"""Heilbronn challenge: place n points in a square so the smallest triangle is large.

Three strategies get the same time and the same method, a chain of small ruins and
repairs. "irregular" starts from random points, "symmetric" keeps an exact symmetry,
and "broken" finds a symmetric optimum first and then drops the symmetry.

The search uses floating point and SciPy. The reported area is recomputed with
exact fractions, so every value is a proved lower bound for its n.
"""
import argparse
import json
import random
import time
from fractions import Fraction as Q
from itertools import combinations
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

STRATEGIES = ("irregular", "symmetric", "broken")
# Lower bounds printed at https://math.tejstead.com/heilbronn/ (copy of 2026-12-24),
# truncated there to 8 decimals.
RECORDS = {7: "0.08385900", 8: "0.07237642", 9: "0.05487599", 10: "0.04653741", 11: "0.03703703",
           12: "0.03259885", 13: "0.02701991", 14: "0.02430397", 15: "0.02121054", 16: "0.02052785",
           17: "0.01726167", 18: "0.01552605", 19: "0.01394786", 20: "0.01293819"}
SCALE = 2**44


def exact_area(points):
    """Smallest triangle area of integer points in units of 1/SCALE, as a fraction."""
    if len(set(map(tuple, points))) != len(points) or any(
            type(v) is not int or not 0 <= v <= SCALE for p in points for v in p):
        raise ValueError("expected distinct integer points inside the square")
    return Q(min(abs((b[0]-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(b[1]-a[1]))
                 for a, b, c in combinations(points, 3)), 2 * SCALE**2)


def family(n, name):
    """Return (M, c) so that the coordinates M y + c have the symmetry for every y."""
    if name == "none":
        return np.eye(2*n), np.zeros(2*n)
    fixed = n % 2 + (2 if name[-1] == "2" else 0)
    pairs = (n - fixed) // 2
    M, c = np.zeros((2*n, 2*pairs + fixed)), np.zeros(2*n)
    for i in range(pairs):
        x, y = 2*i, 2*i + 1
        a, b = 4*i, 4*i + 2
        M[a, x] = M[a+1, y] = 1
        if name == "turn":
            M[b, x] = M[b+1, y] = -1
            c[b] = c[b+1] = 1
        elif name.startswith("mirror"):
            M[b, x], c[b], M[b+1, y] = -1, 1, 1
        else:
            M[b, y] = M[b+1, x] = 1
    for i in range(fixed):
        a, column = 4*pairs + 2*i, 2*pairs + i
        if name == "turn":
            c[a] = c[a+1] = 0.5
        elif name.startswith("mirror"):
            c[a], M[a+1, column] = 0.5, 1
        else:
            M[a, column] = M[a+1, column] = 1
    return M, c


def ascend(y, M, c, triples, deadline, fine=False):
    """Trust-region sequence of linear programs that raises the smallest area."""
    n = len(c) // 2
    i, j, k = triples.T

    def areas(y):
        p = (M @ y + c).reshape(n, 2)
        u, v = p[j] - p[i], p[k] - p[i]
        return p, (u[:, 0]*v[:, 1] - u[:, 1]*v[:, 0]) / 2

    p, area = areas(y)
    best, radius, recent = np.abs(area).min(), 0.1, []
    while radius > 1e-11 and time.monotonic() < deadline:
        near = np.flatnonzero(np.abs(area) <= best + 4*radius)
        sign = np.where(area[near] >= 0, 1.0, -1.0)
        J, rows = np.zeros((len(near), 2*n)), np.arange(len(near))
        a, b, d = i[near], j[near], k[near]
        for t, (q, r) in ((a, (b, d)), (b, (d, a)), (d, (a, b))):
            J[rows, 2*t] += sign * (p[q, 1] - p[r, 1]) / 2
            J[rows, 2*t+1] += sign * (p[r, 0] - p[q, 0]) / 2
        # Every row of M has one entry, so box bounds on the points are bounds on y.
        answer = linprog(np.r_[np.zeros(len(y)), -1.0],
                         A_ub=np.c_[-J @ M, np.ones(len(near))], b_ub=np.abs(area[near]),
                         bounds=[(max(0, v-radius) - v, min(1, v+radius) - v) for v in y] + [(None, None)],
                         method="highs")
        if answer.status != 0:
            break
        trial = np.clip(y + answer.x[:-1], 0, 1)
        q, new = areas(trial)
        gain, promised = np.abs(new).min() - best, answer.x[-1] - best
        if gain > 0:
            y, p, area, best = trial, q, new, best + gain
        recent.append(best)
        if promised < 1e-13 or (not fine and len(recent) > 8 and best < recent[-8] * 1.002):
            break
        radius *= 2 if gain > 0.7*promised else 0.25 if gain < 0.2*promised else 1
        radius = min(radius, 0.3)
    return y, best


def repair(y, M, c, triples, rng):
    """Move one or two free groups of points to good places among random ones."""
    n = len(c) // 2
    y = y.copy()
    for _ in range(rng.integers(1, 3)):
        point = rng.integers(n)
        columns = np.flatnonzero(np.any(M[2*point:2*point+2] != 0, axis=0))
        if not len(columns):
            continue
        trials = np.repeat(y[None], 200, axis=0)
        trials[:, columns] = rng.random((200, len(columns)))
        p = (trials @ M.T + c).reshape(200, n, 2)
        a, b, d = (p[:, t] for t in triples.T)
        u, v = b - a, d - a
        smallest = np.abs(u[..., 0]*v[..., 1] - u[..., 1]*v[..., 0]).min(axis=1)
        y = trials[rng.choice(np.argsort(smallest)[-5:])]
    return y


def search(task):
    n, strategy, seed, seconds = task
    rng = np.random.default_rng([n, STRATEGIES.index(strategy), seed])
    triples = np.array(list(combinations(range(n), 3)))
    names = ["turn", "mirror", "diagonal", "mirror2", "diagonal2"]
    begin = time.monotonic()
    deadline = begin + seconds
    best, solution, starts = 0.0, None, 0

    def chain(y, M, c, patience, start_area=0.0):
        """Accept every repair that does not lower the area, stop after enough failures."""
        nonlocal best, solution
        area, failures = start_area, 0
        while failures < patience and time.monotonic() < deadline:
            z, value = ascend(y if not area else repair(y, M, c, triples, rng), M, c, triples, deadline)
            failures = 0 if value > area * (1 + 1e-6) else failures + 1
            if value >= area:
                y, area = z, value
            if area > best:
                best, solution = area, (y, M, c)
        return y, area

    while time.monotonic() < deadline:
        starts += 1
        M, c = family(n, "none" if strategy == "irregular" else names[rng.integers(len(names))])
        y, area = chain(rng.random(M.shape[1]), M, c, 60)
        if strategy == "broken":
            chain(M @ y + c, *family(n, "none"), 60, area)
    y, M, c = solution
    y, _ = ascend(y, M, c, triples, time.monotonic() + 5, fine=True)
    points = M @ y + c
    integers = [[int(round(float(v) * SCALE)) for v in p] for p in points.reshape(n, 2)]
    return {"n": n, "strategy": strategy, "seed": seed, "starts": starts, "points": integers,
            "area": str(exact_area(integers))}


def matches(area, n):
    """Equal the printed record when truncated to its 8 decimals, or exceed it."""
    return int(area * 10**8) >= int(Q(RECORDS[n]) * 10**8)


def report(rows):
    print("  n  record      " + "".join(f"{s:<13}" for s in STRATEGIES))
    for n in sorted({r["n"] for r in rows}):
        cells = []
        for s in STRATEGIES:
            area = max(Q(r["area"]) for r in rows if (r["n"], r["strategy"]) == (n, s))
            cells.append(f"{float(area):.8f}{'*' if matches(area, n) else ' '}")
        print(f"{n:3}  {RECORDS[n]}  " + "   ".join(cells))
    print("* reaches the published record to its 8 printed decimals")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("sizes", type=int, nargs="+")
    run.add_argument("--seconds", type=float, default=30, help="per size, strategy and seed")
    run.add_argument("--seeds", type=int, nargs="+", default=[0])
    run.add_argument("--out", type=Path, required=True)
    check = sub.add_parser("check", help="recompute every area with exact fractions")
    check.add_argument("file", type=Path)
    args = parser.parse_args()
    if args.command == "check":
        rows = json.loads(args.file.read_text(encoding="utf-8"))["rows"]
        for r in rows:
            if len(r["points"]) != r["n"] or str(exact_area(r["points"])) != r["area"]:
                raise ValueError("stored area is wrong")
    else:
        tasks = [(n, s, seed, args.seconds) for n in args.sizes for s in STRATEGIES for seed in args.seeds]
        random.Random(0).shuffle(tasks)
        with Pool() as pool:
            rows = sorted(pool.map(search, tasks, chunksize=1),
                          key=lambda r: (r["n"], STRATEGIES.index(r["strategy"]), r["seed"]))
        with args.out.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps({"scale": SCALE, "seconds": args.seconds, "rows": rows}) + "\n")
    report(rows)


if __name__ == "__main__":
    main()
