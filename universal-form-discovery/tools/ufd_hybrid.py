#!/usr/bin/env python3
"""Evolution plus local refinement plus restarts for bounded objectives. Standard library only.

A finite search. It returns the best point found, never a certificate of global optimality.
"""
from __future__ import annotations

import math
import random
from typing import Any, Callable, Iterator

STEP = 1e-10         # forward difference in unit coordinates
WIDE = 1e-5          # central difference, used once forward differences stop helping
FIRST = 0.2          # largest move of the first refinement step
NEAR, END = 1e-9, 1e-10  # gains that call for central differences, and that end the refinement
KINK = 0.5
SAME = 1e-3          # unit distance under which two refined points share a basin


def population_size(n: int) -> int:
    return max(10, min(40, 5 * n))


def _refine(x: list[float], fx: float, limit: int, record: float = math.inf) -> Iterator:
    """Projected BFGS on the unit box with forward differences. Yields points, receives values."""
    n = len(x)
    inverse, previous, central, rough, fresh = None, None, False, False, True
    for _ in range(limit):
        gradient = []
        for i in range(n):
            if central:
                high, low = x[:], x[:]
                high[i], low[i] = min(1.0, x[i] + WIDE), max(0.0, x[i] - WIDE)
                up = yield high
                down = yield low
                gradient.append((up - down) / (high[i] - low[i]))
                rough = rough or min(up, down) - fx > KINK * WIDE * abs(gradient[i]) + 1e-9 * max(1.0, abs(fx))
            else:
                h = STEP if x[i] + STEP <= 1 else -STEP
                y = x[:]
                y[i] += h
                fy = yield y
                gradient.append((fy - fx) / (y[i] - x[i]))  # the step actually representable
        if not all(map(math.isfinite, gradient)):
            break
        free = [i for i in range(n) if not (x[i] <= 0 and gradient[i] > 0 or x[i] >= 1 and gradient[i] < 0)]
        if not free or max(abs(gradient[i]) for i in free) == 0:
            if central:
                break
            central = True  # rounding may have hidden a real slope
            continue
        if previous is not None and inverse is not None:
            s = [a - b for a, b in zip(x, previous[0])]
            q = [a - b for a, b in zip(gradient, previous[1])]
            sq = sum(a * b for a, b in zip(s, q))
            qq = sum(b * b for b in q)
            if qq > 0 and sq > 1e-14 * math.sqrt(sum(a * a for a in s) * qq):
                if fresh:  # the first pair sets the scale of the whole matrix
                    inverse, fresh = [[sq / qq if i == j else 0.0 for j in range(n)] for i in range(n)], False
                hq = [sum(a * b for a, b in zip(row, q)) for row in inverse]
                scale = (1 + sum(a * b for a, b in zip(q, hq)) / sq) / sq
                inverse = [[inverse[i][j] + scale * s[i] * s[j] - (hq[i] * s[j] + s[i] * hq[j]) / sq
                            for j in range(n)] for i in range(n)]
        for attempt in range(2):
            if inverse is None or attempt:
                norm = max(abs(gradient[i]) for i in free)
                size, fresh = FIRST / norm, True
                inverse = [[size if i == j else 0.0 for j in range(n)] for i in range(n)]
            step = [-sum(inverse[i][j] * gradient[j] for j in free) if i in free else 0.0 for i in range(n)]
            if sum(a * b for a, b in zip(step, gradient)) < 0:
                break
        slope = sum(a * b for a, b in zip(step, gradient))
        t, accepted = 1.0, None
        for _ in range(12):
            y = [min(1.0, max(0.0, a + t * b)) for a, b in zip(x, step)]
            fy = yield y
            if fy < fx + 1e-4 * sum(g * (b - a) for g, a, b in zip(gradient, x, y)):
                # A gradient costs n calls, so one or two more along the line are cheap.
                for _ in range(8 if fresh else 3):
                    bend = fy - fx - slope * t
                    best = -slope * t * t / (2 * bend) if bend > 0 else 4 * t
                    if 0.6 * t < best < 1.6 * t:
                        break
                    other = min(4 * t, max(0.1 * t, best))
                    z = [min(1.0, max(0.0, a + other * b)) for a, b in zip(x, step)]
                    if z == y:
                        break
                    fz = yield z
                    if not fz < fy:
                        break
                    t, y, fy = other, z, fz
                accepted = y, fy
                break
            # Minimizer of the parabola through both values and the initial slope, kept in range.
            bend = fy - fx - slope * t
            t *= min(0.5, max(0.1, -slope * t / (2 * bend))) if math.isfinite(fy) and bend > 0 else 0.1
        if accepted is None:
            if central:
                break
            central, previous, inverse = True, None, None  # forward error may hide the descent
            continue
        gain = fx - accepted[1]
        previous = x, gradient
        x, fx = accepted
        if gain <= (END if central else NEAR) * max(1.0, abs(fx)):
            if central or fx > record + 1e-6 * max(1.0, abs(record)):  # polishing cannot close this gap
                break
            central = True
    if rough and (yield from _corner(x, fx)):  # gradients mislead there: shrink a coordinate stencil instead
        reach = 1e-5
        while reach > 1e-10:
            for _ in range(4):
                moved = False
                for i in range(n):
                    for side in (reach, -reach):
                        y = x[:]
                        y[i] = min(1.0, max(0.0, y[i] + side))
                        fy = yield y
                        if fy < fx:
                            x, fx, moved = y, fy, True
                            break
                if not moved:
                    break
            reach *= 0.25
    return x, fx


def _corner(x: list[float], fx: float) -> Iterator:
    """Tell a corner from a steep smooth bowl: its rise shrinks like the step, not like its square."""
    for i in range(len(x)):
        rises = []
        for h in (WIDE, WIDE / 8):
            high, low = x[:], x[:]
            high[i], low[i] = min(1.0, x[i] + h), max(0.0, x[i] - h)
            up = yield high
            down = yield low
            rises.append(up + down - 2 * fx)
        if rises[1] > 1e-12 * max(1.0, abs(fx)) and rises[1] > rises[0] / 25:
            return True
    return False


def _search(n: int, rng: random.Random) -> Iterator:
    size = population_size(n)
    refined: list[list[float]] = []
    record = math.inf
    while True:
        # Latin hypercube, so every start covers each axis.
        columns = []
        for _ in range(n):
            order = list(range(size))
            rng.shuffle(order)
            columns.append([(k + rng.random()) / size for k in order])
        population = [list(p) for p in zip(*columns)]
        scores = []
        for p in population:
            scores.append((yield p))
        stale, generation = 0, 0
        polished = None
        while stale < 8:
            generation += 1
            best = min(range(size), key=scores.__getitem__)
            start = scores[best]
            if generation % 3 == 1 and math.isfinite(start) and population[best] != polished:
                known = any(max(abs(a - b) for a, b in zip(population[best], r)) < SAME for r in refined)
                if not known:
                    x, fx = yield from _refine(population[best], start, 200, record)
                    record = min(record, fx)
                    refined.append(x)
                    population[best], scores[best] = x, fx
                polished = population[best]
            for i in range(size):
                a = int(rng.random() * size)
                b = int(rng.random() * size)
                scale, base = 0.4 + 0.6 * rng.random(), population[best if rng.random() < 0.5 else i]
                forced = int(rng.random() * n)
                p, q, own = population[a], population[b], population[i]
                trial = []
                for k in range(n):
                    if k == forced or rng.random() < 0.8:
                        value = base[k] + scale * (p[k] - q[k])
                        # Reflect at the walls, then clamp very long steps.
                        value = -value if value < 0 else 2 - value if value > 1 else value
                        trial.append(min(1.0, max(0.0, value)))
                    else:
                        trial.append(own[k])
                value = yield trial
                if value <= scores[i]:
                    population[i], scores[i] = trial, value
                    if value < scores[best]:
                        best = i
            low, high = min(scores), max(scores)
            stale = 0 if low < start - 1e-9 * max(1.0, abs(start)) else stale + 1
            if high - low <= 1e-12 * max(1.0, abs(low)):
                break


class HybridState:
    """Pausable run on the unit box. advance() charges every call, differences included."""

    def __init__(self, dimension: int, seed: int, evaluator: Callable[[list[float]], float]):
        self._points = _search(dimension, random.Random(seed))
        self._next = next(self._points)
        self._evaluator = evaluator
        self.evaluations = self.invalid = 0
        self.best_score = math.inf
        self.best_vector: list[float] | None = None

    def advance(self, count: int) -> float:
        for _ in range(count):
            point = self._next
            self.evaluations += 1
            try:
                value = float(self._evaluator(point))
                if not math.isfinite(value):
                    raise ValueError("non-finite objective")
            except (ArithmeticError, ValueError):
                self.invalid += 1
                value = math.inf
            if value < self.best_score:
                self.best_score, self.best_vector = value, point[:]
            self._next = self._points.send(value)
        return self.best_score
