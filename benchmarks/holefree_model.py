"""A copper model of the cage without a hole, to test its field with a cheap sensor. See HOLE_FREE_MODEL.md.

python -m benchmarks.holefree_model check          the field of the real wire, with its joints, and what errors of assembly do. About two minutes
python -m benchmarks.holefree_model parts DIR      shells with grooves (STL), wire paths and the table of points to measure (CSV)
python -m benchmarks.holefree_model draw FILE.png  picture of the four coils and of the parts. Needs matplotlib

Needs NumPy, SciPy and contourpy. Lengths in metres unless said otherwise.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.spatial import cKDTree

from benchmarks import holefree as h
from benchmarks.holefree_check import psi
from benchmarks.holefree_wind import METRE, MU0, join, wire_field

CASE, STEPS, AMPS = "A", 16, 5.0  # STEPS: current steps over the layer with most turns
GROOVE, DEPTH, ABOVE = 1.3e-3, 1.35e-3, 0.75e-3  # groove width and depth, surface above the wire centre
INNER = 57e-3, 64.3e-3  # inner radius of the shells. The second leaves 2.3 mm over the first for the leads
LIFT = 1.5e-3  # the return lead runs this far above the wires that it crosses


def turns():
    """One sheet per layer. Every turn: (layer, level, points, tightest bend in mm). Also the step of current and the peak field per ampere."""
    from contourpy import contour_generator
    q, case = json.loads(h.DATA.read_text())["wound_free"][CASE], h.CASES[CASE]
    form = q["form"]
    t, f = np.meshgrid(np.linspace(h.OPENING, np.pi - h.OPENING, 361), np.linspace(0, 2 * np.pi, 721), indexing="ij")
    thick = (case[1] - case[0]) / form[3]
    flow = psi(form, q["numbers"], t.ravel(), f.ravel())[:, 0].reshape(form[3], *t.shape) * thick
    step, out = max(np.ptp(k) for k in flow) / STEPS, []
    for layer, map_ in enumerate(flow):
        lines = contour_generator(f, t, map_)
        for level in np.arange(np.floor(map_.min() / step) + .5, map_.max() / step) * step:
            for line in join([p for p in lines.lines(level) if len(p) > 2]):
                place = h.frame(line[:, 1], line[:, 0])[0] * (case[0] + (layer + .5) * thick) * METRE
                run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(place, axis=0), axis=1))]
                n = max(8, int(run[-1] / 1e-3))
                even = np.stack([np.interp(np.linspace(0, run[-1], n + 1), run, place[:, i]) for i in range(3)], 1)[:-1]
                u, v = even - np.roll(even, 3, 0), np.roll(even, -3, 0) - even
                angle = np.arccos(np.clip((u * v).sum(1) / np.linalg.norm(u, axis=1) / np.linalg.norm(v, axis=1), -1, 1))
                out.append((layer, level, even, 3e3 * run[-1] / n / angle.max()))
    cage, c, _ = h.fine_score(case, form, q["numbers"])
    return out, step, np.linalg.norm(cage.limit @ c, axis=1).max() / step * MU0 / METRE


def coils(loops, step):
    """Lists of turns that lie next to each other: each list is wound as one spiral."""
    trees, after, before = [cKDTree(q[2]) for q in loops], {}, {}

    def apart(i, j):  # largest distance between two turns
        return max(trees[i].query(loops[j][2])[0].max(), trees[j].query(loops[i][2])[0].max())

    def beside(i, sign):
        return [j for j, q in enumerate(loops) if q[0] == loops[i][0] and abs(q[1] - loops[i][1] - sign * step) < .1 * step]
    for i in range(len(loops)):
        up = beside(i, 1)
        if up:
            j = min(up, key=lambda j: apart(i, j))
            if min(beside(j, -1), key=lambda k: apart(k, j)) == i and apart(i, j) < .045:
                after[i], before[j] = j, i
    out = []
    for i in range(len(loops)):
        if i not in before:
            out.append([i])
            while out[-1][-1] in after:
                out[-1].append(after[out[-1][-1]])
    return out


def wind(loops, coil):
    """One closed path: each turn is cut at one place, steps to the next, and the lead returns above the steps. Also the part in the grooves."""
    ways, best = [loops[i][2] for i in coil], None
    for first in range(0, len(ways[0]), max(1, len(ways[0]) // 60)):
        cut, length = [first], 0.0
        for a, b in zip(ways[:-1], ways[1:]):
            d = np.linalg.norm(b - a[cut[-1]], axis=1)
            cut.append(int(d.argmin()))
            length += d.min()
        if best is None or length < best[0]:
            best = length, cut
    groove = np.concatenate([np.roll(p, -j, 0) for p, j in zip(ways, best[1])])
    back = np.array([p[j] for p, j in zip(ways, best[1])])[::-1]
    back = back * (1 + LIFT / np.linalg.norm(back, axis=1)[:, None])
    t = np.linspace(0, len(back) - 1, 20 * (len(back) - 1) + 1)
    return np.concatenate([groove, np.stack([np.interp(t, np.arange(len(back)), back[:, i]) for i in range(3)], 1)]), groove


def field(paths, points, amps=1.0):
    """Field in tesla of closed paths. amps: one current, or one for each path."""
    start, end = np.concatenate(paths), np.concatenate([np.roll(p, -1, 0) for p in paths])
    each = np.repeat(np.broadcast_to(amps, len(paths)), [len(p) for p in paths]).astype(float)
    return wire_field(start, end, each, points)


def weakest(paths, wall, inside):
    """Lowest field per ampere at the wall and inside it, with their places. Also the second weakest place inside."""
    size = lambda p: np.linalg.norm(field(paths, np.atleast_2d(p)), axis=1)

    def descend(x, keep):
        r = minimize(lambda p: size(keep(p))[0] * 1e6, x, method="Nelder-Mead", options={"maxfev": 140, "xatol": 1e-5, "fatol": 1e-6, "initial_simplex": np.r_[[x], x + 2e-3 * np.eye(3)]})
        return keep(r.x), r.fun / 1e6
    on = lambda p: p / np.linalg.norm(p) * METRE
    within = lambda p: p / max(1, np.linalg.norm(p) / METRE)
    w, v = size(wall), size(inside)
    return descend(wall[w.argmin()], on), descend(inside[v.argmin()], within)


# ---------------------------------------------------------------- parts

def save(corners, faces, name):
    """Write a binary STL in millimetres. Tell if the surface is closed and its volume."""
    normal = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    volume = (corners[:, 0] * normal).sum() / 6
    edges = np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), 1)
    closed = (np.unique(edges, axis=0, return_counts=True)[1] == 2).all()
    normal /= np.linalg.norm(normal, axis=1)[:, None] + 1e-30
    record = np.zeros(len(faces), dtype=[("n", "<3f4"), ("c", "<9f4"), ("a", "<u2")])
    record["n"], record["c"] = normal, corners.reshape(-1, 9)
    with open(name, "wb") as file:
        file.write(b"UFD hole-free cage model, millimetres".ljust(80) + struct.pack("<I", len(faces)) + record.tobytes())
    return {"closed": bool(closed), "cm3": volume / 1e3, "triangles": len(faces)}


def shell(path, layer_radius, inner, name, half, cell=0.45e-3, rim=np.radians(13)):
    """Half of a shell with grooves, printed with its flat face down. half: 1 for z > 0 and -1 for z < 0."""
    top = layer_radius + ABOVE
    nt, nf = int((np.pi / 2 - rim) * top / cell) + 1, int(2 * np.pi * top / cell)
    t, f = np.meshgrid(np.linspace(rim, np.pi / 2, nt), np.arange(nf) * 2 * np.pi / nf, indexing="ij")
    way = h.frame(t.ravel(), f.ravel())[0] * [1, 1, half]
    fine = np.concatenate([np.linspace(a, b, max(2, int(np.linalg.norm(b - a) / 2e-4) + 1))[:-1] for a, b in zip(path[:-1], path[1:])])
    gap = cKDTree(fine).query(way * layer_radius, distance_upper_bound=3e-3)[0]
    r = top - DEPTH * np.clip((GROOVE / 2 + cell / 2 - gap) / cell, 0, 1)
    mark = (t.ravel() < np.radians(14.3)) & (np.abs((f.ravel() + np.pi) % (2 * np.pi) - np.pi) * np.sin(t.ravel()) * top < 0.8e-3)
    r = np.where(mark, top - 0.8e-3, r)  # a notch at the opening shows the direction x
    points = np.concatenate([way * r[:, None], way * inner]) * 1e3
    a = np.arange(nt * nf).reshape(nt, nf)
    b, faces = np.roll(a, -1, 1), []

    def quad(p, q, s, u):
        faces.extend([np.stack([p, q, s], -1).reshape(-1, 3), np.stack([p, s, u], -1).reshape(-1, 3)])
    quad(a[:-1], a[1:], b[1:], b[:-1])
    n = nt * nf
    quad(a[:-1] + n, b[:-1] + n, b[1:] + n, a[1:] + n)
    quad(a[0], b[0], b[0] + n, a[0] + n)
    quad(a[-1], a[-1] + n, b[-1] + n, b[-1])
    faces = np.concatenate(faces)
    if half < 0:
        faces = faces[:, ::-1]
        points = points * [1, -1, -1]  # turn it over, so that the flat face is down
    return save(points[faces], faces, name)


def build():
    loops, step, peak = turns()
    groups = coils(loops, step)
    pairs = [wind(loops, g) for g in groups]
    return loops, groups, [p[0] for p in pairs], [p[1] for p in pairs], peak


TILTS, SAFE, TUBE = (0, 10, 20, 30, 40), 42e-3, 6.3e-3  # plugs, radius that a sensor board of 26 x 18 mm can reach, hole for a 6 mm tube
PIVOT = 59.2e-3  # height on the axis where the holes of all the plugs cross


def cork(tilt, name, rim=np.radians(13), sides=360):
    """A tapered plug for the opening of layer 1, with a hole for the tube of the sensor. Twelve notches set the turn; the wide one shows where the hole leans."""
    turn = np.arange(sides) * 2 * np.pi / sides
    ring = np.stack([np.cos(turn), np.sin(turn)], 1)
    low, high, top = INNER[0] * np.cos(rim), 61.9e-3 * np.cos(rim), INNER[0] * np.cos(rim) + 10.5e-3
    notch = np.ones(sides)
    for k in range(12):
        near = np.abs((np.arange(sides) - 30 * k + 180) % 360 - 180) <= (4 if k == 0 else 1)
        notch[near] = 0.93
    slope = np.tan(np.radians(tilt))

    def hole(z):  # section of the leaning tube with a flat plane. Seen from the pole at +z, the tube goes down towards +x
        return np.c_[(PIVOT - z) * slope + ring[:, 0] * TUBE / 2 / np.cos(np.radians(tilt)), ring[:, 1] * TUBE / 2, np.full(sides, z)]
    outer = [np.c_[ring * z * np.tan(rim), np.full(sides, z)] for z in (low, high)]
    wide = high * np.tan(rim) * notch[:, None]
    rings = outer + [np.c_[ring * wide, np.full(sides, z)] for z in (high + 1e-3, top)] + [hole(top), hole(low)]
    points = np.concatenate(rings) * 1e3
    faces, n = [], sides
    for i in range(6):
        p = np.arange(n) + n * i
        q = np.arange(n) + n * ((i + 1) % 6)
        faces += [np.c_[p, np.roll(p, -1), np.roll(q, -1)], np.c_[p, np.roll(q, -1), q]]
    return save(points[np.concatenate(faces)] - [0, 0, low * 1e3], np.concatenate(faces), name)


def along(pole, tilt, turn, depth):
    t, f = np.radians(tilt), np.radians(turn)
    return np.array([0, 0, pole * PIVOT]) + depth * np.array([np.sin(t) * np.cos(f), np.sin(t) * np.sin(f), -pole * np.cos(t)])


def place(pole, tilt, turn, radius):
    """Point where the tube from a pole meets a sphere on its far side, and the depth from the pivot."""
    b = PIVOT * np.cos(np.radians(tilt))
    depth = round((b + np.sqrt(b * b - PIVOT ** 2 + radius ** 2)) * 1e3) / 1e3  # the tube is marked every millimetre
    return along(pole, tilt, turn, depth), depth


def check():
    loops, groups, paths, _, peak = build()
    metres = sum(np.linalg.norm(np.roll(p, -1, 0) - p, axis=1).sum() for p in paths)
    same = [(a, b) for a in range(len(loops)) for b in range(a) if loops[a][0] == loops[b][0]]
    gap = min(cKDTree(loops[a][2]).query(loops[b][2])[0].min() for a, b in same)
    print(f"{len(loops)} turns in {len(groups)} coils of {[len(g) for g in groups]}, {metres:.1f} m, tightest bend {min(q[3] for q in loops):.1f} mm, closest wires {gap * 1e3:.2f} mm")
    wall, inside = h.frame(*h.spiral(1500, 1))[0] * METRE, h.ball(3000, 1) * METRE
    (w, wv), (x, xv) = weakest(paths, wall, inside)
    print(f"per ampere: wall {wv * 1e6:.1f}, inside {xv * 1e6:.2f} microtesla. Depth over the peak field of the design {(wv - xv) / peak:.4f}. Weakest places {np.round(w * 1e3, 1)} and {np.round(x * 1e3, 1)} mm")
    random, near = np.random.default_rng(0), inside[np.argsort(np.linalg.norm(field(paths, inside), axis=1))[:150]]
    for name, change in (("wires 0.3 mm out of place", lambda p: p + random.normal(0, 3e-4, 3)),
                         ("each coil moved 1 mm", lambda p: p + 1e-3 * (lambda d: d / np.linalg.norm(d))(random.normal(size=3))),
                         ("part shrunk by 1 %", lambda p: p * .99)):
        found = []
        for _ in range(3 if "shrunk" not in name else 1):
            if "wires" in name:  # a smooth error along the wire, about 2 cm long
                moved = []
                for p in paths:
                    noise = random.normal(size=p.shape)
                    k = np.exp(-.5 * (np.arange(-30, 31) / 10) ** 2)
                    noise = np.stack([np.convolve(np.r_[noise[-30:, i], noise[:, i], noise[:30, i]], k, "valid") for i in range(3)], 1)
                    moved.append(p + noise / noise.std() * 3e-4)
            else:
                moved = [change(p) for p in paths]
            (_, a), (_, b) = weakest(moved, wall, near)
            found.append((a, b))
        print(f"{name}: wall {min(q[0] for q in found) * 1e6:.1f} to {max(q[0] for q in found) * 1e6:.1f}, inside {min(q[1] for q in found) * 1e6:.2f} to {max(q[1] for q in found) * 1e6:.2f} microtesla per ampere", flush=True)


def points():
    """Places to measure: (name, pole, tilt, turn, depth, point)."""
    rows = []
    for pole in (1, -1):
        for tilt, turns_ in ((0, (0,)), (10, (0, 120, 240)), (20, range(0, 360, 60)), (30, range(0, 360, 60)), (40, range(0, 360, 60))):
            for turn in turns_:
                p, depth = place(pole, tilt, turn, SAFE)
                rows.append(("far side", pole, tilt, turn, depth, p))
        for depth in (49e-3, 54e-3, 59e-3):
            rows.append(("middle", pole, 0, 0, depth, along(pole, 0, 0, depth)))
        for turn in (0, 120, 240):
            rows.append(("middle", pole, 20, turn, 59e-3, along(pole, 20, turn, 59e-3)))
    p, depth = place(-1, 20, 180, METRE)
    return rows + [("weakest of the wall (small sensor only)", -1, 20, 180, depth, p)]


def parts(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    loops, groups, paths, grooves, _ = build()
    for layer in (0, 1):
        track = [p for p, g in zip(grooves, groups) if loops[g[0]][0] == layer]
        track = np.concatenate([np.r_[p, p[-1:] * 1.3] for p in track])  # the jump between coils stays away from the surface
        radius = np.linalg.norm(loops[[g[0] for g in groups if loops[g[0]][0] == layer][0]][2][0])
        for half, side in ((1, "top"), (-1, "bottom")):
            print(f"layer {layer + 1} {side}", shell(track, radius, INNER[layer], folder / f"layer{layer + 1}-{side}.stl", half), flush=True)
    with open(folder / "wire.csv", "w", encoding="utf-8") as file:
        file.write("coil,layer,x_mm,y_mm,z_mm\n")
        for i, (p, g) in enumerate(zip(paths, groups), 1):
            file.writelines(f"{i},{loops[g[0]][0] + 1},{a:.2f},{b:.2f},{c:.2f}\n" for a, b, c in np.r_[p, p[:1]] * 1e3)
    with open(folder / "points.csv", "w", encoding="utf-8") as file:
        file.write(f"place,pole,tilt_deg,turn_deg,depth_mm,x_mm,y_mm,z_mm,bx_uT,by_uT,bz_uT,size_uT,change_uT_per_mm\n")  # at AMPS, after halving the difference between both directions of the current
        rows = points()
        spots = np.array([q[5] for q in rows])
        value = field(paths, spots, AMPS) * 1e6
        change = np.sqrt(sum((np.linalg.norm(field(paths, spots + d, AMPS) * 1e6 - value, axis=1)) ** 2 for d in 1e-3 * np.eye(3)) / 3)
        for (name, pole, tilt, turn, depth, p), v, c in zip(rows, value, change):
            file.write(f"{name},{'+z' if pole > 0 else '-z'},{tilt},{turn},{depth * 1e3:.0f},{p[0] * 1e3:.1f},{p[1] * 1e3:.1f},{p[2] * 1e3:.1f},{v[0]:.0f},{v[1]:.0f},{v[2]:.0f},{np.linalg.norm(v):.0f},{c:.0f}\n")
    for tilt in TILTS:
        print(f"plug {tilt}", cork(tilt, folder / f"plug-{tilt}.stl"))
    for i, p in enumerate(paths, 1):
        print(f"coil {i} alone, field at the centre with 1 A: {np.round(field([p], np.zeros((1, 3)))[0] * 1e6, 1)} microtesla")


def draw(picture):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    loops, groups, paths, grooves, _ = build()
    eye = h.frame(np.radians([65.]), np.radians([-50.]))[0][0]
    figure = plt.figure(figsize=(12, 6), facecolor="white")
    for layer in (0, 1):
        ax = figure.add_subplot(1, 2, 1 + layer, projection="3d")
        number = 0
        for p, g, color in zip(grooves, groups, ("#2a5fa5", "#c4572e", "#2f8557", "#7a4fa3")):
            number += 1
            if loops[g[0]][0] != layer:
                continue
            q = p * 1e3
            front = q @ eye > 0
            ax.plot(*np.where(front, q.T, np.nan), color=color, lw=2, label=f"coil {number}, {len(g)} turns")
            ax.plot(*np.where(front, np.nan, q.T), color=color, lw=.8, alpha=.25)
        ax.set(title=f"Layer {layer + 1}", xlabel="x (mm)", ylabel="y (mm)", zlabel="z (mm)")
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(25, -50)
        ax.legend(loc="upper left")
    figure.tight_layout()
    figure.savefig(picture, dpi=130)


if __name__ == "__main__":
    {"check": check, "parts": parts, "draw": draw}[sys.argv[1]](*sys.argv[2:])
