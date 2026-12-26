"""Cages without a hole made of separate wires. See HOLE_FREE_FORCES.md.

python -m benchmarks.holefree_wind A free 5 [PATHS.csv]    case, free or closed_smooth, tightest bend allowed in mm. Needs contourpy

It builds the stored design from separate wires. Every loop with a tighter bend is removed before measuring. Lengths in metres unless said otherwise.
"""
import json
import sys

import numpy as np
from scipy.optimize import minimize

from benchmarks import holefree as h
from benchmarks.holefree_check import psi

METRE, TESLA, MU0 = 0.05, 5.0, 4e-7 * np.pi
BEND, AMPS, SHEETS, STEP = 5e-3, 1000.0, 5, 2e-3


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


def measure(case, form, numbers, bend=BEND, path=None):
    """Depth over peak field of the design made of separate wires, with the loops that cannot be wound removed."""
    cage, c, got = h.fine_score(case, form, numbers)
    top = np.linalg.norm(cage.limit @ c, axis=1).max()
    kept, lost = loops(case, form, numbers, top, bend)
    start = np.concatenate([q for _, _, q, _, _ in kept])
    end = np.concatenate([np.roll(q, -1, 0) for _, _, q, _, _ in kept])
    amps = np.full(len(start), AMPS)
    wall = h.frame(*h.spiral(500, form[0]))[0] * METRE
    x, low = cage.lowest(c, h.ball(20000, form[0]), keep=200, steps=40)
    seeds = np.r_[x[np.argsort(low)[:12]], h.ball(300, form[0])] * METRE
    inside = np.linalg.norm(wire_field(start, end, amps, seeds), axis=1)
    lowest = inside.min()
    for i in np.argsort(inside)[:3]:  # the hole can move when loops are removed, so descend again

        def strength(p):
            p = p * METRE / max(1, np.linalg.norm(p))
            return np.linalg.norm(wire_field(start, end, amps, p[None])[0])
        lowest = min(lowest, minimize(strength, seeds[i] / METRE, method="Nelder-Mead", options={"maxfev": 60, "xatol": 1e-3, "fatol": 1e-4}).fun)
    at_wall = np.linalg.norm(wire_field(start, end, amps, wall), axis=1).min()
    # peak: at wires with the strongest smooth field, softened to the size of the cable
    chosen = np.random.default_rng(0).choice(len(start), 1200, replace=False)
    peak = np.linalg.norm(wire_field(start, end, amps, start[chosen], core=0.6e-3), axis=1).max()
    if path:
        with open(path, "w", encoding="utf-8") as file:
            file.write("layer,sheet,wire,x_mm,y_mm,z_mm\n")
            for number, (k, i, q, _, _) in enumerate(kept, 1):
                file.writelines(f"{k + 1},{i + 1},{number},{a:.2f},{b:.2f},{c_:.2f}\n" for a, b, c_ in q * 1e3)
    return {"smooth": got["depth"], "loops": len(kept), "removed": lost, "metres": float(np.linalg.norm(end - start, axis=1).sum()),
            "tightest_mm": min(q[3] for q in kept) * 1e3, "wall": at_wall / TESLA, "lowest": lowest / TESLA, "peak": peak / TESLA,
            "depth": (at_wall - lowest) / max(TESLA, peak)}


if __name__ == "__main__":
    name, kind, millimetres = sys.argv[1:4]
    stored = json.loads(h.DATA.read_text())[kind][name]
    found = measure(h.CASES[name], stored["form"], stored["numbers"], float(millimetres) / 1e3, *sys.argv[4:5])
    print({k: float(f"{v:.4g}") for k, v in found.items()})
