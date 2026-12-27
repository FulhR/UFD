"""Settle a design of benchmarks/levitation.py with its rules as real constraints, from many starts.

The score has a sharp ridge where the rules are just met, and searches that only see the score stop on it. Here the free gap is one
more variable, and SciPy's SLSQP keeps every distance above it.

  python -m benchmarks.levitation_settle PAYLOAD MAGNETS SECONDS SEED [START.json]
  python -m benchmarks.levitation_settle PAYLOAD MAGNETS SECONDS SEED --rival [START.json]    simple designs: 12 free numbers, the rest equal or usual
"""
from __future__ import annotations

import json
import sys
import time
import warnings

import numpy as np
from numba import njit
from scipy.optimize import minimize

from . import levitation as lev

LOW = [2, 0.3, -lev.HALF, 0.2]
HIGH = [48, 30, lev.HALF, 3]
SCALE = 10.0


@njit(cache=True)
def _rules(x, signs, n, gx, gw, m, hx, hw, fx, fw, payload, strength, place):
    """Every quantity that must not be negative. x: gap, body, and inner radius, outer radius, bottom and top of each magnet."""
    count = signs.size
    rings = np.zeros((count, 5))
    for i in range(count):
        rings[i, :4] = x[5 + 4 * i:9 + 4 * i]
        rings[i, 4] = signs[i] * lev.BR
    body = x[1:5]
    out = np.full(4 + 5 * count + count * (count - 1) // 2, -1.0)
    s = lev._all(body, rings, n, gx, gw, m, hx, hw, fx, fw, lev.BR, payload, 0.0)
    _, z, k = lev._score(body, rings, n, gx, gw, m, hx, hw, fx, fw, lev.BR, payload, strength, place)
    if s[1] <= 0:
        return out
    r = (s[1] / (2 * np.pi * body[3])) ** (1 / 3)
    out[0], out[1] = z - lev.STIFF_Z, k - lev.STIFF_X
    out[2], out[3] = lev.HALF - r * body[3] - abs(body[2]), lev.RADIUS - r
    at = 4
    parts = ((body[0], -body[1] / 2, body[1] / 2), (1.0, min(0.0, body[2]), max(0.0, body[2])), (r, body[2] - r * body[3], body[2] + r * body[3]))
    for i in range(count):
        a = rings[i]
        out[at], out[at + 1] = a[1] - a[0] - 2, a[3] - a[2] - 2
        at += 2
        for p in parts:
            dr, dz = a[0] - p[0], max(a[2] - p[2], p[1] - a[3])
            d = np.sqrt(dr * dr + dz * dz) if dr > 0 and dz > 0 else max(dr, dz)
            out[at] = d - x[0]
            at += 1
        for j in range(i):
            b = rings[j]
            out[at] = max(a[0] - b[1], b[0] - a[1], a[2] - b[3], b[2] - a[3])
            at += 1
    return out


def rules(x, signs, payload, mesh=6, errors=(0.01, 0.2)):
    return _rules(x, signs, *lev._prepare(x[1:5], [[0, 1, 0, 1, 1]], mesh)[2:], payload, *errors)


def settle(x, signs, payload, mesh=6, steps=150, errors=(0.01, 0.2)):
    count = len(signs)
    bounds = [(0.5 / SCALE, 6)] + [(a / SCALE, b / SCALE) for a, b in zip(LOW, HIGH)] + [(0, 4.8), (0.2, 5), (-7.5, 7.5), (-7.5, 7.5)] * count
    lo, hi = np.array(bounds).T
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        out = minimize(lambda u: -u[0], np.clip(np.asarray(x) / SCALE, lo, hi), jac=lambda u: -np.eye(len(u))[0], method="SLSQP", bounds=bounds,
                       constraints={"type": "ineq", "fun": lambda u: rules(np.clip(u, lo, hi) * SCALE, signs, payload, mesh, errors)}, options={"maxiter": steps, "ftol": 1e-7})
    return np.clip(out.x, lo, hi) * SCALE


def parts_of(x, signs):
    """The same design as a list of parts for the score."""
    rows = [("body", [float(v) for v in x[1:5]])]
    for i, s in enumerate(signs):
        a, b, low, high = map(float, x[5 + 4 * i:9 + 4 * i])
        rows.append(("up" if s > 0 else "down", [b, a / b, (low + high) / 2, high - low]))
    return rows


def vector_of(parts):
    body, rings = lev.build(parts)
    return np.array([1.0, *body] + [v for r in rings for v in r[:4]]), np.array([1.0 if r[4] > 0 else -1.0 for r in rings])


def value(x, signs, payload, mesh=12, errors=(0.01, 0.2)):
    """The gap, or zero if any rule fails by more than rounding."""
    if rules(x, signs, payload, mesh, errors).min() < -1e-3:
        return 0.0
    return float(x[0])


def search(payload, magnets, seconds, seed, starts=(), errors=(0.01, 0.2)):
    """Random starts, and shakes of the best designs."""
    rng = np.random.default_rng(seed)
    pool, end, runs = [], time.time() + seconds, 0
    queue = [vector_of(p) for p in starts]
    while time.time() < end:
        if queue:
            x, signs = queue.pop()
        elif len(pool) < 3 or rng.random() < 0.3:
            signs = rng.choice([-1.0, 1.0], magnets)
            x = [5.0, *(rng.uniform(a, b) for a, b in zip([3, 3, -70, 0.3], [15, 28, 70, 2]))]
            for _ in range(magnets):
                r, z = np.sort(rng.uniform(0, 50, 2)), np.sort(rng.uniform(-75, 75, 2))
                x += [*r, *z]
            x = np.array(x)
        else:
            _, x, signs = pool[min(int(rng.exponential(1.5)), len(pool) - 1)]
            x, signs = x + rng.normal(0, rng.choice([0.5, 2, 6]), len(x)) * (rng.random(len(x)) < rng.choice([0.3, 1])), signs.copy()
            if len(signs) < magnets:  # add a small magnet somewhere
                r, z = rng.uniform(0, 45), rng.uniform(-75, 65)
                x, signs = np.append(x, [r, r + 4, z, z + 8]), np.append(signs, rng.choice([-1.0, 1.0]))
            elif rng.random() < 0.15:
                signs[rng.integers(len(signs))] *= -1
        runs += 1
        x = settle(x, signs, payload, errors=errors)
        if value(x, signs, payload, 6, errors) == 0:
            continue
        x = settle(x, signs, payload, 12, 40, errors)
        v = value(x, signs, payload, 12, errors)
        if v and all(abs(v - p[0]) > 1e-3 for p in pool):
            pool = sorted(pool + [(v, x, signs)], key=lambda p: -p[0])[:8]
    best = pool[0] if pool else (0.0, np.zeros(5), [])
    return {"payload": payload, "magnets": magnets, "runs": runs, "gap": best[0], "best": [round(p[0], 3) for p in pool], "design": parts_of(best[1], best[2])}


def simple(rng, magnets, numbers):
    """A random simple family: which number of the body and of each magnet (outer, hole, middle, height) is free, equal to another, mirrored or usual."""
    while True:
        slots, free = [(0, 1.0), (1, 1.0), (2, 1.0), None], 3
        for i in range(magnets):
            for j in range(4):
                role, twin = rng.random(), slots[4 + 4 * int(rng.integers(i)) + j] if i else None
                if twin and role < 0.4:
                    slots.append((twin[0], twin[1] * (-1.0 if j == 2 and rng.random() < 0.5 else 1.0)))
                elif j == 1 and role < 0.65:
                    slots.append(None)  # no hole
                else:
                    slots.append((free, 1.0))
                    free += 1
        if free <= numbers:
            return slots, free


def spread(y, slots, size=1.0):
    """The gap, the body and the edges of every magnet, from the free numbers of a simple family."""
    v = [y[k[0]] * k[1] if k else 0.0 for k in slots]
    v[3] = 1.0
    x = [size, *v[:4]]
    for i in range(4, len(v), 4):
        outer, hole, middle, height = v[i:i + 4]
        x += [outer * hole, outer, middle - height / 2, middle + height / 2]
    return np.array(x)


def nearest(parts, slots, free):
    """The free numbers of a simple family that are closest to a given design: the mean of the numbers that it makes equal."""
    values = [v for _, row in parts for v in row]
    groups = [[v * k[1] for v, k in zip(values, slots) if k and k[0] == j] for j in range(free)]
    return np.array([sum(g) / len(g) for g in groups])


def settle_simple(y, slots, signs, payload, mesh=6, steps=150, errors=(0.01, 0.2)):
    """The same as settle, inside a simple family."""
    lo, hi = np.zeros(len(y)), np.zeros(len(y))
    body, ring = [(2, 48), (0.3, 30), (-lev.HALF, lev.HALF), None], [(4, lev.RADIUS), (0, 0.95), (-lev.HALF, lev.HALF), (2, 2 * lev.HALF)]
    for i, k in enumerate(slots):
        if k:
            lo[k[0]], hi[k[0]] = (body if i < 4 else ring)[i % 4]
    edges = [i for i in range(5, 5 + 4 * len(signs)) if (i - 5) % 4 > 1]

    def full(u):
        u = np.clip(u, 0, 1)
        return spread(lo + (hi - lo) * u[1:], slots, 0.5 + 49.5 * u[0])

    def margins(u):
        x = full(u)
        return np.append(rules(x, signs, payload, mesh, errors), lev.HALF - np.abs(x[edges])) / 10
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        u = minimize(lambda u: -u[0], np.append(0.2, np.clip((y - lo) / (hi - lo), 0, 1)), jac=lambda u: -np.eye(len(u))[0], method="SLSQP", bounds=[(0, 1)] * (len(y) + 1),
                     constraints={"type": "ineq", "fun": margins}, options={"maxiter": steps, "ftol": 1e-8}).x
    return lo + (hi - lo) * np.clip(u[1:], 0, 1), full(u)


def search_simple(payload, magnets, seconds, seed, starts=(), numbers=lev.NUMBERS, errors=(0.01, 0.2)):
    """The best simple rival: the best free designs with that many magnets, brought to random simple families, and shakes of the best."""
    free_designs = [sorted(p, key=lambda q: q[0] != "body") for p in starts if len(p) == magnets + 1]
    for k in range(4):
        found = search(payload, magnets, seconds / 10, 100 * seed + k, starts, errors)
        if found["gap"]:
            free_designs.append(found["design"])
    rng, pool, end, runs = np.random.default_rng(seed), {}, time.time() + 0.6 * seconds, 0
    while free_designs and time.time() < end:
        ranked = sorted(pool.items(), key=lambda p: -p[1][0])
        if len(ranked) < 5 or rng.random() < 0.6:
            parts = free_designs[rng.integers(len(free_designs))]
            parts = [parts[0]] + [parts[1 + i] for i in rng.permutation(magnets)]
            options = [simple(rng, magnets, numbers) for _ in range(int(rng.choice([60, 600])))]
            flat = np.array([v for _, row in parts for v in row]) / ([20, 20, 50, 1e9] + [50, 1, 50, 50] * magnets)

            def distance(option):
                slots, free = option
                y = nearest(parts, slots, free)
                return np.abs(np.array([y[k[0]] * k[1] if k else 0.0 for k in slots]) / ([20, 20, 50, 1e9] + [50, 1, 50, 50] * magnets) - flat).sum()
            slots, free = min(options, key=distance)
            signs, y = tuple(1.0 if k == "up" else -1.0 for k, _ in parts[1:]), nearest(parts, slots, free)
        else:
            (slots, signs), (_, y) = ranked[min(int(rng.exponential(1.5)), len(ranked) - 1)]
            y = y + rng.normal(0, rng.choice([0.5, 2, 5]), len(y)) * np.where(np.isin(range(len(y)), [k[0] for i, k in enumerate(slots) if k and i > 3 and i % 4 == 1]), 0.02, 1)
        runs += 1
        y, x = settle_simple(y, slots, np.array(signs), payload, 6, 150, errors)
        if value(x, np.array(signs), payload, 6, errors) == 0:
            continue
        y, x = settle_simple(y, slots, np.array(signs), payload, 12, 40, errors)
        v = value(x, np.array(signs), payload, 12, errors)
        if v > pool.get((tuple(slots), signs), (0, None))[0]:
            pool[tuple(slots), signs] = (v, y)
    if not pool:
        return {"payload": payload, "magnets": magnets, "runs": runs, "gap": 0.0}
    ranked = sorted(pool.items(), key=lambda p: -p[1][0])
    (slots, signs), (gap, y) = ranked[0]
    return {"payload": payload, "magnets": magnets, "runs": runs, "numbers": len(y), "gap": gap, "best": [round(p[1][0], 3) for p in ranked[:8]], "design": parts_of(spread(y, slots), signs)}


if __name__ == "__main__":
    simple_only = "--rival" in sys.argv
    args = [v for v in sys.argv[1:] if v != "--rival"]
    first = [d["design"] if isinstance(d, dict) else d for d in json.load(open(args[4]))] if len(args) > 4 else []
    print(json.dumps((search_simple if simple_only else search)(float(args[0]), int(args[1]), float(args[2]), int(args[3]), first)))
