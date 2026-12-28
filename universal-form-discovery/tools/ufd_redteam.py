#!/usr/bin/env python3
"""Attack a claimed advantage before it is reported: strengthen the rival and look for the usual mistakes.

  ufd_redteam.py CASE.py [--out REPORT] [--budget 2000] [--seed 0]

CASE.py is your own Python file, and it is run. It defines `case`, a dictionary. Higher scores are better.

  name, claim            text, and the claimed gain as a fraction: 0.25 means 25 % better than the rival
  design, rival          parameters of both, in any form that the functions below accept. The rival is a list of numbers
  design_score(d, mesh)  the same program that found the design
  rival_score(r, mesh)   the same measure for the rival
  meshes                 increasing levels of detail, such as [1, 2, 4]. The first is the one used by the search
  design_bounds          [[low, high], ...] if the design is a list of numbers: without a rule, the design is then optimized like the rival
  rival_bounds           [[low, high], ...] for every number of the rival: sizes, position and orientation too
  published              [{name, compute, value, tolerance}]: known results, or exact cases, that the program must give
  optimum                [{name, compute, bounds, value, tolerance}]: where a known optimum lies when one parameter varies
  second_design(d), second_rival(r)   the score from another method that shares no code
  limits                 [{name, margin, bounds}]: margin(points) gives one number per point, which must not be negative
                         anywhere in the bounds, not only at the points used by the search
  build                  [{name, margin, repair}]: margin(d) must not be negative for a design that can be made. repair, optional,
                         gives the two scores, of the design and of its rival, once what cannot be made is removed
  rules                  [{name, design_score, rival_score}]: the same scores without one rule that you chose yourself. Optional,
                         best(): the two scores once both are optimized without the rule
  runs                   scores of the same search with other seeds
  samples                [{name, design_score(d), rival_score(r)}]: the same scores with data that the search never used, such as
                         other random particles, scenarios or measurements. Give at least three, so that their noise is
                         known; eight or more is better. [] says that the scores use no sample. Better still, a function: samples(k)
                         gives the sample number k = 0, 1, 2..., each with new data, and the tool asks for more until it can decide
  samples_budget         the most samples that the tool may ask for, the budget by default. Set it for slow programs
  second_budget          evaluations to optimize the rival with the second method, for slow programs. 0 leaves the rival as it is
  families               a problem for ufd_rivals: what a design can be made of, its score and the families already considered. The
                         score must be on the same scale as the two above
  families_budget        evaluations to look for other families, 50 times the budget by default

Checks
  claim       the claimed gain is what the program gives
  rival       the rival is optimized in its bounds, from its own values and from random ones. It must also be better with the
              finest mesh, where the best of both rivals is used
  mesh        both are measured again with finer meshes
  simulator   the program reproduces known results, the place of a known optimum and a second method
  gaps        the limits are attacked between the tested points, with extra effort near the edges of the domain
  build       the design can be made, and the advantage survives without what cannot
  rules       the advantage does not come from a rule that hurts only the rival
  runs        the result does not come from one lucky run
  samples     the advantage remains with data that the search did not use
  families    no other kind of rival, with few free numbers, does better: more parts, unequal parts, numbers left at their usual value

A check without data is reported as "not checked", never as passed. Verdicts: stands, incomplete, overstated, refuted.
With --out, each check is saved in REPORT.partial as soon as it ends. A search expected to take more than a minute is announced.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import runpy
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Callable

try:
    from . import ufd_hybrid as hybrid, ufd_rivals as rivals
except ImportError:
    import ufd_hybrid as hybrid
    import ufd_rivals as rivals

SCHEMA = "ufd.redteam.v4"
CHECKS = ("claim", "rival", "mesh", "simulator", "gaps", "build", "rules", "runs", "samples", "families")
FIELDS = {"name", "claim", "design", "rival", "design_score", "rival_score", "meshes", "rival_bounds", "design_bounds", "published", "optimum",
          "second_design", "second_rival", "second_budget", "limits", "build", "rules", "runs", "samples", "families",
          "families_budget", "samples_budget"}
SHARE = 0.1  # part of the claimed gain that may be lost before it counts as an error
DOUBT = 0.05  # chance of a wrong answer, in each direction and against each rival, for a design exactly at that limit


def gain(design: float, rival: float) -> float:
    if not (math.isfinite(design) and math.isfinite(rival)) or rival == 0:
        return math.nan
    return (design - rival) / abs(rival)


# ---------------------------------------------------------------- searches

def strengthen(score: Callable[[list[float]], float], bounds: list, start: list[float] | None, budget: int,
               seed: int) -> tuple[float, list[float]]:
    """Best parameters in the bounds: a local climb from the given ones, then global searches with other seeds."""
    def place(u):
        return [a + (b - a) * v for (a, b), v in zip(bounds, u)]

    def cost(u):
        try:
            value = float(score(place(u)))
        except (ArithmeticError, ValueError):
            return math.inf
        return -value if math.isfinite(value) else math.inf
    best = (math.inf, [0.5] * len(bounds))
    if start is not None:
        u = [min(1.0, max(0.0, (v - a) / (b - a) if b > a else 0.0)) for (a, b), v in zip(bounds, start)]
        best = descend(cost, u, budget // 4, 0.1)
    for k in range(2):
        state = hybrid.HybridState(len(bounds), seed + k, cost)
        state.advance(budget * 3 // 8)
        if state.best_vector is not None:
            best = min(best, (state.best_score, state.best_vector), key=lambda v: v[0])
    return -best[0], place(best[1])


def descend(cost: Callable, u: list[float], budget: int, step: float) -> tuple[float, list[float]]:
    """Pattern search on the unit box. It needs no slopes and does not trust any mesh."""
    value, used, u = cost(u), 1, list(u)
    while used < budget and step > 1e-9:
        better = False
        for i in range(len(u)):
            for sign in (1, -1):
                v = u[:]
                v[i] = min(1.0, max(0.0, v[i] + sign * step))
                if v[i] == u[i]:
                    continue
                new = cost(v)
                used += 1
                if new < value:
                    value, u, better = new, v, True
                    break
        step = step * 1.5 if better else step / 3
    return value, u


def lowest(margin: Callable[[list], list], bounds: list, budget: int, seed: int) -> tuple[float, list[float]]:
    """The worst point of a continuous domain. Half of the first points crowd the edges at every scale, where thin strips hide."""
    rng, n = random.Random(seed), len(bounds)

    def place(u):
        return [a + (b - a) * v for (a, b), v in zip(bounds, u)]

    def draw(edge):
        u = [rng.random() for _ in range(n)]
        if edge:
            for i in rng.sample(range(n), rng.randint(1, n)):
                near = 10 ** rng.uniform(-7, -0.5)
                u[i] = rng.choice((near, 1 - near, 0.0, 1.0) if rng.random() < 0.2 else (near, 1 - near))
        return u

    def measure(points):
        values = [float(v) for v in margin([place(u) for u in points])]
        if len(values) != len(points):
            raise ValueError("margin must give one number per point")
        return [v if v == v else -math.inf for v in values]  # a margin that cannot be computed is not a pass
    points = [draw(i % 2) for i in range(budget // 2)]
    pool = sorted(zip(measure(points), points), key=lambda p: p[0])
    # Close in on the worst places, many at once: each round tries points around the best ones, at smaller distances.
    keep, rounds = 40, 25
    crowd = pool[:keep]
    for k in range(rounds):
        near, trial = 0.1 * 0.6 ** k, []
        for _ in range(max(keep, budget // 2 // rounds)):
            _, u = crowd[min(int(rng.expovariate(0.1)), len(crowd) - 1)]
            trial.append([min(1.0, max(0.0, v + rng.gauss(0, near * (min(v, 1 - v) + 1e-4 if rng.random() < 0.5 else 1)))) for v in u])
        crowd = sorted(crowd + list(zip(measure(trial), trial)), key=lambda p: p[0])[:keep]
    value, u = crowd[0]
    return value, place(u)


def tightest_bend(points: list[list[float]], closed: bool = True) -> float:
    """Smallest radius of curvature along a path, from the circle through each point and its neighbours. For `build` margins."""
    n, best = len(points), math.inf
    for i in range(n if closed else n - 2):
        a, b, c = points[i], points[(i + 1) % n], points[(i + 2) % n]
        x, y, z = math.dist(a, b), math.dist(b, c), math.dist(a, c)
        s = (x + y + z) / 2
        area = math.sqrt(max(0.0, s * (s - x) * (s - y) * (s - z)))
        if area > 1e-12 * max(x, y, z) ** 2:
            best = min(best, x * y * z / (4 * area))
        elif z < 0.5 * (x + y):  # the path turns back on itself
            return 0.0
    return best


# ---------------------------------------------------------------- checks. Each returns (status, what was found, numbers)

def _spread(case):
    return max(SHARE * abs(case["claim"]), 1e-9)


def check_claim(case, budget, seed):
    mesh = case["meshes"][0]
    d, r = case["design_score"](case["design"], mesh), case["rival_score"](case["rival"], mesh)
    found = gain(d, r)
    numbers = {"design": d, "rival": r, "gain": found}
    if not found >= case["claim"] - _spread(case):
        return "error", f"the program gives a gain of {found:.2%}, not {case['claim']:.2%}", numbers
    return "ok", f"the program gives the claimed gain, {found:.2%}", numbers


def check_rival(case, budget, seed):
    if not case.get("rival_bounds"):
        return "not checked", "no bounds for the rival, so it could not be optimized", {}
    mesh = case["meshes"][0]
    before = case["rival_score"](case["rival"], mesh)
    after, best = strengthen(lambda r: case["rival_score"](r, mesh), case["rival_bounds"], case["rival"], budget, seed)
    if after <= before:
        after, best = before, list(case["rival"])
    d = case["design_score"](case["design"], mesh)
    now, claimed = gain(d, after), gain(d, before)
    numbers = {"before": before, "after": after, "rival": best, "gain": now}
    edge = [i + 1 for i, (v, (a, b)) in enumerate(zip(best, case["rival_bounds"])) if b > a and min(v - a, b - v) <= 1e-6 * (b - a)]
    note = f". Its numbers {edge} end at the edge of their bounds: wider ones may give a stronger rival" if edge else ""
    numbers["at_edge"] = edge
    if now >= case["claim"] - _spread(case):
        return "ok", f"optimizing the rival leaves a gain of {now:.2%}{note}", numbers
    if after > before and len(case["meshes"]) > 1 and claimed >= case["claim"] - _spread(case):
        fine = case["meshes"][-1]
        old, new = case["rival_score"](case["rival"], fine), case["rival_score"](best, fine)
        numbers |= {"fine_before": old, "fine_after": new}
        top = case["design_score"](case["design"], fine)
        if gain(top, old) - gain(top, max(old, new)) <= _spread(case):  # it only exploits the coarse mesh, as a design could
            numbers |= {"coarse_gain": numbers.pop("gain"), "coarse_rival": best, "rival": list(case["rival"])}
            return "ok", f"optimizing the rival leaves a gain of {now:.2%} with the coarse mesh, but with the finest one it is no better than yours{note}", numbers
    return "error", f"the rival was weak: optimized, it goes from {before:.6g} to {after:.6g} and the gain is {now:.2%}{note}", numbers


def _rivals(case):
    """The rival of the author and the optimized one. A rival found with a coarse mesh can be the worse of the two with a fine one."""
    return [case["rival"]] + ([case["_rival"]] if case["_rival"] != case["rival"] else [])


def check_mesh(case, budget, seed):
    if len(case["meshes"]) < 2:
        return "not checked", "only one mesh was given", {}
    rows = [(m, case["design_score"](case["design"], m), max(case["rival_score"](r, m) for r in _rivals(case))) for m in case["meshes"]]
    gains = [gain(d, r) for _, d, r in rows]
    numbers = {"meshes": [{"mesh": m, "design": d, "rival": r, "gain": g} for (m, d, r), g in zip(rows, gains)]}
    if not gains[-1] >= gains[0] - _spread(case):
        return "error", f"the coarse mesh flatters the design: the gain goes from {gains[0]:.2%} to {gains[-1]:.2%} with the finest one", numbers
    if len(rows) > 2 and abs(gains[-1] - gains[-2]) > max(_spread(case), 0.5 * abs(gains[0] - gains[-2])):
        return "error", "the gain has not settled with the finest mesh", numbers
    return "ok", f"the gain is {gains[-1]:.2%} with the finest mesh", numbers


def check_simulator(case, budget, seed):
    wrong, done, numbers = [], [], []
    for known in case.get("published") or []:
        value = float(known["compute"]())
        off = abs(value - known["value"]) / max(abs(known["value"]), 1e-300)
        numbers.append({"known": known["name"], "expected": known["value"], "computed": value})
        (done if off <= known["tolerance"] else wrong).append(f"{known['name']}: {value:.6g} instead of {known['value']:.6g}")
    for known in case.get("optimum") or []:
        a, b = known["bounds"]
        grid = [a + (b - a) * i / 60 for i in range(61)]
        top = max(grid, key=known["compute"])
        cell = (b - a) / 60
        _, u = descend(lambda u: -known["compute"](a + (b - a) * u[0]), [(top - a) / (b - a)], 60, cell / (b - a) / 2)
        place = a + (b - a) * u[0]
        numbers.append({"known": known["name"], "expected": known["value"], "computed": place})
        (done if abs(place - known["value"]) <= known["tolerance"] else wrong).append(
            f"{known['name']}: the optimum is at {place:.6g} instead of {known['value']:.6g}")
    if case.get("second_design") and case.get("second_rival"):
        mesh, count = case["meshes"][-1], case.get("second_budget", budget // 2)
        started = time.perf_counter()
        r, rival = max(((case["second_rival"](v), v) for v in _rivals(case)), key=lambda v: v[0])
        each = (time.perf_counter() - started) / len(_rivals(case))
        d, optimized = case["second_design"](case["design"]), bool(case.get("rival_bounds")) and count > 0
        if optimized:  # a wrong program also chooses a wrong rival, so it is optimized with the second method too
            if each * count > 60:
                print(f"optimizing the rival with the second method: {count} evaluations of {each:.2g} s, about {each * count / 60:.0f} minutes. "
                      "Set second_budget in the case to change it", file=sys.stderr, flush=True)
            r = max(r, strengthen(case["second_rival"], case["rival_bounds"], rival, count, seed)[0])
        ours, theirs = gain(case["design_score"](case["design"], mesh), max(case["rival_score"](v, mesh) for v in _rivals(case))), gain(d, r)
        numbers.append({"known": "second method", "design": d, "rival": r, "gain": theirs, "rival_optimized": optimized})
        (done if theirs >= ours - _spread(case) else wrong).append(f"a second method gives a gain of {theirs:.2%} instead of {ours:.2%}")
    if wrong:
        return "error", "; ".join(wrong), {"comparisons": numbers}
    if any(row.get("rival_optimized") is False for row in numbers):
        return "ok", f"{len(done)} known results or methods agree, but the rival was not optimized with the second method", {"comparisons": numbers}
    if not done:
        return "not checked", "no published result, exact case or second method was given", {}
    return "ok", f"{len(done)} known results or methods agree", {"comparisons": numbers}


def check_gaps(case, budget, seed):
    if not case.get("limits"):
        return "not checked", "no limits were given that must hold at every point", {}
    wrong, numbers = [], []
    for limit in case["limits"]:
        value, point = lowest(limit["margin"], limit["bounds"], 20 * budget, seed)
        numbers.append({"limit": limit["name"], "margin": value, "at": point})
        if value < 0:
            wrong.append(f"{limit['name']} fails by {-value:.3g} at {[round(v, 6) for v in point]}")
    if wrong:
        return "error", "; ".join(wrong), {"limits": numbers}
    return "ok", "no point was found that breaks a limit, which is not a proof", {"limits": numbers}


def check_build(case, budget, seed):
    if not case.get("build"):
        return "not checked", "no rule was given about what can be made", {}
    wrong, numbers = [], []
    for rule in case["build"]:
        value = float(rule["margin"](case["design"]))
        row = {"rule": rule["name"], "margin": value}
        if not value >= 0:
            text = f"{rule['name']} fails by {-value:.3g}"
            if rule.get("repair"):
                d, r = rule["repair"]()
                row |= {"design": d, "rival": r, "gain": gain(d, r)}
                text += f", and without what cannot be made the gain is {gain(d, r):.2%}"
            wrong.append(text)
        numbers.append(row)
    if wrong:
        return "error", "; ".join(wrong), {"rules": numbers}
    return "ok", "the design meets the rules about what can be made", {"rules": numbers}


def check_rules(case, budget, seed):
    if case.get("rules") is None:
        return "not checked", "it was not said which rules of the comparison were chosen by the author", {}
    wrong, numbers = [], []
    mesh = case["meshes"][-1 if case.get("_coarse") else 0]  # where the coarse mesh can be exploited, only the finest one counts
    for rule in case["rules"]:
        d, r = rule["design_score"](case["design"], mesh), rule["rival_score"](case["_rival"], mesh)
        if rule.get("best"):  # both optimized by the caller
            d, r = (max(old, new) for old, new in zip((d, r), rule["best"]()))
        elif case.get("rival_bounds"):
            r = max(r, strengthen(lambda v: rule["rival_score"](v, mesh), case["rival_bounds"], case["_rival"], budget, seed)[0])
        if case.get("design_bounds") and not rule.get("best"):  # the rival may use the new freedom, so the design may too
            d = max(d, strengthen(lambda v: rule["design_score"](v, mesh), case["design_bounds"], case["design"], budget, seed)[0])
        numbers.append({"without": rule["name"], "design": d, "rival": r, "gain": gain(d, r)})
        if not gain(d, r) >= case["claim"] - _spread(case):
            wrong.append(f"without the rule '{rule['name']}' the gain is {gain(d, r):.2%}")
    return ("error", "; ".join(wrong), {"rules": numbers}) if wrong else ("ok", "the gain does not depend on the rules chosen by the author", {"rules": numbers})


def check_runs(case, budget, seed):
    runs = case.get("runs")
    if not runs or len(runs) < 2:
        return "not checked", "the search was not repeated with other seeds", {}
    r = case["rival_score"](case["_rival"], case["meshes"][0])
    gains = sorted(gain(v, r) for v in runs)
    middle = gains[len(gains) // 2] if len(gains) % 2 else (gains[len(gains) // 2 - 1] + gains[len(gains) // 2]) / 2
    if middle <= 0:
        return "error", f"it is a lucky run: the usual run has a gain of {middle:.2%}", {"gains": gains}
    return "ok", f"the usual run has a gain of {middle:.2%}, and the worst {gains[0]:.2%}", {"gains": gains}


def student(tail: float, free: int) -> float:
    """The value that Student's t with `free` degrees of freedom exceeds with probability `tail`."""
    z = statistics.NormalDist().inv_cdf(1 - tail)
    if free > 200:
        return z + (z ** 3 + z) / (4 * free)
    scale = math.exp(math.lgamma((free + 1) / 2) - math.lgamma(free / 2)) / math.sqrt(math.pi)

    def beyond(angle):  # t = sqrt(free) tan(angle) turns the tail into an integral of a power of the cosine
        n, width = 400, math.pi / 2 - angle
        heights = [math.cos(angle + width * i / n) ** (free - 1) for i in range(n)] + [0.0 if free > 1 else 1.0]
        return scale * width / n / 3 * (heights[0] + heights[-1] + 4 * sum(heights[1:-1:2]) + 2 * sum(heights[2:-1:2]))
    low, high = 0.0, math.pi / 2
    for _ in range(50):
        middle = (low + high) / 2
        low, high = (middle, high) if beyond(middle) > tail else (low, middle)
    return math.sqrt(free) * math.tan(low)


def _judge(scores, floor, tail):
    """Is the gain over one rival above `floor`? `scores` has the pair of both designs with each sample.

    The gain is above the floor when the mean of design - rival - floor |rival| is positive. That mean is a plain average,
    so Student's t applies to it even if the scores change a lot between samples. Returns the answer, None if in doubt."""
    n = len(scores)
    d, r = (math.fsum(column) / n for column in zip(*scores))
    size = math.copysign(1.0, r)
    lead = [a - b * (1 + floor * size) for a, b in scores]
    middle = math.fsum(lead) / n
    row = {"gain": gain(d, r), "design": d, "rival": r, "noise": None}
    if n < 3:  # the noise is unknown
        return middle >= 0, row
    error = math.sqrt(math.fsum((v - middle) ** 2 for v in lead) / (n - 1) / n)
    reach = student(tail, n - 1) * error
    row |= {"noise": reach / abs(r) if r else math.inf, "needed": n * (reach / middle) ** 2 if middle else math.inf}
    return (True if middle - reach >= 0 else False if middle + reach < 0 else None), row


def check_samples(case, budget, seed):
    given = case.get("samples")
    if given is None:
        return "not checked", "it was not said whether the scores use a sample that the search could adjust to", {}
    endless = callable(given)
    if not endless and not given:
        return "ok", "the author says that the scores use no sample", {}
    if endless:  # the answer is looked at after 8, 16, 32... samples, and the allowed doubt is shared among the looks
        most, looks = max(8, case.get("samples_budget") or budget), [8]
        while looks[-1] < most:
            looks.append(min(most, 2 * looks[-1]))
    else:
        looks = [len(given)]
    floor, teams, rows = case["claim"] - _spread(case), _rivals(case), []
    started = time.perf_counter()
    for count in looks:
        while len(rows) < count:
            sample = given(len(rows)) if endless else given[len(rows)]
            rows.append({"sample": sample["name"], "design": float(sample["design_score"](case["design"])),
                         "rivals": [float(sample["rival_score"](v)) for v in teams]})
        broken = [row["sample"] for row in rows if not all(map(math.isfinite, [row["design"], *row["rivals"]]))]
        if broken:
            return "error", f"the scores cannot be calculated with new data: {broken[0]}", {"samples": rows}
        if endless and count == 8 and all(row["design"] == rows[0]["design"] and row["rivals"] == rows[0]["rivals"] for row in rows):
            return "not checked", "samples(k) gives the same scores for every k, so its data are not new", {"samples": rows}
        # Every rival is judged with all the samples. Taking the better one in each sample would favour the rivals.
        judged = [_judge([(row["design"], row["rivals"][i]) for row in rows], floor, DOUBT / len(looks)) for i in range(len(teams))]
        answers, worst = [answer for answer, _ in judged], min((row for _, row in judged), key=lambda row: row["gain"])
        if False in answers or None not in answers:
            break
        each = (time.perf_counter() - started) / count
        if endless and count == 8 and each * (most - count) > 60:
            print(f"looking at new data: up to {most} samples of {each:.2g} s, about {each * most / 60:.0f} minutes. "
                  "Set samples_budget in the case to change it", file=sys.stderr, flush=True)
    numbers = {"samples": rows, "count": len(rows), "gain": worst["gain"], "noise": worst["noise"]}
    about = f"{worst['gain']:.2%}" + (f", give or take {worst['noise']:.2%}" if worst["noise"] is not None else ", with unknown noise")
    if False in answers:
        return "error", f"the design is adjusted to its own data: with {len(rows)} samples that the search did not use the gain is {about}", numbers
    if None in answers:
        numbers["undecided_gain"] = numbers.pop("gain")
        needed = max(row["needed"] for answer, row in judged if answer is None)
        more = f"About {math.ceil(needed)} samples like these are needed" if needed < 1e6 else "The gain is too close to the limit"
        return "not checked", f"{len(rows)} new samples give {about}, so they cannot decide. {more}", numbers
    return "ok", f"with {len(rows)} samples that the search did not use the gain is {about}", numbers


def check_families(case, budget, seed):
    if not case.get("families"):
        return "not checked", "it was not said what a rival can be made of, so other kinds of rival were not tried", {}
    found = rivals.hunt(case["families"], case.get("families_budget") or 50 * budget, seed)
    mesh = case["meshes"][-1]
    d, r = case["design_score"](case["design"], mesh), max(case["rival_score"](v, mesh) for v in _rivals(case))
    best = found["strongest"]
    numbers = {"families": found["families"], "evaluations": found["evaluations"], "closed": found["closed"], "best": best, "front": found["front"]}
    if not found["conclusive"]:
        return "not checked", f"only {found['families']} other families fit in the budget and none beats the rival. Set a larger families_budget", numbers
    if best["score"] <= r:
        return "ok", f"{found['families']} other families were tried and none beats the rival", numbers
    numbers["gain"] = gain(d, best["score"])
    text = f"{best['family']}, with {best['numbers']} free numbers, scores {best['score']:.6g} against {r:.6g}, and the gain is {numbers['gain']:.2%}"
    if not numbers["gain"] >= case["claim"] - _spread(case):
        return "error", "a kind of rival was missing: " + text, numbers
    return "ok", "a better kind of rival exists, but the advantage remains: " + text, numbers


# ---------------------------------------------------------------- report

def normalize(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict) or set(raw) - FIELDS:
        raise ValueError("the case accepts " + ", ".join(sorted(FIELDS)))
    missing = {"name", "claim", "design", "rival", "design_score", "rival_score"} - set(raw)
    if missing:
        raise ValueError("the case needs " + ", ".join(sorted(missing)))
    case = dict(raw)
    if isinstance(case["claim"], bool) or not isinstance(case["claim"], (int, float)) or not 0 < case["claim"] < math.inf:
        raise ValueError("claim must be a gain above 0, such as 0.25")
    case["meshes"] = list(case.get("meshes") or [1])
    bounds = case.get("rival_bounds")
    if bounds and (len(bounds) != len(case["rival"]) or not all(a <= b for a, b in bounds)):
        raise ValueError("rival_bounds needs one [low, high] for each number of the rival")
    for name in ("second_budget", "families_budget", "samples_budget"):
        count = case.get(name, 0)
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError(f"{name} must be a whole number, 0 or more")
    return case


def audit(raw: Any, budget: int = 2000, seed: int = 0, save: Callable[[list], None] | None = None) -> dict[str, Any]:
    """`save` receives the checks made so far, after each one."""
    case = normalize(raw)
    case["_rival"], checks = case["rival"], []
    for name in CHECKS:
        try:
            status, found, numbers = globals()["check_" + name](case, budget, seed)
        except Exception as error:  # noqa: BLE001  the functions of the case are the user's
            status, found, numbers = "error", f"the check could not finish: {type(error).__name__}: {error}", {}
        if name == "rival" and "rival" in numbers:
            case["_rival"], case["_coarse"] = numbers["rival"], "coarse_rival" in numbers  # later checks face the strongest rival
        checks.append({"check": name, "status": status, "found": found, "numbers": numbers})
        if save:
            save(checks)
    errors = [c["check"] for c in checks if c["status"] == "error"]
    skipped = [c["check"] for c in checks if c["status"] == "not checked"]
    left = _corrected(case, checks)
    verdict = ("refuted" if not left > 0 or {"gaps", "simulator"} & set(errors) else "overstated") if errors else \
        "incomplete" if skipped else "stands"
    return {"schema": SCHEMA, "name": case["name"], "claim": case["claim"], "verdict": verdict, "gain_left": left, "errors": errors,
            "not_checked": skipped, "checks": checks,
            "limits": "It only finds what these checks look for. 'stands' means that they failed to break the claim, not that it is proved."}


def _corrected(case, checks) -> float:
    """The smallest gain seen: strongest rival, finest mesh, without the author's rules and without what cannot be made."""
    gains = []

    def collect(value):
        if isinstance(value, dict):
            for key, v in value.items():
                if key == "gain":
                    gains.append(v if v == v else -math.inf)
                else:
                    collect(v)
        elif isinstance(value, list):
            for v in value:
                collect(v)
    for check in checks:
        if check["check"] != "mesh":
            collect(check["numbers"])
    meshes = next(c["numbers"] for c in checks if c["check"] == "mesh").get("meshes")
    if meshes:
        collect(meshes[-1])
    return min(gains) if gains else -math.inf


def explain(report: dict[str, Any]) -> str:
    mark = {"ok": "passed", "error": "ERROR", "not checked": "not checked"}
    lines = [f"{report['name']}: {report['verdict']}. Claimed gain {report['claim']:.2%}, smallest gain left {report['gain_left']:.2%}"]
    lines += [f"  {c['check']:9} {mark[c['status']]:11} {c['found']}" for c in report["checks"]]
    return "\n".join(lines + [report["limits"]])


def _plain(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if value is None or isinstance(value, (bool, int, str)):
        return value
    number = float(value)
    return number if math.isfinite(number) else str(number)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", help="your own Python file. It is executed")
    parser.add_argument("--out")
    parser.add_argument("--budget", type=int, default=2000, help="evaluations of the rival, and a twentieth of the points for each limit")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    try:
        out, partial = args.out and Path(args.out), args.out and Path(args.out + ".partial")
        if out and out.exists():
            raise ValueError(f"{out} exists already")

        def save(checks):
            partial.write_text(json.dumps(_plain({"schema": SCHEMA + ".partial", "checks": checks}), indent=1, allow_nan=False) + "\n", encoding="utf-8")
        report = audit(runpy.run_path(args.case)["case"], args.budget, args.seed, save if out else None)
        if out:
            with open(out, "x", encoding="utf-8") as handle:
                json.dump(_plain(report), handle, indent=1, allow_nan=False)
                handle.write("\n")
            partial.unlink(missing_ok=True)
        print(explain(report))
        return 0 if report["verdict"] == "stands" else 1
    except (OSError, ValueError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
