"""Lightest warp shell to leading order in gravity. See WARP_SHELL.md.

python -m benchmarks.warpshell check          mass of the stored shell, bound for every shape and spherical rival, about 20 seconds
python -m benchmarks.warpshell prove          the same bound with exact fractions, about 1 minute
python -m benchmarks.warpshell design OUT     search for the shell again, about 6 minutes, needs clarabel
python -m benchmarks.warpshell bound OUT      search for the bound again, about 1 minute, needs clarabel

Needs NumPy and SciPy. G = c = 1 and lengths are in metres. s is the distance to the axis and z runs along the motion.
"""
import gzip
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from scipy.interpolate import BSpline
from scipy.optimize import linprog

DATA = Path(__file__).with_name("warpshell")
INNER, OUTER, BETA = 10.0, 20.0, 0.02
KG_PER_METRE, JUPITER = 1.346643e27, 1.89813e27
ROOT = math.sqrt(2)


# ------------------------------------------------------------------ the shell: fields that are conserved by construction

class Shell:
    """Three smooth functions a, b, c of (r, angle) give momentum and stress:

    q = curl(s^2 a) / (2 pi s),  S_zz = d(s^2 b)/ds / s,  S_sz = -s db/dz,  S_ss = c,  S_ff = d(s c)/ds - s^2 d2b/dz2.
    They satisfy div q = 0 and div S = 0 exactly. At the two faces a = c = 0 and b has a double zero, so no force acts there.
    """

    def __init__(self, radii, sectors):
        self.radii, self.sectors = np.asarray(radii), sectors
        self.kr = np.r_[[INNER] * 3, self.radii, [OUTER] * 3]
        self.kt = np.r_[[0] * 3, np.linspace(0, math.pi / 2, sectors + 1), [math.pi / 2] * 3]

    @staticmethod
    def _basis(knots, x, derivative):
        n = len(knots) - 4
        return np.stack([BSpline(knots, np.eye(n)[i], 3)(x, derivative) for i in range(n)], 1)

    def operators(self, r, t):
        """Matrices from the coefficients to q_s, q_z, S_ss, S_zz, S_sz, S_ff at the points."""
        radial = [self._basis(self.kr, r, i) for i in range(3)]
        angular = []
        for i in range(3):  # even around the axis and the middle plane
            m = self._basis(self.kt, t, i)
            m[:, 1] += m[:, 0]
            m[:, -2] += m[:, -1]
            angular.append(m[:, 1:-1])

        def product(i, j):
            return np.einsum("pi,pj->pij", radial[i], angular[j])
        f, fr, ft, frr, frt, ftt = (product(*k) for k in ((0, 0), (1, 0), (0, 1), (2, 0), (1, 1), (0, 2)))
        sin, cos, rad = np.sin(t)[:, None, None], np.cos(t)[:, None, None], r[:, None, None]
        fs, fz = sin * fr + cos / rad * ft, cos * fr - sin / rad * ft
        fzz = cos ** 2 * frr - 2 * sin * cos / rad * frt + (sin / rad) ** 2 * ftt + sin ** 2 / rad * fr + 2 * sin * cos / rad ** 2 * ft

        def inside(m, zeros):
            return m[:, zeros:m.shape[1] - zeros].reshape(len(r), -1)
        s = (r * np.sin(t))[:, None]
        a, b, c = inside(f, 1), inside(f, 2), inside(f, 1)
        parts = [(-s * inside(fz, 1) / (2 * math.pi), None, None), ((2 * a + s * inside(fs, 1)) / (2 * math.pi), None, None), (None, None, c),
                 (None, 2 * b + s * inside(fs, 2), None), (None, -s * inside(fz, 2), None), (None, -s ** 2 * inside(fzz, 2), c + s * inside(fs, 1))]
        sizes = [a.shape[1], b.shape[1], c.shape[1]]
        return [sp.csr_matrix(np.hstack([np.zeros((len(r), n)) if p is None else p for p, n in zip(row, sizes)])) for row in parts]

    def fields(self, y, r, t):
        qs, qz, *stress = (o @ y for o in self.operators(r, t))
        return np.stack([qs, qz], 1), np.stack(stress, 1)

    def points(self, order):
        x, w = np.polynomial.legendre.leggauss(order)

        def cells(k):
            half = np.diff(k)[:, None] / 2
            return (half * x + (k[1:] + k[:-1])[:, None] / 2).ravel(), (half * w).ravel()
        (r, wr), (t, wt) = cells(self.radii), cells(np.linspace(0, math.pi / 2, self.sectors + 1))
        rr, tt = np.meshgrid(r, t, indexing="ij")
        return rr.ravel(), tt.ravel(), (4 * math.pi * np.outer(wr * r * r, wt * np.sin(t))).ravel()  # both halves


def tensor(stress):
    ss, zz, sz, ff = stress.T
    m = np.zeros((len(ss), 3, 3))
    m[:, 0, 0], m[:, 1, 1], m[:, 2, 2] = ss, zz, ff
    m[:, 0, 1] = m[:, 1, 0] = sz
    return m


def worst_pair(rho, q, stress, steps=14):
    """Smallest rho - q.(n + m) + n S m over unit vectors n and m, and the vectors. It is negative where dominant energy fails."""
    m, q3, rng = tensor(stress), np.c_[q, 0 * rho], np.random.default_rng(0)
    a, b = np.meshgrid(np.linspace(0, math.pi, 17), np.linspace(0, math.pi, 17), indexing="ij")
    start = np.stack([np.sin(a) * np.cos(b), np.cos(a), np.sin(a) * np.sin(b)], -1).reshape(-1, 3)
    every = np.arange(len(rho))

    def value(n):
        return rho[:, None] - np.einsum("ei,eni->en", q3, n) - np.linalg.norm(q3[:, None] - np.einsum("eij,enj->eni", m, n), axis=2)
    n = np.broadcast_to(start, (len(rho),) + start.shape)
    v = value(n)
    k = v.argmin(1)
    best, n, width = v[every, k], n[every, k], 0.2
    for _ in range(steps):
        trial = n[:, None] + width * rng.normal(size=(len(rho), 24, 3))
        trial /= np.linalg.norm(trial, axis=2, keepdims=True)
        v = value(trial)
        k = v.argmin(1)
        better = v[every, k] < best
        n, best, width = np.where(better[:, None], trial[every, k], n), np.minimum(best, v[every, k]), 0.7 * width
    other = q3 - np.einsum("eij,ej->ei", m, n)
    return best, n, other / np.maximum(np.linalg.norm(other, axis=1, keepdims=True), 1e-300)


def least_density(q, stress):
    """Smallest energy density that satisfies the null, weak, strong and dominant conditions for this momentum and stress."""
    dominant = -worst_pair(np.zeros(len(q)), q, stress)[0]  # it includes null and weak
    e, v = np.linalg.eigh(tensor(stress))
    square = np.einsum("eji,ej->ei", v, np.c_[q, np.zeros(len(q))]) ** 2
    size, low, trace = np.sqrt(square.sum(1)) + np.abs(e).max(1) + 1e-300, np.maximum(-e[:, 0], 0), e.sum(1)

    def needed(x):  # by the S-lemma, for a multiplier x
        return x + (square / np.maximum(e + x[:, None], 1e-300)).sum(1)

    def root(rising):
        a, b = low.copy(), low + 4 * size
        for _ in range(70):
            c = (a + b) / 2
            up = rising(c) > 0
            a, b = np.where(up, a, c), np.where(up, c, b)
        return b
    x = np.maximum(root(lambda x: 1 - (square / np.maximum(e + x[:, None], 1e-150) ** 2).sum(1)), root(lambda x: 2 * x + trace - needed(x)))
    return np.maximum(dominant, needed(x))


def mass(shell, y, order):
    """Mass for the wanted shift. The density is the least one allowed at each point, so only the integral is approximate."""
    r, t, w = shell.points(order)
    total = shift = 0.0
    for k in np.array_split(np.arange(len(r)), max(1, len(r) // 1500)):
        q, stress = shell.fields(y, r[k], t[k])
        total += (w[k] * least_density(q, stress)).sum()
        shift += (6 * w[k] / r[k] * q[:, 1]).sum()
    return total / shift * BETA


def _cone(n, matrices):
    import clarabel
    return [clarabel.PSDTriangleConeT(3)] * n, sp.vstack(matrices).tocsr()[np.arange(6 * n).reshape(6, n).T.ravel()]


def _solve(cost, equal, positive, offset, cone, matrix, matrix_offset, value):
    import clarabel
    settings = clarabel.DefaultSettings()
    settings.verbose = False
    n = len(cost)
    return clarabel.DefaultSolver(sp.csc_matrix((n, n)), cost, sp.vstack([equal, -positive, -matrix]).tocsc(),
                                  np.concatenate([value, offset, matrix_offset]),
                                  [clarabel.ZeroConeT(equal.shape[0]), clarabel.NonnegativeConeT(positive.shape[0])] + cone, settings).solve()


def design(radial=30, sectors=24, order=3, power=2.5, rounds=12):
    x = np.linspace(-1, 1, radial + 1)
    shell = Shell(15 + 5 * np.sign(x) * (1 - (1 - abs(x)) ** power), sectors)
    r, t, w = shell.points(order)
    qs, qz, ss, zz, sz, ff = ops = shell.operators(r, t)
    m, n = len(r), qs.shape[1]
    one, none, empty = sp.eye(m, format="csr"), sp.csr_matrix((m, m)), sp.csr_matrix((m, n))

    def row(a, rho=none, x=none):
        return sp.hstack([a, rho, x]).tocsr()
    cone, matrix = _cone(m, [row(empty, one, -one), row(-ROOT * qs), row(ss, none, one), row(-ROOT * qz), row(ROOT * sz), row(zz, none, one)])
    base = [row(ff, none, one), row(ss + zz + ff, -one, 2 * one), row(empty, none, one)]
    equal = sp.hstack([sp.csr_matrix(6 * (w / r) @ qz), sp.csr_matrix((1, 2 * m))])
    cost, cuts = np.r_[np.zeros(n), w, np.zeros(m)], []
    for _ in range(rounds):
        rows = list(base)
        if cuts:  # dominant energy, added only for the pairs of directions where it fails
            e, a, b = (np.concatenate(c) for c in zip(*cuts))
            pairs = [(qs, -a[:, 0] - b[:, 0]), (qz, -a[:, 1] - b[:, 1]), (ss, a[:, 0] * b[:, 0]), (zz, a[:, 1] * b[:, 1]),
                     (sz, a[:, 0] * b[:, 1] + a[:, 1] * b[:, 0]), (ff, a[:, 2] * b[:, 2])]
            rows.append(sp.hstack([sum(sp.diags(v) @ o[e] for o, v in pairs), one[e], none[e]]))
        positive = sp.vstack(rows)
        done = _solve(cost, equal, positive, np.zeros(positive.shape[0]), cone, matrix, np.zeros(6 * m), [1.0])
        y, rho = np.array(done.x)[:n], np.array(done.x)[n:n + m]
        value, a, b = worst_pair(rho, *(np.stack([o @ y for o in part], 1) for part in (ops[:2], ops[2:])))
        missing = -(w * np.minimum(value, 0)).sum() / done.obj_val
        print(f"{done.status}: mass {done.obj_val * BETA:.5f}, still missing {missing:.2%}", flush=True)
        if missing < 2e-3:
            break
        bad = np.nonzero(value * w < -1e-6 * done.obj_val)[0]
        cuts.append((bad, a[bad], b[bad]))
    return {"radii": shell.radii.tolist(), "sectors": sectors, "coefficients": [float(f"{v:.9g}") for v in y / np.abs(y).max()]}


# ------------------------------------------------------------------ a bound for every shape

def mesh(radial, sectors):
    """Triangles that cover a quarter of the section of the shell."""
    r = 15 + 5 * np.sin(np.pi / 2 * np.linspace(-1, 1, radial + 1))
    r[-1] = OUTER / math.cos(math.pi / 4 / sectors)  # so that straight sides still cover the outer edge
    t = np.linspace(0, math.pi / 2, sectors + 1)
    p = np.stack([np.outer(r, np.sin(t)).ravel(), np.outer(r, np.cos(t)).ravel()], 1)
    p[np.abs(p) < 1e-12] = 0
    i, j = (g.ravel() for g in np.meshgrid(np.arange(radial), np.arange(sectors), indexing="ij"))
    a = i * (sectors + 1) + j
    b, c, d = a + sectors + 1, a + sectors + 2, a + 1
    odd = ((i + j) % 2 == 1)[:, None]
    return p, np.concatenate([np.where(odd, np.stack([a, b, c], 1), np.stack([a, b, d], 1)), np.where(odd, np.stack([a, c, d], 1), np.stack([b, c, d], 1))])


class Triangles:
    def __init__(self, points, corners):
        self.p, self.t = p, t = points, corners
        x = p[t]
        d1, d2 = x[:, 1] - x[:, 0], x[:, 2] - x[:, 0]
        det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
        g1, g2 = np.stack([d2[:, 1], -d2[:, 0]], 1) / det[:, None], np.stack([-d1[:, 1], d1[:, 0]], 1) / det[:, None]
        self.slope = np.stack([-g1 - g2, g1, g2], 1)
        s = p[t, 0]
        self.on_axis = (s == 0).sum(1)
        side = np.max([np.hypot(*(x[:, i] - x[:, j]).T) for i, j in ((0, 1), (1, 2), (0, 2))], 0)
        near, free = np.where(s > 0, s, np.inf).min(1), self.on_axis == 0
        # Error of straight interpolation of 1/r, and of u_s/s, inside each triangle.
        self.radius_error = side ** 2 / 4 / np.hypot(*np.moveaxis(x, 2, 0)).min(1).min() ** 3 * 1.001
        self.c1, self.c2 = np.where(free, side ** 2 / 4 / near ** 3, 0), np.where(free, side ** 2 / 4 / near ** 2, 0)
        self.c3 = np.where(self.on_axis == 1, s.max(1) / near - 1, 0)
        # At a corner on the axis u_s/s depends on the direction, so both directions are used.
        self.cases = np.array([(k, v, o) for k, c in enumerate(t) for v in c for o in ([v] if p[v, 0] > 0 else [i for i in c if p[i, 0] > 0])])

    def pinned(self):
        p, n = self.p, len(self.p)
        middle, axis = np.nonzero(p[:, 1] == 0)[0], np.nonzero(p[:, 0] == 0)[0]
        return np.concatenate([middle, n + axis, 2 * n + middle])


def search_bound(radial=60, sectors=110, pull=1e-4):
    p, t = mesh(radial, sectors)
    g = Triangles(p, t)
    (tri, v, o), n, m, k = g.cases.T, len(p), len(t), len(g.cases)
    size, e, r = 3 * n + k + 1 + m, np.arange(k), np.hypot(*p[g.cases[:, 1]].T)

    def pick(columns, values=1.0):
        return sp.csr_matrix((np.broadcast_to(values, k), (e, columns)), (k, size))

    def grad(first, axis):
        return sp.csr_matrix((g.slope[tri][:, :, axis].ravel(), (np.repeat(e, 3), (first + t[tri]).ravel())), (k, size))
    mu, kappa, extra = pick(np.full(k, 3 * n + k)), pick(3 * n + e), pick(3 * n + k + 1 + tri)
    ws, wz = grad(0, 0), grad(0, 1) + sp.diags(6 / r) @ mu
    ss, zz, sz, ff = -grad(n, 0), -grad(2 * n, 1), -0.5 * (grad(n, 1) + grad(2 * n, 0)), pick(n + o, -1 / p[o, 0])
    cone, matrix = _cone(k, [kappa, -ROOT / 2 * ws, ss - kappa, -ROOT / 2 * wz, ROOT * sz, zz - kappa])
    bend = sp.diags(g.c1[tri]) @ (pick(n + v) - sp.diags(p[v, 0]) @ grad(n, 0))
    lean = sp.diags(g.c2[tri]) @ grad(n, 1)
    one = np.nonzero(g.on_axis == 1)[0]
    ends = np.array([[i for i in t[c] if p[i, 0] > 0] for c in one])
    split = sp.csr_matrix(((g.c3[one][:, None] * [1, -1] / p[ends, 0]).ravel(), (np.repeat(np.arange(len(one)), 2), (n + ends).ravel())), (len(one), size))
    slack = sp.csr_matrix((np.ones(len(one)), (np.arange(len(one)), 3 * n + k + 1 + one)), (len(one), size))
    positive = sp.vstack([ff - extra - kappa, 2 * kappa - ss - zz - ff - extra, kappa, slack - split, slack + split]
                         + [extra - a * bend - b * lean for a in (1, -1) for b in (1, -1)])
    offset = np.zeros(positive.shape[0])
    offset[k:2 * k] = 1
    corner = np.zeros(6 * k)
    corner[::6] = 1
    zero = g.pinned()
    equal = sp.csr_matrix((np.ones(len(zero)), (np.arange(len(zero)), zero)), (len(zero), size))
    cost = np.zeros(size)
    cost[3 * n + k] = -1
    x = np.array(_solve(cost, equal, positive, offset, cone, matrix, corner, np.zeros(len(zero))).x)
    x[zero] = 0
    x *= 1 - pull  # move slightly inwards, so that rounding cannot matter
    u = x[n:3 * n].reshape(2, n).T - pull / 4 * p
    return {"radial": radial, "sectors": sectors, "mu": float(x[3 * n + k]), "phi": np.round(x[:n], 9).tolist(), "u": np.round(u, 9).tolist()}


def certified(bound):
    """Margin and lower bound for the mass. The bound holds when the margin is positive."""
    p, t = mesh(bound["radial"], bound["sectors"])
    g, phi, u, mu = Triangles(p, t), np.array(bound["phi"]), np.array(bound["u"]), bound["mu"]
    if np.any(np.concatenate([phi, u[:, 0], u[:, 1]])[g.pinned()]):
        raise ValueError("the symmetry conditions are not satisfied")
    tri, v, o = g.cases.T
    dphi, du = np.einsum("kia,ki->ka", g.slope, phi[t]), np.einsum("kia,kib->kba", g.slope, u[t])
    w = dphi[tri]
    w[:, 1] += 6 * mu / np.hypot(*p[v].T)
    e, ff = -(du + du.transpose(0, 2, 1))[tri] / 2, -u[o, 0] / p[o, 0]
    extra = g.c1 * np.abs(u[t, 0] - p[t, 0] * du[:, 0, 0][:, None]).max(1) + g.c2 * np.abs(du[:, 0, 1])
    for c in np.nonzero(g.on_axis == 1)[0]:
        a, b = (i for i in t[c] if p[i, 0] > 0)
        extra[c] = g.c3[c] * abs(u[a, 0] / p[a, 0] - u[b, 0] / p[b, 0])
    extra = extra[tri]

    def margin(x):
        m = np.zeros((len(x), 3, 3))
        m[:, 0, 0], m[:, 1:, 1:] = 1 + x, e - x[:, None, None] * np.eye(2)
        m[:, 0, 1:] = m[:, 1:, 0] = -w / 2
        return np.minimum(np.linalg.eigvalsh(m)[:, 0], np.minimum(ff - extra - x, 1 + 2 * x - np.trace(e, axis1=1, axis2=2) - ff - extra))
    a, b = np.zeros(len(w)), np.ones(len(w))
    for _ in range(45):  # the margin is concave in the multiplier
        c, d = a + (b - a) * 0.4, a + (b - a) * 0.6
        left = margin(c) > margin(d)
        a, b = np.where(left, a, c), np.where(left, d, b)
    x = np.where(margin((a + b) / 2) > margin(np.zeros(len(w))), (a + b) / 2, 0)
    return margin(x).min(), mu * BETA / (1 + 6 * mu * g.radius_error.max()), x


def proved(bound, spare=Fraction(1, 10 ** 7)):
    """The same check with exact fractions, so that rounding plays no part. It returns the lower bound for the mass, or raises an error.

    The inner edge moves in and the outer edge out by one part in 10^12, so that the triangles cover the whole shell.
    """
    points, corners = mesh(bound["radial"], bound["sectors"])
    size, last = np.hypot(*points.T), len(points) - bound["sectors"] - 1
    tiny = Fraction(1, 10 ** 12)
    p = [[Fraction(float(c)) * (1 - tiny if i <= bound["sectors"] else 1 + tiny if i >= last else 1) for c in v] for i, v in enumerate(points)]
    ring = range(bound["sectors"] + 1)
    if any(p[i][0] ** 2 + p[i][1] ** 2 > Fraction(INNER) ** 2 for i in ring) or any(
            (p[last + i][0] + p[last + i + 1][0]) ** 2 + (p[last + i][1] + p[last + i + 1][1]) ** 2 < 4 * Fraction(OUTER) ** 2 for i in ring if i < bound["sectors"]):
        raise ValueError("the triangles do not cover the shell")
    phi, u, mu = [Fraction(v) for v in bound["phi"]], [[Fraction(v) for v in w] for w in bound["u"]], Fraction(bound["mu"])
    if np.any(np.concatenate([bound["phi"], *np.array(bound["u"]).T])[Triangles(points, corners).pinned()]):
        raise ValueError("the symmetry conditions are not satisfied")
    multipliers, case, radius_error = [Fraction(float(v)) for v in certified(bound)[2]], 0, Fraction(0)
    low = [Fraction(float(v)) * (1 - 2 * tiny) for v in size]  # below the true radius
    if any(a * a > x * x + y * y for a, (x, y) in zip(low, p)):
        raise ValueError("a radius is not bounded")
    for t in corners.tolist():
        (x0, y0), (x1, y1), (x2, y2) = (p[i] for i in t)
        det = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
        slope = [((y1 - y2) / det, (x2 - x1) / det), ((y2 - y0) / det, (x0 - x2) / det), ((y0 - y1) / det, (x1 - x0) / det)]
        a, b, side2 = sorted((p[i][0] - p[j][0]) ** 2 + (p[i][1] - p[j][1]) ** 2 for i, j in ((t[0], t[1]), (t[1], t[2]), (t[0], t[2])))
        # Square of the radius of the smallest circle around the triangle. Straight interpolation errs by at most half of it times the largest second derivative.
        circle2 = side2 / 4 if a + b <= side2 else a * b * side2 / (4 * det * det)
        away = [i for i in t if p[i][0] > 0]
        near = min(p[i][0] for i in away)
        # The nearest point to the centre can be inside a side: its distance is at least the smallest radius times 1 - side2 / 4 r2.
        inner = min(low[i] for i in t)
        radius_error = max(radius_error, circle2 / (inner * (1 - side2 / 4 / inner ** 2)) ** 3)
        dphi = [sum(phi[i] * g[k] for i, g in zip(t, slope)) for k in (0, 1)]
        du = [[sum(u[i][k] * g[m] for i, g in zip(t, slope)) for m in (0, 1)] for k in (0, 1)]
        extra = Fraction(0)
        if len(away) == 3:
            extra = circle2 / near ** 3 * max(abs(u[i][0] - p[i][0] * du[0][0]) for i in t) + circle2 / 2 / near ** 2 * abs(du[0][1])
        elif len(away) == 2:
            a, b = away
            extra = (max(p[a][0], p[b][0]) / near - 1) * abs(u[a][0] / p[a][0] - u[b][0] / p[b][0])
        e11, e22, e12 = -du[0][0], -du[1][1], -(du[0][1] + du[1][0]) / 2
        for v in t:
            for o in ([v] if p[v][0] > 0 else away):
                x, ff = multipliers[case], -u[o][0] / p[o][0]
                case += 1
                w1, w2 = -dphi[0] / 2, -(dphi[1] + 6 * mu / low[v]) / 2  # the spare margin covers the error of the radius
                a, b, c = 1 + x - spare, e11 - x - spare, e22 - x - spare
                if not (x >= 0 and ff - extra - x >= spare and 1 + 2 * x - e11 - e22 - ff - extra >= spare and a > 0 and a * b - w1 * w1 > 0
                        and a * (b * c - e12 * e12) - w1 * (w1 * c - e12 * w2) + w2 * (w1 * e12 - b * w2) > 0):
                    raise ValueError("the inequality fails in a triangle")
    return mu * Fraction(2, 100) / (1 + 6 * mu * radius_error)


# ------------------------------------------------------------------ the rival

def spherical(n=800, edge=1.0, inner=INNER, outer=OUTER):
    """Least mass with spherical density and no stress, over every shift profile. edge = 0.5 counts thin layers at the faces by half."""
    r = np.linspace(inner, outer, n + 1)
    h, m, one = r[1] - r[0], (r[1:] + r[:-1]) / 2, sp.eye(n)
    mean, rate = sp.diags([0.5, 0.5], [0, 1], (n, n + 1)), sp.diags([-1 / h, 1 / h], [0, 1], (n, n + 1))
    along, across = sp.diags(2 * m) @ mean, sp.diags(m * m) @ rate + sp.diags(m) @ mean
    weights = np.full(n + 1, h)
    weights[[0, -1]] /= 2
    cost = np.r_[np.zeros(n + 1), np.full(n, h)]
    cost[[0, n]] = edge * inner ** 2, edge * outer ** 2
    limits = sp.vstack([sp.hstack([s * a, -one]) for a in (along, across) for s in (1, -1)]).tocsr()
    done = linprog(cost, A_ub=limits, b_ub=np.zeros(4 * n), A_eq=[np.r_[weights, np.zeros(n)]], b_eq=[1],
                   bounds=[(None, None)] * (n + 1) + [(0, None)] * n)
    return BETA / 2 * done.fun


def load(name):
    with gzip.open(DATA / name, "rt") as handle:
        return json.load(handle)


def main():
    if sys.argv[1] in ("design", "bound"):
        with gzip.GzipFile(sys.argv[2], "wb", mtime=0) as handle:
            handle.write(json.dumps(design() if sys.argv[1] == "design" else search_bound(), separators=(",", ":")).encode())
        return
    if sys.argv[1] == "prove":
        print(f"every shape: at least {float(proved(load('bound.json.gz'))):.6f} m, checked with exact fractions")
        return
    stored = load("shell.json.gz")
    shell, y = Shell(stored["radii"], stored["sectors"]), np.array(stored["coefficients"])
    masses = [mass(shell, y, order) for order in (5, 8)]
    margin, floor, _ = certified(load("bound.json.gz"))
    rival = spherical()
    print(f"shell: {masses[0]:.5f} and {masses[1]:.5f} m with two sets of points, {masses[1] * KG_PER_METRE:.3e} kg, "
          f"{masses[1] * KG_PER_METRE / JUPITER:.3f} Jupiter masses")
    print(f"every shape: at least {floor:.5f} m, margin {margin:.1e}")
    half, full = (spherical(edge=v, inner=9.456068, outer=19.2339) / 2 for v in (0.5, 1))  # radii of the 2026 repository
    print(f"momentum alone, spherical density, radii of the repository: {half:.4f} m with half faces and {full:.4f} m with whole faces")
    print(f"spherical rival: {rival:.5f} m. The shell needs {1 - masses[1] / rival:.1%} less, and no shape needs {1 - floor / rival:.1%} less")


if __name__ == "__main__":
    main()
