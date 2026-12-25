"""Certified minimum of the L2 star discrepancy of n points in the unit square.

python -m benchmarks.l2disc prove 6 --out proof-6.json   search, prove twice and store the result
python -m benchmarks.l2disc check benchmarks/l2disc/proofs.json   check the stored points exactly
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from fractions import Fraction as Q
from pathlib import Path

HERE = Path(__file__).resolve().parent / "l2disc"
BITS = 200


def warnock(points):
    """Exact squared discrepancy of rational points."""
    n = len(points)
    total = Q(1, 9) - sum((1 - x * x) * (1 - y * y) for x, y in points) / (2 * n)
    return total + sum((1 - max(a, c)) * (1 - max(b, d)) for a, b in points for c, d in points) / (n * n)


# Intervals are pairs of fractions.
def add(a, b):
    return a[0] + b[0], a[1] + b[1]


def mul(a, b):
    p = (a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1])
    return min(p), max(p)


def scale(c, a):
    return (c * a[0], c * a[1]) if c >= 0 else (c * a[1], c * a[0])


def total(items):
    out = (Q(0), Q(0))
    for item in items:
        out = add(out, item)
    return out


ONE = (Q(1), Q(1))


def sub(a, b):
    return a[0] - b[1], a[1] - b[0]


def system(order, z):
    """Gradient and Hessian of the polynomial of one order, multiplied by n^2, over the box z."""
    n = len(order)
    x, y = z[:n], z[n:]
    c = [1 + 2 * sum(order[j] < order[k] for j in range(k)) for k in range(n)]
    pairs = [(k, j) for k in range(n) for j in range(k) if order[j] > order[k]]
    zero = (Q(0), Q(0))
    g, h = [zero] * (2 * n), [[zero] * (2 * n) for _ in range(2 * n)]
    for k in range(n):
        ax, ay = sub(ONE, mul(x[k], x[k])), sub(ONE, mul(y[k], y[k]))
        g[k] = total([scale(n, mul(x[k], ay)), scale(-c[k], sub(ONE, y[k]))])
        g[n + k] = total([scale(n, mul(y[k], ax)), scale(-c[k], sub(ONE, x[k]))])
        h[k][k], h[n + k][n + k] = scale(n, ay), scale(n, ax)
        h[k][n + k] = h[n + k][k] = add(scale(-2 * n, mul(x[k], y[k])), (Q(c[k]), Q(c[k])))
    for k, j in pairs:  # term 2 (1-x_k)(1-y_j)
        g[k] = add(g[k], scale(-2, sub(ONE, y[j])))
        g[n + j] = add(g[n + j], scale(-2, sub(ONE, x[k])))
        h[k][n + j] = add(h[k][n + j], (Q(2), Q(2)))
        h[n + j][k] = add(h[n + j][k], (Q(2), Q(2)))
    return g, h


def rounded(value):
    return Q(round(value * 2**BITS), 2**BITS)


def inverse(matrix):
    n = len(matrix)
    m = [list(row) + [Q(i == j) for j in range(n)] for i, row in enumerate(matrix)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[p] = m[p], m[i]
        m[i] = [rounded(v / m[i][i]) for v in m[i]]
        for r in range(n):
            if r != i and m[r][i]:
                f = m[r][i]
                m[r] = [rounded(a - f * b) for a, b in zip(m[r], m[i])]
    return [row[n:] for row in m]


def refine(order, start):
    z = [rounded(Q(v)) for v in start]
    for _ in range(12):
        g, h = system(order, [(v, v) for v in z])
        inv = inverse([[e[0] for e in row] for row in h])
        step = [sum(a * e[0] for a, e in zip(row, g)) for row in inv]
        z = [rounded(v - s) for v, s in zip(z, step)]
        if max(map(abs, step)) < Q(1, 2**(BITS - 30)):
            return z
    raise ValueError("Newton did not converge")


def krawczyk(order, box):
    """True if the box holds exactly one critical point of the polynomial (Krawczyk's test)."""
    centre = [rounded((a + b) / 2) for a, b in box]
    g, h0 = system(order, [(v, v) for v in centre])
    inv = [[Q(round(v * 2**60), 2**60) for v in row] for row in inverse([[e[0] for e in r] for r in h0])]
    _, h = system(order, box)
    size = range(len(box))
    delta = [(a - c, b - c) for (a, b), c in zip(box, centre)]
    for i in size:
        image = (centre[i],) * 2
        image = sub(image, total(scale(inv[i][k], g[k]) for k in size))
        for j in size:
            entry = sub((Q(i == j),) * 2, total(scale(inv[i][k], h[k][j]) for k in size))
            image = add(image, mul(entry, delta[j]))
        if not box[i][0] < image[0] <= image[1] < box[i][1]:
            return False
    return True


def exact(order, hull):
    """Exact statement for the critical point inside the hull left by a search."""
    n = len(order)
    hull = [(Q(a) - Q(1, 10**9), Q(b) + Q(1, 10**9)) for a, b in hull]
    z = refine(order, [(a + b) / 2 for a, b in hull])
    r = Q(1, 2**150)
    if not krawczyk(order, hull) or not krawczyk(order, [(v - r, v + r) for v in z]):
        raise ValueError("The hull does not isolate one critical point")
    if not all(a < v - r and v + r < b for v, (a, b) in zip(z, hull)):
        raise ValueError("The critical point is outside the hull")
    value = warnock(list(zip(z[:n], z[n:])))
    # Each coordinate changes D^2 at a rate of at most (2n-1)/n^2 <= 1: |D^2(p)-D^2(q)| <= 4 n r.
    return z, value - 4 * n * r, value + 4 * n * r


def decimal(value, digits, up=False):
    scaled = value * 10**digits
    whole = math.ceil(scaled) if up else math.floor(scaled)
    return f"0.{whole:0{digits}d}"


def root(value, digits):
    return f"0.{math.isqrt(math.floor(value * 10**(2 * digits))):0{digits}d}"


def descend(n, rng):
    """Alternate the exact one-coordinate minimum from a random start. Heuristic."""
    pts = [[rng.random() for _ in range(n)] for _ in range(2)]
    last = 9.0
    for sweep in range(4000):
        for p, q in (pts, pts[::-1]):
            for k in range(n):
                if q[k] == 1:  # the point contributes nothing wherever p[k] is
                    continue
                others = sorted((p[j], 2 * (1 - max(q[k], q[j]))) for j in range(n) if j != k)
                edges = [0.0] + [o[0] for o in others] + [1.0]
                weight, area, best = 1 - q[k], 1 - q[k] ** 2, (9.0, p[k])
                for i in range(n):
                    if i:
                        weight += others[i - 1][1]
                    t = min(max(weight / (n * area), edges[i]), edges[i + 1])
                    f = -(1 - t * t) * area * n / 2 + (1 - t) * weight + sum((1 - o[0]) * o[1] for o in others[i:])
                    best = min(best, (f, t))
                p[k] = best[1]
        if sweep % 20 == 19:
            value = float(warnock(list(zip(*pts))))
            if last - value < 1e-15:
                break
            last = value
    return last, sorted(zip(*pts))


def one_start(task):
    n, seed = task
    return descend(n, random.Random(seed))


def candidate(n, starts, seed, jobs):
    with ProcessPoolExecutor(jobs) as pool:
        found = pool.map(one_start, [(n, seed * 10**9 + i) for i in range(starts)], chunksize=16)
        _, pts = min(d for d in found if max(map(max, d[1])) < 1)
    ys = sorted(p[1] for p in pts)
    order = [ys.index(p[1]) for p in pts]
    z = refine(order, [p[0] for p in pts] + [p[1] for p in pts])
    return list(zip(z[:n], z[n:]))


def build(folder):
    prove, check = Path(folder) / "prove", Path(folder) / "check"
    subprocess.run(["gcc", "-O3", "-march=native", "-ffp-contract=off", str(HERE / "prove.c"), "-o", str(prove), "-lm"], check=True)
    subprocess.run(["rustc", "-O", "-C", "target-cpu=native", "-C", "overflow-checks=on", str(HERE / "check.rs"), "-o", str(check)], check=True)
    return prove, check


def run(program, n, bound, jobs):
    parts = 1 if n < 7 else 16 * jobs
    call = lambda i: subprocess.run([str(program), str(n), bound, str(i), str(parts)], check=True, capture_output=True, text=True).stdout
    with ThreadPoolExecutor(jobs) as pool:
        rows = [json.loads(line) for out in pool.map(call, range(parts)) for line in out.splitlines()]
    ends = [r for r in rows if "nodes" in r]
    if sorted(r["part"] for r in ends) != list(range(parts)):
        raise ValueError("A part is missing")
    summary = {key: sum(r[key] for r in ends) for key in ("orders", "nodes", "leaves")}
    return [r for r in rows if "hull" in r], summary


def expected_orders(n):
    involutions = [1, 1]
    for k in range(2, n + 1):
        involutions.append(involutions[-1] + (k - 1) * involutions[-2])
    return (math.factorial(n) + involutions[n]) // 2


def improve(n, points, found):
    best = points
    for f in found:
        try:
            z = refine(f["order"], [sum(h) / 2 for h in f["hull"]])
        except (ValueError, ZeroDivisionError):
            continue
        new = list(zip(z[:n], z[n:]))
        if all(0 < v < 1 for v in z) and warnock(new) < warnock(best) - Q(1, 10**12):
            best = new
    return best


def prove(n, starts, seed, jobs, second=True):
    points = candidate(n, starts, seed, jobs)
    with tempfile.TemporaryDirectory() as folder:
        programs = build(folder)
        while True:  # a search that leaves better points supplies the next candidate
            bound = decimal(warnock(points), 14, up=True)
            found, summary = run(programs[0], n, bound, jobs)
            better = improve(n, points, found)
            if better is points:
                break
            print("improved", float(warnock(better)), flush=True)
            points = better
        report = {"n": n, "bound": bound}
        for name, program, orders in zip(("prove", "check"), programs, (expected_orders(n), math.factorial(n))):
            if name == "check" and not second:
                continue
            if name == "check":
                found, summary = run(program, n, bound, jobs)
            if summary["orders"] != orders:
                raise ValueError("Not every order was searched")
            report[name] = {**summary, "found": [{"order": f["order"], "hull": f["hull"]} for f in found]}
            print(name, n, summary, [f["order"] for f in found], flush=True)
    report["points"] = [[decimal(a, 40), decimal(b, 40)] for a, b in points]
    return report


def reflected(order):
    return [order.index(k) for k in range(len(order))]


def check(report):
    """Everything about a stored proof that does not need the searches again."""
    n, bound = report["n"], Q(report["bound"])
    if warnock([(Q(a), Q(b)) for a, b in report["points"]]) > bound:
        raise ValueError("The stored points do not reach the bound")
    values = {}
    for name in ("prove", "check"):
        if name not in report:
            continue
        if report[name]["orders"] != (expected_orders(n) if name == "prove" else math.factorial(n)):
            raise ValueError("Not every order was searched")
        seen = set()
        for found in report[name]["found"]:
            z, low, high = exact(found["order"], found["hull"])
            seen.add(min(tuple(found["order"]), tuple(reflected(found["order"]))))
            values[name, tuple(found["order"])] = low, high
        if len(seen) != 1:
            raise ValueError(f"{len(seen)} candidate orders are left, not one")
    low, high = min(v[0] for v in values.values()), max(v[1] for v in values.values())
    if high - low > Q(1, 10**40) or low > bound:
        raise ValueError("The programs disagree")
    return low, root(low, 20)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub_ = parser.add_subparsers(dest="command", required=True)
    p = sub_.add_parser("prove")
    p.add_argument("n", type=int)
    p.add_argument("--starts", type=int, default=2000)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--jobs", type=int, default=os.cpu_count())
    p.add_argument("--only-first", action="store_true", help="skip the second program")
    p.add_argument("--out", type=Path)
    c = sub_.add_parser("check")
    c.add_argument("file", type=Path)
    a = parser.parse_args()
    if a.command == "prove":
        reports = [prove(a.n, a.starts, a.seed, a.jobs, not a.only_first)]
        if a.out:
            a.out.write_text(json.dumps(reports, indent=1) + "\n", encoding="utf-8")
    else:
        reports = json.loads(a.file.read_text(encoding="utf-8"))
    for report in reports:
        low, d = check(report)
        print(f"n={report['n']}: minimum D^2 = {decimal(low, 20)}..., D = {d}..., both programs: {'check' in report}")


if __name__ == "__main__":
    main()
