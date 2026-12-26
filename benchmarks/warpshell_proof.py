"""Proof by computer that a stored warp shell satisfies the energy conditions everywhere. See WARP_SHELL_FULL.md.

python -m benchmarks.warpshell_proof [shell] [first last]     all the cells, or only some of the radial ones

shell is full.json.gz, the default, or full_rival.json.gz.

About 5 minutes for the free shape, or less with several parts at once. It needs only NumPy. Every function is replaced, on each small rectangle, by a polynomial and a bound of its error, which also covers rounding.
"""
import gzip
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

DATA = Path(__file__).with_name("warpshell")
ORDER = 7
POWERS = [(i, d - i) for d in range(ORDER + 1) for i in range(d, -1, -1)]
INDEX = {p: k for k, p in enumerate(POWERS)}
COUNT = len(POWERS)
DEGREE = np.array([sum(p) for p in POWERS])
EPS = 2.0 ** -52
UP = 1 + 1e-12  # makes a sum of errors an upper bound in spite of rounding


# ------------------------------------------------------------------ polynomials in x and y, both in [-1, 1], with a bound of the error

class Poly:
    """c: coefficients (points, COUNT). e: bound of the error over the whole rectangle."""
    __slots__ = ("c", "e")

    def __init__(self, c, e):
        self.c, self.e = c, e

    @staticmethod
    def constant(v, n, error=None):
        c = np.zeros((n, COUNT))
        c[:, 0] = v
        return Poly(c, np.abs(c[:, 0]) * EPS if error is None else error + np.abs(c[:, 0]) * EPS)

    def size(self):
        return np.abs(self.c).sum(1) * UP + self.e

    def __add__(self, o):
        if not isinstance(o, Poly):
            c = self.c.copy()
            c[:, 0] += o
            return Poly(c, (self.e + EPS * np.abs(c[:, 0])) * UP)
        c = self.c + o.c
        return Poly(c, (self.e + o.e + EPS * np.abs(c).sum(1)) * UP)
    __radd__ = __add__

    def __neg__(self):
        return Poly(-self.c, self.e)

    def __sub__(self, o):
        return self + (-o)

    def __rsub__(self, o):
        return (-self) + o

    def __mul__(self, o):
        if not isinstance(o, Poly):  # a float, or an array with one float for each rectangle, taken as exact
            o = np.asarray(o, float)
            c = self.c * (o[:, None] if o.ndim else o)
            return Poly(c, (self.e * np.abs(o) + EPS * np.abs(c).sum(1)) * UP)
        return multiply(self, o)
    __rmul__ = __mul__

    def __truediv__(self, o):
        return self * (1 / o if not isinstance(o, Poly) else o.inverse())

    def __rtruediv__(self, o):
        return self.inverse() * o

    def series(self, terms, rest):
        """Sum of terms[k] u**k with u = self minus its constant. rest is a bound of what is left out, given the size of u."""
        u = Poly(self.c.copy(), self.e)
        u.c[:, 0] = 0
        out = Poly.constant(terms[-1], len(u.c))
        for t in terms[-2::-1]:
            out = out * u + t
        return Poly(out.c, (out.e + rest(u.size())) * UP)

    def inverse(self):
        a = self.c[:, 0]
        s = self * (1 / a)  # near 1. The two roundings of 1 / a are inside the errors below
        s.c[:, 0] = 1
        s.e = s.e + 4 * EPS

        def rest(h):
            require(h < 0.9)
            return h ** (ORDER + 1) / (1 - h)
        v = s.series([(-1.0) ** k for k in range(ORDER + 1)], rest)
        out = v * (1 / a)
        return Poly(out.c, (out.e + 4 * EPS * out.size()) * UP)

    def sqrt(self):
        a = self.c[:, 0]
        require(a > 0)
        s = self * (1 / a)
        s.c[:, 0] = 1
        s.e = s.e + 4 * EPS
        terms, t = [], 1.0
        for k in range(ORDER + 1):
            terms.append(t)
            t *= (0.5 - k) / (k + 1)

        def rest(h):
            require(h < 0.9)
            return h ** (ORDER + 1) / (1 - h) + 20 * EPS / (1 - h)  # the coefficients of the series are below 1
        v = s.series(terms, rest)
        out = v * np.sqrt(a)
        return Poly(out.c, (out.e + 4 * EPS * out.size()) * UP)

    def exp(self):
        terms = [1 / math.factorial(k) for k in range(ORDER + 1)]

        def rest(h):
            require(h < 1)
            return 3 * h ** (ORDER + 1) / math.factorial(ORDER + 1)
        v = self.series(terms, rest)
        v.e = v.e + 8 * EPS * v.size()
        a = np.exp(self.c[:, 0])
        out = v * a
        return Poly(out.c, (out.e + 8 * EPS * out.size()) * UP)


def multiply(a, b):
    n = len(a.c)
    c, low = np.zeros((n, COUNT)), np.zeros(n)
    x, y = np.abs(a.c).sum(1), np.abs(b.c).sum(1)
    for i in range(COUNT):  # terms with degree up to ORDER
        m = PREFIX[ORDER - DEGREE[i]]
        c[:, TARGET[i]] += a.c[:, i:i + 1] * b.c[:, :m]
    ax = np.stack([np.abs(a.c[:, DEGREE == d]).sum(1) for d in range(ORDER + 1)], 1)
    by = np.stack([np.abs(b.c[:, DEGREE == d]).sum(1) for d in range(ORDER + 1)], 1)
    tail = np.cumsum(by[:, ::-1], 1)[:, ::-1]
    for d in range(1, ORDER + 1):
        low += ax[:, d] * tail[:, ORDER - d + 1]
    return Poly(c, (low + a.e * (y + b.e) + b.e * x + 40 * EPS * x * y) * UP)


PREFIX = [int((DEGREE <= d).sum()) for d in range(ORDER + 1)]
TARGET = [np.array([INDEX[p[0] + q[0], p[1] + q[1]] for q in POWERS[:PREFIX[ORDER - sum(p)]]]) for p in POWERS]


class Undecided(Exception):
    pass


def require(condition):
    if not np.all(condition):
        raise Undecided("a rectangle is too large")


# ------------------------------------------------------------------ the metric

class Jet:
    """A function and its derivatives r, a, rr, ra, aa, each one a Poly."""

    def __init__(self, *d):
        self.d = d

    def __add__(self, o):
        return Jet(*(p + q for p, q in zip(self.d, o.d))) if isinstance(o, Jet) else Jet(self.d[0] + o, *self.d[1:])

    def __sub__(self, o):
        return self + o * -1.0

    def __mul__(self, o):
        if not isinstance(o, Jet):
            return Jet(*(p * o for p in self.d))
        f, fr, fa, frr, fra, faa = self.d
        g, gr, ga, grr, gra, gaa = o.d
        return Jet(f * g, fr * g + f * gr, fa * g + f * ga, frr * g + 2.0 * (fr * gr) + f * grr, fra * g + fr * ga + fa * gr + f * gra, faa * g + 2.0 * (fa * ga) + f * gaa)

    def chain(self, h, h1, h2):
        f, fr, fa, frr, fra, faa = self.d
        return Jet(h, h1 * fr, h1 * fa, h2 * fr * fr + h1 * frr, h2 * fr * fa + h1 * fra, h2 * fa * fa + h1 * faa)

    def inverse(self):
        v = self.d[0].inverse()
        return self.chain(v, -(v * v), 2.0 * (v * v * v))

    def sqrt(self):
        h = self.d[0].sqrt()
        v = h.inverse()
        return self.chain(h, 0.5 * v, -0.25 * (v * v * v))


def cubic_pieces(knots):
    """For each interval, the exact cubic of each of the four splines that live there, in t from 0 to 1, as floats, and the error of rounding them."""
    k = [Fraction(v) for v in knots]
    out = []
    for i in range(3, len(k) - 4):
        a, h, pieces = k[i], k[i + 1] - k[i], {i: [Fraction(1)]}
        for degree in range(1, 4):
            new = {}
            for j in range(i - degree, i + 1):
                total = [Fraction(0)] * (degree + 1)
                for source, start, sign in ((j, k[j], 1), (j + 1, k[j + degree + 1], -1)):
                    if source in pieces:
                        width = k[j + degree] - k[j] if sign == 1 else k[j + degree + 1] - k[j + 1]
                        if width:
                            for power, c in enumerate(pieces[source]):  # times (r - start) / width, with r = a + h t
                                total[power] += c * sign * (a - start) / width
                                total[power + 1] += c * sign * h / width
                new[j] = total
            pieces = new
        out.append([pieces[j] for j in range(i - 3, i + 1)])
    return out


class Shell:
    def __init__(self, d):
        self.d, self.radii, self.weyl = d, d["radii"], d["outside"] == "weyl"
        self.sectors = d["sectors"] if self.weyl else 14  # the rival has no splines in the angle, so any number is valid
        self.radial = cubic_pieces([self.radii[0]] * 3 + self.radii + [self.radii[-1]] * 3)
        n = self.sectors
        self.angular = cubic_pieces([0] * 3 + list(range(n + 1)) + [n] * 3) if self.weyl else None
        self.tables = [np.array(t) if t else None for t in d["coefficients"]]
        self.cells = {}
        if self.weyl:
            self.outer = self._weyl_series()

    def cell(self, f, i, j):
        """The spline part of field f in a cell: exact coefficients of t**p u**q as fractions, with t and u from 0 to 1."""
        key = (f, i, j)
        if key not in self.cells:
            out = [[Fraction(0)] * 4 for _ in range(4)]
            table = self.tables[f]
            if table is not None:
                zeros, rows = 1 if f == 5 else 2, table.shape[0]
                for p in range(4):
                    row = i + p - zeros
                    if not 0 <= row < rows:
                        continue
                    if not self.weyl:
                        value = Fraction(float(table[row, 0]))
                        for a in range(4):
                            out[a][0] += self.radial[i][p][a] * value
                        continue
                    for q in range(4):
                        column = min(max(j + q, 1), self.sectors + 1) - 1  # the end splines are joined to their neighbours
                        value = Fraction(float(table[row, column]))
                        for a in range(4):
                            for b in range(4):
                                out[a][b] += self.radial[i][p][a] * self.angular[j][q][b] * value
            self.cells[key] = np.array([[float(v) for v in row] for row in out])
        return self.cells[key]

    def _weyl_series(self):
        """u and k / sin2 as sums of x**-m times polynomials in c = cos(angle), with exact fractions."""
        a = [Fraction(v) for v in self.d["moments"]]
        top = 2 * len(a)
        p = [[Fraction(1)], [Fraction(0), Fraction(1)]]
        for n in range(1, top):
            q = [Fraction(0)] + [v * (2 * n + 1) / (n + 1) for v in p[n]]
            for i, v in enumerate(p[n - 1]):
                q[i] -= v * n / (n + 1)
            p.append(q)

        def times(x, y):
            z = [Fraction(0)] * (len(x) + len(y) - 1)
            for i, v in enumerate(x):
                for j, w in enumerate(y):
                    z[i + j] += v * w
            return z
        # Powers of 20 / x keep the numbers of ordinary size
        u, k = {}, {}
        for i, v in enumerate(a):
            u[2 * i + 1] = [-v / 20 * c for c in p[2 * i]]
            for j, w in enumerate(a):
                l, m = 2 * i, 2 * j
                f, g = times(p[l], p[m]), times(p[l + 1], p[m + 1])
                f = [(f[n] if n < len(f) else 0) - g[n] for n in range(len(g))]
                q = [Fraction(0)] * (len(f) - 2)  # divide by 1 - c2
                rest = list(f)
                for n in range(len(f) - 1, 1, -1):
                    q[n - 2] = -rest[n]
                    rest[n - 2] += rest[n]
                    rest[n] = Fraction(0)
                assert not any(rest)
                old = k.setdefault(l + m + 2, [])
                scale = -v * w * (l + 1) * (m + 1) / (l + m + 2) / 400
                for n, c in enumerate(q):
                    if n >= len(old):
                        old.append(Fraction(0))
                    old[n] += c * scale
        return u, k


def exact_float(poly, relative=4 * EPS):
    """The same polynomial, whose factors were rounded."""
    return Poly(poly.c, (poly.e + relative * poly.size()) * UP)


def horner(coefficients, x):
    """Coefficients are arrays or floats that were rounded once."""
    n = len(x.c)
    out = Poly.constant(coefficients[-1], n)
    for c in coefficients[-2::-1]:
        out = out * x + Poly.constant(c, n)
    return out


class Boxes:
    """Rectangles: cell i, j and the parts [t0, t1] and [u0, u1] of it, which are exact floats."""

    def __init__(self, shell, i, j, t0, t1, u0, u1):
        self.shell, self.i, self.j, n = shell, i, j, len(i)
        k = np.array(shell.radii)
        self.h = k[i + 1] - k[i]
        self.t, self.u = self._line(t0, t1, 1), self._line(u0, u1, 2)
        self.r = exact_float(self.t * self.h, 2 * EPS) + Poly.constant(k[i], n, 0)
        self.turn = math.pi / 2 / shell.sectors
        self.angle = exact_float((self.u + Poly.constant(j.astype(float), n, 0)) * self.turn)
        self.s, self.c = self._sine()
        self.first = j == 0
        # angle / sin(angle), used where the axis is near
        self.ratio = None
        if self.first.any():
            require(self.first)
            v = self.angle * self.angle
            top = 9
            series = horner([(-1.0) ** m / math.factorial(2 * m + 1) for m in range(top)], v)
            size = v.size()
            require(size < 1)
            self.ratio = Poly(series.c, (series.e + size ** top) * UP).inverse()
        else:
            self.over_s = self.s.inverse()

    @staticmethod
    def _line(a, b, position):
        c = np.zeros((len(a), COUNT))
        c[:, 0], c[:, position] = (a + b) / 2, (b - a) / 2  # exact, because a and b are multiples of a power of two
        return Poly(c, np.zeros(len(a)))

    def _sine(self):
        a, d = self.angle.c[:, 0], self.angle.c[:, 2]
        sine, cosine = np.sin(a), np.cos(a)
        out = []
        for turn in ((sine, cosine, -sine, -cosine), (cosine, -sine, -cosine, sine)):
            c = np.zeros((len(a), COUNT))
            for k in range(ORDER + 1):
                c[:, INDEX[0, k]] = turn[k % 4] * d ** k / math.factorial(k)
            out.append(Poly(c, (np.abs(d) ** (ORDER + 1) / math.factorial(ORDER + 1) + self.angle.e + 40 * EPS) * UP))
        return out

    def spline(self, f):
        """Value, r, a / s, rr, ra / s and aa of the spline part of an even field, where / s means divided by sin(angle)."""
        n = len(self.i)
        c = np.stack([self.shell.cell(f, i, j) for i, j in zip(self.i, self.j)])
        if not c.any():
            return None
        over_h, over_turn = 1 / self.h, 1 / self.turn

        def total(table, scale, count):
            """table[p][q] with rounded entries, times scale, which has at most count more roundings."""
            rows = [horner([table[:, p, q] for q in range(table.shape[2])], self.u) for p in range(table.shape[1])]
            out = rows[-1]
            for row in rows[-2::-1]:
                out = out * self.t + row
            return exact_float(out * scale, (count + 2) * EPS)
        p = np.arange(4.0)[None, :, None]
        d1, d2 = (c * p)[:, 1:], (c * p * (p - 1))[:, 2:]

        def by_angle(table):  # derivative divided by the sine
            q = np.arange(4.0)[None, None, :]
            if self.first[0]:
                if table[:, :, 1].any():
                    raise ValueError("the field is not smooth at the axis")
                return self.ratio, (table * q)[:, :, 2:], over_turn ** 2
            return self.over_s, (table * q)[:, :, 1:], over_turn
        factor, e1, scale = by_angle(c)
        _, e2, _ = by_angle(d1)
        q = np.arange(4.0)[None, None, :]
        return [total(c, np.ones(n), 0), total(d1, over_h, 4), total(e1, scale, 6) * factor, total(d2, over_h ** 2, 8), total(e2, over_h * scale, 8) * factor,
                total((c * q * (q - 1))[:, :, 2:], over_turn ** 2, 8)]

    def background(self):
        """Blend of the flat cabin and the vacuum outside, for the fields N, X, A and D."""
        n, d, zero = len(self.i), self.shell.d, Poly.constant(0.0, len(self.i))
        one = Poly.constant(1.0, n)
        r, c = Jet(self.r, one, zero, zero, zero, zero), Jet(self.c, zero, one, zero, zero, zero)  # derivatives in r and c
        x = r + Poly.constant(-d["offset"], n)
        if self.shell.weyl:
            z = x.inverse() * 20.0
            u, k = self._sum(self.shell.outer[0], z, c), self._sum(self.shell.outer[1], z, c)
            s2 = c * c * -1.0 + 1.0
            v = s2 * k * 2.0
            size = v.d[0].size()
            require(size < 0.1)

            def entire(order):  # (exp(v) - 1) / v and its derivatives
                p = horner([math.prod(range(m + 1, m + order + 1)) / math.factorial(m + order + 1) for m in range(8)], v.d[0])
                return Poly(p.c, (p.e + size ** 8) * UP)
            ratio = v.chain(entire(0), entire(1), entire(2))

            def exponential(w):
                h = w.d[0].exp()
                return w.chain(h, h, h)
            flat = exponential(u * -2.0)
            q = x * r.inverse()
            around = flat * q * q
            out = [exponential(u), flat * exponential(v), around, around * k * 2.0 * ratio]
        else:
            f = x.inverse() * (d["moments"][0] / 2) + 1.0
            f2 = f * f
            q = x * r.inverse()
            out = [(f * -1.0 + 2.0) * f.inverse(), f2 * f2, f2 * f2 * q * q, None]
        t = (self.r + Poly.constant(-self.shell.radii[0], n, 0)) * 0.1
        t = exact_float(t, 2 * EPS)
        b = [t * t * t * (t * t * 6.0 + t * -15.0 + 10.0), exact_float(t * t * (t * t * 30.0 + t * -60.0 + 30.0) * 0.1), exact_float(t * (t * t * 120.0 + t * -180.0 + 60.0) * 0.01)]
        fields = []
        for g, inside in zip(out, (d["lapse"], 1.0, 1.0, 0.0)):
            if g is None:
                fields.append(None)
                continue
            f, fr, fc, frr, frc, fcc = g.d
            gap = f + Poly.constant(-inside, n, 0)
            fields.append([gap * b[0] + Poly.constant(inside, n, 0), gap * b[1] + fr * b[0], -(fc * b[0]), gap * b[2] + 2.0 * (fr * b[1]) + frr * b[0],
                           -(fc * b[1] + frc * b[0]), b[0] * (fcc * self.s * self.s - fc * self.c)])
        return fields

    def _sum(self, terms, z, c):
        """Sum of z**m times polynomials in c, with derivatives in r and c. z is 20 / x."""
        n, zero = len(self.i), Poly.constant(0.0, len(self.i))
        total = Jet(zero, zero, zero, zero, zero, zero)
        for m in range(max(terms), 0, -1):
            if m in terms:
                p = terms[m]
                d = [[float(v) for v in q] or [0.0] for q in (p, [i * v for i, v in enumerate(p)][1:], [i * (i - 1) * v for i, v in enumerate(p)][2:])]
                h = [horner(q, c.d[0]) for q in d]
                total = total + Jet(h[0], zero, h[1], zero, zero, h[2])
            total = total * z
        return total

    def fields(self):
        base, n = self.background() + [None, None], len(self.i)
        zero, out = Poly.constant(0.0, n), []
        for f in range(6):
            g = self.spline(f)
            if g is not None and f >= 4:  # odd in the middle plane: times cos(angle)
                v, r, a, rr, ra, aa = g
                s2 = self.s * self.s
                g = [v * self.c, r * self.c, a * self.c - v, rr * self.c, ra * self.c - r, aa * self.c - 2.0 * (s2 * a) - v * self.c]
            parts = [p for p in (base[f], g) if p is not None]
            out.append([zero] * 6 if not parts else parts[0] if len(parts) == 1 else [p + q for p, q in zip(*parts)])
        return out

    def matter(self):
        """8 pi times density, momentum (2) and stress (11, 22, 12, 33) seen by an observer at rest."""
        lapse, xx, aa, dd, ee, w = self.fields()
        s, c, r, n = self.s, self.c, self.r, len(self.i)
        zero, one = Poly.constant(0.0, n), Poly.constant(1.0, n)
        s2 = s * s

        def jet(f):  # ordinary derivatives in r and the angle
            return Jet(f[0], f[1], f[2] * s, f[3], f[4] * s, f[5])
        jr, js = Jet(r, one, zero, zero, zero, zero), Jet(s, zero, c, zero, zero, -s)
        x, e = jet(xx), jet(ee)
        q = jet(aa) + js * js * jet(dd)
        delta = x * q - js * js * e * e
        a = x.sqrt()
        over_a = a.inverse()
        b, k = jr * js * e * over_a, jr * delta.sqrt() * over_a
        # Curvature of the plane r, angle, with the frame a dr + b da and k da
        ik, ia = k.d[0].inverse(), over_a.d[0]
        gap = b.d[1] - a.d[2]
        u = -(gap * ik)
        u_a = gap * k.d[2] * ik * ik - (b.d[4] - a.d[5]) * ik
        u_r = gap * k.d[1] * ik * ik - (b.d[3] - a.d[4]) * ik
        v = (u * b.d[0] - k.d[1]) * ia
        v_r = (u_r * b.d[0] + u * b.d[1] - k.d[3]) * ia - v * a.d[1] * ia
        curvature = (v_r - u_a) * ia * ik
        # Christoffel symbols, with the factors sin(angle) taken out
        ir, idelta = r.inverse(), delta.d[0].inverse()
        X, Xr, X1, E = xx[0], xx[1], xx[2], ee[0]
        Q, Qr = q.d[0], q.d[1]
        Q1 = aa[2] + 2.0 * (c * dd[0]) + s2 * dd[2]
        re_r = E + r * ee[1]
        half_q = r * Q + 0.5 * (r * r * Qr)  # half of the slope of r2 Q
        skew = r * (c * E + s2 * ee[2]) - half_q
        a_rr = X * idelta * ir * ir * (re_r - 0.5 * X1) - 0.5 * (E * Xr * idelta * ir)  # times s
        a_aa = 0.5 * (X * Q1 * idelta) - E * idelta * ir * skew  # times s
        a_ra = X * idelta * ir * ir * half_q - 0.5 * (s2 * E * X1 * idelta * ir)
        r_rr = 0.5 * (Q * Xr * idelta) - s2 * E * idelta * ir * (re_r - 0.5 * X1)
        r_ra = 0.5 * (Q * X1 * idelta) - E * idelta * ir * half_q  # times s
        r_aa = Q * idelta * skew - 0.5 * (s2 * r * E * Q1 * idelta)
        odd = X * dd[0] - E * E
        mixed = 0.5 * ((aa[1] * odd - aa[0] * X * dd[1]) * idelta * aa[0].inverse()) + (0.5 * (E * X1) - E * E) * idelta * ir

        def hessian(f):  # rr, ra / s, aa
            return [f[3] - r_rr * f[1] - s2 * a_rr * f[2], f[4] - r_ra * f[1] - a_ra * f[2], f[5] - r_aa * f[1] - s2 * a_aa * f[2]]
        # The circle around the axis has radius s P
        root = aa[0].sqrt()
        half = 0.5 * root.inverse()
        g = [root, aa[1] * half, aa[2] * half]
        iroot = 2.0 * half
        g += [aa[3] * half - g[1] * g[1] * iroot, aa[4] * half - g[1] * g[2] * iroot, aa[5] * half - s2 * g[2] * g[2] * iroot]
        P = [r * g[0], g[0] + r * g[1], r * g[2], 2.0 * g[1] + r * g[3], g[2] + r * g[4], r * g[5]]
        ip = iroot * ir
        hp = hessian(P)
        circle = [hp[0] * ip - c * a_rr, hp[1] * ip + c * mixed, hp[2] * ip + 2.0 * (c * P[2] * ip) - 1.0 - c * a_aa]
        beta = r * E * ia * ia  # b / a = s beta

        def framed(h):  # 11, 12 / s, 22
            return h[0] * ia * ia, (h[1] - beta * h[0]) * ia * ik, (h[2] - 2.0 * (s2 * beta * h[1]) + s2 * beta * beta * h[0]) * ik * ik
        il = lapse[0].inverse()
        n11, n12, n22 = (h * il for h in framed(hessian(lapse)))
        w11, w12, w22 = framed(circle)
        slope = lapse[2] - beta * lapse[1]
        along = P[2] * ip - beta * P[1] * ip
        mix = (P[1] * ip * lapse[1] * ia * ia + (s2 * along + c) * slope * ik * ik) * il
        # Rotation of the observers, b = s b1
        area, area_r, area_a = a.d[0] * k.d[0], a.d[1] * k.d[0] + a.d[0] * k.d[1], a.d[2] * k.d[0] + a.d[0] * k.d[2]
        over = area.inverse()
        b1 = -(w[2] * over)
        b1_r = -(w[4] * over) - b1 * area_r * over
        b_a = -(w[5] * over) - s * b1 * area_a * over
        l2 = lapse[0] * lapse[0]
        spin = l2 * s2 * b1 * b1
        total = w11 + w22
        ricci = 2.0 * curvature - 2.0 * total - 2.0 * (n11 + n22 + mix) + 0.5 * spin
        common = curvature + 0.5 * spin - 0.5 * ricci
        b_r = b1_r + 3.0 * (lapse[1] * il * b1)  # times s
        along_1 = s * (b_r + b1 * P[1] * ip) * ia
        along_2 = (b_a + 3.0 * (s2 * lapse[2] * il * b1) - s2 * beta * b_r + b1 * (s2 * along + c)) * ik
        half_l = 0.5 * lapse[0]
        return [curvature - total + 0.75 * spin, half_l * along_2, -(half_l * along_1),
                common - w11 - n11, common - w22 - n22, -(s * (w12 + n12)), -total - mix - 0.5 * ricci]


# ------------------------------------------------------------------ positive on a whole rectangle

SMALL = 6  # coefficients of 1, x, y, x2, xy, y2


def halves():
    """Matrices that rewrite a polynomial for each quarter of its rectangle. Their entries are exact."""
    out = []
    for sx in (-0.5, 0.5):
        for sy in (-0.5, 0.5):
            m = np.zeros((COUNT, COUNT))
            for k, (p, q) in enumerate(POWERS):
                for i in range(p + 1):
                    for j in range(q + 1):
                        m[k, INDEX[i, j]] += math.comb(p, i) * math.comb(q, j) * sx ** (p - i) * sy ** (q - j) * 0.5 ** (i + j)
            out.append(m)
    return out


QUARTERS = halves()


def short(c, e):
    """Keep the terms up to degree 2 and move the rest to the error."""
    return c[..., :SMALL], (e + np.abs(c[..., SMALL:]).sum(-1)) * UP


def product(a, b):
    """Product of two short polynomials, again short."""
    (c, e), (d, f) = a, b
    out = np.stack([c[:, 0] * d[:, 0], c[:, 0] * d[:, 1] + c[:, 1] * d[:, 0], c[:, 0] * d[:, 2] + c[:, 2] * d[:, 0],
                    c[:, 0] * d[:, 3] + c[:, 1] * d[:, 1] + c[:, 3] * d[:, 0], c[:, 0] * d[:, 4] + c[:, 1] * d[:, 2] + c[:, 2] * d[:, 1] + c[:, 4] * d[:, 0],
                    c[:, 0] * d[:, 5] + c[:, 2] * d[:, 2] + c[:, 5] * d[:, 0]], 1)
    one, two = np.abs(c[:, 1:3]).sum(1), np.abs(c[:, 3:]).sum(1)
    uno, dos = np.abs(d[:, 1:3]).sum(1), np.abs(d[:, 3:]).sum(1)
    x, y = np.abs(c).sum(1), np.abs(d).sum(1)
    return out, (one * dos + two * uno + two * dos + e * (y + f) + f * x + 20 * EPS * x * y) * UP


def combine(*terms):
    """Sum of factor * polynomial."""
    c = sum(k * p[0] for k, p in terms)
    size = sum(abs(k) * np.abs(p[0]).sum(1) for k, p in terms)
    return c, (sum(abs(k) * p[1] for k, p in terms) + 10 * EPS * size) * UP


def least(p):
    """Lower bound over the rectangle."""
    c, e = p
    return c[:, 0] - 8 * EPS * np.abs(c[:, 0]) - (np.abs(c[:, 1]) + np.abs(c[:, 2]) + np.maximum(-c[:, 3], 0) + np.abs(c[:, 4]) + np.maximum(-c[:, 5], 0)) * UP - e


SIGNATURE = np.array([1.0, -1, -1])
PLACES = np.array([[0, 0], [0.8, 0], [-0.8, 0], [0, 0.8], [0, -0.8]])


def at(p, places):
    x, y = places.T
    return p[0] @ np.stack([np.ones_like(x), x, y, x * x, x * y, y * y])


def multiplier(entries, scalars, scale):
    """A linear function m, chosen by trial, that makes entries - m diag(1, -1, -1) and k m + f, for (k, f) in scalars, as positive as possible."""
    v = [at(p, PLACES) for p in entries]
    shape = v[0].shape
    base = np.zeros(shape + (3, 3))
    for (i, j), w in zip(((0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 2)), v):
        base[..., i, j] = base[..., j, i] = w
    lines = [(k, at(p, PLACES)) for k, p in scalars]

    def value(m):
        out = smallest(base - m[..., None, None] * np.diag(SIGNATURE))
        for k, w in lines:
            out = np.minimum(out, k * m + w)
        return out
    a, b = -2 * scale[:, None] * np.ones(shape), 2 * scale[:, None] * np.ones(shape)
    golden = (math.sqrt(5) - 1) / 2
    c, d = b - golden * (b - a), a + golden * (b - a)
    fc, fd = value(c), value(d)
    for _ in range(34):
        left = fc > fd
        a, b = np.where(left, a, c), np.where(left, d, b)
        new = np.where(left, b - golden * (b - a), a + golden * (b - a))
        f = value(new)
        c, d, fc, fd = np.where(left, new, d), np.where(left, c, new), np.where(left, f, fd), np.where(left, fc, f)
    m = (a + b) / 2
    out = np.zeros((shape[0], SMALL))
    out[:, 0], out[:, 1], out[:, 2] = m[:, 0], (m[:, 1] - m[:, 2]) / 1.6, (m[:, 3] - m[:, 4]) / 1.6
    return out, np.zeros(shape[0])


def smallest(m):
    """Smallest eigenvalue of 3 x 3 symmetric matrices, only used to choose."""
    a, b, c, d, e, f = m[..., 0, 0], m[..., 1, 1], m[..., 2, 2], m[..., 0, 1], m[..., 1, 2], m[..., 0, 2]
    q = (a + b + c) / 3
    x, y, z = a - q, b - q, c - q
    p = np.sqrt((x * x + y * y + z * z + 2 * (d * d + e * e + f * f)) / 6) + 1e-300
    det = (x * (y * z - e * e) - d * (d * z - e * f) + f * (d * e - y * f)) / p ** 3 / 2
    return q + 2 * p * np.cos(np.arccos(np.clip(det, -1, 1)) / 3 + 2 * math.pi / 3)


def positive(entries):
    """True where the symmetric matrix of polynomials (00, 01, 02, 11, 12, 22) is positive definite on the whole rectangle."""
    n = len(entries[0][1])
    m, e = np.zeros((n, SMALL, 3, 3)), np.zeros((n, 3, 3))
    for (i, j), p in zip(((0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 2)), entries):
        m[:, :, i, j] = m[:, :, j, i] = p[0]
        e[:, i, j] = e[:, j, i] = p[1]
    good = smallest(m[:, 0]) > 0
    centre = np.where(good[:, None, None], m[:, 0], np.eye(3))
    w = np.zeros((n, 3, 3))  # any triangular matrix with a positive diagonal is valid. This one is nearly the inverse of the Cholesky factor
    a = np.sqrt(np.maximum(centre[:, 0, 0], 1e-300))
    l10, l20 = centre[:, 1, 0] / a, centre[:, 2, 0] / a
    b = np.sqrt(np.maximum(centre[:, 1, 1] - l10 ** 2, 1e-300))
    l21 = (centre[:, 2, 1] - l20 * l10) / b
    c = np.sqrt(np.maximum(centre[:, 2, 2] - l20 ** 2 - l21 ** 2, 1e-300))
    w[:, 0, 0], w[:, 1, 1], w[:, 2, 2] = 1 / a, 1 / b, 1 / c
    w[:, 1, 0], w[:, 2, 1] = -l10 / a / b, -l21 / b / c
    w[:, 2, 0] = (l10 * l21 / b - l20) / a / c
    good &= np.isfinite(w).all((1, 2))
    w[~good] = np.eye(3)
    g = np.einsum("nij,nkjl,nml->nkim", w, m, w)
    big = np.abs(w)
    error = np.einsum("nij,njl,nml->nim", big, e + 40 * EPS * np.abs(m).sum(1), big)
    error = np.abs(error).sum(2).max(1) * UP
    low = np.full(n, np.inf)
    for sx in (-1, 1):
        for sy in (-1, 1):  # the linear part is smallest at a corner
            low = np.minimum(low, np.linalg.eigvalsh(g[:, 0] + sx * g[:, 1] + sy * g[:, 2])[:, 0])
    down = [np.maximum(-np.linalg.eigvalsh(g[:, k])[:, 0], 0) for k in (3, 5)]
    cross = np.abs(np.linalg.eigvalsh(g[:, 4])).max(1)
    norm = np.abs(g).sum((1, 2, 3))
    return good & (low - down[0] - down[1] - cross - error - 1e-12 * norm > 0)


def hold(c, e):
    """True where the dominant and strong conditions are proved on the whole rectangle. Dominant energy includes weak and null."""
    rho, q1, q2, s11, s22, s12, s33 = (short(c[:, k], e[:, k]) for k in range(7))
    size = np.abs(c[:, :, 0]).max(1) + 1e-300
    ok = least(rho) > 0
    # Strong: density - 2 q.v + v S v + (trace - density) (1 - v2) / 2 >= 0 for |v| <= 1
    entries = [rho, combine((-1, q1)), combine((-1, q2)), s11, s12, s22]
    trace = combine((1, s11), (1, s22), (1, s33), (-1, rho))
    m = multiplier(entries, [(1, s33), (2, trace)], size)

    def reduced(entries, m):
        return [combine((1, p), (-k, m)) if k else p for p, k in zip(entries, (1, 0, 0, -1, 0, -1))]
    ok &= positive(reduced(entries, m)) & (least(combine((1, s33), (1, m))) > 0) & (least(combine((1, trace), (2, m))) > 0)
    # Dominant: (density - q.v)2 - |q - S v|2 >= 0 for |v| <= 1
    k = np.nonzero(ok)[0]
    if not len(k):
        return ok
    rho, q1, q2, s11, s22, s12, s33 = ((p[0][k], p[1][k]) for p in (rho, q1, q2, s11, s22, s12, s33))
    q11, q22, s2 = product(q1, q1), product(q2, q2), product(s12, s12)
    entries = [combine((1, product(rho, rho)), (-1, q11), (-1, q22)),
               combine((1, product(combine((1, s11), (-1, rho)), q1)), (1, product(s12, q2))),
               combine((1, product(combine((1, s22), (-1, rho)), q2)), (1, product(s12, q1))),
               combine((1, q11), (-1, product(s11, s11)), (-1, s2)),
               combine((1, product(q1, q2)), (-1, product(s12, combine((1, s11), (1, s22))))),
               combine((1, q22), (-1, product(s22, s22)), (-1, s2))]
    s3 = combine((-1, product(s33, s33)))
    zero = (np.zeros_like(rho[0]), np.zeros(len(k)))
    m = multiplier(entries, [(1, s3), (1, zero)], size[k] ** 2)
    ok[k] = positive(reduced(entries, m)) & (least(combine((1, s3), (1, m))) > 0) & (least(m) > 0)
    return ok


def cover(shell, i, split=4, deepest=12, batch=4000):
    """Prove the conditions in one radial cell. Returns the number of rectangles used, and the places where it failed."""
    j, a, b = (v.ravel() for v in np.meshgrid(np.arange(shell.sectors), np.arange(split), np.arange(split), indexing="ij"))
    stack, used, failed = [], 0, []
    for first in (True, False):
        k = np.nonzero((j == 0) == first)[0]
        if not len(k):
            continue
        t = Boxes(shell, np.full(len(k), i), j[k], a[k] / split, (a[k] + 1) / split, b[k] / split, (b[k] + 1) / split).matter()
        c, e = np.stack([p.c for p in t], 1), np.stack([p.e for p in t], 1)
        stack.append((c, e, np.stack([j[k], a[k], b[k]], 1), 0))
    while stack:
        c, e, place, level = stack.pop()
        if len(c) > batch:
            stack += [(c[batch:], e[batch:], place[batch:], level)]
            c, e, place = c[:batch], e[:batch], place[:batch]
        ok = hold(c, e)
        used += int(ok.sum())
        c, e, place = c[~ok], e[~ok], place[~ok]
        if not len(c):
            continue
        if level == deepest:
            failed += [tuple(int(v) for v in p) for p in np.unique(place, axis=0)]
            continue
        e = (e + 60 * EPS * np.abs(c).sum(2)) * UP
        stack.append((np.concatenate([c @ m for m in QUARTERS]), np.tile(e, (4, 1)), np.tile(place, (4, 1)), level + 1))
    return used, sorted(set(failed))


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "full.json.gz"
    with gzip.open(DATA / name, "rt") as handle:
        shell = Shell(json.load(handle))
    cells = len(shell.radii) - 1
    first, last = (int(v) for v in sys.argv[2:4]) if len(sys.argv) > 3 else (0, cells)
    total, bad = 0, 0
    for i in range(first, last):
        used, failed = cover(shell, i)
        total, bad = total + used, bad + len(failed)
        print(f"radial cell {i}: {used} rectangles, {len(failed)} places not proved {failed[:4]}", flush=True)
    print(f"{total} rectangles in cells {first} to {last - 1} of {cells}. " + ("Not proved." if bad else "All the energy conditions are proved there."))


if __name__ == "__main__":
    main()
