"""The known magnetic cages without a hole, with every dimension free. See HOLE_FREE_CAGE.md.

python -m benchmarks.holefree_rivals baseball A 200 4000    kind, case, seed, evaluations. Needs NumPy, SciPy and cma.

Kinds: ioffe2, ioffe3 and ioffe4 (2, 3 or 4 pairs of bars) and baseball. Each has two more pairs of ring coils with free currents.
Every conductor is a layer with a constant thickness and a current function that rises linearly across its width.
"""
import sys

import numpy as np

from benchmarks.holefree import CASES, CURRENT, OPENING, RADII, Modes, legendre, spiral


def rings(first, last):
    """Two equal coils with the same direction of current."""
    return lambda t, p: np.sign(np.pi / 2 - t) * np.clip((last - np.minimum(t, np.pi - t)) / (last - first), 0, 1)


def bars(pairs, width, straight, end):
    """Alternating saddle coils: bars of the given half width, joined by turns between two latitudes."""
    def psi(t, p):
        q = np.abs((p + np.pi / pairs) % (2 * np.pi / pairs) - np.pi / pairs) * pairs / np.pi * 2
        across = np.clip((1 - q) * np.pi / 2 / pairs / width, -1, 1)
        return np.sign(across) * np.minimum(np.abs(across), np.clip((end - np.abs(t - np.pi / 2)) / (end - straight), 0, 1))
    return psi


def baseball(first, third, bend, width):
    """One winding along the seam of a baseball: the zero line of a function with that symmetry."""
    def seam(t, p):
        c, s = np.cos(t), np.sin(t)
        return s * s * np.cos(2 * p) * (1 + bend * c * c) - first * c - third * c ** 3

    def psi(t, p, h=1e-4):
        slope = np.hypot((seam(t + h, p) - seam(t - h, p)) / 2 / h,
                         (seam(t, p + h) - seam(t, p - h)) / 2 / h / np.maximum(np.sin(t), 1e-6))
        return np.clip(seam(t, p) / (slope + 1e-9) / width, -1, 1)
    return psi


def slopes(psi, t, p, h=2e-4):
    return ((psi(np.minimum(t + h, np.pi), p) - psi(np.maximum(t - h, 0), p)) / 2 / h,
            (psi(t, p + h) - psi(t, p - h)) / 2 / h / np.maximum(np.sin(t), 1e-6))


class Rival:
    def __init__(self, kind, a, b, floor, current=CURRENT, top=40, density=3):
        self.kind, self.a, self.b, self.floor, self.current = kind, a, b, floor, current
        self.fold = 2 if kind == "baseball" else int(kind[-1])
        self.size = 16 if kind == "baseball" else 15
        self.modes = modes = Modes(self.fold, top)
        self.wall = modes.tables(*spiral(300 * density, self.fold))
        self.inside = [modes.tables(*spiral(max(20, int(900 * density * r * r / 3.3)), self.fold)) for r in RADII]
        self.t, self.p = spiral(900 * density, self.fold)
        self.shell, self.depths = modes.tables(self.t, self.p), np.linspace(a, b, 6 if density < 6 else 9)
        x, w = np.polynomial.legendre.leggauss(2 * top + 20)
        n = max(24, 3 * top // self.fold)
        t, p = np.arccos(x), (np.arange(n) + 0.5) * np.pi / self.fold / n
        self.grid, self.phase = np.meshgrid(t, p, indexing="ij"), np.cos(np.outer(modes.m, p)) / n
        self.weights = legendre(top, t)[0][modes.l, modes.m] * w / 2

    def expand(self, psi):
        values, out = psi(*self.grid), np.empty(len(self.modes.l))
        for m in np.unique(self.modes.m):
            chosen = self.modes.m == m
            out[chosen] = self.weights[chosen] @ (values @ self.phase[np.argmax(chosen)])
        return out

    def parts(self, x):
        """(current function, (inner, outer radius), current) of the three conductors, from numbers between 0 and 1."""
        def ordered(u, v, least):
            u, v = sorted((u, v))
            return u, max(v, u + least)

        def thick(u, v):
            u, v = ordered(u, v, 0.08)
            if v > 1:
                u, v = 1 - (v - u), 1
            return self.a + (self.b - self.a) * max(0, u), self.a + (self.b - self.a) * v

        def pair(u, v):
            u, v = ordered(u, v, 0.05)
            if v > 1:
                u, v = 0.95, 1
            return rings(OPENING + (np.pi / 2 - OPENING) * u, OPENING + (np.pi / 2 - OPENING) * v)
        if self.kind == "baseball":
            main = baseball(2 * x[0], 4 * x[1] - 2, 4 * x[2] - 2, 0.06 + 0.6 * x[3])
        else:
            u, v = ordered(x[0], x[1], 0.05)
            main = bars(self.fold, np.pi / 2 / self.fold * (0.12 + 0.88 * x[2]), (np.pi / 2 - OPENING) * min(u, 0.95),
                        (np.pi / 2 - OPENING) * min(v, 1.0))
        return [(main, thick(x[4], x[5]), 1.0), (pair(x[6], x[7]), thick(x[8], x[9]), 6 * (x[10] - 0.5)),
                (pair(x[11], x[12]), thick(x[13], x[14]), 4 * x[15 if self.kind == "baseball" else 3] - 2)]

    def score(self, x):
        """(depth, lowest inside, lowest at the wall, peak at its own conductors, current in the forbidden openings)."""
        parts = self.parts(x)
        waves = [self.expand(psi) * current for psi, _, current in parts]

        def strength(tables, r):
            u = v = 0
            for wave, (_, (r0, r1), _) in zip(waves, parts):
                radial, along = self.modes.radial(r, r0, r1)
                u, v = u + radial * wave, v + along * wave
            return np.sqrt((tables[0] @ u) ** 2 + (tables[1] @ v) ** 2 + (tables[2] @ v) ** 2)
        wall = strength(self.wall, 1.0).min()
        low = min(strength(self.inside[0], 0.001).min(), *(strength(q, r).min() for q, r in zip(self.inside, RADII)))
        slope = [slopes(psi, self.t, self.p) for psi, _, _ in parts]
        peak = most = astray = 0.0
        near_axis = np.minimum(self.t, np.pi - self.t) < OPENING * 0.98
        for (_, (r0, r1), current), s in zip(parts, slope):
            density = abs(current) * np.hypot(*s)  # overlaps do not add up, in favor of the rival
            used = density > 1e-3
            most, astray = max(most, density.max() / r0), max(astray, (density * near_axis).max() / r0)
            if used.any():
                for r in (r0, *self.depths[(self.depths > r0) & (self.depths < r1)], r1):
                    peak = max(peak, strength(self.shell, r)[used].max())
        top = max(peak, most / self.current) + 1e-12
        return (wall - low) / top, low / top, wall / top, peak / top, astray / (most + 1e-12)

    def loss(self, x):
        inside = np.clip(x, 0, 1)
        depth, low, _, _, astray = self.score(inside)
        return -depth + 0.7 * max(0, 1 - low / self.floor) + 0.5 * (astray > 1e-6) + np.sum((x - inside) ** 2)


def search(kind, case, seed, evaluations):
    import cma
    rival = Rival(kind, *case)
    es = cma.CMAEvolutionStrategy(np.random.default_rng(seed).uniform(.25, .75, rival.size), .25,
                                  {"maxfevals": evaluations, "seed": seed + 1, "verbose": -9, "popsize": 24})
    es.optimize(rival.loss)
    dense = Rival(kind, *case, CURRENT, 48, 5)
    es = cma.CMAEvolutionStrategy(np.clip(es.result.xbest, 0, 1), .04, {"maxfevals": evaluations // 2, "seed": 5, "verbose": -9, "popsize": 16})
    es.optimize(dense.loss)
    x = np.clip(es.result.xbest, 0, 1)
    return Rival(kind, *case, CURRENT, 80, 10).score(x), x


if __name__ == "__main__":
    print(*search(sys.argv[1], CASES[sys.argv[2]], int(sys.argv[3]), int(sys.argv[4])))
