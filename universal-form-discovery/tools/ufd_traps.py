#!/usr/bin/env python3
"""Search in landscapes with many trap solutions: points that beat everything around them and are not the best. Standard library only.

It shares the budget between three searches that fail in different places:
  near   the search of ufd_hybrid: evolution, and exact descent from every new valley. Good with few wide valleys or with isolated peaks.
  wide   covariance adaptation from random starts, with groups that double and small runs between them (BIPOP, Hansen 2009). It averages
         over the small valleys and follows the slope of the whole. When a group is small, a descent is tried, and the group goes on only if
         it still finds better points than the descent did.
  axes   one variable at a time across its whole range, from the best point known. It costs little and solves the problems whose variables
         do not depend on each other, however many traps they have.
A finite search. It returns the best point found, never a proof that nothing is better.
"""
from __future__ import annotations

import math
import random
from typing import Callable, Iterator

try:
    from . import ufd_hybrid as hybrid
except ImportError:
    import ufd_hybrid as hybrid

WARM = 60       # calls per variable that the near search gets alone
START = 0.3     # first deviation of a wide run, in units of the box
VALLEY = 3e-3   # deviation under which a descent is tried from a group
SHARE = 0.5     # calls of the near search for each one of the wide search
CELLS = 40      # places tried along each axis


def _wide(n: int, rng: random.Random) -> Iterator:
    base = 4 + int(3 * math.log(n)) if n > 1 else 4
    doubling, spent = 0, {"large": 0, "small": 0}
    record = math.inf
    while True:
        origin = [rng.random() for _ in range(n)]
        if doubling and spent["small"] < spent["large"]:
            kind, u = "small", rng.random()
            size = max(base, int(base * (0.5 * 2 ** doubling) ** (u * u)))
            sigma = START * 10 ** (-2 * rng.random())
        else:
            kind, size, sigma = "large", base << doubling, START
            doubling = min(doubling + 1, 9)
        x, fx = yield from _count(_adapt(origin, sigma, size, rng), spent, kind)
        if math.isfinite(fx):
            _, fx, _ = yield from _count(hybrid._refine(x, fx, 200, record), spent, kind)
            record = min(record, fx)


def _axes(x: list[float], fx: float, rng: random.Random) -> Iterator:
    """Look along each axis for the best valley, then shrink around it. Repeats while a sweep still changes the point much."""
    x = x[:]
    for _ in range(4):
        before = fx
        for i in range(len(x)):
            def at(t):
                return x[:i] + [t] + x[i + 1:]
            shift, row = rng.random(), []
            for k in range(CELLS):
                t = (k + shift) / CELLS
                row.append(((yield at(t)), t))
            best = (fx, x[i])
            for value, t in sorted(row)[:4]:
                a, b, width = t, value, 0.5 / CELLS
                while width > 1e-7:  # parabola through three points, and a narrower one each time
                    low, high = max(0.0, a - width), min(1.0, a + width)
                    fl, fh = (yield at(low)), (yield at(high))
                    options = [(b, a), (fl, low), (fh, high)]
                    if high > a > low and math.isfinite(fl) and math.isfinite(fh):
                        d1, d2 = (fh - b) / (high - a), (b - fl) / (a - low)
                        if d1 > d2:
                            middle = (a + low) / 2 - d2 * (high - low) / (2 * (d1 - d2))
                            if 0 <= middle <= 1:
                                options.append(((yield at(middle)), middle))
                    b, a = min(options)
                    width *= 0.2
                    if b > best[0] + 1e-3 * abs(best[0]) and width < 1e-4:
                        break
                best = min(best, (b, a))
            fx, x[i] = best
        if not before - fx > 1e-6 * max(1.0, abs(fx)):
            break
    x, fx, _ = yield from hybrid._refine(x, fx, 200)
    return x, fx


def _count(source: Iterator, spent: dict, kind: str) -> Iterator:
    try:
        point = next(source)
        while True:
            value = yield point
            spent[kind] += 1
            point = source.send(value)
    except StopIteration as end:
        return end.value


def _adapt(origin: list[float], sigma: float, size: int, rng: random.Random) -> Iterator:
    """Covariance adaptation with negative weights for the worst half (Hansen, 2016). Returns the best point once it sits in one valley."""
    n, half = len(origin), size // 2
    raw = [math.log((size + 1) / 2) - math.log(i + 1) for i in range(size)]
    good, bad = raw[:half], raw[half:]
    total = sum(good)
    mass = total ** 2 / sum(w * w for w in good)
    lost = sum(bad) ** 2 / sum(w * w for w in bad) if any(bad) else 1.0
    cs = (mass + 2) / (n + mass + 5)
    damping = 1 + 2 * max(0.0, math.sqrt((mass - 1) / (n + 1)) - 1) + cs
    cc = (4 + mass / n) / (n + 4 + 2 * mass / n)
    c1 = 2 / ((n + 1.3) ** 2 + mass)
    cm = min(1 - c1, 2 * (0.25 + mass + 1 / mass - 2) / ((n + 2) ** 2 + mass))
    most = min(1 + c1 / cm, 1 + 2 * lost / (lost + 2), (1 - c1 - cm) / (n * cm))
    weights = [w / total for w in good] + [w * most / -sum(bad) if sum(bad) < 0 else 0.0 for w in bad]
    whole = sum(weights)
    expected = math.sqrt(n) * (1 - 1 / (4 * n) + 1 / (21 * n * n))
    mean, span = origin[:], range(n)
    cov = [[float(i == j) for j in span] for i in span]
    root = [row[:] for row in cov]
    ps, pc = [0.0] * n, [0.0] * n
    best, best_value, history, descent, since = origin, math.inf, [], None, 0
    lag = max(1, int(1 / ((c1 + cm) * n * 10)))
    for generation in range(1, 100000):
        batch = []
        for _ in range(size):
            z = [rng.gauss(0, 1) for _ in span]
            y = [sum(map(float.__mul__, root[i][:i + 1], z)) for i in span]
            x = [m + sigma * d for m, d in zip(mean, y)]
            if min(x) < 0 or max(x) > 1:
                x = [min(1.0, max(0.0, -t if t < 0 else 2 - t if t > 1 else t)) for t in x]
                y = [(a - m) / sigma for a, m in zip(x, mean)]
            value = yield x
            batch.append((value, y))
            if value < best_value:
                best, best_value = x, value
        batch.sort(key=lambda b: b[0])
        if not math.isfinite(batch[0][0]):
            break
        history.append(batch[0][0])
        solved = []
        for _, y in batch:
            z = []
            for i in span:
                z.append((y[i] - sum(map(float.__mul__, root[i][:i], z))) / root[i][i])
            solved.append(z)
        step = [sum(w * b[1][i] for w, b in zip(weights[:half], batch)) for i in span]
        zs = [sum(w * z[i] for w, z in zip(weights[:half], solved)) for i in span]
        mean = [m + sigma * d for m, d in zip(mean, step)]
        k = math.sqrt(cs * (2 - cs) * mass)
        ps = [(1 - cs) * a + k * b for a, b in zip(ps, zs)]
        length = math.sqrt(sum(a * a for a in ps))
        steady = length / math.sqrt(1 - (1 - cs) ** (2 * generation)) < (1.4 + 2 / (n + 1)) * expected
        k = math.sqrt(cc * (2 - cc) * mass) if steady else 0.0
        pc = [(1 - cc) * a + k * b for a, b in zip(pc, step)]
        keep = 1 - c1 - cm * whole + (0 if steady else c1 * cc * (2 - cc))
        scaled = [(cm * (w if w >= 0 else w * n / max(1e-12, sum(a * a for a in z))), b[1]) for w, b, z in zip(weights, batch, solved)]
        for i in span:
            left = [w * y[i] for w, y in scaled]
            for j in range(i + 1):
                cov[i][j] = cov[j][i] = keep * cov[i][j] + c1 * pc[i] * pc[j] + sum(a * y[j] for a, (_, y) in zip(left, scaled))
        sigma *= math.exp(min(1.0, cs / damping * (length / expected - 1)))
        if generation % lag == 0:
            fresh = hybrid._cholesky(cov)
            if fresh is None:
                break
            root = fresh
        widest = sigma * math.sqrt(max(cov[i][i] for i in span))
        if widest < 1e-9 or widest > 1e3:
            break
        if descent is None and widest < VALLEY:
            x, descent, _ = yield from hybrid._refine(best, best_value, 100)
            since = generation
            if descent < best_value:
                best, best_value = x, descent
        elif descent is not None and history[-1] < descent:
            descent = -math.inf  # the descent stopped in a ripple: the group goes on to the end
        elif descent is not None and descent > -math.inf and generation - since > 10 + 2 * n and widest < VALLEY / 30:
            break
        window = 10 + int(30 * n / size)
        if len(history) > window and max(history[-window:]) - min(history[-window:]) <= 1e-12 * max(1.0, abs(best_value)):
            break
        recent = 4 * window
        if len(history) > 2 * recent and min(history[-recent:]) >= min(history[:-recent]):
            break
    return best, best_value


def _search(n: int, rng: random.Random) -> Iterator:
    near, wide = hybrid._search(n, random.Random(rng.random())), _wide(n, random.Random(rng.random()))
    turns, ask, calls = (near, wide), [next(near), next(wide)], [0, 0]
    best, record = [0.5] * n, math.inf
    looked = False
    while True:
        if not looked and calls[0] >= WARM * n:
            looked = True
            x, fx = yield from _axes(best, record, rng)
            if fx < record:
                best, record = x, fx
        turn = 0 if calls[0] < WARM * n or calls[0] <= SHARE * calls[1] else 1
        point = ask[turn]
        value = yield point
        calls[turn] += 1
        if value < record:
            best, record = point, value
        ask[turn] = turns[turn].send(value)


class TrapState(hybrid.HybridState):
    """The same interface as HybridState, without exact derivatives."""

    def __init__(self, dimension: int, seed: int, evaluator: Callable[[list[float]], float]):
        super().__init__(dimension, seed, evaluator)
        self._points = _search(dimension, random.Random(seed))
        self._next = next(self._points)
