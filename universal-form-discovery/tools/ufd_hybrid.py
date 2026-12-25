#!/usr/bin/env python3
"""Evolution, local refinement, covariance adaptation and restarts for bounded objectives. Standard library only.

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
CURVE = 1e-6         # step between exact derivatives when measuring curvature
NATURAL = 0.35       # share of model-predicted steps below which the function is not treated as smooth
WIDTH = 0.1          # first deviation of the adaptive evolution
SAME = 1e-3          # unit distance under which two refined points share a basin


def population_size(n: int) -> int:
    return max(10, min(40, 5 * n))


def _refine(x: list[float], fx: float, limit: int, record: float = math.inf, exact: bool = False) -> Iterator:
    """Projected BFGS on the unit box with forward differences. Yields points, receives values.

    Returns the point, its value and whether the gradients settled there. They do not on a plateau
    or where slopes jump, and then a search that only compares values does better.
    With exact set it yields (x,) to ask for the derivatives instead of estimating them.
    """
    n = len(x)
    inverse, previous, central, rough, fresh = None, None, False, False, True
    settled, natural = False, []
    for _ in range(limit):
        gradient = (yield (x,)) if exact else []
        for i in range(0 if exact else n):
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
                settled = not free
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
                settled, rough = True, rough or exact
                break
            central, previous, inverse = True, None, None  # forward error may hide the descent
            continue
        gain = fx - accepted[1]
        natural.append(0.5 < t < 2)  # on a smooth function the quadratic model predicts most steps
        window = 30 + 4 * n
        if len(natural) >= window and sum(natural[-window:]) < NATURAL * window:
            break
        previous = x, gradient
        x, fx = accepted
        if gain <= (END if central else NEAR) * max(1.0, abs(fx)):
            if central or fx > record + 1e-6 * max(1.0, abs(record)):  # polishing cannot close this gap
                settled = True
                break
            central = True
    if rough and (yield from _corner(x, fx)):  # gradients mislead there: shrink a coordinate stencil instead
        reach, settled = 1e-5, True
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
    return x, fx, settled


def _newton(x: list[float], fx: float, limit: int) -> Iterator:
    """Damped Newton steps on the free coordinates, with curvature from differences of exact derivatives.

    Damping by the size of each diagonal entry makes it indifferent to the scale of each variable.
    """
    n, damping, small = len(x), 1e-3, 0
    for _ in range(limit):
        gradient = yield (x,)
        free = [i for i in range(n) if not (x[i] <= 0 and gradient[i] >= 0 or x[i] >= 1 and gradient[i] <= 0)]
        if not free or not all(map(math.isfinite, gradient)):
            break
        rows = {}
        for i in free:
            y = x[:]
            y[i] += CURVE if x[i] < 0.5 else -CURVE
            other = yield (y,)
            rows[i] = [(other[j] - gradient[j]) / (y[i] - x[i]) for j in free]
        if not all(math.isfinite(v) for row in rows.values() for v in row):
            break
        hessian = [[(rows[i][b] + rows[j][a]) / 2 for b, j in enumerate(free)] for a, i in enumerate(free)]
        size = [max(abs(hessian[k][k]), 1e-12 * max(abs(v) for v in hessian[k]), 1e-300) for k in range(len(free))]
        gain = None
        while damping < 1e12:
            root = _cholesky([[v + damping * size[a] if a == b else v for b, v in enumerate(row)]
                              for a, row in enumerate(hessian)])
            if root is not None:
                z = []
                for a, i in enumerate(free):
                    z.append((-gradient[i] - sum(root[a][k] * z[k] for k in range(a))) / root[a][a])
                for a in reversed(range(len(free))):
                    z[a] = (z[a] - sum(root[k][a] * z[k] for k in range(a + 1, len(free)))) / root[a][a]
                y = x[:]
                for a, i in enumerate(free):
                    y[i] = min(1.0, max(0.0, x[i] + z[a]))
                fy = yield y
                if fy < fx:
                    gain, x, fx = fx - fy, y, fy
                    damping = max(1e-12, damping / 10)
                    break
            damping = max(damping * 4, 1e-6)
        if gain is None:
            break
        small = small + 1 if gain <= 1e-12 * max(1.0, abs(fx)) else 0
        if small == 2:
            break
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


def _adapt(origin: list[float], sigma: float, size: int, rng: random.Random) -> Iterator:
    """Evolution strategy with covariance matrix adaptation (Hansen, 2016), sampled by Cholesky factors."""
    n = len(origin)
    parents = size // 2
    raw = [math.log((size + 1) / 2) - math.log(i + 1) for i in range(parents)]
    weights = [w / sum(raw) for w in raw]
    mass = 1 / sum(w * w for w in weights)
    cs = (mass + 2) / (n + mass + 5)
    damping = 1 + 2 * max(0.0, math.sqrt((mass - 1) / (n + 1)) - 1) + cs
    cc = (4 + mass / n) / (n + 4 + 2 * mass / n)
    c1 = 2 / ((n + 1.3) ** 2 + mass)
    cm = min(1 - c1, 2 * (mass - 2 + 1 / mass) / ((n + 2) ** 2 + mass))
    expected = math.sqrt(n) * (1 - 1 / (4 * n) + 1 / (21 * n * n))
    mean = origin[:]
    cov = [[float(i == j) for j in range(n)] for i in range(n)]
    root = [row[:] for row in cov]
    ps, pc = [0.0] * n, [0.0] * n
    best, best_value, history = None, math.inf, []
    lag = max(1, int(1 / ((c1 + cm) * n * 10)))
    for generation in range(1, 100000):
        batch = []
        for _ in range(size):
            z = [rng.gauss(0, 1) for _ in range(n)]
            x = [m + sigma * sum(a * b for a, b in zip(root[i], z)) for i, m in enumerate(mean)]
            x = [min(1.0, max(0.0, -t if t < 0 else 2 - t if t > 1 else t)) for t in x]
            value = yield x
            batch.append((value, x))
            if value < best_value:
                best, best_value = x, value
        batch.sort(key=lambda b: b[0])
        if not math.isfinite(batch[0][0]):
            break
        history.append(batch[0][0])
        ys = [[(a - m) / sigma for a, m in zip(x, mean)] for _, x in batch[:parents]]
        step = [sum(w * y[i] for w, y in zip(weights, ys)) for i in range(n)]
        # Solve root * zs = step, so that folding at the walls also counts in the step length.
        zs = []
        for i in range(n):
            zs.append((step[i] - sum(root[i][k] * zs[k] for k in range(i))) / root[i][i])
        mean = [m + sigma * d for m, d in zip(mean, step)]
        k = math.sqrt(cs * (2 - cs) * mass)
        ps = [(1 - cs) * a + k * b for a, b in zip(ps, zs)]
        length = math.sqrt(sum(a * a for a in ps))
        steady = length / math.sqrt(1 - (1 - cs) ** (2 * generation)) < (1.4 + 2 / (n + 1)) * expected
        k = math.sqrt(cc * (2 - cc) * mass) if steady else 0.0
        pc = [(1 - cc) * a + k * b for a, b in zip(pc, step)]
        keep = 1 - c1 - cm + (0 if steady else c1 * cc * (2 - cc))
        for i in range(n):
            for j in range(i + 1):
                cov[i][j] = cov[j][i] = (keep * cov[i][j] + c1 * pc[i] * pc[j]
                                         + cm * sum(w * y[i] * y[j] for w, y in zip(weights, ys)))
        sigma *= math.exp(min(1.0, cs / damping * (length / expected - 1)))
        if generation % lag == 0:
            root = _cholesky(cov)
            if root is None:
                break
        widest = sigma * math.sqrt(max(cov[i][i] for i in range(n)))
        if widest < 1e-9 or widest > 1e3:
            break
        window = 10 + int(30 * n / size)
        if len(history) > window and max(history[-window:]) - min(history[-window:]) <= 1e-12 * max(1.0, abs(best_value)):
            break
        recent = 4 * window
        if len(history) > 2 * recent and min(history[-recent:]) >= min(history[:-recent]):
            break
    return best or origin, best_value


def _cholesky(a: list[list[float]]) -> list[list[float]] | None:
    n = len(a)
    root = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            rest = a[i][j] - sum(root[i][k] * root[j][k] for k in range(j))
            if i == j:
                if not rest > 0:
                    return None
                root[i][i] = math.sqrt(rest)
            else:
                root[i][j] = rest / root[j][j]
    return root


def _search(n: int, rng: random.Random, exact: bool = False) -> Iterator:
    size = population_size(n)
    refined: list[list[float]] = []
    record, doubling = math.inf, 0
    base_size = 4 + int(3 * math.log(n)) if n > 1 else 4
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
                    x, fx, settled = yield from _refine(population[best], start, 1000, record, exact)
                    if exact and not settled:
                        x, fx = yield from _newton(x, fx, 100)
                    record = min(record, fx)
                    refined.append(x)
                    population[best], scores[best] = x, fx
                    if not settled:
                        # Gradients did not settle here, so learn the shape from ranks alone.
                        y, fy = yield from _adapt(x, WIDTH, base_size << doubling, rng)
                        doubling = min(doubling + 1, 5)
                        if fy < fx:
                            y, fy, _ = yield from _refine(y, fy, 1000, record, exact)
                            record = min(record, fy)
                            refined.append(y)
                            population[best], scores[best] = y, fy
                        break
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

    def __init__(self, dimension: int, seed: int, evaluator: Callable[[list[float]], float],
                 gradient: Callable[[list[float]], list[float]] | None = None, cost: int = 1):
        """gradient returns the derivatives on the unit box and is charged as cost evaluations."""
        self._points = _search(dimension, random.Random(seed), gradient is not None)
        self._gradient, self._cost = gradient, cost
        self._next = next(self._points)
        self._evaluator = evaluator
        self.evaluations = self.invalid = 0
        self.best_score = math.inf
        self.best_vector: list[float] | None = None

    def advance(self, count: int) -> float:
        target = self.evaluations + count
        while self.evaluations < target:
            point = self._next
            if type(point) is tuple:
                if self.evaluations + self._cost > target:
                    self.evaluations = target  # not enough left for a whole gradient
                    break
                self.evaluations += self._cost
                try:
                    slopes = self._gradient(point[0])
                except (ArithmeticError, ValueError):
                    slopes = [math.nan] * len(point[0])
                self._next = self._points.send(slopes)
                continue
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
