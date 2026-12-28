#!/usr/bin/env python3
"""Make many signed errors small at once: the field of some coils at many points, a filter at many frequencies, a sum against an integral.

A score that only tells the largest error hides which error it was, so a search gets lost in narrow curved valleys. With the list of errors,
each step solves a damped linear least-squares problem (Levenberg and Marquardt). When that settles, the largest errors get more weight
(Lawson), which goes from the smallest sum of squares towards the smallest largest error. Standard library only.

It is a local method. It returns nothing: `see` receives every point that improves on the previous ones, and decides which one is best.
"""
from __future__ import annotations

import math
from typing import Callable

STEP = 1e-7      # difference used for the slopes, in unit coordinates
SMALL = 0.02     # relative gain of a step below which the weights change
IDLE = 12        # changes of weights in a row without a smaller largest error that end the trip


def _solve(a: list[list[float]], b: list[float], n: int) -> list[float]:
    """Least squares by Householder reflections. Normal equations would lose half of the digits. Both arguments are overwritten."""
    m = len(a)
    for k in range(n):
        size = math.sqrt(sum(a[i][k] ** 2 for i in range(k, m)))
        if size == 0:
            continue
        v = [a[i][k] for i in range(k, m)]
        v[0] += size if v[0] > 0 else -size
        vv = sum(t * t for t in v)
        for j in range(k, n):
            f = 2 * sum(p * a[k + i][j] for i, p in enumerate(v)) / vv
            for i, p in enumerate(v):
                a[k + i][j] -= f * p
        f = 2 * sum(p * b[k + i] for i, p in enumerate(v)) / vv
        for i, p in enumerate(v):
            b[k + i] -= f * p
    x = [0.0] * n
    for k in reversed(range(n)):
        x[k] = (b[k] - sum(a[k][j] * x[j] for j in range(k + 1, n))) / a[k][k] if a[k][k] else 0.0
    return x


def _step(slopes, errors, weights, u, gradient, damping):
    """The damped step inside the unit box. Numbers that would leave it early in the step stay where they are."""
    n, m = len(u), len(errors)
    root = [math.sqrt(w) for w in weights]
    free = [i for i in range(n) if not (u[i] <= 0 and gradient[i] > 0 or u[i] >= 1 and gradient[i] < 0)]
    size = {i: math.sqrt(sum((r * p) ** 2 for r, p in zip(root, slopes[i]))) for i in free}
    free = [i for i in free if size[i] > 0]
    while free:
        a = [[root[k] * slopes[i][k] / size[i] for i in free] for k in range(m)]
        a += [[math.sqrt(damping) if i == j else 0.0 for j in free] for i in free]
        move = _solve(a, [-r * e for r, e in zip(root, errors)] + [0.0] * len(free), len(free))
        y, part, hit = u[:], 1.0, set()
        for i, t in zip(free, move):
            y[i] = u[i] + t / size[i]
            if not 0 <= y[i] <= 1:
                hit.add(i)
                part = min(part, ((1.0 if y[i] > 1 else 0.0) - u[i]) / (y[i] - u[i]))
        if part > 0.1:
            return [min(1.0, max(0.0, p + part * (q - p))) for p, q in zip(u, y)]
        free = [i for i in free if i not in hit]
    return None


def cancel(errors: Callable[[list[float]], list[float] | None], u: list[float], budget: int, see: Callable[[list[float]], None]) -> None:
    """Improve `u`, in the unit box, with at most `budget` calls of `errors`, which returns None where it has no value."""
    left = budget

    def ask(x):
        nonlocal left
        left -= 1
        found = errors(x)
        return found if found is not None and all(map(math.isfinite, found)) else None
    now = ask(u) if left > 0 else None
    if not now:
        return
    n, m, damping, idle = len(u), len(now), 1e-2, 0
    weights, least = [1.0] * m, max(map(abs, now))
    while left > n and least > 0:
        slopes = []
        for i in range(n):
            y = u[:]
            y[i] += STEP if y[i] < 0.5 else -STEP
            there = ask(y)
            if there is None or len(there) != m:
                return
            slopes.append([(p - q) / (y[i] - u[i]) for p, q in zip(there, now)])
        total = sum(w * e * e for w, e in zip(weights, now))
        gradient = [sum(w * p * e for w, p, e in zip(weights, row, now)) for row in slopes]
        gain = 0.0
        while left > 0 and damping < 1e12:
            y = _step(slopes, now, weights, u, gradient, damping)
            if y is None or y == u:
                break
            there = ask(y)
            value = sum(w * e * e for w, e in zip(weights, there)) if there is not None and len(there) == m else math.inf
            if value < total:
                gain, u, now, damping = 1 - value / total, y, there, max(1e-20, damping / 10)
                see(u)
                break
            damping *= 8
        largest = max(map(abs, now))
        if gain < SMALL:
            idle = 0 if largest < (1 - 1e-3) * least else idle + 1
            if idle > IDLE or largest == 0:
                return
            weights = [w * (abs(e) / largest + 1e-3) for w, e in zip(weights, now)]
            top = max(weights)
            weights, damping = [max(w / top, 1e-8) for w in weights], min(damping, 1e-3)
        least = min(least, largest)
