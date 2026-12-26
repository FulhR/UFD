"""Second program for VACUUM_FORCE.md. It shares no field calculation with vacuumforce.py.

The unknown here is the charge on the surface, constant on each panel, where the first program uses the potential. It is slower to
converge, so the force is extrapolated from two meshes. The profiles, that is, the shapes, are the same.

python -m benchmarks.vacuumforce_check     gold designs, and the thin perfect sheets of the ideal model. Needs NumPy and SciPy.
"""
import json
import math

import numpy as np
from scipy.special import ellipe, ellipk, ellipkm1

from benchmarks.vacuumforce import DATA, body

NODES, WEIGHTS = np.polynomial.legendre.leggauss(8)


def legendre(m, gap):
    """Q of degree m - 1/2 and its derivative at 1 + gap, the toroidal functions of a ring of charge."""
    chi, rest = 1 + gap, gap / (2 + gap)
    k = np.sqrt(2 / (2 + gap))
    q0 = k * ellipkm1(np.maximum(rest, 1e-300))
    q1 = chi * q0 - (1 + chi) * k * ellipe(1 - rest)
    far, c = gap > 30, np.maximum(chi, 2)
    q1 = np.where(far, math.pi / (4 * math.sqrt(2) * c ** 1.5) * (1 + 15 / (16 * c * c)), q1)
    square = gap * (2 + gap)
    if m == 0:
        return q0, -0.5 * (chi * q0 - q1) / square
    slope = np.where(far, -1.5 * math.pi / (4 * math.sqrt(2) * c ** 2.5) * (1 + 35 / (16 * c * c)), 0.5 * (chi * q1 - q0) / square)
    return q1, slope


class Charges:
    def __init__(self, profiles):
        self.a = np.concatenate([p[:-1] for p in profiles])
        self.b = np.concatenate([p[1:] for p in profiles])
        self.part = np.concatenate([[i] * (len(p) - 1) for i, p in enumerate(profiles)])
        d = self.b - self.a
        self.length, self.middle = np.hypot(*d.T), (self.a + self.b) / 2
        self.normal = np.stack([d[:, 1], -d[:, 0]], 1) / self.length[:, None]

    def matrix(self, m):
        """Outward field at the middle of panel i from a unit charge density on panel j."""
        n = len(self.a)
        i, j = (g.ravel() for g in np.meshgrid(np.arange(n), np.arange(n), indexing="ij"))
        t0, t1, out = np.zeros(n * n), np.ones(n * n), np.zeros(n * n)
        for level in range(14):
            start, d = self.a[j], self.b[j] - self.a[j]
            p, q = start + d * t0[:, None], start + d * t1[:, None]
            size = np.hypot(*(q - p).T)
            u = np.clip(((self.middle[i] - p) * (q - p)).sum(1) / size ** 2, 0, 1)
            good = (np.hypot(*(self.middle[i] - p - (q - p) * u[:, None]).T) > 0.7 * size) | (level == 13)
            gi, gj = i[good], j[good]
            (r, z), (nr, nz) = self.middle[gi].T, self.normal[gi].T
            for x, w in zip(NODES, WEIGHTS):
                t = t0[good] + (t1 - t0)[good] * (x + 1) / 2
                s, y = (start[good] + d[good] * t[:, None]).T
                s = np.maximum(s, 1e-12)
                gap = ((r - s) ** 2 + (z - y) ** 2) / (2 * r * s)
                value, slope = legendre(m, gap)
                scale = 1 / (2 * math.pi * np.sqrt(r * s))
                dr = scale * (slope * (1 / s - (1 + gap) / r) - value / (2 * r))
                dz = scale * slope * (z - y) / (r * s)
                out += np.bincount(gi * n + gj, w / 2 * (t1 - t0)[good] * self.length[gj] * (nr * dr + nz * dz) * s, n * n)
            i, j, t0, t1 = (v[~good] for v in (i, j, t0, t1))
            if not len(i):
                break
            half = (t0 + t1) / 2
            i, j, t0, t1 = np.tile(i, 2), np.tile(j, 2), np.concatenate([t0, half]), np.concatenate([half, t1])
        return 4 * math.pi * out.reshape(n, n)

    def force(self, m, contrast):
        """Force on a unit dipole at height 1, for each contrast (eps + 1) / (eps - 1)."""
        (r, z), h = self.middle.T, self.middle[:, 1] - 1
        d, area = np.hypot(r, h), self.length * r
        if m == 0:
            field = 3 * h * r / d ** 5 * self.normal[:, 0] - (1 / d ** 3 - 3 * h * h / d ** 5) * self.normal[:, 1]
            pull = 2 * math.pi * (1 / d ** 3 - 3 * h * h / d ** 5)
        else:
            field = -(1 / d ** 3 - 3 * r * r / d ** 5) * self.normal[:, 0] + 3 * r * h / d ** 5 * self.normal[:, 1]
            pull = -3 * math.pi * r * h / d ** 5
        k = self.matrix(m)
        if m == 0:  # Gauss's law holds exactly for every body, so that no net charge can leak in
            for c in range(self.part.max() + 1):
                q = self.part == c
                k[q] += (np.where(q, -2 * math.pi * area, 0) - (area[q][:, None] * k[q]).sum(0)) / area[q].sum()
                field[q] -= (area[q] * field[q]).sum() / area[q].sum()
        return np.array([(pull * area * np.linalg.solve(2 * math.pi * c * np.eye(len(r)) + k, field)).sum() for c in contrast])


def gold(profiles, aspect=8):
    x, w = np.polynomial.legendre.leggauss(10)
    charges, e = Charges(profiles), math.sqrt(1 - aspect ** -2)
    along = (1 - e * e) / e ** 2 * (math.atanh(e) / e - 1)
    return sum(copies * math.sqrt(along / f) * (w / 2 * charges.force(m, 1 + 2 * f * np.tan((x + 1) * math.pi / 4) ** 2)).sum()
               for m, f, copies in ((0, along, 1), (1, (1 - along) / 2, 2)))


def split(profile, parts):
    t = np.arange(parts)[:, None] / parts
    return np.concatenate([p + (q - p) * t for p, q in zip(profile[:-1], profile[1:])] + [profile[-1:]])


def thin_sheets(bars, n=300):
    """Ideal model: infinitely thin perfect sheets without net charge, and a needle polarized only along the axis."""
    t = (1 - np.cos(np.linspace(0, np.pi, n + 1))) / 2
    p = np.concatenate([a + (np.array(b) - a) * ((t[1:] + t[:-1]) / 2)[:, None] for a, b in np.array(bars)])
    h = np.concatenate([math.dist(a, b) * np.diff(t) for a, b in bars])
    r, z = np.maximum(p[:, 0], 1e-6), p[:, 1]
    far = np.hypot(r[:, None] + r, z[:, None] - z)
    a = 2 / np.pi * ellipk(np.clip(4 * r[:, None] * r / far ** 2, 0, 1 - 1e-14)) / far
    np.fill_diagonal(a, (np.log(16 * r / h) + 1) / (np.pi * r))
    k = np.eye(len(bars)).repeat(n, 0)
    d = np.hypot(r, 1 - z)
    system = np.block([[a, -k], [k.T, np.zeros((len(bars),) * 2)]])
    charge = np.linalg.solve(system, np.r_[(1 - z) / d ** 3, np.zeros(len(bars))])[:len(r)]
    return -(charge * (3 * (1 - z) ** 2 - d ** 2) / d ** 5).sum()


def main():
    designs = json.loads((DATA / "designs.json").read_text())
    for name in ("plate", "curved sheet"):
        coarse, fine = (gold([split(p, n) for p in body(designs[name], 0.4)]) for n in (3, 6))
        print(f"{name}: {coarse:.4e}, {fine:.4e}, extrapolated {2 * fine - coarse:.4e}")
    for name in ("ideal plate", "tilted rings"):
        print(f"{name}, thin perfect sheets: {thin_sheets(designs[name]['thin bars']):.4e}")


if __name__ == "__main__":
    main()
