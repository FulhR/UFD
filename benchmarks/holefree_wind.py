"""Cages without a hole that can be wound with separate wires. See HOLE_FREE_WINDING.md.

python -m benchmarks.holefree_wind A free 5 [PATHS.csv]       the first design, which was searched without a limit on the bends
python -m benchmarks.holefree_wind A wound_free 5 [PATHS.csv]  the design with that limit. Also closed_smooth and wound_ioffe, the rivals, and rich_free and rich_ioffe, the second round
python -m benchmarks.holefree_wind A misplaced 0.2             both designs of the second round with every loop moved at random, standard deviation in mm
python -m benchmarks.holefree_wind draw PATHS.csv FILE.png     picture of the wires and of their field. Needs matplotlib
python -m benchmarks.holefree_wind A search FILE.json          search again from the stored first design, a few minutes

A design becomes closed wires along the level lines of psi. Every loop with a tighter bend, in mm, is removed before measuring. If the stored
design has `bands`, they are the currents of its groups of wires. Needs contourpy. Lengths in metres unless said otherwise.
"""
import json
import sys

import numpy as np
from scipy.optimize import minimize

from benchmarks import holefree as h
from benchmarks.holefree_check import psi

METRE, TESLA, MU0 = 0.05, 5.0, 4e-7 * np.pi
BEND, AMPS, SHEETS, STEP, BANDS = 5e-3, 1000.0, 5, 2e-3, 6


def loops(case, form, numbers, top, bend=BEND):
    """Closed level lines of psi, with a point every 2 mm: (layer, sheet, points in metres, tightest bend, level). top: peak field of the smooth design."""
    from contourpy import contour_generator
    opening = np.radians(form[4]) if len(form) > 4 else h.OPENING
    t, f = np.meshgrid(np.linspace(opening, np.pi - opening, 361), np.linspace(0, 2 * np.pi, 721), indexing="ij")
    shapes = psi(form, numbers, t.ravel(), f.ravel())[:, 0].reshape(form[3], *t.shape)
    edges, unit, kept, lost = np.linspace(case[0], case[1], form[3] + 1), TESLA / top * METRE / MU0, [], 0
    for k in range(form[3]):
        thick = (edges[k + 1] - edges[k]) / SHEETS
        step = AMPS / unit / thick
        lines = contour_generator(f, t, shapes[k])
        for level in np.arange(np.floor(shapes[k].min() / step) + .5, shapes[k].max() / step) * step:
            pieces = [q for q in lines.lines(level) if len(q) > 2]
            for line in join(pieces):
                way = h.frame(line[:, 1], line[:, 0])[0]
                for i in range(SHEETS):
                    place = way * (edges[k] + (i + .5) * thick) * METRE
                    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(place, axis=0), axis=1))]
                    n = max(6, int(round(run[-1] / STEP)))
                    even = np.stack([np.interp(np.linspace(0, run[-1], n + 1), run, place[:, q]) for q in range(3)], 1)[:-1]
                    u, v = even - np.roll(even, 2, 0), np.roll(even, -2, 0) - even  # closed, chords of two steps
                    angle = np.arccos(np.clip((u * v).sum(1) / np.linalg.norm(u, axis=1) / np.linalg.norm(v, axis=1), -1, 1))
                    tight = 2 * run[-1] / n / angle.max()
                    if tight < bend:
                        lost += 1
                    else:
                        kept.append((k, i, even, tight, float(level)))
    return kept, lost


def join(pieces):
    """The map ends at phi = 0 and 2 pi, so a line that crosses it comes in open pieces. Put them together."""
    closed = [q for q in pieces if np.allclose(q[0], q[-1])]
    loose = [q for q in pieces if not np.allclose(q[0], q[-1])]
    while loose:
        path = loose.pop()
        while True:
            end = path[-1]
            gap = [(abs((q[0, 0] - end[0] + np.pi) % (2 * np.pi) - np.pi) + abs(q[0, 1] - end[1]), i) for i, q in enumerate(loose)]
            gap.append((abs((path[0, 0] - end[0] + np.pi) % (2 * np.pi) - np.pi) + abs(path[0, 1] - end[1]), -1))
            size, i = min(gap)
            if size > 1e-6:
                raise ValueError(f"a level line does not close: gap {size:.2g}")
            if i < 0:
                closed.append(path)
                break
            path = np.concatenate([path, loose.pop(i)])
    return closed


def wire_field(start, end, amps, points, core=0.0):
    """Biot-Savart of straight pieces, in tesla. `core` softens the wires, to measure the field where they are."""
    out = np.zeros_like(points)
    for i in range(0, len(points), 16):
        u, v = start - points[i:i + 16, None], end - points[i:i + 16, None]
        nu, nv = np.sqrt((u * u).sum(2) + core ** 2), np.sqrt((v * v).sum(2) + core ** 2)
        w = amps * (nu + nv) / (nu * nv * (nu * nv + (u * v).sum(2)) + 1e-30)
        cross = np.stack([u[..., 1] * v[..., 2] - u[..., 2] * v[..., 1], u[..., 2] * v[..., 0] - u[..., 0] * v[..., 2],
                          u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]], 2)
        out[i:i + 16] = (cross * w[..., None]).sum(1) * MU0 / 4 / np.pi
    return out


class Bent(h.Cage):
    """A cage whose search also limits the curvature of the level lines of psi, where there is current."""

    def __init__(self, case, form, radius, points=1500, **mesh):
        super().__init__(case, form, **mesh)
        self.tightest, self.bend_weight = METRE / radius, 0.0  # curvature at a wall of radius 1
        fold, orders, knots, _, *opening = form
        opening = np.radians(opening[0]) if opening else h.OPENING
        t, f = (q[2:] for q in h.spiral(points, fold))
        inside = (t > opening) & (t < np.pi - opening)
        t, f = t[inside], f[inside]
        s, cot, e, columns = np.sin(t), 1 / np.tan(t), 1e-3, []
        for m in range(0, orders * fold + 1, fold):
            for shape in h.splines(knots, m == 0, opening):
                v, up, down = shape(t), shape(t + e), shape(t - e)
                d, dd, cos, sin = (up - down) / 2 / e, (up - 2 * v + down) / e ** 2, np.cos(m * f), np.sin(m * f)
                columns.append(np.stack([d * cos, -m * v * sin / s, dd * cos, (-m * d * sin + cot * m * v * sin) / s,
                                         -m * m * v * cos / s ** 2 + cot * d * cos]))
        self.slopes = np.array(columns).transpose(1, 2, 0)  # gradient (2) and Hessian (3) on the unit sphere

    def smooth(self, c, p, weight):
        value, slope = super().smooth(c, p, weight)
        if not self.bend_weight:
            return value, slope
        limit = np.tensordot(self.limit, c, 1)
        size = (limit ** 2).sum(1)
        i, top = size.argmax(), np.sqrt(size.max())
        dtop, units = limit[i] @ self.limit[i] / top, c / self.size / top
        excess, pull = 0.0, []
        for (r0, _), u in zip(self.layers, units.reshape(len(self.layers), -1)):
            g1, g2, a1, a2, a3 = self.slopes @ u
            rr = g1 * g1 + g2 * g2 + 1e-12
            r = np.sqrt(rr)
            n = a1 * g2 * g2 - 2 * a2 * g1 * g2 + a3 * g1 * g1  # second derivative along the line, times r^2
            over = np.maximum(0, np.abs(n) / rr - self.tightest * r0 * r)
            excess += (over ** 2).mean()
            z, sign = 2 * over / len(over), np.sign(n)
            parts = (sign * ((2 * a3 * g1 - 2 * a2 * g2) / rr - 2 * n * g1 / rr ** 2) - self.tightest * r0 * g1 / r,
                     sign * ((2 * a1 * g2 - 2 * a2 * g1) / rr - 2 * n * g2 / rr ** 2) - self.tightest * r0 * g2 / r,
                     sign * g2 * g2 / rr, -2 * sign * g1 * g2 / rr, sign * g1 * g1 / rr)
            pull.append(sum((z * q) @ rows for q, rows in zip(parts, self.slopes)))
        pull = np.concatenate(pull)
        return value + self.bend_weight * excess, slope + self.bend_weight * (pull / self.size / top - (pull @ units) / top * dtop)


def search(case, form, numbers, radius=9e-3, weight=0.1, floor=1.3):
    """Start from a design and give way to the bends little by little. `floor` leaves room for the loops that will be removed."""
    cage = Bent(case, form, radius)
    cage.inside = np.concatenate([cage.inside, cage.rows(h.ball(1500, form[0]))])
    c, low = np.array(numbers) * cage.size, floor * case[2]
    for cage.bend_weight in (weight / 100, weight / 10, weight, weight):
        c = cage.climb(c, ((100, 5, low), (400, 20, low)), 150)
    return c / cage.size


def bands(kept, layers):
    """The group of every loop: six bands of consecutive level lines per layer."""
    groups = []
    for layer in range(layers):
        lines = sorted({q[4] for q in kept if q[0] == layer})
        groups.append({level: layer * BANDS + min(BANDS - 1, i * BANDS // len(lines)) for i, level in enumerate(lines)})
    return [groups[q[0]][q[4]] for q in kept]


def measure(case, form, numbers, bend=BEND, path=None, currents=None, misplaced=0.0, seed=0):
    """Depth of the design made of separate wires, over the larger of the peak field at the wires and 5 T.

    misplaced: every loop moves by a random vector with this standard deviation in each direction."""
    cage, c, got = h.fine_score(case, form, numbers)
    top = np.linalg.norm(cage.limit @ c, axis=1).max()
    kept, lost = loops(case, form, numbers, top, bend)
    start, end = np.concatenate([q[2] for q in kept]), np.concatenate([np.roll(q[2], -1, 0) for q in kept])
    start, end = (q + np.repeat(np.random.default_rng(seed).normal(0, misplaced, (len(kept), 3)), [len(w[2]) for w in kept], 0) for q in (start, end))
    share = [(currents or {}).get(str(g), 1.0) for g in bands(kept, form[3])]
    amps = AMPS * np.concatenate([np.full(len(q[2]), v) for q, v in zip(kept, share)])

    def strength(points, core=0.0):
        return np.linalg.norm(wire_field(start, end, amps, points * METRE, core), axis=1) / TESLA
    at_wall = strength(h.frame(*h.spiral(500, form[0]))[0]).min()
    x, low = cage.lowest(c, h.ball(20000, form[0]), keep=200, steps=40)
    seeds = np.r_[x[np.argsort(low)[:40]], h.ball(1500, form[0])]
    inside = strength(seeds)
    lowest = inside.min()
    for i in np.argsort(inside)[:8]:  # the weakest point moves when loops are removed, so descend again
        first = np.r_[[seeds[i]], seeds[i] + 0.05 * np.eye(3)]
        lowest = min(lowest, minimize(lambda p: strength(p[None] / max(1, np.linalg.norm(p)))[0], seeds[i], method="Nelder-Mead",
                                      options={"maxfev": 90, "xatol": 1e-3, "fatol": 1e-5, "initial_simplex": first}).fun)
    chosen = np.random.default_rng(1).choice(len(start), 4000, replace=False)
    peak = strength(start[chosen] / METRE, core=0.6e-3).max()
    if path:
        with open(path, "w", encoding="utf-8") as file:
            file.write("layer,sheet,wire,amperes,x_mm,y_mm,z_mm\n")
            for number, (q, v) in enumerate(zip(kept, share), 1):
                file.writelines(f"{q[0] + 1},{q[1] + 1},{number},{v * AMPS:.1f},{a:.2f},{b:.2f},{z:.2f}\n" for a, b, z in q[2] * 1e3)
    return {"smooth": got["depth"], "loops": len(kept), "removed": lost, "metres": float(np.linalg.norm(end - start, axis=1).sum()),
            "tightest_mm": min(q[3] for q in kept) * 1e3, "wall": at_wall, "lowest": lowest, "peak": peak,
            "depth": (at_wall - lowest) / max(1, peak)}


def draw(paths, picture):
    """The wires of each layer in space, and the field that the wires of the file make in two sections."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = np.genfromtxt(paths, delimiter=",", skip_header=1)
    cuts = np.flatnonzero(np.diff(rows[:, 2])) + 1
    wires = np.split(rows, cuts)
    start, end = rows[:, 4:] / 1e3, np.concatenate([np.roll(w[:, 4:], -1, 0) for w in wires]) / 1e3
    figure = plt.figure(figsize=(12.5, 11), facecolor="white")
    layers = int(rows[:, 0].max())
    for k, color in enumerate(("#2a5fa5", "#c4572e", "#2f8557", "#7a4fa3")[:layers]):
        ax = figure.add_subplot(2, layers, 1 + k, projection="3d")
        eye = np.array([np.cos(np.radians(20)) * np.cos(np.radians(-50)), np.cos(np.radians(20)) * np.sin(np.radians(-50)), np.sin(np.radians(20))])
        for w in wires:
            if w[0, 0] == k + 1 and w[0, 1] == SHEETS:
                line = np.r_[w, w[:1]][:, 4:]
                front = line @ eye > 0
                ax.plot(*np.where(front, line.T, np.nan), color=color, lw=1.1)
                ax.plot(*np.where(front, np.nan, line.T), color=color, lw=.6, alpha=.18)
        ax.set(title=f"Wires of layer {k + 1}, outermost of {SHEETS} sheets", xlabel="x (mm)", ylabel="y (mm)", zlabel="z (mm)")
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(20, -50)
    side = np.linspace(-1, 1, 81) + 1e-6
    x, z = np.meshgrid(side, side)
    inside = x ** 2 + z ** 2 <= 1
    for k, name in enumerate(("x-z", "y-z")):
        points = np.stack([x[inside], 0 * x[inside], z[inside]] if k == 0 else [0 * x[inside], x[inside], z[inside]], 1) * METRE
        value = np.full(x.shape, np.nan)
        value[inside] = np.linalg.norm(wire_field(start, end, rows[:, 3], points), axis=1)
        ax = figure.add_subplot(2, 2, 3 + k)
        image = ax.contourf(50 * x, 50 * z, value, levels=np.linspace(0, 5, 21), cmap="viridis")
        ax.contour(50 * x, 50 * z, value, levels=[0.5, 1, 2, 3], colors="white", linewidths=.7)
        ax.set(title=f"Field of the wires, plane {name}", aspect="equal", xlabel=f"{name[0]} (mm)", ylabel="z (mm)")
        figure.colorbar(image, ax=ax, label="field (T)")
    figure.tight_layout()
    figure.savefig(picture, dpi=130)


if __name__ == "__main__":
    if sys.argv[1] == "draw":
        draw(*sys.argv[2:4])
        sys.exit()
    name, kind, last = sys.argv[1:4]
    data = json.loads(h.DATA.read_text())
    if kind == "search":
        first = data["free"][name]
        design = {"form": first["form"], "numbers": [float(f"{v:.9g}") for v in search(h.CASES[name], first["form"], first["numbers"])]}
        with open(last, "w", encoding="utf-8") as out:
            json.dump(design, out)
        print({k: float(f"{v:.4g}") for k, v in measure(h.CASES[name], design["form"], design["numbers"]).items()})
    elif kind == "misplaced":
        for kind in ("rich_free", "rich_ioffe"):
            q = data[kind][name]
            for seed in range(3):
                found = measure(h.CASES[name], q["form"], q["numbers"], currents=q.get("bands"), misplaced=float(last) / 1e3, seed=seed)
                print(kind, seed, {k: float(f"{found[k]:.4g}") for k in ("depth", "lowest", "wall", "peak")}, flush=True)
    else:
        stored = data[kind][name]
        found = measure(h.CASES[name], stored["form"], stored["numbers"], float(last) / 1e3, *sys.argv[4:5], currents=stored.get("bands"))
        print({k: float(f"{v:.4g}") for k, v in found.items()})
