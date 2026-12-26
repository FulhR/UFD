"""Magnetic cage whose field never vanishes inside. See HOLE_FREE_CAGE.md.

python -m benchmarks.holefree score                 the stored designs and rivals, measured again on a fine mesh
python -m benchmarks.holefree search A 1 6 100 FILE  search again: case, symmetry, orders, seed (about a minute)
python -m benchmarks.holefree draw FILE.png          needs matplotlib

Units: wall radius 1, largest field at the conductors 1, mu0 = 1. Needs NumPy and SciPy.
A layer of conductor from r0 to r1 has the current density J = (1/r) r^ x grad psi, with grad on the unit sphere. The windings follow
the level lines of psi. In spherical harmonics the field of such a layer is known in closed form, also inside the conductor.
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import BSpline
from scipy.optimize import minimize
from scipy.special import logsumexp

DATA = Path(__file__).with_name("holefree") / "designs.json"
CASES = {"A": (1.1, 1.6, 0.02), "B": (1.15, 1.75, 0.02), "C": (1.3, 1.9, 0.02), "D": (1.1, 1.6, 0.1)}
CURRENT = 7.54  # 600 A/mm2 with 5 T and a wall of 5 cm
OPENING = np.radians(15)
RADII = (.06, .15, .27, .4, .53, .65, .76, .86, .94)


# ---------------------------------------------------------------- fields

def legendre(top, angle):
    """P_lm(cos angle), its derivative and sin(angle). The mean square over the sphere of P_lm cos(m phi) is one."""
    x, s = np.cos(angle), np.maximum(np.sin(angle), 1e-7)
    p = np.zeros((top + 2, top + 2, len(angle)))
    p[0, 0] = 1
    for m in range(1, top + 2):
        p[m, m] = p[m - 1, m - 1] * s * np.sqrt((2 * m + 1) / (2 * m) if m > 1 else 3.0)
    for m in range(top + 1):
        p[m + 1, m] = np.sqrt(2 * m + 3) * x * p[m, m]
        for l in range(m + 2, top + 2):
            a = np.sqrt((4 * l * l - 1) / (l * l - m * m))
            p[l, m] = a * (x * p[l - 1, m] - np.sqrt(((l - 1) ** 2 - m * m) / (4 * (l - 1) ** 2 - 1)) * p[l - 2, m])
    d = np.zeros((top + 1, top + 1, len(angle)))
    for l in range(1, top + 1):
        for m in range(l + 1):
            below = np.sqrt((l * l - m * m) * (2 * l + 1) / (2 * l - 1)) * p[l - 1, m] if l > m else 0
            d[l, m] = (l * x * p[l, m] - below) / s
    return p[:top + 1, :top + 1], d, s


class Modes:
    """Harmonics that repeat `fold` times around the axis and are even in phi."""

    def __init__(self, fold, top):
        self.fold, self.top = fold, top
        pairs = [(l, m) for m in range(0, top + 1, fold) for l in range(max(1, m), top + 1)]
        self.l, self.m = np.array(pairs).T

    def tables(self, t, f):
        """Y, dY/dt and dY/df / sin t at every point, one column per mode."""
        angles, back = np.unique(t, return_inverse=True)
        p, d, s = legendre(self.top, angles)
        phase = np.outer(f, self.m)
        value, slope = p[self.l, self.m][:, back].T, d[self.l, self.m][:, back].T
        return value * np.cos(phase), slope * np.cos(phase), -value * np.sin(phase) * self.m / s[back][:, None]

    def radial(self, r, r0, r1):
        """Factors of the radial and tangential field at radius r for psi = Y in the layer from r0 to r1."""
        l, cut = self.l.astype(float), min(max(r, r0), r1)
        other = np.where(l == 1, 1, l - 1)
        above = np.where(l == 1, np.log(r1 / cut), ((r / cut) ** (l - 1) - (r / r1) ** (l - 1)) / other)
        below = ((cut / r) ** (l + 2) - (r0 / r) ** (l + 2)) / (l + 2) if r > r0 else 0 * l
        a, b = (l + 1) / (2 * l + 1) * above, l / (2 * l + 1) * below
        return -(l * a + (l + 1) * b), b - a


def frame(t, f):
    st, ct, sf, cf = np.sin(t), np.cos(t), np.sin(f), np.cos(f)
    return np.c_[st * cf, st * sf, ct], np.c_[ct * cf, ct * sf, -st], np.c_[-sf, cf, 0 * f]


def spiral(n, fold):
    """Even directions over one half sector, which is enough because of the symmetry, and both poles."""
    i = np.arange(n) + 0.5
    return (np.r_[1e-4, np.pi - 1e-4, np.arccos(1 - 2 * i / n)],
            np.r_[0.1, 0.1, (i * (np.sqrt(5) - 1) / 2 % 1) * np.pi / fold])


def ball(n, fold):
    t, f = spiral(n, fold)
    return frame(t, f)[0] * (((np.arange(len(t)) + 0.5) * 0.7548776662 % 1) ** (1 / 3))[:, None]


# ---------------------------------------------------------------- free currents

def splines(knots, step, opening=OPENING):
    """Cubic splines that vanish at both openings. With `step`, also one that joins 0 to 1: a ring current."""
    line = np.r_[[opening] * 3, np.linspace(opening, np.pi - opening, knots + 2), [np.pi - opening] * 3]
    n = len(line) - 4
    out = [lambda t, b=BSpline(line, np.eye(n)[i], 3, extrapolate=False): np.nan_to_num(b(t)) for i in range(2, n - 2)]
    if step:
        ramp = BSpline(line, np.r_[np.zeros(n // 2), np.ones(n - n // 2)], 3, extrapolate=False)
        out.append(lambda t: np.where(t >= np.pi - opening, 1.0, np.nan_to_num(ramp(t))))
    return out


class Cage:
    """Responses of every unknown at the wall, inside and in the conductor.

    form = (symmetry, orders, knots, layers), and the opening in degrees if it is not 15. A point is (three components, one column per unknown)."""

    def __init__(self, case, form, top=28, wall=400, inside=900, shell=900, levels=7):
        a, b, self.floor = case
        fold, orders, knots, layers, *opening = self.form = form
        opening = np.radians(opening[0]) if opening else OPENING
        self.modes = modes = Modes(fold, top)
        edges = np.linspace(a, b, layers + 1)
        self.layers = list(zip(edges[:-1], edges[1:]))
        x, w = np.polynomial.legendre.leggauss(3 * top + 30)
        t = np.arccos(x)
        p = legendre(top, t)[0]
        ts, fs = spiral(shell, fold)
        columns, slopes, h = [], [], 1e-4
        for m in range(0, orders * fold + 1, fold):
            chosen = modes.m == m
            for s in splines(knots, m == 0, opening):
                c = np.zeros(len(modes.l))
                c[chosen] = p[modes.l[chosen], m] @ (w * s(t)) / (4 if m else 2)  # mean of psi Y over the sphere
                columns.append(c)
                slopes.append(np.stack([(s(ts + h) - s(ts - h)) / 2 / h * np.cos(m * fs), -m * s(ts) * np.sin(m * fs) / np.sin(ts),
                                        0 * ts], 1))
        self.psi, slopes = np.array(columns).T, np.stack(slopes, 2)

        def rows(tables, r):
            parts = []
            for r0, r1 in self.layers:
                u, v = modes.radial(r, r0, r1)
                parts.append(np.stack([(tables[0] * u) @ self.psi, (tables[1] * v) @ self.psi, (tables[2] * v) @ self.psi], 1))
            return np.concatenate(parts, 2)
        self.wall = rows(modes.tables(*spiral(wall, fold)), 1.0)
        self.centre = self.wall[:1] * 0 + rows(tuple(q[:1] for q in modes.tables(*spiral(20, fold))), 1e-3)
        self.inside = np.concatenate([rows(modes.tables(*spiral(max(20, int(inside * r * r / 3.3)), fold)), r) for r in RADII])
        tables = modes.tables(ts, fs)
        field = np.concatenate([rows(tables, r) for r in np.linspace(a, b, levels)])
        none = np.zeros_like(slopes)
        current = [np.concatenate([slopes / r0 / CURRENT if i == k else none for i in range(layers)], 2)
                   for k, (r0, _) in enumerate(self.layers)]
        self.fields, self.limit = len(field), np.concatenate([field, *current])
        self.size = np.sqrt((self.limit ** 2).sum(1).max(0))
        self.use(self.size)

    def use(self, size):
        """Measure every unknown in units of its own largest effect."""
        self.wall, self.inside, self.limit, self.centre = (q / size for q in (self.wall, self.inside, self.limit, self.centre))
        self.size = size
        l, parts = self.modes.l.astype(float), []
        for r0, r1 in self.layers:
            up = np.where(l == 1, np.log(r1 / r0), (r0 ** (1 - l) - r1 ** (1 - l)) / np.where(l == 1, 1, l - 1))
            parts.append(self.psi * ((l + 1) / (2 * l + 1) * up)[:, None])
        self._inner = np.concatenate(parts, 1) / size

    def rows(self, points):
        """Responses at any point inside the wall, in Cartesian components."""
        r = np.maximum(np.linalg.norm(points, axis=1), 1e-6)
        t, f = np.arccos(np.clip(points[:, 2] / r, -1, 1)), np.arctan2(points[:, 1], points[:, 0])
        y, power = self.modes.tables(t, f), r[:, None] ** (self.modes.l - 1.0)
        parts = -(y[0] * power * self.modes.l) @ self._inner, -(y[1] * power) @ self._inner, -(y[2] * power) @ self._inner
        return sum(e[:, :, None] * part[:, None, :] for e, part in zip(frame(t, f), parts))

    def lowest(self, c, points, keep=40, steps=25):
        """Descend from the lowest samples to the true minima of |F| in the ball. Sampling alone misses narrow holes."""
        value = np.linalg.norm(self.rows(points) @ c, axis=1)
        order = np.argsort(value)[:keep]
        x, value, reach, h = points[order].copy(), value[order], np.full(len(order), 0.03), 1e-4
        for _ in range(steps):
            field = self.rows(x) @ c
            slope = np.stack([(self.rows(x + h * e) @ c - self.rows(x - h * e) @ c) / 2 / h for e in np.eye(3)], 2)
            down = np.einsum("pij,pi->pj", slope, field)
            damp = (np.linalg.norm(down, axis=1) + 1e-12) / reach
            y = x - np.linalg.solve(np.einsum("pij,pik->pjk", slope, slope) + damp[:, None, None] * np.eye(3), down[..., None])[..., 0]
            y /= np.maximum(np.linalg.norm(y, axis=1), 1)[:, None]
            new = np.linalg.norm(self.rows(y) @ c, axis=1)
            better = new < value
            x[better], value[better] = y[better], new[better]
            reach = np.where(better, reach * 2, reach / 4)
        return x, value

    def measure(self, c, points, **options):
        """(depth, lowest field inside, lowest field at the wall), for a limit of one, and where the lowest points are."""
        top = np.linalg.norm(self.limit @ c, axis=1).max()
        wall = np.linalg.norm(self.wall @ c, axis=1).min() / top
        x, low = self.lowest(c, points, **options)
        return wall - low.min() / top, low.min() / top, wall, x

    def smooth(self, c, p, weight):
        """Minus the depth, with smooth extremes, plus a penalty below the floor, and the gradient."""
        found = []
        for rows, sign in ((self.wall, -1), (self.inside, -1), (self.limit, 1)):
            v = np.tensordot(rows, c, 1)
            q = (v ** 2).sum(1) + 1e-16
            logs = sign * p / 2 * np.log(q)
            total = logsumexp(logs)
            found.append((sign * total / p, (v * (np.exp(logs - total) / q)[:, None]).ravel() @ rows.reshape(-1, rows.shape[2])))
        (wall, dwall), (low, dlow), (top, dtop) = found
        middle = (self.centre @ c)[0]
        size = np.sqrt(middle @ middle + 1e-16)
        s, n = np.exp(wall - top), size / np.exp(top)
        value, slope = n - s, middle @ self.centre[0] / size / np.exp(top) - n * dtop - s * (dwall - dtop)
        lack = np.log(self.floor) - (low - top)
        if lack > 0:
            value, slope = value + weight * lack ** 2, slope + 2 * weight * lack * (dtop - dlow)
        return value, slope

    def climb(self, c, levels, steps):
        """levels: (sharpness, weight of the floor, floor). The floor starts high, or the search falls into cages with a hole."""
        for p, weight, self.floor in levels:
            c = minimize(self.smooth, c / np.linalg.norm(c), args=(p, weight), jac=True, method="L-BFGS-B",
                         options={"maxiter": steps, "maxcor": 30}).x
        return c


def polish(case, form, c, rounds=5):
    """Search again with the worst points of a finer mesh and with the holes that the descent finds. c in natural units."""
    floor = case[2]
    fine, cage = Cage(case, form, 44, 1500, 300, 2000, 11), Cage(case, form, 44)
    cage.wall, cage.inside, cage.limit, cage.centre = (q * cage.size for q in (cage.wall, cage.inside, cage.limit, cage.centre))
    cage.use(fine.size)
    c, points, best = c * fine.size, ball(6000, form[0]), (-9.0, None)
    for step in range(rounds + 1):
        depth, low, wall, x = fine.measure(c, points)
        if low >= 0.95 * floor and depth > best[0]:
            best = depth, c / fine.size
        if step < rounds:
            worst = np.argsort(-np.linalg.norm(fine.limit @ c, axis=1))[:200]
            weak = np.argsort(np.linalg.norm(fine.wall @ c, axis=1))[:120]
            cage.limit = np.concatenate([cage.limit, fine.limit[worst]])
            cage.wall = np.concatenate([cage.wall, fine.wall[weak]])
            cage.inside = np.concatenate([cage.inside, fine.rows(x)])
            c = cage.climb(c, ((600, 20, floor), (2000, 100, floor)), 150)
    return best


def search(case, form, seed, starts=6):
    floor, rng, found = case[2], np.random.default_rng(seed), []
    cage, points = Cage(case, form), ball(3000, form[0])
    cage.inside = np.concatenate([cage.inside, cage.rows(ball(1500, form[0]))])
    for _ in range(starts):
        c = cage.climb(rng.normal(size=len(cage.size)),
                       ((10, 1, .3), (20, 1, .2), (40, 2, .1), (80, 3, .05), (150, 5, floor)), 80)
        depth, low, _, _ = cage.measure(c, points)
        found.append((depth - (low < 0.3 * floor), c / cage.size))
    found.sort(key=lambda q: -q[0])
    return max((polish(case, form, c) for _, c in found[:2]), key=lambda q: q[0])


def degree(cage, c, rows=300, columns=600):
    """How many times the direction of the field covers the sphere of directions, over the wall. It is 0 without zeros inside."""
    t, f = np.meshgrid(np.linspace(1e-4, np.pi - 1e-4, rows), np.linspace(0, 2 * np.pi, columns + 1), indexing="ij")
    b = np.concatenate([cage.rows(q) @ c for q in np.array_split(frame(t.ravel(), f.ravel())[0], 40)])
    b = (b / np.linalg.norm(b, axis=1)[:, None]).reshape(rows, columns + 1, 3)
    total = 0.0
    for u, v, w in ((b[:-1, :-1], b[1:, :-1], b[1:, 1:]), (b[:-1, :-1], b[1:, 1:], b[:-1, 1:])):
        total += 2 * np.arctan2((u * np.cross(v, w)).sum(2), 1 + (u * v).sum(2) + (v * w).sum(2) + (w * u).sum(2)).sum()
    return total / 4 / np.pi


def fine_score(case, form, c):
    cage = Cage(case, form, 60, 6000, 200, 7000, 31)
    c = np.asarray(c) * cage.size
    depth, low, wall, _ = cage.measure(c, ball(20000, form[0]), keep=200, steps=40)
    return cage, c, {"depth": depth, "lowest": low, "wall": wall, "degree": degree(cage, c)}


def draw(data, path):
    """Left: the windings of both layers in case A. Right: |F| in two sections of the cage, free form above and rival below."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from benchmarks.holefree_check import anywhere, psi
    from benchmarks.holefree_rivals import Rival
    case, design, known = CASES["A"], data["free"]["A"], data["rivals"]["A"]
    form, numbers = design["form"], design["numbers"]
    cage = Cage(case, form, 44, 20, 30, 20, 2)
    rival = Rival(known["kind"], *case, CURRENT, 60, 5)
    parts = rival.parts(known["numbers"])
    waves = [rival.expand(p) * c for p, _, c in parts]

    def other(points):
        r = np.linalg.norm(points, axis=1)
        y, out = rival.modes.tables(np.arccos(points[:, 2] / r), np.arctan2(points[:, 1], points[:, 0])), []
        for i, radius in enumerate(r):
            u = v = 0
            for wave, (_, (r0, r1), _) in zip(waves, parts):
                a, b = rival.modes.radial(radius, r0, r1)
                u, v = u + a * wave, v + b * wave
            out.append(np.sqrt((y[0][i] @ u) ** 2 + (y[1][i] @ v) ** 2 + (y[2][i] @ v) ** 2))
        return np.array(out)
    around = frame(*spiral(3000, form[0]))[0]
    tops = (np.linalg.norm(anywhere(cage, numbers, around), axis=1).min() / fine_score(case, form, numbers)[2]["wall"],
            other(around).min() / Rival(known["kind"], *case, CURRENT, 80, 10).score(known["numbers"])[2])
    figure = plt.figure(figsize=(12.5, 7.2), facecolor="white")
    t, f = np.meshgrid(np.linspace(0.02, np.pi - 0.02, 181), np.linspace(0, 2 * np.pi, 361), indexing="ij")
    shapes = psi(form, numbers, t.ravel(), f.ravel())[:, 0].reshape(form[3], *t.shape)
    most = np.abs(shapes - shapes.mean()).max()
    for k, name in enumerate(("inner layer", "outer layer")):
        ax = figure.add_subplot(2, 3, 1 + 3 * k)
        ax.contour(np.degrees(f), 90 - np.degrees(t), shapes[k], levels=np.linspace(-most, most, 45) + shapes.mean(), cmap="coolwarm", linewidths=1)
        ax.set(title=f"Windings of the {name}", xlabel="angle around the axis (degrees)", ylabel="latitude (degrees)", xticks=range(0, 361, 90))
    side = np.linspace(-1, 1, 101) + 1e-6
    x, z = np.meshgrid(side, side)
    for row, (name, field) in enumerate((("free form", lambda p: np.linalg.norm(anywhere(cage, numbers, p), axis=1) / tops[0]),
                                         (known["kind"] + " rival", lambda p: other(p) / tops[1]))):
        for column, (plane, points) in enumerate((("plane x-z", np.c_[x.ravel(), 0 * x.ravel() + 1e-6, z.ravel()]),
                                                  ("plane y-z", np.c_[0 * x.ravel() + 1e-6, x.ravel(), z.ravel()]))):
            ax = figure.add_subplot(2, 3, 2 + column + 3 * row)
            value = 5 * field(points).reshape(x.shape)
            value[x ** 2 + z ** 2 > 1] = np.nan
            image = ax.contourf(5 * x, 5 * z, value, levels=np.linspace(0, 5, 21), cmap="viridis")
            ax.contour(5 * x, 5 * z, value, levels=[0.5, 1, 2, 3], colors="white", linewidths=.6)
            ax.set(title=f"{name}, {plane}", aspect="equal", xlabel="cm", ylabel="cm")
            figure.colorbar(image, ax=ax, label="field (T)", shrink=.8)
    figure.tight_layout()
    figure.savefig(path, dpi=160)


def main(argv):
    if argv[0] == "search":
        form = (int(argv[2]), int(argv[3]), 8, 2)
        depth, c = search(CASES[argv[1]], form, int(argv[4]))
        print(argv[1], form, round(float(depth), 4))
        Path(argv[5]).write_text(json.dumps({"case": argv[1], "form": form, "numbers": list(map(float, c))}) + "\n")
        return
    data = json.loads(DATA.read_text())
    if argv[0] == "draw":
        return draw(data, argv[1])
    for name, case in CASES.items():
        got = {kind: fine_score(case, data[kind][name]["form"], data[kind][name]["numbers"])[2]
               for kind in ("free", "smooth", "closed_free", "closed_smooth")}
        depth = {kind: value["depth"] for kind, value in got.items()}
        upright = max(depth["smooth"], *data["rivals"][name]["light_mesh"].values(), *data["rivals"][name]["fine_mesh"].values())
        print(f"{name}: free {depth['free']:.4f} (lowest {got['free']['lowest']:.4f}, degree {got['free']['degree']:+.3f}). "
              f"Best rival with the same openings {upright:.4f}, without openings {depth['closed_smooth']:.4f}. "
              f"Free without openings {depth['closed_free']:.4f}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or ["score"])
