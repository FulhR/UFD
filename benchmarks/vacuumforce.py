"""Vacuum force on a small gold needle near gold bodies of revolution. See VACUUM_FORCE.md.

python -m benchmarks.vacuumforce sphere     compare with a sphere, whose force is known as a series
python -m benchmarks.vacuumforce cases      score the stored designs in every case and write the reality specifications
python -m benchmarks.vacuumforce units      the best force in newtons for one example, against weight and thermal motion
python -m benchmarks.vacuumforce search     search for a curved sheet from several starts, about 2 minutes

Needs NumPy and SciPy, and cma for the search. The potential on the surface is the unknown, with linear elements.
"""
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.special import ellipe, ellipk

DATA = Path(__file__).with_name("vacuumforce")
PLASMA, LOSS = 9.0, 0.035  # eV, gold

NODES, WEIGHTS = np.polynomial.legendre.leggauss(6)


def kernel(m, r, z, s, y, nr, nz):
    """Integral around the axis of cos(m f) times the normal derivative, at (s, y), of 1/distance to (r, z)."""
    a, b, dz = r * r + s * s + (z - y) ** 2, 2 * r * s, z - y
    near, far = np.maximum((r - s) ** 2 + dz ** 2, 1e-24), (r + s) ** 2 + dz ** 2
    k, e = ellipk(np.minimum(2 * b / far, 1 - 1e-15)), ellipe(np.minimum(2 * b / far, 1.0))
    j0 = 4 * e / (near * np.sqrt(far))
    j1 = 4 * k / np.sqrt(far)
    c1 = (a * j0 - j1) / b
    if m == 0:
        return (nz * dz - nr * s) * j0 + nr * r * c1
    c2 = (a * a * j0 - 2 * a * j1 + 4 * np.sqrt(far) * e) / (b * b)
    # Far away the difference of large terms loses digits, so expand it.
    small = b / a < 1e-2
    c1 = np.where(small, 1.5 * math.pi * b / a ** 2.5, c1)
    c2 = np.where(small, math.pi / a ** 1.5 * (1 + 45 / 32 * (b / a) ** 2), c2)
    return (nz * dz - nr * s) * c1 + nr * r * c2


class Surface:
    """Closed profiles of points (r, z), counterclockwise. A profile that touches the axis starts and ends on it."""

    def __init__(self, profiles):
        self.points, self.first, self.second, start = [], [], [], 0
        for p in profiles:
            p = np.asarray(p, float)
            closed = np.allclose(p[0], p[-1])
            p = p[:-1] if closed else p
            n = len(p)
            self.points.append(p)
            self.first += list(range(start, start + n - (not closed)))
            self.second += [start + (i + 1) % n for i in range(n - (not closed))]
            start += n
        self.points = np.concatenate(self.points)
        self.a, self.b = self.points[self.first], self.points[self.second]
        d = self.b - self.a
        self.length = np.hypot(*d.T)
        self.normal = np.stack([d[:, 1], -d[:, 0]], 1) / self.length[:, None]
        self.cache = {}

    def _rule(self, rows, columns, t0, t1):
        for x, w in zip(NODES, WEIGHTS):
            t = t0 + (t1 - t0) * (x + 1) / 2
            p = self.a[columns] + (self.b[columns] - self.a[columns]) * t[:, None]
            yield t, np.maximum(p[:, 0], 1e-12), p[:, 1], w / 2 * (t1 - t0) * self.length[columns]

    def matrix(self, m):
        """Double layer at the nodes. The row sums give the solid angle, so corners need no special care."""
        if m in self.cache:
            return self.cache[m]
        n, e = len(self.points), len(self.a)
        r, z = np.maximum(self.points[:, 0], 1e-9), self.points[:, 1]
        out, around = np.zeros(n * n), np.zeros(n)
        i, j = (g.ravel() for g in np.meshgrid(np.arange(n), np.arange(e), indexing="ij"))
        t0, t1 = np.zeros(len(i)), np.ones(len(i))
        for level in range(16):
            p, q = (self.a[j] + (self.b[j] - self.a[j]) * t[:, None] for t in (t0, t1))
            d, x = q - p, np.stack([r[i], z[i]], 1)
            size = np.hypot(*d.T)
            u = np.clip(((x - p) * d).sum(1) / (size * size), 0, 1)
            good = (np.hypot(*(x - p - d * u[:, None]).T) > size) | (level == 15)
            g = np.nonzero(good)[0]
            for t, s, y, w in self._rule(i[g], j[g], t0[g], t1[g]):
                nr, nz = self.normal[j[g]].T
                flat = w * s * kernel(0, r[i[g]], z[i[g]], s, y, nr, nz)
                value = flat if m == 0 else w * s * kernel(m, r[i[g]], z[i[g]], s, y, nr, nz)
                around += np.bincount(i[g], flat, n)
                out += np.bincount(i[g] * n + np.array(self.first)[j[g]], value * (1 - t), n * n)
                out += np.bincount(i[g] * n + np.array(self.second)[j[g]], value * t, n * n)
            i, j, t0, t1 = (v[~good] for v in (i, j, t0, t1))
            if not len(i):
                break
            half = (t0 + t1) / 2
            i, j, t0, t1 = np.tile(i, 2), np.tile(j, 2), np.concatenate([t0, half]), np.concatenate([half, t1])
        self.cache[m] = out.reshape(n, n), around
        return self.cache[m]

    def force(self, m, permittivity, height=1.0):
        """Vertical force on a unit dipole on the axis, along z (m = 0) or sideways (m = 1). Positive means repulsion."""
        double, around = self.matrix(m)
        r, z = self.points.T
        d = np.hypot(r, z - height)
        source = (z - height) / d ** 3 if m == 0 else r / d ** 3
        rim = np.maximum(r, 1e-9)
        out = []
        for eps in np.atleast_1d(permittivity):
            # phi (1 + (eps - 1) * solid angle inside) + (eps - 1) * double layer = source
            system = (eps - 1) / (4 * math.pi) * double + np.diag(1 - (eps - 1) / (4 * math.pi) * around)
            phi = np.linalg.solve(system, source)
            if m:
                phi = np.where(rim < 1e-8, 0, phi)
            total = 0.0
            every = np.arange(len(self.a))
            for t, s, y, w in self._rule(every, every, np.zeros(len(every)), np.ones(len(every))):
                value = phi[self.first] * (1 - t) + phi[self.second] * t
                h = height - y
                q = s * s + h * h
                if m == 0:  # second derivative along z of 1/distance, and then its normal derivative
                    ds = (-15 * h * h / q ** 3.5 + 3 / q ** 2.5) * s
                    dy = 15 * h ** 3 / q ** 3.5 - 9 * h / q ** 2.5
                    part = 2 * math.pi
                else:  # derivative along x and z
                    ds = -3 * h / q ** 2.5 + 15 * h * s * s / q ** 3.5
                    dy = 3 * s / q ** 2.5 - 15 * h * h * s / q ** 3.5
                    part = math.pi
                total += (w * s * part * value * (self.normal[:, 0] * ds + self.normal[:, 1] * dy)).sum()
            out.append((eps - 1) / (4 * math.pi) * total)
        return np.array(out)


def sphere(radius, distance, eps, m):
    """Known series for a sphere at the given distance between centres."""
    l = np.arange(1, 400)
    a = (eps - 1) * l / (eps * l + l + 1) * (radius / distance) ** (2 * l + 1.0) * (2 * l + 4) / distance ** 4
    return -0.5 * (a * (l + 1) ** 2).sum() if m == 0 else -0.25 * (a * l * (l + 1)).sum()


def check_sphere():
    for n in (24, 48, 96):
        t = np.linspace(-math.pi / 2, math.pi / 2, n + 1)
        r = 1.5 * np.cos(t)
        r[[0, -1]] = 0
        body = Surface([np.stack([r, -1.6 + 1.5 * np.sin(t)], 1)])
        print(n, [[round(float(body.force(m, eps)[0] / sphere(1.5, 2.6, eps, m) - 1), 5) for eps in (2, 5, 41)] for m in (0, 1)])


def needle(aspect):
    """Depolarization factors of a long spheroid, along its axis and sideways."""
    e = math.sqrt(1 - aspect ** -2)
    along = (1 - e * e) / e ** 2 * (math.atanh(e) / e - 1)
    return along, (1 - along) / 2


def gold(profiles, aspect=8, height=1.0, loss=0.0):
    """Force on a gold needle. A perfect flat plane attracts a needle polarized only along the axis with 0.375."""
    x, w = np.polynomial.legendre.leggauss(10)
    angle, body, total = (x + 1) * math.pi / 4, Surface(profiles), 0.0
    along, sideways = needle(aspect)
    for m, factor, copies in ((0, along, 1), (1, sideways, 2)):
        # The variable is the imaginary frequency in units of the plasma frequency.
        xi = math.sqrt(factor) * np.tan(angle)
        square = xi * (xi + loss / PLASMA)
        weight = w * math.sqrt(factor) / np.cos(angle) ** 2 / (square + factor)
        total += copies * (weight * body.force(m, 1 + 1 / square, height)).sum()
    return total * math.sqrt(along) / 2


def perfect(profiles, aspect=None):
    """The same with perfectly conducting bodies. Without an aspect, the needle has no sideways polarizability."""
    body = Surface(profiles)
    force = body.force(0, 1e4)[0]
    if aspect:
        along, sideways = needle(aspect)
        force += 2 * math.sqrt(along / sideways) * body.force(1, 1e4)[0]
    return force


def _spread(length, first, step):
    s, d = [0.0], min(first, step)
    while s[-1] < length / 2:
        s.append(s[-1] + d)
        d = min(1.5 * d, step)
    s = np.array(s) / s[-1] / 2
    return np.concatenate([s, 1 - s[-2::-1]])


def sheet(inner, width, top, thickness, step):
    """Closed profile of a ring-shaped sheet. top and thickness are given at five places and joined smoothly."""
    knots = (0, 0.12, 0.35, 0.65, 1)
    a, b = thickness[0] / 2, thickness[-1] / 2
    s = _spread(width - a - b, 0.1 * min(1, 2 * step), step)
    r, up = inner + a + (width - a - b) * s, PchipInterpolator(knots, top)(s)
    low = up - PchipInterpolator(knots, thickness)(s)
    turn = np.linspace(0, math.pi, int(5 + 2 / step))[1:-1]

    def cap(k, radius, start):
        return np.stack([r[k] + radius * np.cos(turn + start), (up[k] + low[k]) / 2 + radius * np.sin(turn + start)], 1)
    p = np.concatenate([np.stack([r, low], 1), cap(-1, b, -math.pi / 2), np.stack([r, up], 1)[::-1], cap(0, a, math.pi / 2)])
    return np.concatenate([p, p[:1]])


def bar(p, q, step, thickness=0.2):
    """Straight sheet of the given thickness between two points of its middle line, with round ends."""
    p, q, half = np.array(p, float), np.array(q, float), thickness / 2
    length = math.hypot(*(q - p))
    u = (q - p) / length
    v, s = np.array([-u[1], u[0]]) * half, _spread(length, half * step, step)[:, None]
    turn = np.linspace(0, math.pi, int(5 + 2 / step))[1:-1, None]

    def cap(centre, sign):
        return centre + sign * (-v * np.cos(turn) + u * half * np.sin(turn))
    out = np.concatenate([p - v + (q - p) * s, cap(q, 1), q + v + (p - q) * s, cap(p, -1)])
    return np.concatenate([out, out[:1]])


def body(design, step, thicker=1.0):
    if "bars" in design:
        return [bar(p, q, step, design["thickness"] * thicker) for p, q in design["bars"]]
    return [sheet(design["inner"], design["width"], design["top"], [t * thicker for t in design["thickness"]], step)]


CASES = {
    "gold plates, gold needle of aspect 8": ("realistic", lambda d: gold(body(d, 0.2))),
    "finer mesh": ("mesh", lambda d: gold(body(d, 0.1))),
    "needle of aspect 6": ("variation", lambda d: gold(body(d, 0.2), aspect=6)),
    "needle of aspect 12": ("variation", lambda d: gold(body(d, 0.2), aspect=12)),
    "gold with losses": ("variation", lambda d: gold(body(d, 0.2), loss=LOSS)),
    "particle at 0.9 of the distance": ("variation", lambda d: gold(body(d, 0.2), height=0.9)),
    "particle at 1.1 times the distance": ("variation", lambda d: gold(body(d, 0.2), height=1.1)),
    "bodies 10 % thicker": ("variation", lambda d: gold(body(d, 0.2, 1.1))),
}
STEPS = {
    "perfect metal, ideal needle, real thickness": ("realistic", lambda d: perfect(body(d, 0.2))),
    "perfect metal, needle of aspect 8, real thickness": ("realistic", lambda d: perfect(body(d, 0.2), 8)),
    "gold, needle of aspect 8, real thickness": ("realistic", lambda d: gold(body(d, 0.2))),
    "finer mesh": ("mesh", lambda d: gold(body(d, 0.1))),
}


def _score(job):
    table, case, design = job
    return float({"cases": CASES, "steps": STEPS}[table][case][1](design))


def cases():
    designs = json.loads((DATA / "designs.json").read_text())
    pairs = {"curved-sheet": ("cases", CASES, "curved sheet", "plate"), "tilted-rings": ("steps", STEPS, "tilted rings", "ideal plate")}
    jobs = [(t, c, designs[n]) for t, table, a, b in pairs.values() for c in table for n in (a, b)]
    with Pool() as pool:
        scores = iter(pool.map(_score, jobs, chunksize=1))
    for name, (_, table, a, b) in pairs.items():
        rows = []
        if name == "tilted-rings":
            rows.append({"name": "infinitely thin perfect metal, ideal needle", "kind": "simple"} | designs["thin sheets"])
        for case, (kind, _) in table.items():
            rows.append({"name": case, "kind": kind, "design": next(scores), "rival": next(scores)})
            # The difference between both meshes stays below this share of the force.
            rows[-1] |= {"design_error": 5e-3 * abs(rows[-1]["design"]), "rival_error": 5e-3 * abs(rows[-1]["rival"])}
        for r in rows:
            print(f"{name:13s} {r['name']:52s} {r['design']:.4e} {r['rival']:.4e}")
        spec = {"name": name, "domain": "vacuum forces", "question": f"Does the {a} repel more than the {b}?",
                "threshold": 0, "cases": rows}
        (DATA / f"{name}.json").write_text(json.dumps(spec, indent=1) + "\n")


def units(distance=50e-9, length=16e-9, aspect=8):
    design = json.loads((DATA / "designs.json").read_text())["curved sheet"]
    volume = math.pi / 6 * length ** 3 / aspect ** 2
    # The unit of force is hbar / (pi d^4) times the integral of the polarizability over imaginary frequencies.
    unit = PLASMA * 1.602177e-19 * volume / (8 * math.pi * math.sqrt(needle(aspect)[0]) * distance ** 4)
    force = unit * gold(body(design, 0.2), aspect)
    print(f"force {force:.2e} N, attraction of a flat perfect plane on the same needle polarized only along the axis {0.375 * unit:.2e} N")
    print(f"force / weight of the needle {force / (19300 * volume * 9.81):.0f}")
    print(f"force * distance / thermal energy at 300 K {force * distance / (1.380649e-23 * 300):.1e}")


def _decode(x):
    return {"inner": math.exp(x[0]), "width": math.exp(x[1]), "top": [-abs(v) for v in x[2:7]],
            "thickness": [0.2 + abs(v) for v in x[7:12]]}


def _cost(x):
    d = _decode(x)
    if d["inner"] + d["width"] > 12 or d["width"] < 1 or d["inner"] < 0.05:
        return 1 + max(0, d["inner"] + d["width"] - 12)
    value = -1e4 * gold(body(d, 0.6))
    return value if abs(value) < 50 else 1  # anything larger is a crossed profile


def _climb(seed):
    import cma
    rng, start = np.random.default_rng(seed), time.time()
    if seed % 2:
        inner = rng.uniform(1, 5)
        x = np.r_[math.log(inner), math.log(0.8 * (12 - inner)), rng.uniform(0, 0.6, 5), rng.uniform(0, 0.3, 5)]
    else:
        x = np.r_[math.log(2.75), math.log(9.2), np.zeros(10)]
    es = cma.CMAEvolutionStrategy(x, 0.2 if seed % 2 else 0.05, {"verbose": -9, "seed": seed + 1})
    while not es.stop() and time.time() - start < 100:
        found = es.ask()
        es.tell(found, [_cost(v) for v in found])
    return es.result.fbest, es.result.evaluations, _decode([float(v) for v in es.result.xbest])


def search():
    with Pool(4) as pool:
        for cost, tried, d in sorted(pool.map(_climb, range(4)), key=lambda r: r[0]):
            print(round(-cost, 4), "finer", round(1e4 * gold(body(d, 0.2)), 4), tried, json.dumps(d))


if __name__ == "__main__":
    {"sphere": check_sphere, "cases": cases, "units": units, "search": search}[sys.argv[1]]()
