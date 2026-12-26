"""Second program for WARP_SHELL_FULL.md. It shares no code with the search and needs only NumPy and SciPy.

python -m benchmarks.warpshell_full_check     about 3 minutes

It builds the metric in Cartesian coordinates (t, x, y, z), differentiates it numerically and forms the Einstein tensor from
Christoffel symbols. Then it checks every observer condition with random observers, the joints, the mass, the size and the shift.
"""
import gzip
import json
import math
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from numpy.polynomial import legendre
from scipy.interpolate import BSpline
from scipy.sparse.linalg import spsolve

DATA = Path(__file__).with_name("warpshell")
FLAT = np.diag([-1.0, 1, 1, 1])


class Metric:
    """Fields N, X, A, D, E and w of
    ds2 = -N2 (dt + w dr)2 + X dr2 + 2 E sin r dr da + r2 (A + sin2 D) da2 + r2 sin2 A df2, with a the angle to the motion."""

    def __init__(self, d):
        self.d, self.lapse, self.offset = d, d["lapse"], d["offset"]
        self.kr = np.r_[[10.0] * 3, d["radii"], [20.0] * 3]
        self.kt = np.r_[[0.0] * 3, np.linspace(0, math.pi / 2, d["sectors"] + 1), [math.pi / 2] * 3]
        self.tables = [np.array(v) if v else None for v in d["coefficients"]]

    def spline(self, k, r, a):
        c = self.tables[k]
        if c is None:
            return np.zeros_like(r)
        zeros = 1 if k == 5 else 2
        full = np.zeros((len(self.kr) - 4, c.shape[1]))
        full[zeros:len(full) - zeros] = c
        radial = BSpline(self.kr, full, 3)(r)
        if c.shape[1] > 1:  # mirror the ends, which makes the function even at both
            n = len(self.kt) - 4
            fold = np.zeros((n, n - 2))
            fold[1:-1] = np.eye(n - 2)
            fold[0, 0] = fold[-1, -1] = 1
            radial = np.einsum("pi,ip->p", radial, fold.T @ BSpline(self.kt, np.eye(n), 3)(np.minimum(a, math.pi - a)).T)
        else:
            radial = radial[:, 0]
        return radial * (np.cos(a) if k >= 4 else 1)

    def outside(self, r, a):
        x, s2, m = r - self.offset, np.sin(a) ** 2, self.d["moments"]
        if self.d["outside"] == "schwarzschild":
            f = 1 + m[0] / 2 / x
            return [(2 - f) / f, f ** 4, f ** 4 * (x / r) ** 2, 0 * r]
        c, u, k = np.cos(a), 0 * r, 0 * r
        orders = 2 * np.arange(len(m))
        p = [legendre.legval(c, np.eye(orders[-1] + 2)[i]) for i in range(orders[-1] + 2)]
        y = [v * (20 / x) ** i / x for i, v in zip(orders, m)]
        for i, yi in zip(orders, y):
            u -= yi * p[i]
            for j, yj in zip(orders, y):
                k -= yi * yj * (i + 1) * (j + 1) / (i + j + 2) * (p[i] * p[j] - p[i + 1] * p[j + 1])
        scale = (x / r) ** 2
        return [np.exp(u), np.exp(2 * k - 2 * u), np.exp(-2 * u) * scale, np.exp(-2 * u) * scale * np.expm1(2 * k) / np.maximum(s2, 1e-300)]

    def fields(self, r, a):
        out, inside = np.zeros((6, len(r))), [self.lapse, 1, 1, 0]
        u = np.clip((r - 10) / 10, 0, 1)
        blend = u ** 3 * (10 - 15 * u + 6 * u * u)
        shell, far = (r > 10) & (r < 20), self.outside(np.maximum(r, 10), a)
        for k in range(4):
            out[k] = blend * far[k] + (1 - blend) * inside[k]
        for k in range(6):
            out[k, shell] += self.spline(k, r[shell], a[shell])
        return out

    def __call__(self, p):
        x, y, z = p.T
        r, s = np.sqrt((p * p).sum(1)), np.hypot(x, y)
        n, xx, aa, dd, ee, w = self.fields(r, np.arctan2(s, z))
        er = p / r[:, None]
        da = np.stack([x * z, y * z, -s * s], 1) / (r ** 3)[:, None]  # sin(a) times the gradient of a
        time = np.c_[np.ones(len(r)), w[:, None] * er]
        # r2 da2 + r2 sin2 df2 = flat - dr2, so A multiplies that part
        space = (xx - aa)[:, None, None] * np.einsum("pi,pj->pij", er, er) + aa[:, None, None] * np.eye(3)
        space += (r ** 2 * dd)[:, None, None] * np.einsum("pi,pj->pij", da, da)
        mix = np.einsum("pi,pj->pij", er, da)
        space += (ee * r)[:, None, None] * (mix + mix.transpose(0, 2, 1))
        g = -(n * n)[:, None, None] * np.einsum("pi,pj->pij", time, time)
        g[:, 1:, 1:] += space
        return g


def christoffel(metric, p, h):
    dg = np.zeros((len(p), 4, 4, 4))
    for i in range(3):
        e = h[:, None] * np.eye(3)[i]
        dg[:, :, :, i + 1] = (8 * (metric(p + e) - metric(p - e)) - metric(p + 2 * e) + metric(p - 2 * e)) / (12 * h)[:, None, None]
    low = (dg + dg.transpose(0, 1, 3, 2) - dg.transpose(0, 3, 1, 2)) / 2
    return np.einsum("pae,pebc->pabc", np.linalg.inv(metric(p)), low)


def stress_energy(metric, p, h):
    """T with lower indices, from the Riemann tensor. Every step is a numerical difference."""
    c, dc = christoffel(metric, p, h), np.zeros((len(p), 4, 4, 4, 4))
    for i in range(3):
        e = h[:, None] * np.eye(3)[i]
        near, wide = (christoffel(metric, p + k * e, h) - christoffel(metric, p - k * e, h) for k in (1, 2))
        dc[..., i + 1] = (8 * near - wide) / (12 * h)[:, None, None, None]
    ricci = (np.einsum("pabca->pbc", dc) - np.einsum("pabac->pbc", dc) + np.einsum("paae,pebc->pbc", c, c) - np.einsum("pace,peba->pbc", c, c))
    g = metric(p)
    return (ricci - 0.5 * g * np.einsum("pab,pab->p", np.linalg.inv(g), ricci)[:, None, None]) / (8 * math.pi)


def frame(g, rng):
    """Vectors with inner products diag(-1, 1, 1, 1), turned at random."""
    e, v = np.linalg.eigh(g)
    v = v / np.sqrt(np.abs(e))[:, None, :]
    q, _ = np.linalg.qr(rng.normal(size=(len(g), 3, 3)))
    v[:, :, 1:] = v[:, :, 1:] @ q
    return v


def worst(t, g, rng, pairs):
    """Smallest value of each condition, relative to the energy density at the point, with random observers and light rays."""
    v = frame(g, rng)
    local = np.einsum("pai,pab,pbj->pij", v, t, v)
    size = np.abs(local).max((1, 2))
    trace = np.einsum("pii,ii->p", local, FLAT)
    low = {k: np.full(len(t), np.inf) for k in ("null", "weak", "strong", "dominant")}
    for _ in range(max(1, pairs // 500)):
        n, m = (x / np.linalg.norm(x, axis=2, keepdims=True) for x in rng.normal(size=(2, len(t), 500, 3)))
        speed = 1 - 10.0 ** rng.uniform(-6, 0, size=(len(t), 500, 1))
        light, other = (np.concatenate([np.ones_like(speed), x], 2) for x in (n, m))
        u = np.concatenate([np.ones_like(speed), speed * n], 2)
        norm = 1 - speed[..., 0] ** 2

        def pair(a, b):
            return np.einsum("pni,pij,pnj->pn", a, local, b) / size[:, None]
        for k, value in (("null", pair(light, light)), ("weak", pair(u, u)), ("strong", pair(u, u) + (norm / 2) * (trace / size)[:, None]), ("dominant", pair(light, other))):
            low[k] = np.minimum(low[k], value.min(1))
    # directions found by minimization, which random ones can miss
    for k in ("strong", "dominant"):
        a, b = (x / np.linalg.norm(x, axis=2, keepdims=True) for x in rng.normal(size=(2, len(t), 40, 3)))
        s = np.full((len(t), 40, 1), 0.5)
        form = local + (np.zeros_like(local) if k == "dominant" else -0.5 * trace[:, None, None] * FLAT)
        for step in range(60):
            if k == "dominant":  # for one ray fixed, the best other ray has a formula
                f = np.einsum("pij,pni->pnj", form, np.concatenate([np.ones_like(s), a], 2))
                b = -f[..., 1:] / np.linalg.norm(f[..., 1:], axis=2, keepdims=True)
                a, b = b, a
                value = f[..., 0] - np.linalg.norm(f[..., 1:], axis=2)
            else:
                y = s * a
                f = 2 * (np.einsum("pij,pnj->pni", form[:, 1:, 1:], y) + form[:, None, 0, 1:])
                y = y - 0.15 * f / size[:, None, None]
                s = np.minimum(np.linalg.norm(y, axis=2, keepdims=True), 1)
                a = y / np.maximum(np.linalg.norm(y, axis=2, keepdims=True), 1e-300)
                full = np.concatenate([np.ones_like(s), s * a], 2)
                value = np.einsum("pni,pij,pnj->pn", full, form, full)
        low[k] = np.minimum(low[k], (value / size[:, None]).min(1))
    return low, local[:, 0, 0]


def shift(metric, split=8, angular=64, far=6000.0):
    """1.5 times the speed of the cabin when time satisfies the wave equation. Finite volumes on a grid of radius and angle."""
    knots = np.array(metric.d["radii"])
    shell = (knots[:-1, None] + np.diff(knots)[:, None] * np.arange(split) / split).ravel()  # it follows the thin layers at the faces
    grid = np.r_[10 - 10 * np.linspace(1, 0, 10 * split) ** 2, shell[1:], 20 * np.geomspace(1, far / 20, 30 * split)]
    a = np.linspace(0, math.pi / 2, angular + 1)
    r, t = (grid[1:] + grid[:-1]) / 2, (a[1:] + a[:-1]) / 2
    nr, nt = len(r), len(t)

    def flux(rr, tt):  # N sqrt(h) times the inverse of the spatial metric, and w
        shape = rr.shape
        n, x, aa, d, e, w = metric.fields(rr.ravel(), tt.ravel())
        s, q = np.sin(tt.ravel()), rr.ravel()
        b, c = e * s * q, q * q * (aa + s * s * d)
        f = n * q * s * np.sqrt(aa / (x * c - b * b))
        return [v.reshape(shape) for v in (f * c, -f * b, f * x, w)]
    index = np.arange(nr * nt).reshape(nr, nt)
    m, rhs = sp.lil_matrix((nr * nt, nr * nt)), np.zeros(nr * nt)
    rows, cols, vals = [], [], []

    def add(i, j, v):
        rows.append(np.broadcast_to(i, np.shape(v)).ravel()), cols.append(np.broadcast_to(j, np.shape(v)).ravel()), vals.append(np.ravel(v))
    ha = a[1] - a[0]
    # radial faces
    rf, tf = np.meshgrid(grid[1:-1], t, indexing="ij")
    rr, rt, _, w = flux(rf, tf)
    gap = (r[1:] - r[:-1])[:, None]
    left, right = index[:-1], index[1:]
    up, down = np.minimum(np.arange(nt) + 1, nt - 1), np.maximum(np.arange(nt) - 1, 0)

    def radial_flux(j, v):
        add(left, j, v * ha), add(right, j, -v * ha)
    radial_flux(right, rr / gap), radial_flux(left, -rr / gap)
    slope = np.where(np.arange(nt) == nt - 1, -1.0, 1.0)  # the solution is odd across the middle plane
    for k in (left, right):
        radial_flux(k[:, up], rt * slope / (4 * ha)), radial_flux(k[:, down], -rt / (4 * ha))
    np.add.at(rhs, left.ravel(), -(rr * w * ha).ravel()), np.add.at(rhs, right.ravel(), (rr * w * ha).ravel())
    # angular faces between cells, and the middle plane where the solution is zero
    rf, tf = np.meshgrid(r, a[1:-1], indexing="ij")
    _, rt, tt, w = flux(rf, tf)
    width = np.diff(grid)[:, None]
    left, right = index[:, :-1], index[:, 1:]

    def angular_flux(j, v):
        add(left, j, v * width), add(right, j, -v * width)
    angular_flux(right, tt / ha), angular_flux(left, -tt / ha)
    i = np.arange(1, nr - 1)
    span = (r[2:] - r[:-2])[:, None]
    for k in (left, right):
        v = rt[1:-1] / (2 * span) * width[1:-1]
        for j, sign in ((k[i + 1], 1), (k[i - 1], -1)):
            add(left[1:-1], j, sign * v), add(right[1:-1], j, -sign * v)
    np.add.at(rhs, left.ravel(), -(rt * w * width).ravel()), np.add.at(rhs, right.ravel(), (rt * w * width).ravel())
    _, _, tt, _ = flux(r[:, None], np.full((nr, 1), math.pi / 2))
    add(index[:, -1:], index[:, -1:], -tt * width / (ha / 2))
    rr, _, _, _ = flux(np.full((1, nt), grid[-1]), t[None])
    add(index[-1:], index[-1:], -rr / (grid[-1] - r[-1]) * ha)
    m = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), (nr * nt, nr * nt))
    psi = spsolve(m.tocsc(), rhs).reshape(nr, nt)
    k = np.nonzero((r > 0.5) & (r < 1))[0]  # near the centre, where only the uniform part remains
    return 1.5 * metric.lapse * np.mean(psi[k] / (r[k][:, None] * np.cos(t)))


def travel(metric):
    """Difference between light going through the cabin along the axis and coming back outside, beyond that of a round trip."""
    x, h = np.polynomial.legendre.leggauss(8)
    k = np.array(metric.d["radii"])
    r, h = (np.diff(k)[:, None] / 2 * x + (k[1:] + k[:-1])[:, None] / 2).ravel(), (np.diff(k)[:, None] / 2 * h).ravel()
    return -2 * (h * metric.fields(r, 0 * r)[5]).sum()


def examine(name, points=2500, pairs=4000, seed=5):
    with gzip.open(DATA / name, "rt") as handle:
        data = json.load(handle)
    metric, rng = Metric(data), np.random.default_rng(seed)
    knots = np.array(data["radii"])
    cell = rng.integers(0, len(knots) - 1, points)
    h = np.minimum(1.5e-4, np.diff(knots)[cell] / 30)
    r = knots[cell] + 4 * h + rng.random(points) * (np.diff(knots)[cell] - 8 * h)  # differences must not cross a joint
    a, f = np.arccos(rng.uniform(-1, 1, points)), rng.uniform(0, 2 * math.pi, points)
    step = math.pi / 2 / data["sectors"]
    a = np.clip(a, 0.01, math.pi - 0.01)
    joint = np.round(a / step) * step
    a = np.where(np.abs(a - joint) < 1e-4, joint + 1e-4, a)
    p = np.stack([r * np.sin(a) * np.cos(f), r * np.sin(a) * np.sin(f), r * np.cos(a)], 1)
    low = {k: [] for k in ("null", "weak", "strong", "dominant")}
    dense = []
    for k in np.array_split(np.arange(points), max(1, points // 250)):
        part = p[k]
        t = stress_energy(metric, part, h[k])
        values, rho = worst(t, metric(part), rng, pairs)
        dense.append(rho)
        for k in low:
            low[k].append(values[k])
    print(name)
    for k in low:
        v = np.concatenate(low[k])
        print(f"  {k:9s} smallest value {v.min():+.1e} of the local density, negative at {(v < 0).sum()} of {points} points")
    scale = np.median(np.concatenate(dense))
    out = rng.normal(size=(60, 3))
    out *= (rng.uniform(20.01, 60, 60) / np.linalg.norm(out, axis=1))[:, None]
    # Wider steps are possible outside, where the metric is smooth
    print(f"  outside: largest stress-energy {np.abs(stress_energy(metric, out, np.full(60, 4e-3))).max() / scale:.1e} of the typical density in the shell")
    a = np.linspace(0.02, 1.5, 40)
    jumps = []
    for face in (10.0, 20.0):
        e = 1e-6
        v = [metric.fields(np.full(40, face + k * e), a)[:5] for k in (-2, -1, 1, 2)]
        jumps.append([np.abs(2 * v[2] - v[3] - 2 * v[1] + v[0]).max(), np.abs((v[3] - v[2]) - (v[1] - v[0])).max() / e])
    print(f"  joints: largest jump {np.max(jumps, 0)[0]:.0e} in the metric and {np.max(jumps, 0)[1]:.0e} in its slope")
    big = 1e5
    x, wt = np.polynomial.legendre.leggauss(20)
    a = np.arccos(x)
    n = [metric.fields(np.full(20, big * k), a)[0] for k in (0.999, 1.001)]
    mass = (wt * (n[1] - n[0])).sum() / (0.002 * big) * big ** 2 / 2
    a, wt = (x + 1) * math.pi / 4, wt * math.pi / 4
    _, _, aa, d, _, _ = metric.fields(np.full(20, 20.0), a)
    size = 20 * math.sqrt((wt * np.sin(a) * np.sqrt(aa * (aa + np.sin(a) ** 2 * d))).sum())
    beta = [shift(metric, *k) for k in ((4, 32), (8, 64))]
    beta = beta[1] + (beta[1] - beta[0]) / 3
    print(f"  mass {mass:.5f} m, outer radius by area {size:.5f} m, shift {beta:.6f}, light gains {-travel(metric):.5f} m")
    return mass / beta, mass / travel(metric)


def main():
    free, rival = examine("full.json.gz"), examine("full_rival.json.gz")
    print(f"for the same shift the free shape needs {1 - free[0] / rival[0]:.1%} less mass, and for the same gain in travel time {1 - free[1] / rival[1]:.1%} less")


if __name__ == "__main__":
    main()
