#!/usr/bin/env python3
"""Reheated search: make a field strong everywhere it is wanted while it stays below a limit elsewhere. Needs NumPy.

    score = min |A_j x| on the strong points / max |B_i x| on the limit points

A_j and B_i are the responses of any linear system: antennas, loudspeakers, coils, electrodes, heaters, actuators. The
problem is not convex and has many local summits. Two decisions keep the search out of the poor ones:

  hot start  maximize  t + (T/J) sum log(|A_j x|^2 - t) + (T/I) sum log(1 - |B_i x|^2)  and lower the temperature T.
             When T is large every point counts and the landscape has few summits. As T falls only the worst points
             count. Each stage is climbed with Newton steps that reuse the few unknowns, so one path takes milliseconds.
             Half of the paths use log |A_j x|^2 instead of |A_j x|^2, which leads to other summits.
  reheating  push the best shape, at random or by turning the field over at the points that block it, raise T again
             and cool. The temperatures and pushes that worked before are chosen more often.

  ufd_maxmin.py run SPEC --out ARTIFACT      SPEC: the 'table' format of ufd_freeform, plus an optional number of solves
  ufd_maxmin.py explain ARTIFACT
  ufd_maxmin.py verify ARTIFACT              measures the shape again without NumPy

The result is the best shape found, not a proven optimum.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

try:
    from . import ufd_freeform as freeform
except ImportError:
    import ufd_freeform as freeform
try:
    import numpy as np
except ImportError:  # only the search needs it
    np = None

SCHEMA = "ufd.maxmin.v1"
LIMITS = ("Best shape found, not a proven optimum. It is only as good as the supplied responses, and it says "
          "nothing between the supplied points. Other processors can follow a different path.")
COLD = 1e-7  # final temperature, relative to the mean of |A_j x|^2 at the start
# Paths from a random shape: temperature, cooling factor and landscape. The logarithm reaches other summits.
STARTS = ((10.0, 0.8, False), (10.0, 0.7, True), (3.0, 0.6, False), (30.0, 0.7, True))
HEATS, REHEAT_COOLING = (0.3, 1.0, 3.0, 10.0), 0.5
PUSHES = (0.05, 0.2, 0.5, 1.0)
FRESH = (8, 16)  # random shapes per restart, when each point has one component and when it has more
PATIENCE = 30  # reheats without progress before a restart
HOPELESS = 0.97  # a path is dropped when even a generous estimate stays below this part of the current score


class Problem:
    """strong: array (points, components, sources). limits: arrays of the same kind. zero: rows that must give 0."""

    def __init__(self, strong, limits, zero=None):
        if np is None:
            raise ValueError("this search needs NumPy: pip install numpy")
        strong, limits = np.asarray(strong, float), [np.asarray(b, float) for b in limits]
        deep = max(b.shape[1] for b in limits)
        limit = np.concatenate([np.pad(b, ((0, 0), (0, deep - b.shape[1]), (0, 0))) for b in limits])
        self.basis = np.eye(strong.shape[2])
        if zero is not None and len(zero):
            _, size, rows = np.linalg.svd(np.asarray(zero, float))
            self.basis = rows[int((size > 1e-12 * size[0]).sum()):].T
        strong, limit = strong @ self.basis, limit @ self.basis
        scale = np.sqrt((limit ** 2).sum((0, 1)) / len(limit))
        if not strong.shape[2] or not (scale > 0).all():
            raise ValueError("every source must reach a limit point, or the score has no bound")
        self.scale, self.size = scale, strong.shape[2]
        self.a, self.b = strong / scale, limit / scale
        self.rows_a, self.rows_b = (m.reshape(-1, self.size) for m in (self.a, self.b))
        q = self.rows_b.T @ self.rows_b
        self.metric = q + 1e-9 * np.trace(q) / self.size * np.eye(self.size)
        self.inverse = np.linalg.inv(self.metric)
        self.spread = np.linalg.cholesky(self.inverse)

    def squares(self, x):
        """|A_j x|^2 and |B_i x|^2."""
        return (((rows @ x).reshape(len(m), -1) ** 2).sum(1) for rows, m in ((self.rows_a, self.a), (self.rows_b, self.b)))

    def coefficients(self, x):
        """Back to the user's sources, with the largest value on the limit points equal to one."""
        return self.basis @ (x / math.sqrt(max(list(self.squares(x))[1])) / self.scale)


def _level(values, weight: float) -> float:
    """The t that solves sum weight / (values - t) = 1: a soft minimum."""
    low = values.min()
    t = low - weight
    for _ in range(50):
        r = 1 / (values - t)
        total = r.sum()
        step = (1 / total - weight) * total * total / (r @ r)
        t += step
        if t >= low:
            t = low - 1e-3 * weight
        if abs(step) < 1e-10 * (weight + low - t):
            break
    return t


def cool(p: Problem, x, heat: float, cooling: float, log: bool = False, target: float = 0.0, end: float | None = None):
    """Follow one summit from a hot landscape to the real one. Returns its score, shape and the weight of each strong point.

    With log, the first term uses log |A_j x|^2, so that at high temperature the product of the strengths counts and not their sum."""
    a_, b_ = p.a, p.b
    n, (nj, k, _), (ni, h, _) = p.size, a_.shape, b_.shape
    x = 0.9 * x / math.sqrt(max(list(p.squares(x))[1]))
    unit = (((p.rows_a @ x) ** 2).sum() / nj) or 1.0
    a_, rows_a, rows_b = a_ / math.sqrt(unit), p.rows_a / math.sqrt(unit), p.rows_b
    fa, fb = rows_a @ x, rows_b @ x
    sa, sb = (fa.reshape(nj, k) ** 2).sum(1), (fb.reshape(ni, h) ** 2).sum(1)
    wa, wb = heat / nj, heat / ni

    def seen(sa):
        return np.log(sa + 1e-12) if log else sa

    def value(sa, sb):
        sa = seen(sa)
        t = _level(sa, wa)
        return t + wa * np.log(sa - t).sum() + wb * np.log(1 - sb).sum(), t

    now, t = value(sa, sb)
    ya, yb = wa / (seen(sa) - t), wb / (1 - sb)  # multipliers, updated with each step
    best, shape, shift, stage = 0.0, x, 0.0, 0
    for _ in range(150):
        score = math.sqrt(sa.min() * unit / sb.max())
        if score > best:
            best, shape = score, x
        if end is not None and time.process_time() > end:
            break
        gap_a, gap_b = seen(sa) - t, 1 - sb
        pull_a, pull_b = wa / gap_a, wb / gap_b
        ya, yb = np.clip(ya, 1e-3 * pull_a, 1e3 * pull_a), np.clip(yb, 1e-3 * pull_b, 1e3 * pull_b)
        ga = 2 * np.einsum("jk,jkn->jn", fa.reshape(nj, k), a_)
        gb = 2 * np.einsum("ih,ihn->in", fb.reshape(ni, h), b_)
        rate = 1 / (sa + 1e-12) if log else np.ones(nj)
        ga *= rate[:, None]
        slope = pull_b @ gb - pull_a @ ga
        da, db = ya / gap_a, yb / gap_b
        middle = da @ ga
        bowl = (rows_b * np.repeat(2 * yb, h)[:, None]).T @ rows_b
        curve = (bowl - (rows_a * np.repeat(2 * ya * rate, k)[:, None]).T @ rows_a + (gb * db[:, None]).T @ gb
                 + (ga * da[:, None]).T @ ga - np.outer(middle, middle) / da.sum())
        if log:
            curve += (ga * ya[:, None]).T @ ga
        size = np.trace(bowl) / n + 1e-12
        extra, bent = 1e-10 * size, False
        while True:  # a landscape that curves upwards needs a shorter, damped step
            try:
                root = np.linalg.cholesky(curve + extra * np.eye(n))
                break
            except np.linalg.LinAlgError:
                extra, bent = extra * 5 if bent else max(shift / 4, 1e-2 * size), True
        shift = extra if bent else 0.0
        dx = -np.linalg.solve(root.T, np.linalg.solve(root, slope))
        gain, dt = -slope @ dx, middle @ dx / da.sum()
        ma, mb = rows_a @ dx, rows_b @ dx
        la, qa = 2 * (fa * ma).reshape(nj, k).sum(1), (ma.reshape(nj, k) ** 2).sum(1)
        lb, qb = 2 * (fb * mb).reshape(ni, h).sum(1), np.maximum((mb.reshape(ni, h) ** 2).sum(1), 1e-300)
        step = min(1.0, 0.99 * float(((np.sqrt(lb * lb + 4 * qb * gap_b) - lb) / (2 * qb)).min()))
        for _ in range(25):
            new_a, new_b = np.maximum(sa + step * la + step * step * qa, 0), sb + step * lb + step * step * qb
            new, level = value(new_a, new_b)
            if new >= now + 1e-4 * step * gain - 1e-13 * abs(now):
                moved = True
                break
            step *= 0.5
        else:
            moved = False
        ya = np.maximum(ya + step * (pull_a - ya - da * (rate * la - dt)), 1e-3 * pull_a)
        yb = np.maximum(yb + step * (pull_b - yb + db * lb), 1e-3 * pull_b)
        stage += 1
        if moved:
            x, fa, fb, sa, sb, t, now = x + step * dx, fa + step * ma, fb + step * mb, new_a, new_b, level, new
        if not moved or gain < heat or stage >= 4:
            if heat > COLD:
                heat, stage = max(heat * (cooling if heat > 1e-3 else 0.1), COLD), 0
                wa, wb = heat / nj, heat / ni
                now, t = value(sa, sb)
            elif gain < 1e-3 * heat or not moved or stage >= 4:
                break
        if target and heat < 0.03 and math.sqrt((sa.min() * (1 + 3 * heat) if log else sa.min() + 3 * heat) * unit / sb.max()) < target:
            break
    sa, sb = p.squares(x)
    score = math.sqrt(sa.min() / sb.max())
    return (score, x, ya) if score > best else (best, shape, ya)


def search(p: Problem, seed: int = 0, solves: int | None = None, seconds: float | None = None) -> dict[str, Any]:
    """Best shape after a number of cooling paths, or of seconds of processor time. Only the first can be repeated exactly."""
    if solves is None and seconds is None:
        raise ValueError("give a number of solves or of seconds")
    rng, end = np.random.default_rng(seed), None if seconds is None else time.process_time() + seconds
    starts = np.ones(len(STARTS))  # how often each kind of start gave the best shape of its group
    moves = [(heat, push) for heat in HEATS for push in PUSHES]
    wins, uses = np.ones(len(moves)), np.full(len(moves), 2.0)
    n, count, best, path = p.size, 0, (0.0, None, None), []

    def left():
        return (solves is None or count < solves) and (end is None or time.process_time() < end)

    def record(found, how):
        nonlocal best
        if found[0] > best[0] * (1 + 1e-6) or best[1] is None:
            path.append({"solve": count, "how": how, "score": found[0]})
        best = max(best, found, key=lambda f: f[0])

    def restart():
        nonlocal count
        top, first = (-1.0, None, None), 0
        for i in range(FRESH[p.a.shape[1] > 1]):
            if top[1] is None or left():
                kind = i if i < len(STARTS) else int(rng.choice(len(STARTS), p=starts / starts.sum()))
                found = cool(p, p.spread @ rng.normal(size=n), *STARTS[kind], end=end)
                count += 1
                record(found, "hot start from a random shape" + (", with logarithms" if STARTS[kind][2] else ""))
                if found[0] > top[0]:
                    top, first = found, kind
        starts[first] += 1
        return top

    here, idle = restart(), 0
    while left():
        odds = wins / uses
        pick = rng.choice(len(moves), p=0.8 * odds / odds.sum() + 0.2 / len(moves))
        (heat, push), x = moves[pick], here[1]
        if rng.random() < 0.5:
            how = "turned the field over at the points that block it"
            odds = 0.9 * here[2] / here[2].sum() + 0.1 / len(p.a)
            chosen = rng.choice(len(p.a), min(int(rng.integers(1, 5)), len(p.a)), replace=False, p=odds / odds.sum())
            rows = p.a[chosen].reshape(-1, n)
            link = rows @ p.inverse @ rows.T
            link += 1e-6 * np.trace(link) / len(link) * np.eye(len(link))
            y = x - p.inverse @ rows.T @ np.linalg.solve(link, (1 + push) * (rows @ x))
        else:
            how = f"random push of {push:g}"
            z = p.spread @ rng.normal(size=n)
            y = x / math.sqrt(x @ p.metric @ x) + push * z / math.sqrt(z @ p.metric @ z)
        found = cool(p, y, heat, REHEAT_COOLING, False, HOPELESS * here[0], end)
        count += 1
        uses[pick] += 1
        record(found, f"{how}, then reheated to {heat:g}")
        if found[0] > here[0] * (1 + 1e-6):
            here, idle = found, 0
            wins[pick] += 1
        else:
            idle += 1
        if idle >= PATIENCE and left():
            here, idle = restart(), 0
    return {"score": best[0], "coefficients": p.coefficients(best[1]).tolist(), "solves": count, "path": path}


# ---------------------------------------------------------------- specification and artifact

def normalize_spec(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict) or raw.get("law", "table") != "table":
        raise ValueError("the specification must be a table of responses")
    rest = {k: v for k, v in raw.items() if k != "solves"}
    spec = freeform.normalize_spec(rest | {"law": "table"})
    del spec["starts"], spec["min_gain"]
    return spec | {"solves": freeform._number(raw.get("solves", 300), "solves", 1, 1_000_000, True)}


def _goal(spec):
    return freeform.table_goal(spec)


def run(raw: Any) -> dict[str, Any]:
    spec = normalize_spec(raw)
    goal = _goal(spec)

    def points(part):
        rows, size = part
        return np.array(rows).reshape(-1, size, goal.size)
    if np is None:
        raise ValueError("this search needs NumPy: pip install numpy")
    problem = Problem(points(goal.strong), [points(part) for part in goal.limits], goal._zero)
    design = search(problem, spec["seed"], spec["solves"])
    design["score"] = goal.score(design["coefficients"])
    artifact = {"schema": SCHEMA, "spec": spec, "design": design, "limits": LIMITS}
    artifact = json.loads(json.dumps(artifact, allow_nan=False))
    artifact["sha256"] = freeform._digest(artifact)
    return artifact


def verify(artifact: Any) -> list[str]:
    """Measure the shape again. The search is not repeated."""
    try:
        if artifact["schema"] != SCHEMA:
            return ["not an artifact of this tool"]
        issues = []
        if freeform._digest({k: v for k, v in artifact.items() if k != "sha256"}) != artifact["sha256"]:
            issues.append("the content does not match its digest")
        spec, design = artifact["spec"], artifact["design"]
        if normalize_spec({k: v for k, v in spec.items() if v is not None}) != spec:
            issues.append("the specification is not in its normal form")
        score = _goal(spec).score(design["coefficients"])
        if not abs(score - design["score"]) <= 1e-9 * max(1.0, abs(score)):
            issues.append(f"the score is {score:.6g}, not {design['score']:.6g}")
        if artifact.get("limits") != LIMITS:
            issues.append("the stated limits were changed")
        return issues
    except (KeyError, TypeError, ValueError, IndexError) as error:
        return [f"unreadable artifact: {error}"]


def explain(artifact: dict[str, Any]) -> str:
    spec, design = artifact["spec"], artifact["design"]
    lines = [spec["name"], spec["question"], "", "The path, one line for each time the best shape improved:"]
    lines += [f"  after {s['solve']} paths, {s['how']}: {s['score']:.5f}" for s in design["path"]]
    lines += ["", f"Best score {design['score']:.5f} after {design['solves']} paths. Strength of each source:"]
    lines += [f"  {name}: {c:+.5g}" for name, c in zip(spec["sources"], design["coefficients"])]
    return "\n".join(lines + ["", artifact["limits"]])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    go = commands.add_parser("run")
    go.add_argument("spec")
    go.add_argument("--out", required=True)
    for name in ("explain", "verify"):
        commands.add_parser(name).add_argument("artifact")
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            artifact = run(json.loads(Path(args.spec).read_text(encoding="utf-8")))
            with open(args.out, "x", encoding="utf-8") as handle:
                json.dump(artifact, handle, indent=1, allow_nan=False)
                handle.write("\n")
            print(f"score {artifact['design']['score']:.6g} after {artifact['design']['solves']} paths")
            return 0
        artifact = json.loads(Path(args.artifact).read_text(encoding="utf-8"))
        issues = verify(artifact)
        if args.command == "verify":
            print("NOT VERIFIED: " + "; ".join(issues) if issues else "VERIFIED: the shape has the stated score")
            return int(bool(issues))
        if issues:
            raise ValueError("; ".join(issues))
        print(explain(artifact))
        return 0
    except (OSError, ValueError, ArithmeticError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
