"""Does UFD investigate well alone when several rules conflict? See CONFLICTING_RULES_PROTOCOL.md.

  python -m benchmarks.conflicting check               exact cases of the six programs
  python -m benchmarks.conflicting run --out FILE      36 investigations and the referee. Needs SciPy
  python -m benchmarks.conflicting report FILE
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
import warnings
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "universal-form-discovery"))
from tools import ufd_investigate as investigate, ufd_redteam as redteam, ufd_rivals as rivals  # noqa: E402

BUDGET, CASES = 3_000_000, 3


def problem(name, parts, terms, first, numbers, most, ordered=False):
    def score(d, mesh):
        values, rules = terms(d, mesh)
        return min(values) / (1 + 50 * sum(max(0.0, -r) for r in rules))
    return {"name": name, "parts": parts, "score": score, "terms": terms, "rivals": first, "numbers": numbers, "most": most, "ordered": ordered}


# -------------------------------------------------------------- the six fields

def shaft(rng):
    """Load at the tip of a cantilever of length 1 and width 1. Stress grows with the distance to the tip."""
    strong, soft, mass = rng.uniform(1, 2), rng.uniform(2, 8), rng.uniform(0.35, 0.6)

    def terms(d, mesh):
        total = sum(v[0] for _, v in d)
        start, sag, used, loads = 0.0, 0.0, 0.0, []
        for _, (length, height) in d:
            a, b = 1 - start, max(0.0, 1 - start - length / total)
            loads.append(strong * height ** 2 / a)
            sag += (a ** 3 - b ** 3) / (3 * height ** 3)
            used += height * length / total
            start = 1 - b
        return loads + [soft / sag], [1 - used / mass]
    return problem("shaft", {"segment": {"length": [0.05, 1], "height": [0.1, 1]}}, terms, [[["segment", {"length": 1}]]], 3, 6, True)


def antenna(rng):
    """Pairs of elements at equal distances from the centre, in wavelengths. The score is one minus the highest side lobe."""
    edge, wide, even = rng.uniform(0.14, 0.2), rng.uniform(3.0, 4.0), rng.uniform(0.8, 0.95)
    angles = [edge + (1 - edge) * k / 39 for k in range(40)]

    def terms(d, mesh):
        total = sum(w for _, (_, w) in d)
        values = []
        for u in angles:
            f = sum(w * math.cos(2 * math.pi * x * u) for _, (x, w) in d) / total
            values += [1 - f, 1 + f]
        places = sorted(x for _, (x, _) in d)
        apart = [places[0] - 0.2] + [b - a - 0.4 for a, b in zip(places, places[1:])]
        return values, apart + [1 - places[-1] / wide, total ** 2 / (len(d) * sum(w * w for _, (_, w) in d)) - even]
    return problem("antenna", {"pair": {"place": [0.2, 4], "weight": [0.1, 1, 1]}}, terms, [[["pair", {"weight": 1}]] * 2, [["pair", {"weight": 1}]] * 3], 4, 6)


def doses(rng):
    """Level of a drug that is absorbed and removed at fixed rates. The lowest level from hour 2 to hour 24 counts."""
    enter, leave, top, total, apart = rng.uniform(0.8, 2), rng.uniform(0.12, 0.3), rng.uniform(1.2, 1.8), rng.uniform(4, 7), rng.uniform(2, 4)
    hours = [0.5 * k for k in range(1, 49)]

    def terms(d, mesh):
        level = [sum(a * enter / (enter - leave) * (math.exp(-leave * (t - s)) - math.exp(-enter * (t - s))) for _, (s, a) in d if t > s) for t in hours]
        times = sorted(s for _, (s, _) in d)
        return level[3:], [1 - v / top for v in level] + [(b - a) / apart - 1 for a, b in zip(times, times[1:])] + [1 - sum(a for _, (_, a) in d) / total]
    return problem("doses", {"dose": {"time": [0, 24, 0], "amount": [0.05, 4]}}, terms, [[["dose", {"time": 0}]], [["dose", {"time": 0}], ["dose", {}]]], 5, 6)


def coils(rng):
    """Pairs of coils at both sides of the centre. Field on the axis, in units of mu0 / 2."""
    zone, even, stray, power = rng.uniform(0.3, 0.6), rng.uniform(0.01, 0.05), rng.uniform(0.01, 0.05), rng.uniform(2, 5)
    near, far = [zone * k / 8 for k in range(9)], [3.0, 4.0, 5.0]

    def terms(d, mesh):
        def field(z):
            return sum(i * r * r * ((r * r + (z - p) ** 2) ** -1.5 + (r * r + (z + p) ** 2) ** -1.5) for _, (r, p, i) in d)
        inside = [field(z) for z in near]
        rules = [even - v / inside[0] + 1 for v in inside] + [even + v / inside[0] - 1 for v in inside] if inside[0] > 1e-6 else [-1.0] * 18
        out = [field(z) for z in far]
        return inside, rules + [stray - v for v in out] + [stray + v for v in out] + [1 - sum(2 * r * i * i for _, (r, _, i) in d) / power]
    return problem("coils", {"pair": {"radius": [0.4, 1.5], "place": [0.1, 2], "current": [-3, 3]}}, terms, [[["pair", {}]]], 6, 4)


def wall(rng):
    """Layers from the hot side to the cold one. Conductivity, highest temperature, price and weight of each material."""
    hot, cold = rng.uniform(900, 1300), 20.0
    stuff = {"brick": (1.2, 1500, 1.0, 2.0), "fibre": (0.25, 1100, 8.0, 0.3), "wool": (0.06, 600, 3.0, 0.1), "foam": (0.03, 120, 2.0, 0.04)}
    price, load, deep = rng.uniform(0.6, 1.4), rng.uniform(0.3, 0.6), rng.uniform(0.25, 0.5)

    def terms(d, mesh):
        r = [v[0] / stuff[k][0] for k, v in d]
        total = 0.15 + sum(r)
        rules, gone = [], 0.05
        for (k, _), one in zip(d, r):
            rules.append((stuff[k][1] - (hot - (hot - cold) * gone / total)) / 1000)
            gone += one
        return [total], rules + [1 - sum(v[0] * stuff[k][2] for k, v in d) / price, 1 - sum(v[0] * stuff[k][3] for k, v in d) / load, 1 - sum(v[0] for _, v in d) / deep]
    return problem("wall", {k: {"thickness": [0.002, 0.5]} for k in stuff}, terms, [[["brick", {}]], [["brick", {}], ["wool", {}]]], 3, 6, True)


def dampers(rng):
    """A mass on a spring, pushed at any frequency, with small masses hung from it. The score is one over the largest movement."""
    mass, travel, own = rng.uniform(0.03, 0.08), rng.uniform(2.5, 5), rng.uniform(0.002, 0.01)
    speeds = [0.7 + 0.6 * k / 39 for k in range(40)]

    def terms(d, mesh):
        values, moves = [], []
        for w in speeds:
            stiff, parts = complex(1 - w * w, 2 * own * w), []
            for _, (m, f, c) in d:
                k = complex(f * f, 2 * c * f * w)
                parts.append(w * w / (k - w * w))
                stiff -= m * w * w * k / (k - w * w)
            x = 1 / stiff
            values.append(abs(stiff))
            moves += [1 - abs(x * p) / (10 * travel) for p in parts]
        return values, moves + [1 - sum(m for _, (m, _, _) in d) / mass]
    return problem("dampers", {"damper": {"mass": [0.001, 0.08], "tuning": [0.7, 1.3], "damping": [0.005, 0.4]}}, terms, [[["damper", {}]]], 5, 4)


FIELDS = {f.__name__: f for f in (shaft, antenna, doses, coils, wall, dampers)}


def case(name, k):
    return FIELDS[name](random.Random(f"conflicting-{name}-{k}"))


def check():
    """Exact cases: they do not depend on the random numbers, or are compared with their formula."""
    def near(a, b):
        assert abs(a - b) < 1e-9 * max(1, abs(b)), (a, b)
    rng = random.Random(1)
    v, _ = shaft(random.Random(1))["terms"]([("segment", [1, 0.5])], 1)
    strong, soft = rng.uniform(1, 2), rng.uniform(2, 8)
    near(v[0], strong / 4), near(v[1], soft * 3 * 0.5 ** 3)  # P = 3 E I d / L^3, with E / 12 in one constant
    split = shaft(random.Random(1))["terms"]([("segment", [1, 0.5]), ("segment", [2, 0.5])], 1)[0]
    near(split[-1], v[1])
    v, _ = antenna(random.Random(1))["terms"]([("pair", [1.0, 1]), ("pair", [2.0, 1])], 1)
    near(v[-2], 0.0)  # whole wavelengths add up at the last angle
    rng = random.Random(1)
    enter, leave = rng.uniform(0.8, 2), rng.uniform(0.12, 0.3)
    v, _ = doses(random.Random(1))["terms"]([("dose", [0, 1])], 1)
    near(v[0], enter / (enter - leave) * (math.exp(-2 * leave) - math.exp(-2 * enter)))
    v, _ = coils(random.Random(1))["terms"]([("pair", [1.0, 0.5, 1.0])], 1)
    near(v[0], 2 * 0.8 ** 1.5)  # Helmholtz
    v, _ = wall(random.Random(1))["terms"]([("brick", [0.12]), ("wool", [0.06])], 1)
    near(v[0], 0.15 + 0.1 + 1.0)
    v, _ = dampers(random.Random(1))["terms"]([("damper", [1e-3, 1.0, 0.1])], 1)
    w, z, m = 0.7, 0.1, 1e-3
    rng = random.Random(1)
    rng.uniform(0, 1), rng.uniform(0, 1)
    own = rng.uniform(0.002, 0.01)
    k = 1 + 2j * z * w  # Den Hartog, damper tuned to the main mass
    near(v[0], abs(((1 - w * w + 2j * own * w) * (k - w * w) - m * w * w * k) / (k - w * w)))
    for name in FIELDS:
        for i in range(CASES):
            p = case(name, i)
            assert max(rivals.hunt(p | {"terms": None}, 3000)["strongest"]["score"], 0) > 0
    print("the exact cases are correct")


# -------------------------------------------------------------- the referee, apart from the tool

def settle(p, layout, start):
    """One trip of SLSQP, with the score as one more variable."""
    import numpy as np
    from scipy.optimize import minimize
    space, n = p["space"], len(start)

    def both(x):
        values, rules = p["terms"](space.place(layout, [min(1.0, max(0.0, float(v))) for v in x[:n]]), 1)
        return np.array([v - x[n] for v in values] + list(rules))
    down = np.zeros(n + 1)
    down[n] = -1
    first = min(p["terms"](space.place(layout, list(start)), 1)[0])
    out = minimize(lambda x: -x[n], [*start, first], jac=lambda x: down, method="SLSQP", bounds=[(0, 1)] * n + [(None, None)], constraints={"type": "ineq", "fun": both},
                   options={"maxiter": 200, "ftol": 1e-10})
    u = [min(1.0, max(0.0, float(v))) if v == v else 0.5 for v in out.x[:n]]
    return space.score(space.place(layout, u)), u


def many(p, layout, starts, rng):
    n, best = rivals.size(layout), (-math.inf, None)
    for k in range(starts):
        u = [rng.random() for _ in range(n)] if k % 3 or best[1] is None else [min(1, max(0, v + rng.gauss(0, 0.05))) for v in best[1]]
        try:
            best = max(best, settle(p, layout, u), key=lambda b: b[0])
        except (ValueError, ArithmeticError):
            continue
    return best[0]


def referee(p, seed):
    """The best free design and the best simple family."""
    import itertools
    p = {k: v for k, v in p.items()}
    space = p["space"] = rivals.Space({k: v for k, v in p.items() if k not in ("terms", "space")}, seed)
    rng, kinds = random.Random(seed), list(space.names)
    choose = itertools.product if space.ordered else itertools.combinations_with_replacement
    free = simple = -math.inf
    plans = [k for m in range(1, space.most + 1) for k in choose(kinds, repeat=m)] if space.ordered else [k for m in range(1, space.most + 1) for k in choose(kinds, m)]
    layouts = [space.read([[k, {}] for k in plan]) for plan in plans]
    if len(layouts) > 40:  # many orders of materials: a short look at each, and more at the best
        rough = sorted(layouts, key=lambda f: -many(p, f, 1, rng))
        rivals_free = sorted((f for f in layouts if rivals.size(f) <= space.numbers), key=lambda f: -many(p, f, 2, rng))[:20]
        layouts = rough[:60] + rivals_free
    for layout in layouts:
        small = rivals.size(layout) <= space.numbers
        value = many(p, layout, 40 if len(layouts) > 40 else 200, rng)
        free, simple = max(free, value), max(simple, value) if small else simple
    tied = {}
    for _ in range(4000):  # equal and usual numbers drawn at random
        rows, count = [], 0
        for _ in range(rng.randint(1, space.most)):
            kind, slots = rng.choice(kinds), []
            twins = [s for k, s in rows if k == kind]
            for j, usual in enumerate(space.usual[kind]):
                role = rng.random()
                if usual is not None and role < 0.4:
                    slots.append(("fixed", usual))
                elif twins and role < 0.8:
                    slots.append(rng.choice(twins)[j] if role < 0.7 else rivals.reflect(rng.choice(twins)[j]))
                else:
                    slots.append(("free", count))
                    count += 1
            rows.append((kind, tuple(slots)))
        layout = rivals.canonical(tuple(rows), space.ordered)
        if 0 < rivals.size(layout) <= space.numbers and len(tied) < 300:
            tied.setdefault(layout, None)
    for layout in tied:
        tied[layout] = many(p, layout, 2, rng)
    for layout in sorted(tied, key=lambda f: -tied[f])[:15]:
        simple = max(simple, many(p, layout, 40, rng))
    return {"design": max(free, simple), "rival": simple}


# -------------------------------------------------------------- the test

def one(job):
    name, k = job
    warnings.simplefilter("ignore")
    p, row = case(name, k), {"field": name, "case": k}
    for label in ("with", "without"):
        started = time.perf_counter()
        question = {"name": name, "problem": p if label == "with" else {a: b for a, b in p.items() if a != "terms"}}
        try:
            r = investigate.investigate({"name": name, "questions": [question]}, BUDGET, 20 + k)
            design = p["score"](r["design"], 1) if r.get("design") else -math.inf
            row[label] = {"conclusion": r["conclusion"], "why": r["why"], "gain": r.get("gain", 0.0), "design": max(design, r["rival"]["score"]), "rival": p["score"](r["rival"]["design"], 1),
                          "family": r["rival"]["family"], "parts": r.get("design")}
        except Exception as error:  # noqa: BLE001  a crash is a failure of the tool and is counted
            row[label] = {"conclusion": f"crash: {type(error).__name__}: {error}"}
        row[label]["seconds"] = time.perf_counter() - started
    started = time.perf_counter()
    row["referee"] = referee(p, 500 + k) | {"seconds": time.perf_counter() - started}
    return redteam._plain(row)


def truth(row):
    known = [row["referee"], *(row[x] for x in ("with", "without") if "rival" in row[x])]
    rival = max(k["rival"] for k in known)
    return max(max(k["design"] for k in known), rival), rival


def correct(row, label):
    mine, (design, rival) = row[label], truth(row)
    gain = redteam.gain(design, rival)
    return mine["conclusion"] in ("advantage", "no advantage") and (gain > 0.01) == (mine["conclusion"] == "advantage") and abs(gain - mine["gain"]) <= max(0.01, 0.1 * gain)


def report(rows):
    lines = []
    for label in ("with", "without"):
        lines.append(f"{label} terms: {sum(correct(r, label) for r in rows)} of {len(rows)} correct")
    for r in rows:
        design, rival = truth(r)
        text = f"{r['field']:8} {r['case']} true gain {redteam.gain(design, rival):7.2%}"
        for label in ("with", "without"):
            m = r[label]
            text += f" | {label:7} {'ok   ' if correct(r, label) else 'WRONG'} {m['conclusion'][:14]:14}"
            if "rival" in m:
                text += f" {m['gain']:7.2%} design {m['design'] / design:7.2%} rival {m['rival'] / rival:7.2%} of the best known, {m['seconds']:4.0f} s"
        lines.append(text + f" | referee rival {r['referee']['rival'] / rival:.2%} design {r['referee']['design'] / design:.2%}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("check", "run", "report"))
    parser.add_argument("file", nargs="?")
    parser.add_argument("--out")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.command == "check":
        return check()
    if args.command == "report":
        return print(report(json.loads(Path(args.file).read_text())["rows"]))
    partial = Path(args.out + ".partial")
    rows = json.loads(partial.read_text()) if partial.exists() else []  # an interrupted run goes on
    jobs = [(n, k) for k in range(CASES) for n in FIELDS if (n, k) not in {(r["field"], r["case"]) for r in rows}]
    with Pool(args.jobs) as pool:
        for row in pool.imap_unordered(one, jobs):
            rows.append(row)
            partial.write_text(json.dumps(rows))
            print(len(rows), row["field"], row["case"], file=sys.stderr, flush=True)
    rows.sort(key=lambda r: (list(FIELDS).index(r["field"]), r["case"]))
    Path(args.out).write_text(json.dumps({"schema": "ufd.benchmark.conflicting.v1", "budget": BUDGET, "rows": rows}, indent=1) + "\n")
    partial.unlink(missing_ok=True)
    print(report(rows))


if __name__ == "__main__":
    main()
