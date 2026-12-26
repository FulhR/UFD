"""Second program for WARP_SHELL.md. It only takes the stored coefficients and the density from warpshell.py.

python -m benchmarks.warpshell_check     about 2 minutes, needs NumPy and SciPy

It builds the fields again from finite differences of the three functions, in three dimensions, and tries the conditions with random observers.
It then tests the bound at random places, and joins both results: the bound applied to the shell must not exceed its mass.
"""
import math

import numpy as np
from scipy.interpolate import NdBSpline

from benchmarks.warpshell import BETA, INNER, OUTER, Shell, least_density, load, mesh


class Potentials:
    def __init__(self, stored):
        self.kr = np.r_[[INNER] * 3, stored["radii"], [OUTER] * 3]
        self.kt = np.r_[[0] * 3, np.linspace(0, math.pi / 2, stored["sectors"] + 1), [math.pi / 2] * 3]
        n, m, y = len(self.kr) - 4, len(self.kt) - 6, np.array(stored["coefficients"])
        self.splines, at = [], 0
        for zeros in (1, 2, 1):
            c = np.zeros((n, m))
            count = (n - 2 * zeros) * m
            c[zeros:n - zeros] = y[at:at + count].reshape(-1, m)
            at += count
            self.splines.append(NdBSpline((self.kr, self.kt), np.concatenate([c[:, :1], c, c[:, -1:]], 1), 3))

    def __call__(self, k, s, z):
        r = np.hypot(s, z)
        return self.splines[k](np.stack([np.clip(r, INNER, OUTER), np.arctan2(np.abs(s), np.abs(z))], -1))

    def fields(self, s, z, h=1e-4):
        """q and S in the directions (s, z, around), from differences."""
        a, b, c = (lambda x, y, k=k: self(k, x, y) for k in range(3))

        def ds(f):
            return (f(s + h, z) - f(s - h, z)) / (2 * h)

        def dz(f):
            return (f(s, z + h) - f(s, z - h)) / (2 * h)
        qz = ds(lambda x, y: x * x * a(x, y)) / s / (2 * math.pi)
        qs = -s * dz(a) / (2 * math.pi)
        second = (b(s, z + h) - 2 * b(s, z) + b(s, z - h)) / h ** 2
        around = ds(lambda x, y: x * c(x, y)) - s * s * second
        return np.stack([qs, qz], 1), np.stack([c(s, z), ds(lambda x, y: x * x * b(x, y)) / s, -s * dz(b), around], 1)


def main():
    rng, stored = np.random.default_rng(7), load("shell.json.gz")
    shell, y, potentials = Shell(stored["radii"], stored["sectors"]), np.array(stored["coefficients"]), Potentials(stored)

    # 1. Fields: differences against the formulas of the first program.
    n = 1500
    r, t = rng.uniform(INNER + 0.01, OUTER - 0.01, n), rng.uniform(0.02, math.pi / 2 - 0.02, n)
    first, second = shell.fields(y, r, t), potentials.fields(r * np.sin(t), r * np.cos(t))
    print("fields differ by at most", *(f"{np.abs(a - b).max() / np.abs(a).max():.1e}" for a, b in zip(first, second)))

    # 2. Conservation in Cartesian coordinates.
    def cartesian(x):
        s, z = np.hypot(x[:, 0], x[:, 1]), x[:, 2]
        q, stress = shell.fields(y, np.hypot(s, z), np.arctan2(s, np.abs(z)))
        sign = np.sign(z)
        e, f = np.stack([x[:, 0] / s, x[:, 1] / s, 0 * s], 1), np.stack([-x[:, 1] / s, x[:, 0] / s, 0 * s], 1)
        k = np.array([0, 0, 1.0])
        two = np.einsum("p,pi,pj->pij", stress[:, 0], e, e) + np.einsum("p,pi,pj->pij", stress[:, 3], f, f)
        two = two + stress[:, 1][:, None, None] * np.outer(k, k) + (sign * stress[:, 2])[:, None, None] * (e[:, :, None] * k + k[:, None] * e[:, None])
        return (sign * q[:, 0])[:, None] * e + q[:, 1][:, None] * k, two
    turn, h = rng.uniform(0, 2 * math.pi, n), 1e-5
    x = np.stack([r * np.sin(t) * np.cos(turn), r * np.sin(t) * np.sin(turn), r * np.cos(t)], 1)
    dq, ds, size = 0, 0, 0
    for i in range(3):
        step = np.eye(3)[i] * h
        (q1, s1), (q0, s0) = cartesian(x + step), cartesian(x - step)
        dq, ds = dq + (q1 - q0)[:, i] / (2 * h), ds + (s1 - s0)[:, i] / (2 * h)
        size = size + np.abs((s1 - s0) / (2 * h)).max((1, 2)) + np.abs((q1 - q0) / (2 * h)).max(1)
    print(f"conservation: largest divergence {max(np.abs(dq).max(), np.abs(ds).max()) / size.max():.1e} of the largest slope")

    # 3. Random observers.
    q, stress = cartesian(x)
    rho, worst = least_density(*first), np.inf
    whole = np.zeros((n, 4, 4))
    whole[:, 0, 0], whole[:, 1:, 1:], whole[:, 0, 1:], whole[:, 1:, 0] = rho, stress, -q, -q
    trace = -rho + np.trace(stress, axis1=1, axis2=2)
    for _ in range(40):
        d = rng.normal(size=(2, 250, 3))
        d /= np.linalg.norm(d, axis=2, keepdims=True)
        speed = np.where(rng.random((2, 250, 1)) < 0.5, 1, rng.random((2, 250, 1)))
        k, m = (np.concatenate([np.ones((250, 1)), v * u], 1) for v, u in zip(speed, d))
        both = np.einsum("pij,oi,oj->po", whole, k, m)
        same = np.einsum("pij,oi,oj->po", whole, k, k)
        strong = same + 0.5 * trace[:, None] * (1 - speed[0][:, 0] ** 2)
        worst = min(worst, *((v / rho[:, None]).min() for v in (both, same, strong)))
    print(f"smallest value for 10,000 pairs of observers at {n} points: {worst:.1e} of the local density")

    # 4. Mass and shift with evenly spread points.
    a, b = 1600, 300
    u = (np.arange(a) + 0.5) / a * math.pi - math.pi / 2
    rr, tt = 15 + 5 * np.sin(u), (np.arange(b) + 0.5) / b * math.pi / 2
    weight = np.outer(5 * np.cos(u) * math.pi / a * rr ** 2, np.sin(tt) * math.pi / 2 / b) * 4 * math.pi
    bound = load("bound.json.gz")
    p, corners = mesh(bound["radial"], bound["sectors"])
    phi, move, mu = np.array(bound["phi"]), np.array(bound["u"]), bound["mu"]
    affine = np.linalg.inv(np.concatenate([p[corners], np.ones(corners.shape + (1,))], 2))
    dphi, du = np.einsum("kij,kj->ki", affine, phi[corners])[:, :2], np.einsum("kij,kjb->kib", affine, move[corners])
    radii = np.hypot(*p[::bound["sectors"] + 1].T)

    def find(s, z):
        """Triangle that contains each point."""
        rad, ang = np.hypot(s, z), np.arctan2(s, z)
        i0, j0 = np.searchsorted(radii, rad) - 1, np.minimum((ang / (math.pi / 2) * bound["sectors"]).astype(int), bound["sectors"] - 1)
        best, where = np.full(len(s), -np.inf), np.zeros(len(s), int)
        for i in (i0, i0 + 1):
            i = np.clip(i, 0, bound["radial"] - 1)
            for half in (0, 1):
                k = i * bound["sectors"] + j0 + half * len(corners) // 2
                inside = np.einsum("pi,pij->pj", np.stack([s, z, np.ones(len(s))], 1), affine[k]).min(1)
                where, best = np.where(inside > best, k, where), np.maximum(best, inside)
        return where, best
    total = shift = nothing = 0.0
    for i in np.array_split(np.arange(a), 160):
        r1, t1 = (g.ravel() for g in np.meshgrid(rr[i], tt, indexing="ij"))
        w, s, z = weight[i].ravel(), r1 * np.sin(t1), r1 * np.cos(t1)
        q, stress = shell.fields(y, r1, t1)
        total += (w * least_density(q, stress)).sum()
        shift += (6 * w * q[:, 1] / r1).sum()
        k, _ = find(s, z)
        g = du[k]
        nothing += (w * ((q * dphi[k]).sum(1) + stress[:, 0] * g[:, 0, 0] + stress[:, 1] * g[:, 1, 1] + stress[:, 2] * (g[:, 0, 1] + g[:, 1, 0])
                         + stress[:, 3] * (move[corners[k]] * (np.einsum("pi,pij->pj", np.stack([s, z, np.ones(len(s))], 1), affine[k]))[:, :, None]).sum(1)[:, 0] / s)).sum()
    print(f"mass {total / shift * BETA:.5f} m. Work of the shell on the test functions {nothing / total:.1e} of the mass, zero if it is conserved up to its faces")

    # 5. The bound at random places, for light in random directions.
    r, t = rng.uniform(INNER, OUTER, 20000), np.arccos(rng.random(20000))
    s, z = r * np.sin(t), r * np.cos(t)
    k, inside = find(s, z)
    share = np.einsum("pi,pij->pj", np.stack([s, z, np.ones(len(s))], 1), affine[k])
    us, g = (share * move[corners[k], 0]).sum(1), du[k]
    lowest = np.inf
    for _ in range(300):
        d = rng.normal(size=(len(s), 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        pull = 6 * mu * d[:, 1] / r + (d[:, :2] * dphi[k]).sum(1)
        work = d[:, 0] ** 2 * g[:, 0, 0] + d[:, 1] ** 2 * g[:, 1, 1] + d[:, 0] * d[:, 1] * (g[:, 0, 1] + g[:, 1, 0]) + d[:, 2] ** 2 * us / s
        lowest = min(lowest, (1 - pull - work).min())
    print(f"bound: every place found in a triangle: {bool((inside > -1e-9).all())}. Smallest value for beams of light: {lowest:.1e}, never negative if it holds")


if __name__ == "__main__":
    main()
