"""Lightest warp shell with Einstein's equations in full. See WARP_SHELL_FULL.md.

python -m benchmarks.warpshell_full free OUT  [radial angular shift start]   the free shape, about 15 minutes
python -m benchmarks.warpshell_full rival OUT [radial angular shift start]   the best shell with a spherical metric, about 3 minutes

With start, a stored shell, it only repairs the places where the conditions fail.

Needs NumPy, SciPy, clarabel and jax. The stored shells are checked by warpshell_full_check.py, which needs only NumPy and SciPy.
G = c = 1 and lengths are in metres. r is the radius and a the angle to the direction of motion.
"""
import gzip
import json
import math
import sys

import clarabel
import jax
import jax.numpy as jnp
import numpy as np
import scipy.sparse as sp
from numpy.polynomial import legendre, polynomial
from scipy.sparse.linalg import splu

from benchmarks.warpshell import ROOT, Shell, least_density, worst_pair

jax.config.update("jax_enable_x64", True)
INNER, OUTER = 10.0, 20.0
MATTER, METRIC = 1e4, 1e-2  # sizes used to scale the unknowns
JETS = ((0, 0), (1, 0), (0, 1), (2, 0), (1, 1), (0, 2))
ORDERS = np.arange(0, 17, 2)


# ------------------------------------------------------------------ Einstein's equations

def metric(f, r, a):
    """ds2 = -N2 (dt + w dr)2 + X dr2 + 2 E sin r dr da + r2 (A + sin2 D) da2 + r2 sin2 A df2"""
    n, x, aa, d, e, w = f
    s = jnp.sin(a)
    return jnp.array([[-n * n, -n * n * w, 0, 0], [-n * n * w, x - n * n * w * w, e * s * r, 0],
                      [0, e * s * r, r * r * (aa + s * s * d), 0], [0, 0, 0, r * r * s * s * aa]])


def matter(jet, r, a):
    """Density, momentum (2) and stress (11, 22, 12, 33) for an observer at rest, from the exact Einstein tensor.

    jet has, for each field, its value and its derivatives r, a, rr, ra, aa.
    """
    def g_at(x):
        d, e = x
        return metric(jet @ jnp.array([1, d, e, d * d / 2, d * e, e * e / 2]), r + d, a + e)
    zero = jnp.zeros(2)
    g, inverse = g_at(zero), jnp.linalg.inv(g_at(zero))
    d1 = jnp.zeros((4, 4, 4)).at[:, :, 1:3].set(jax.jacfwd(g_at)(zero))
    d2 = jnp.zeros((4, 4, 4, 4)).at[:, :, 1:3, 1:3].set(jax.jacfwd(jax.jacfwd(g_at))(zero))
    c = (d1 + jnp.einsum("acb->abc", d1) - jnp.einsum("bca->abc", d1)) / 2
    riemann = (jnp.einsum("adbc->abcd", d2) + jnp.einsum("bcad->abcd", d2) - jnp.einsum("acbd->abcd", d2) - jnp.einsum("bdac->abcd", d2)) / 2
    riemann += jnp.einsum("ef,ebc,fad->abcd", inverse, c, c) - jnp.einsum("ef,ebd,fac->abcd", inverse, c, c)
    ricci = jnp.einsum("ac,abcd->bd", inverse, riemann)
    einstein = ricci - g * jnp.sum(inverse * ricci) / 2
    n, x, aa, d, e, w = jet[:, 0]
    s = jnp.sin(a)
    p = jnp.sqrt(x)
    q = e * s * r / p
    frame = jnp.linalg.inv(jnp.array([[n, n * w, 0, 0], [0, p, q, 0], [0, 0, jnp.sqrt(r * r * (aa + s * s * d) - q * q), 0], [0, 0, 0, r * s * jnp.sqrt(aa)]]))
    t = frame.T @ einstein @ frame / (8 * jnp.pi)
    return jnp.array([t[0, 0], -t[0, 1], -t[0, 2], t[1, 1], t[2, 2], t[1, 2], t[3, 3]])


all_matter = jax.jit(jax.vmap(matter))
matter_and_slope = jax.jit(jax.vmap(lambda j, r, a: (matter(j, r, a), jax.jacfwd(matter)(j, r, a))))


# ------------------------------------------------------------------ exact vacuum outside. p = lapse of the cabin, offset, moments

def _weyl_tables():
    top = ORDERS[-1]
    p = [legendre.leg2poly(np.eye(top + 2)[i]) for i in range(top + 2)]
    k = np.zeros((len(ORDERS), len(ORDERS), 2 * top + 3))
    for i, m in enumerate(ORDERS):
        for j, n in enumerate(ORDERS):
            c = polynomial.polydiv(polynomial.polysub(polynomial.polymul(p[m], p[n]), polynomial.polymul(p[m + 1], p[n + 1])), [1, 0, -1])[0]
            k[i, j, :len(c)] = c * (m + 1) * (n + 1) / (m + n + 2)
    return jnp.array([np.pad(p[m], (0, top + 1 - len(p[m]))) for m in ORDERS]), jnp.array(k)


LEGENDRE, PRODUCT = _weyl_tables()


def weyl(p, r, a):
    """The general static vacuum with this symmetry, in Weyl's coordinates."""
    x, c = r - p[1], jnp.cos(a)
    y = p[2:] * (OUTER / x) ** ORDERS / x
    u = -y @ (LEGENDRE @ c ** jnp.arange(LEGENDRE.shape[1]))
    k = -jnp.einsum("i,j,ijk,k", y, y, PRODUCT, c ** jnp.arange(PRODUCT.shape[2]))  # over sin2
    z = 2 * k * jnp.sin(a) ** 2
    small = jnp.abs(z) < 1e-5
    ratio = jnp.where(small, 1 + z / 2 + z * z / 6, jnp.expm1(z) / jnp.where(small, 1.0, z))
    scale = jnp.exp(-2 * u)
    return jnp.array([jnp.exp(u), scale * jnp.exp(z), scale * (x / r) ** 2, scale * (x / r) ** 2 * 2 * k * ratio, 0.0, 0.0])


def schwarzschild(p, r, a):
    x = r - p[1]
    f = 1 + p[2] / 2 / x
    return jnp.array([(2 - f) / f, f ** 4, f ** 4 * (x / r) ** 2, 0.0, 0.0, 0.0])


class Full:
    """Metric = blend of the flat cabin and the vacuum outside + splines that vanish at both faces, with their slope except for w."""

    def __init__(self, radii, sectors, rival):
        self.radii, self.sectors, self.rival = np.asarray(radii), sectors, rival
        self.outside, self.count = (schwarzschild, 3) if rival else (weyl, 2 + len(ORDERS))
        self.knots = Shell(self.radii, sectors)
        rows, self.columns = len(self.radii) + 2, 1 if rival else sectors + 1
        sizes = [(rows - 4) * self.columns] * 5 + [(rows - 2) * self.columns]
        if rival:
            sizes[3] = sizes[4] = 0
        self.at = np.r_[0, np.cumsum(sizes)]
        self.size = self.at[-1] + self.count

        def blend(p, r, a):
            u = (r - INNER) / (OUTER - INNER)
            c = u ** 3 * (10 - 15 * u + 6 * u * u)
            return c * self.outside(p, r, a) + (1 - c) * jnp.array([p[0], 1.0, 1.0, 0.0, 0.0, 0.0])

        def jet(p, r, a):
            def f(x):
                return blend(p, x[0], x[1])
            x = jnp.array([r, a])
            d, h = jax.jacfwd(f)(x), jax.jacfwd(jax.jacfwd(f))(x)
            return jnp.stack([f(x), d[:, 0], d[:, 1], h[:, 0, 0], h[:, 0, 1], h[:, 1, 1]], 1)
        self.base = jax.jit(jax.vmap(jet, (None, 0, 0)))
        self.base_slope = jax.jit(jax.vmap(jax.jacfwd(jet), (None, 0, 0)))
        self.far = jax.jit(jax.vmap(self.outside, (None, 0, 0)))
        self.far_slope = jax.jit(jax.vmap(jax.jacfwd(self.outside), (None, 0, 0)))
        x, w = np.polynomial.legendre.leggauss(40)

        def area(p):
            a = (jnp.array(x) + 1) * math.pi / 4
            v, s = jax.vmap(lambda b: self.outside(p, OUTER, b))(a), jnp.sin(a)
            return jnp.sum(jnp.array(w) * math.pi / 4 * s * jnp.sqrt(v[:, 2] * (v[:, 2] + s * s * v[:, 3]))) - 1
        self.area, self.area_slope = area, jax.grad(area)

    def points(self):
        """Five radii and four angles in each cell, ends included, where the conditions are imposed."""
        def cells(k, x):
            return (np.diff(k)[:, None] / 2 * x + (k[1:] + k[:-1])[:, None] / 2).ravel()
        end = 1 - 1e-6
        a = cells(np.linspace(0, math.pi / 2, (3 if self.rival else self.sectors) + 1), np.array([-end, -1 / 3, 1 / 3, end]))
        r, a = np.meshgrid(cells(self.radii, np.array([-end, -0.5, 0, 0.5, end])), np.maximum(a, 2e-3), indexing="ij")
        return r.ravel(), a.ravel()

    def splines(self, r, a):
        """For each field and each derivative, the matrix from its coefficients to the points."""
        radial, even = [Shell._basis(self.knots.kr, r, i) for i in range(3)], []
        for i in range(3):
            if self.rival:
                even.append(np.full((len(a), 1), float(i == 0)))
                continue
            m = Shell._basis(self.knots.kt, a, i)
            m[:, 1] += m[:, 0]
            m[:, -2] += m[:, -1]
            even.append(m[:, 1:-1])
        c, s = np.cos(a)[:, None], np.sin(a)[:, None]
        odd = [even[0] * c, even[1] * c - even[0] * s, even[2] * c - 2 * even[1] * s - even[0] * c]
        out = []
        for f in range(6):
            zeros, angular = 1 if f == 5 else 2, odd if f >= 4 else even
            out.append(None if self.at[f] == self.at[f + 1] else [
                sp.csr_matrix(np.einsum("pi,pj->pij", radial[i][:, zeros:radial[i].shape[1] - zeros], angular[j]).reshape(len(r), -1)) for i, j in JETS])
        return out

    def jets(self, x, r, a, splines):
        out = np.array(self.base(jnp.array(x[-self.count:]), r, a))
        for f, part in enumerate(splines):
            for k in range(6 if part else 0):
                out[:, f, k] += part[k] @ x[self.at[f]:self.at[f + 1]]
        return out

    def linear(self, x, r, a, splines):
        """Matter at the points, and its slope with respect to every unknown."""
        t, d = (np.array(v) for v in matter_and_slope(self.jets(x, r, a, splines), r, a))
        e, rows = np.array(self.base_slope(jnp.array(x[-self.count:]), r, a)), []
        for c in range(7):
            parts = [sum(sp.diags(d[:, c, f, k]) @ part[k] for k in range(6)) for f, part in enumerate(splines) if part]
            rows.append(sp.hstack(parts + [sp.csr_matrix(np.einsum("pfk,pfke->pe", d[:, c], e))]))
        return t, sp.vstack(rows)

    def shift(self, x, top=9):
        """1.5 times the speed of the cabin when time satisfies the wave equation, and its slope with respect to every unknown.

        t + psi satisfies it when div(N (w dr + grad psi)) = 0. psi is a sum of odd Legendre polynomials with linear elements in r.
        """
        grid = np.r_[np.unique(np.r_[np.linspace(INNER, OUTER, 161), self.radii]), OUTER * np.geomspace(1, 300, 140)[1:]]
        (gx, gw), (tx, tw) = np.polynomial.legendre.leggauss(3), np.polynomial.legendre.leggauss(24)
        h, a, orders = np.diff(grid), (tx + 1) * math.pi / 4, np.arange(1, top + 1, 2)
        r = (h[:, None] / 2 * gx + (grid[1:] + grid[:-1])[:, None] / 2).ravel()
        weight = (np.outer(h / 2, gw).ravel()[:, None] * tw * math.pi / 4).ravel() * 4 * math.pi
        r, a = np.repeat(r, len(a)), np.tile(a, len(r))
        near, p, lapse = r < OUTER, jnp.array(x[-self.count:]), x[-self.count]
        parts, f = self.splines(r[near], a[near]), np.zeros((len(r), 6))
        f[near], f[~near] = self.jets(x, r[near], a[near], parts)[:, :, 0], np.array(self.far(p, r[~near], a[~near]))

        def tensor(f):  # N sqrt(h) times the inverse of the spatial metric
            n, xx, aa, d, e, _ = f.T
            s = np.sin(a)
            b, c = e * s * r, r * r * (aa + s * s * d)
            q = n * r * s * np.sqrt(aa / (xx * c - b * b))
            return q * c, -q * b, q * xx
        m, nl = tensor(f), len(orders)
        values = np.stack([legendre.legval(np.cos(a), np.eye(top + 1)[i]) for i in orders], 1)
        slopes = np.stack([-np.sin(a) * legendre.legval(np.cos(a), legendre.legder(np.eye(top + 1)[i])) for i in orders], 1)
        cell = np.repeat(np.arange(len(h)), 3 * len(tx))
        t = ((r - grid[cell]) / h[cell])[:, None]
        columns = np.concatenate([cell[:, None] * nl + np.arange(nl), (cell[:, None] + 1) * nl + np.arange(nl)], 1).ravel()
        rows, shape = np.repeat(np.arange(len(r)), 2 * nl), (len(r), len(grid) * nl)
        dr = sp.csr_matrix((np.concatenate([-values, values], 1).ravel() / np.repeat(h[cell], 2 * nl), (rows, columns)), shape)
        da = sp.csr_matrix((np.concatenate([slopes * (1 - t), slopes * t], 1).ravel(), (rows, columns)), shape)
        rr, ra, aa = (sp.diags(v * weight) for v in m)
        cabin = 4 * math.pi * INNER * orders / (2 * orders + 1)  # psi is harmonic in the flat cabin
        k = (dr.T @ rr @ dr + dr.T @ ra @ da + da.T @ ra @ dr + da.T @ aa @ da + sp.diags(np.r_[lapse * cabin, np.zeros(shape[1] - nl)])).tocsc()
        free = shape[1] - nl
        solver, psi, z = splu(k[:free, :free]), np.zeros(shape[1]), np.zeros(shape[1])
        psi[:free] = solver.solve(-(dr.T @ (rr @ f[:, 5]) + da.T @ (ra @ f[:, 5]))[:free])
        z[:free] = solver.solve(np.eye(1, free)[0])
        shift, scale = 1.5 * lapse * psi[0] / INNER, -1.5 * lapse / INNER * weight
        zr, za, pr, pa = dr @ z, da @ z, dr @ psi + f[:, 5], da @ psi
        slope, by_field = np.zeros(self.size), np.zeros((len(r), 6))
        by_field[:, 5] = scale * (m[0] * zr + m[1] * za)
        for i in range(5):
            step = 1e-6 * np.eye(6)[i]
            u = [(b - c) / 2e-6 for b, c in zip(tensor(f + step), tensor(f - step))]
            by_field[:, i] = scale * (u[0] * pr * zr + u[1] * (pr * za + pa * zr) + u[2] * pa * za)
        for i, part in enumerate(parts):
            if part:
                slope[self.at[i]:self.at[i + 1]] = part[0].T @ by_field[near, i]
        e = np.zeros((len(r), 6, self.count))
        e[near], e[~near] = np.array(self.base_slope(p, r[near], a[near]))[:, :, 0], np.array(self.far_slope(p, r[~near], a[~near]))
        slope[-self.count:] = np.einsum("pf,pfe->e", by_field, e)
        slope[-self.count] += shift / lapse - 1.5 * lapse / INNER * (cabin * psi[:nl] * z[:nl]).sum()
        return shift, slope


# ------------------------------------------------------------------ the search

def lack(shell, x, r, a):
    """Density missing for the four conditions, relative to the largest entry of the matter at each point. Negative where they hold."""
    t = np.concatenate([np.array(all_matter(shell.jets(x, u, v, shell.splines(u, v)), u, v)) for u, v in zip(np.array_split(r, 40), np.array_split(a, 40))])
    return (least_density(t[:, 1:3], t[:, 3:]) - t[:, 0]) / np.abs(t).max(1)


def sample(shell, x, rng, count=200000):
    """Random places, more of them near the ends of the cells and near the axis, and what is missing there."""
    k = rng.integers(0, len(shell.radii) - 1, count)
    r = shell.radii[k] + np.diff(shell.radii)[k] * rng.beta(0.5, 0.5, count)
    kind = rng.integers(0, 3, count)
    a = np.choose(kind, [np.arccos(rng.random(count)), rng.random(count) * math.pi / 2, 10 ** rng.uniform(-4, -1, count)])
    a = np.maximum(a, 1e-4)
    return r, a, lack(shell, x, r, a)


def repair(shell, shift, x, floor=2e-8, rounds=20, seed=0):
    """Add the little density that is missing between the points of the search, with least squares, until 200,000 random places pass twice."""
    (r, a), rng, clean = shell.points(), np.random.default_rng(seed), 0
    for turn in range(rounds):
        u, v, missing = sample(shell, x, rng)
        print(f"repair {turn}: mass {x[-shell.count + 2]:.5f}, shift {shell.shift(x)[0]:.6f}, it fails at {(missing > 0).sum()} places, lack of density {missing.max():+.1e}", flush=True)
        clean = 0 if (missing > 0).any() else clean + 1
        if clean == 2:
            return x
        near = np.argsort(-missing)[:1500]
        near = near[missing[near] > -1e-3]
        r, a = np.r_[r, u[near]], np.r_[a, v[near]]
        t, slope = shell.linear(x, r, a, shell.splines(r, a))
        value, value_slope = shell.shift(x)
        p, size_slope, size = jnp.array(x[-shell.count:]), np.zeros(shell.size), np.abs(t).max(1)
        size_slope[-shell.count:] = np.array(shell.area_slope(p))
        spare, wanted = t[:, 0] - least_density(t[:, 1:3], t[:, 3:]), np.zeros_like(t)
        wanted[:, 0] = 1.5 * np.maximum(floor + 3e-3 * size - spare, 0)
        weight = np.tile(1 / (0.3 * np.maximum(spare, 0) + 0.3 * floor + 1e-3 * size), 7)
        m = sp.vstack([sp.diags(weight) @ slope, sp.csr_matrix(1e7 * np.stack([value_slope, size_slope]))]).tocsr()
        square = (m.T @ m).toarray()
        square += 1e-10 * np.trace(square) / len(square) * np.eye(len(square))
        x = x + np.linalg.solve(square, m.T @ np.r_[wanted.T.ravel() * weight, (shift - value) * 1e7, -float(shell.area(p)) * 1e7])
    raise RuntimeError("the conditions do not hold everywhere yet")


def search(shell, shift, rounds=30, margin=4e-3, floor=4e-8, bend=1e-7, step=1e-4):
    """Solve a chain of convex problems. Each one uses the slope of Einstein's equations at the last metric, and starts from empty space.

    Every density must exceed the least one allowed by a relative margin and a floor. It stops when the conditions hold at all the points.
    """
    r, a = shell.points()
    splines, cuts, start = shell.splines(r, a), [], np.zeros(shell.size)
    start[-shell.count] = 1
    x, settings = start.copy(), clarabel.DefaultSettings()
    settings.verbose, settings.max_iter = False, 120
    for turn in range(rounds):
        x, short = _advance(shell, shift, x, start, r, a, splines, cuts, settings, 1 / (1 + margin), floor, bend * (10 if turn < 3 else 1), step)
        print(f"{turn}: mass {x[-shell.count + 2]:.5f}, shift {shell.shift(x)[0]:.6f}, largest lack of density {short:+.1e}", flush=True)
        if short <= 0:
            break
    return x


def _advance(shell, shift, x, start, r, a, splines, cuts, settings, least, floor, keep, step):
    """One convex problem. It adds to cuts the pairs of directions where dominant energy fails."""
    m, n = len(r), shell.size
    width = n + 8 * m
    names = {k: n + i * m for i, k in enumerate(("rho", "q1", "q2", "s1", "s2", "s12", "s3", "x"))}

    def row(**values):
        return sum(sp.csr_matrix((np.full(m, v), (np.arange(m), names[k] + np.arange(m))), (m, width)) for k, v in values.items())
    cone = sp.vstack([row(rho=least, x=-1), row(q1=-ROOT), row(s1=1, x=1), row(q2=-ROOT), row(s12=ROOT), row(s2=1, x=1)]).tocsr()
    cone = cone[np.arange(6 * m).reshape(6, m).T.ravel()]
    base = [row(s3=1, x=1), row(s1=1, s2=1, s3=1, rho=-least, x=2), row(x=1)]
    t, slope = shell.linear(x, r, a, splines)
    value, value_slope = shell.shift(x)
    p, size_slope = jnp.array(x[-shell.count:]), np.zeros(n)
    size_slope[-shell.count:] = np.array(shell.area_slope(p))
    equal = sp.vstack([sp.hstack([slope * (METRIC * MATTER), -sp.eye(7 * m), sp.csr_matrix((7 * m, m))]),
                       sp.csr_matrix(np.pad(np.stack([value_slope, size_slope]) * METRIC * 50, ((0, 0), (0, 8 * m))))])
    target = np.r_[-t.T.ravel() * MATTER, (shift - value) * 50, -float(shell.area(p)) * 50]
    rows = list(base)
    if cuts:  # dominant energy, only for the pairs of directions where it failed
        e, u, v = (np.concatenate(c) for c in zip(*cuts))
        entries = [np.full(len(e), least), -u[:, 0] - v[:, 0], -u[:, 1] - v[:, 1], u[:, 0] * v[:, 0], u[:, 1] * v[:, 1],
                   u[:, 0] * v[:, 1] + u[:, 1] * v[:, 0], u[:, 2] * v[:, 2]]
        rows.append(sp.csr_matrix((np.concatenate(entries), (np.tile(np.arange(len(e)), 7), np.concatenate([n + i * m + e for i in range(7)]))), (len(e), width)))
    positive = sp.vstack(rows)
    lower, corner = np.full(positive.shape[0], floor * MATTER), np.zeros(6 * m)  # the floor is taken from the density
    lower[:m] = lower[2 * m:3 * m] = 0
    corner[::6] = -floor * MATTER
    # a small preference for flat metrics (keep) and short steps fixes the coordinates
    cost, square = np.zeros(width), np.zeros(width)
    cost[:n], square[:n] = keep * (x - start) / METRIC, keep + step
    cost[n - shell.count + 2] += 1
    done = clarabel.DefaultSolver(sp.diags(square).tocsc(), cost, sp.vstack([equal, -positive, -cone]).tocsc(),
                                  np.r_[target, -lower, corner],
                                  [clarabel.ZeroConeT(len(target)), clarabel.NonnegativeConeT(positive.shape[0])] + [clarabel.PSDTriangleConeT(3)] * m, settings).solve()
    z = np.array(done.x)
    x = x + z[:n] * METRIC
    planned, exact = z[n:n + 7 * m].reshape(7, m).T, np.array(all_matter(shell.jets(x, r, a, splines), r, a))
    low, u, v = worst_pair(planned[:, 0] * least - floor, planned[:, 1:3], planned[:, 3:])
    bad = np.nonzero(low < -0.3 * (1 - least) * planned[:, 0] - 0.3 * floor)[0]
    cuts.append((bad, u[bad], v[bad]))
    # exact matter, without the margin and the floor
    short = ((least_density(exact[:, 1:3], exact[:, 3:]) - exact[:, 0]) / np.abs(exact).max(1)).max()
    return x, short


def grid(radial, power=2.5):
    u = np.linspace(-1, 1, radial + 1)
    return 15 + 5 * np.sign(u) * (1 - (1 - abs(u)) ** power)


def read(name):
    with gzip.open(name, "rt") as handle:
        d = json.load(handle)
    return np.concatenate([np.ravel(c) for c in d["coefficients"] if c] + [[d["lapse"], d["offset"]], d["moments"]])


def main():
    kind, out = sys.argv[1:3]
    rival = kind == "rival"
    radial, sectors = (int(v) for v in sys.argv[3:5]) if len(sys.argv) > 4 else ((60, 1) if rival else (20, 14))
    shell = Full(grid(radial), sectors, rival)
    shift = float(sys.argv[5]) if len(sys.argv) > 5 else 0.02
    x = read(sys.argv[6]) if len(sys.argv) > 6 else search(shell, shift)
    x = repair(shell, shift, x)
    tables = [x[shell.at[f]:shell.at[f + 1]].reshape(-1, shell.columns).tolist() if shell.at[f] < shell.at[f + 1] else None for f in range(6)]
    p = x[-shell.count:].tolist()
    data = {"outside": "schwarzschild" if rival else "weyl", "radii": shell.radii.tolist(), "sectors": sectors, "lapse": p[0], "offset": p[1],
            "moments": p[2:], "coefficients": tables}
    with gzip.GzipFile(out, "wb", mtime=0) as handle:
        handle.write(json.dumps(data, separators=(",", ":")).encode())


if __name__ == "__main__":
    main()
