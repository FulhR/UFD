"""Second program for the cage without a hole: no spherical harmonics in the reference. See HOLE_FREE_CAGE.md.

python -m benchmarks.holefree_check            every stored free form, or only the cases given, 2 minutes each. Needs NumPy and SciPy.
python -m benchmarks.holefree_check wires [FILE.csv | rival]    case A with separate wires of 1000 A, and their paths. Needs contourpy
python -m benchmarks.holefree_check alpha      the published ALPHA design of 2006, from straight and circular wires

It integrates the current of every design with the law of Biot and Savart, and compares the field at the wall and inside. In the
conductor it checks the differential laws at random points: div B = 0, curl B = J, and no jump between layers.
"""
import json
import sys

import numpy as np
from scipy.interpolate import BSpline

from benchmarks import holefree as h

OPENING = np.radians(15)


def psi(form, c, t, f):
    """(value, slope in t, slope in f) of the current function of each layer, from the splines and their exact derivatives."""
    fold, orders, knots, layers, *opening = form
    opening = np.radians(opening[0]) if opening else OPENING
    line = np.r_[[opening] * 3, np.linspace(opening, np.pi - opening, knots + 2), [np.pi - opening] * 3]
    n = len(line) - 4
    c, out, k = np.asarray(c).reshape(layers, -1), np.zeros((layers, 3, len(t))), 0
    band = (t > opening) & (t < np.pi - opening)
    for m in range(0, orders * fold + 1, fold):
        shapes = [np.eye(n)[i] for i in range(2, n - 2)]
        if m == 0:
            shapes.append(np.r_[np.zeros(n // 2), np.ones(n - n // 2)])
        for number, shape in enumerate(shapes):
            s = BSpline(line, shape, 3)
            after = 1.0 * (t >= np.pi - opening) if number == n - 4 else 0.0
            value, slope = np.where(band, s(t), after), np.where(band, s.derivative()(t), 0.0)
            out += c[:, k, None, None] * np.stack([value * np.cos(m * f), slope * np.cos(m * f), -m * value * np.sin(m * f)])
            k += 1
    return out


def density(form, c, layer, points):
    r = np.linalg.norm(points, axis=1)
    t, f = np.arccos(points[:, 2] / r), np.arctan2(points[:, 1], points[:, 0])
    slope, (_, et, ef) = psi(form, c, t, f)[layer], h.frame(t, f)
    return (slope[1] / r)[:, None] * ef - (slope[2] / np.sin(t) / r)[:, None] * et


def biot_savart(form, c, a, b, points, deep=6, polar=110, around=160):
    x, w = np.polynomial.legendre.leggauss(polar)
    y, v = np.polynomial.legendre.leggauss(deep)
    half = np.pi / 2 - OPENING
    t, f = (q.ravel() for q in np.meshgrid(np.pi / 2 + half * x, np.arange(around) * 2 * np.pi / around, indexing="ij"))
    area = np.repeat(w * half, around) * 2 * np.pi / around * np.sin(t)
    (er, et, ef), slope, field = h.frame(t, f), psi(form, c, t, f), np.zeros_like(points)
    edges = np.linspace(a, b, form[3] + 1)
    for k, (r0, r1) in enumerate(zip(edges[:-1], edges[1:])):
        unit = slope[k, 1][:, None] * ef - (slope[k, 2] / np.sin(t))[:, None] * et
        for u, q in zip(y, v):
            r = (r0 + r1) / 2 + (r1 - r0) / 2 * u
            source, place = unit * (area * r * q * (r1 - r0) / 2)[:, None], er * r
            for i, point in enumerate(points):
                d = point - place
                field[i] += (np.cross(source, d) / ((d ** 2).sum(1) ** 1.5)[:, None]).sum(0) / 4 / np.pi
    return field


def anywhere(cage, c, points):
    """Field of the first program at any point, also in the conductor. c in natural units."""
    waves = cage.psi @ np.asarray(c).reshape(len(cage.layers), -1).T
    r = np.linalg.norm(points, axis=1)
    t, f = np.arccos(points[:, 2] / r), np.arctan2(points[:, 1], points[:, 0])
    y, axes, out = cage.modes.tables(t, f), h.frame(t, f), np.zeros_like(points)
    for i, radius in enumerate(r):
        u = v = 0
        for k, (r0, r1) in enumerate(cage.layers):
            radial, along = cage.modes.radial(radius, r0, r1)
            u, v = u + radial * waves[:, k], v + along * waves[:, k]
        out[i] = sum((y[j][i] @ w) * axes[j][i] for j, w in enumerate((u, v, v)))
    return out


def check(case, form, numbers, seed=0):
    a, b, _ = case
    rng = np.random.default_rng(seed)
    cage, c, got = h.fine_score(case, form, numbers)
    strength = np.linalg.norm(cage.limit @ c, axis=1)
    top = strength.max()
    got["peak"], got["current"] = strength[:cage.fields].max() / top, strength[cage.fields:].max() / top
    x, low = cage.lowest(c, h.ball(20000, form[0]), keep=200, steps=40)
    points = np.r_[h.frame(*h.spiral(150, 1))[0], x[np.argsort(low)[:10]], h.ball(60, 1)]
    got["integral_difference"] = np.linalg.norm(cage.rows(points) @ c - biot_savart(form, numbers, a, b, points), axis=1).max() / top
    edges, n, e = np.linspace(a, b, form[3] + 1), 60, 1e-4
    layer = rng.integers(0, form[3], n)
    way = h.frame(np.arccos(rng.uniform(-.94, .94, n)), rng.uniform(0, 2 * np.pi, n))[0]
    points = way * (edges[layer] + (edges[layer + 1] - edges[layer]) * rng.uniform(.05, .95, n))[:, None]
    d = np.stack([(anywhere(cage, numbers, points + e * u) - anywhere(cage, numbers, points - e * u)) / 2 / e for u in np.eye(3)], 2)
    curl = np.c_[d[:, 2, 1] - d[:, 1, 2], d[:, 0, 2] - d[:, 2, 0], d[:, 1, 0] - d[:, 0, 1]]
    wanted = np.array([density(form, numbers, layer[i], points[i:i + 1])[0] for i in range(n)])
    largest = np.linalg.norm(wanted, axis=1).max()
    got["div_over_J"] = np.abs(np.trace(d, axis1=1, axis2=2)).max() / largest
    got["curl_error_over_J"] = np.linalg.norm(curl - wanted, axis=1).max() / largest
    got["jump"] = max(np.linalg.norm(anywhere(cage, numbers, way * (r + 1e-6)) - anywhere(cage, numbers, way * (r - 1e-6)), axis=1).max()
                      for r in edges) / top
    depths, floors = [], []
    for _ in range(50):
        z = c * (1 + rng.uniform(-.01, .01, len(c)))
        limit = np.linalg.norm(cage.limit[::7] @ z, axis=1).max()
        hole = cage.lowest(z, x, keep=60, steps=15)[1].min() / limit
        depths.append(np.linalg.norm(cage.wall @ z, axis=1).min() / limit - hole)
        floors.append(hole)
    got["depth_with_1pct_errors"], got["lowest_with_1pct_errors"] = min(depths), min(floors)
    return {k: float(v) for k, v in got.items()}


def wires(case, form, numbers, path=None, amps=1000.0, tesla=5.0, metre=0.05, sheets=5, shortest=0.06):
    """Replace the smooth current by separate closed wires along the level lines of psi. Needs contourpy.

    Loops with less than `shortest` metres of wire are left out, because they cannot be wound. `path` receives every wire in mm."""
    from contourpy import contour_generator
    a, b, _ = case
    opening = np.radians(form[4]) if len(form) > 4 else OPENING
    t, f = np.meshgrid(np.linspace(opening, np.pi - opening, 361), np.linspace(0, 2 * np.pi, 721), indexing="ij")
    shapes, edges = psi(form, numbers, t.ravel(), f.ravel())[:, 0].reshape(form[3], *t.shape), np.linspace(a, b, form[3] + 1)
    cage, c, got = h.fine_score(case, form, numbers)
    top = np.linalg.norm(cage.limit @ c, axis=1).max()
    x, low = cage.lowest(c, h.ball(20000, form[0]), keep=200, steps=40)
    points = np.r_[h.frame(*h.spiral(600, form[0]))[0], x[np.argsort(low)[:20]], h.ball(300, form[0])]
    field, length, turns, dropped, bends, listing = np.zeros_like(points), 0.0, 0, 0, [], []
    unit = tesla / top * metre / (4e-7 * np.pi)  # amperes for one unit of psi times radius
    for k in range(form[3]):
        thick = (edges[k + 1] - edges[k]) / sheets
        step = amps / unit / thick
        lines = contour_generator(f, t, shapes[k])
        for level in np.arange(np.floor(shapes[k].min() / step) + .5, shapes[k].max() / step) * step:
            for line in lines.lines(level):
                way = h.frame(line[:, 1], line[:, 0])[0]
                for i in range(sheets):
                    place = way * (edges[k] + (i + .5) * thick)
                    start, end = place[:-1], place[1:]
                    pieces = np.linalg.norm(end - start, axis=1) * metre
                    if pieces.sum() < shortest:
                        dropped += 1
                        continue
                    length, turns = length + pieces.sum(), turns + 1
                    even = np.arange(0, pieces.sum(), 2e-3)  # points every 2 mm, for the bends and the list
                    run = np.r_[0, np.cumsum(pieces)]
                    smooth_way = np.stack([np.interp(even, run, place[:, q] * metre) for q in range(3)], 1)
                    u, v = smooth_way[2:-2] - smooth_way[:-4], smooth_way[4:] - smooth_way[2:-2]
                    turn = np.arccos(np.clip((u * v).sum(1) / np.linalg.norm(u, axis=1) / np.linalg.norm(v, axis=1), -1, 1))
                    bends.append(4e-3 / turn.max())
                    listing += [f"{k + 1},{i + 1},{turns},{x_:.2f},{y_:.2f},{z_:.2f}" for x_, y_, z_ in smooth_way * 1e3]
                    for j, point in enumerate(points):
                        u, v = start - point, end - point
                        nu, nv = np.linalg.norm(u, axis=1), np.linalg.norm(v, axis=1)
                        factor = (nu + nv) / (nu * nv * (nu * nv + (u * v).sum(1)))
                        field[j] += (np.cross(u, v) * factor[:, None]).sum(0) * step * thick / 4 / np.pi
    smooth = cage.rows(points) @ c
    sign = np.sign((field * smooth).sum())  # the direction in which the level lines are drawn
    size = np.linalg.norm(field, axis=1) / top
    if path:
        with open(path, "w", encoding="utf-8") as file:
            file.write("layer,sheet,wire,x_mm,y_mm,z_mm\n" + "\n".join(listing) + "\n")
    return {"loops": turns, "left_out": dropped, "metres": length, "tightest_bend_mm": min(bends) * 1e3, "bend_below_5mm": int((np.array(bends) < 5e-3).sum()), "wall": size[:602].min(), "lowest": size[602:].min(), "depth": size[:602].min() - size[602:].min(),
            "smooth_depth": got["depth"], "difference": np.linalg.norm(sign * field - smooth, axis=1).max() / top}


def alpha():
    """ALPHA, 2006: 8 layers of octupole wires at 1100 A, two mirror coils of 4 x 30 turns at 750 A, 1 T along the axis."""
    wire, start, end, amps = 1.156e-3, [], [], []

    def add(p, q, current):
        start.append(p), end.append(q), amps.append(current)

    def turn(r, t, z):
        return [r * np.cos(t), r * np.sin(t), z]
    for k, n in enumerate((11, 11, 13, 13, 15, 15, 15, 15)):
        r = 0.025 + wire * (k + 0.5)
        for leg in range(8):
            sign, t = (-1) ** leg, leg * np.pi / 4
            for j in range(n):
                u = t + (j - (n - 1) / 2) * wire / r
                add(turn(r, u, -.175), turn(r, u, .175), sign * 1100)
            for z, way in ((.175, 1), (-.175, -1)):
                for j in range(8):
                    add(turn(r, t + j * np.pi / 32, z), turn(r, t + (j + 1) * np.pi / 32, z), sign * way * 1100 * n / 2)
    for middle in (-.137, .137):
        for k in range(4):
            for j in range(30):
                r, z = .0435 + wire * (k - 1.5), middle + wire * (j - 14.5)
                for s in range(72):
                    add(turn(r, s * np.pi / 36, z), turn(r, (s + 1) * np.pi / 36, z), 750)
    start, end, amps = map(np.array, (start, end, amps))

    def field(p):
        u, v = start - p, end - p
        nu, nv = np.linalg.norm(u, axis=1), np.linalg.norm(v, axis=1)
        factor = amps * (nu + nv) / (nu * nv * (nu * nv + (u * v).sum(1)))
        return np.linalg.norm((np.cross(u, v) * factor[:, None]).sum(0) * 1e-7 + [0, 0, 1])
    low, saddle = field(np.zeros(3)), field(np.array([0, 0, .137]))
    print(f"lowest {low:.3f} T (published 1.09), saddle {saddle:.3f} T (published 2.25), depth {saddle - low:.3f} T (published 1.16)")


if __name__ == "__main__":
    if sys.argv[1:] == ["alpha"]:
        alpha()
    elif sys.argv[1:2] == ["wires"]:
        design = json.loads(h.DATA.read_text())["closed_smooth" if sys.argv[2:3] == ["rival"] else "free"]["A"]
        print({k: float(f"{v:.5g}") for k, v in wires(h.CASES["A"], design["form"], design["numbers"], *[q for q in sys.argv[2:3] if q != "rival"]).items()})
    else:
        for name, design in json.loads(h.DATA.read_text())["free"].items():
            if sys.argv[1:] and name not in sys.argv[1:]:
                continue
            print(name, json.dumps({k: float(f"{v:.4g}") for k, v in check(h.CASES[name], design["form"], design["numbers"]).items()}), flush=True)
