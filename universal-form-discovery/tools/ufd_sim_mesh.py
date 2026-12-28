#!/usr/bin/env python3
"""Divide a plane region into curved triangles, for ufd_sim_fields and ufd_sim_flow. Needs NumPy and SciPy.

The first mesh follows the outlines, and is finer at inner corners, small holes and narrow gaps. The next ones split
every triangle in four and put the new points of a circle on the circle, so the error shrinks at a regular pace.
"""
from __future__ import annotations

import math
from typing import Any

try:
    from . import ufd_sim_core as core
except ImportError:
    import ufd_sim_core as core

import numpy as np
from scipy.spatial import Delaunay, cKDTree

SHAPES = ("{polygon: [[x, y], ...]}, {rect: [x0, y0, x1, y1]} or {circle: [x, y], radius}. "
          "Sides of a polygon are called NAME.1, NAME.2... in order, and those of a rect are bottom, right, top and left: NAME.bottom")


def _outline(raw: Any, name: str) -> list[dict]:
    """The curves of an outline: straight pieces, or arcs of a circle."""
    core.keys(raw, name, (), ("polygon", "rect", "circle", "radius", "name", "conduct", "source", "absorb", "weight"))
    if sum(k in raw for k in ("polygon", "rect", "circle")) != 1:
        raise core.Refused(f"{name} must be one of polygon, rect or circle")
    if "circle" in raw:
        c = _at(raw["circle"], name)
        r = core.number(core.quantity(raw.get("radius"), name + ": radius")[0] if "radius" in raw else None, name + ": radius", 0, open_low=True)
        return [{"label": name, "side": name, "centre": c, "radius": r, "from": 2 * math.pi * i / 4, "to": 2 * math.pi * (i + 1) / 4} for i in range(4)]
    if "rect" in raw:
        if not isinstance(raw["rect"], list) or len(raw["rect"]) != 4:
            raise core.Refused(f"{name}: rect is [x0, y0, x1, y1]")
        x0, y0, x1, y1 = (core.quantity(v, name)[0] for v in raw["rect"])
        if x0 >= x1 or y0 >= y1:
            raise core.Refused(f"{name}: rect is [x0, y0, x1, y1], from the lower left corner to the upper right one")
        points, sides = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], ("bottom", "right", "top", "left")
    else:
        if not isinstance(raw["polygon"], list) or not 3 <= len(raw["polygon"]) <= 2000:
            raise core.Refused(f"{name}: a polygon needs between 3 and 2000 corners")
        points = [tuple(_at(p, name)) for p in raw["polygon"]]
        sides = [str(i + 1) for i in range(len(points))]
        if len(set(points)) != len(points):
            raise core.Refused(f"{name}: two corners are the same")
    return [{"label": name, "side": f"{name}.{s}", "a": np.array(a), "b": np.array(b)} for s, a, b in zip(sides, points, points[1:] + points[:1])]


def _at(raw, name):
    if not isinstance(raw, (list, tuple)) or len(raw) != 2:
        raise core.Refused(f"{name}: a place is [x, y]")
    return np.array([core.quantity(v, name)[0] for v in raw])


def _along(c: dict, t):
    """Places on a curve for t between 0 and 1."""
    t = np.asarray(t, float)
    if "centre" in c:
        angle = c["from"] + (c["to"] - c["from"]) * t
        return c["centre"] + c["radius"] * np.stack([np.cos(angle), np.sin(angle)], -1)
    return c["a"] + (c["b"] - c["a"]) * t[..., None]


def _long(c):
    return c["radius"] * abs(c["to"] - c["from"]) if "centre" in c else float(np.linalg.norm(c["b"] - c["a"]))


def _ring(curves, n=64):
    return np.concatenate([_along(c, np.linspace(0, 1, n + 1)[:-1] if "centre" in c else np.zeros(1)) for c in curves])


def _inside(points, ring) -> np.ndarray:
    """Which points are inside a closed line, by counting crossings."""
    out = np.zeros(len(points), bool)
    a, b = ring, np.roll(ring, -1, 0)
    for (ax, ay), (bx, by) in zip(a, b):
        if ay == by:
            continue
        hit = (ay > points[:, 1]) != (by > points[:, 1])
        out ^= hit & (points[:, 0] < (bx - ax) * (points[:, 1] - ay) / (by - ay) + ax)
    return out


class Region:
    """Outlines and zones, with a function that says how fine the mesh must be at each place."""

    def __init__(self, outer: Any, holes: Any, zones: Any, marks: dict, detail: float = 14.0, bend: float = 0.45, wall: float = math.inf, solid=lambda curve: True):
        def named(raw, base, i=None):
            name = raw.get("name", base if i is None else f"{base}_{i}") if isinstance(raw, dict) else base
            if not isinstance(name, str) or not name or "." in name:
                raise core.Refused("the name of an outline is a word without dots")
            return name
        self.outer = _outline(outer, named(outer, "outer"))
        self.holes = [_outline(h, named(h, "hole", i)) for i, h in enumerate(holes or [], 1)]
        self.zones = [_outline(z, named(z, "zone", i)) for i, z in enumerate(zones or [], 1)]
        groups = [self.outer, *self.holes, *self.zones]
        if len({g[0]["label"] for g in groups}) != len(groups):
            raise core.Refused("two outlines have the same name")
        self.walls = [c for g in (self.outer, *self.holes) for c in g]
        self.marks, self.solid = marks, solid
        self.rings = [_ring(g) for g in groups]
        self.size = float(max(np.ptp(self.rings[0], 0)))
        self.area_box = float(np.prod(np.ptp(self.rings[0], 0)))
        for g, r in zip(groups[1:], self.rings[1:]):
            sample = np.concatenate([_along(c, np.linspace(0.01, 0.99, 25)) for c in g])
            if not np.all(_inside(sample, self.rings[0]) | (self._gap(sample, self.outer) < 1e-9 * self.size)):
                raise core.Refused(f"{g[0]['label']} is not inside the outer outline")
        for i, g in enumerate(groups[1:1 + len(self.holes)], 1):
            for r in self.rings[1:1 + len(self.holes)][:i - 1]:
                if _inside(_ring(g), r).any() or _inside(r, self.rings[i]).any():
                    raise core.Refused("two holes touch each other")
        for g in groups:
            self._simple(g)
        self._join(groups)
        self.walls = [c for g in (self.outer, *self.holes) for c in g]
        self._sizes(detail, bend, wall)
        area = self._cost()
        if area > 30000:
            raise core.Refused("the region has details too small for its size: it would need more than 30000 triangles to begin with")

    @staticmethod
    def _gap(points, curves):
        best = np.full(len(points), np.inf)
        for c in curves:
            if "centre" in c:
                best = np.minimum(best, np.abs(np.linalg.norm(points - c["centre"], axis=1) - c["radius"]))
            else:
                d = c["b"] - c["a"]
                t = np.clip((points - c["a"]) @ d / (d @ d), 0, 1)
                best = np.minimum(best, np.linalg.norm(points - c["a"] - t[:, None] * d, axis=1))
        return best

    @staticmethod
    def _simple(group):
        if "centre" in group[0] or len(group) < 4 or len(group) > 400:
            return
        for i, p in enumerate(group):
            for j in range(i + 2, len(group)):
                q = group[j]
                if i == 0 and j == len(group) - 1:
                    continue
                d1, d2, w = p["b"] - p["a"], q["b"] - q["a"], q["a"] - p["a"]
                det = d1[0] * d2[1] - d1[1] * d2[0]
                if abs(det) < 1e-14 * np.linalg.norm(d1) * np.linalg.norm(d2):
                    continue
                s, t = (w[0] * d2[1] - w[1] * d2[0]) / det, (w[0] * d1[1] - w[1] * d1[0]) / det
                if -1e-12 <= s <= 1 + 1e-12 and -1e-12 <= t <= 1 + 1e-12:
                    raise core.Refused(f"the outline {p['label']} crosses itself")

    def _join(self, groups):
        """Outlines may share a stretch of a straight side. It is cut at the ends, so that both use the same points."""
        ends = [c[k] for g in groups for c in g if "a" in c for k in ("a", "b")]
        near = 1e-9 * self.size
        for g in groups:
            out = []
            for c in g:
                cuts = []
                if "a" in c:
                    d = c["b"] - c["a"]
                    long = float(d @ d)
                    for p in ends:
                        t = float((p - c["a"]) @ d / long)
                        if near < t * math.sqrt(long) < math.sqrt(long) - near and np.linalg.norm(p - c["a"] - t * d) < near:
                            cuts.append(t)
                places = [c.get("a")] + [c["a"] + t * d for t in sorted(cuts) if "a" in c]
                places = [p for i, p in enumerate(places) if i == 0 or np.linalg.norm(p - places[i - 1]) > near] + [c.get("b")]
                out += [c] if len(places) == 2 else [{**c, "a": a, "b": b} for a, b in zip(places, places[1:])]
            g[:] = out
        self.curves, seen = [], set()
        for g in groups:
            for c in g:
                if "a" in c:
                    key = frozenset(tuple(np.round(c[k] / near / 4).astype(np.int64)) for k in ("a", "b"))
                    if key in seen:
                        continue
                    seen.add(key)
                self.curves.append(c)
        lines = [c for c in self.curves if "a" in c]
        if len(lines) < 400:
            for i, p in enumerate(lines):
                for q in lines[i + 1:]:
                    if p["label"] == q["label"]:
                        continue
                    d1, d2, w = p["b"] - p["a"], q["b"] - q["a"], q["a"] - p["a"]
                    det = d1[0] * d2[1] - d1[1] * d2[0]
                    if abs(det) > 1e-12 * np.linalg.norm(d1) * np.linalg.norm(d2):
                        s, t = (w[0] * d2[1] - w[1] * d2[0]) / det, (w[0] * d1[1] - w[1] * d1[0]) / det
                        if 1e-9 < s < 1 - 1e-9 and 1e-9 < t < 1 - 1e-9:
                            raise core.Refused(f"{p['label']} and {q['label']} cross each other")

    def _cost(self):
        """About how many triangles the first mesh needs."""
        rng = np.random.default_rng(1)
        low, high = self.rings[0].min(0), self.rings[0].max(0)
        p = low + (high - low) * rng.random((4000, 2))
        near = self.places[rng.integers(0, len(self.places), 2000)] if len(self.places) else p[:0]
        p = p[self._holds(p)]
        total = self.area_box * len(p) / 4000 * float(np.mean(2.3 / self.fine(p) ** 2)) if len(p) else 0.0
        return max(total, 0.0) if not len(near) else max(total, sum(_long(c) / float(self.fine(_along(c, np.array([0.5])))[0]) for c in self.curves))

    def _sizes(self, detail, bend, wall):
        coarse = math.sqrt(self.area_box) / detail
        self.coarse = min(coarse, self.size / 6)
        places, sizes = [], []
        samples = [_along(c, np.linspace(0, 1, 25)) for c in self.curves]
        for i, c in enumerate(self.curves):
            # Narrow gaps: three triangles across, at least, except between curves that meet.
            other = [s for j, s in enumerate(samples) if j != i and not any(np.linalg.norm(p - q) < 1e-9 * self.size for p in samples[i][[0, -1]] for q in s[[0, -1]])]
            if "centre" in c:
                places.append(samples[i])
                sizes.append(np.full(25, bend * c["radius"]))
            if wall < self.coarse and any(c is w for w in self.walls) and self.solid(c):
                places.append(_along(c, np.linspace(0, 1, 100)))
                sizes.append(np.full(100, wall))
            if other:
                near = cKDTree(np.concatenate(other)).query(samples[i])[0]
                places.append(samples[i])
                sizes.append(0.45 * near)
            places.append(samples[i][[0, 12, -1]])
            sizes.append(np.full(3, _long(c) * 0.5))
        for g, hole in [(self.outer, False)] + [(h, True) for h in self.holes] + [(z, None) for z in self.zones]:
            if "centre" in g[0]:
                continue
            ring = _ring(g)
            turn = np.sign(np.sum(ring[:, 0] * np.roll(ring[:, 1], -1) - ring[:, 1] * np.roll(ring[:, 0], -1)))
            for i, c in enumerate(g):
                p = g[i - 1]
                d1, d2 = p["b"] - p["a"], c["b"] - c["a"]
                bend = turn * math.atan2(d1[0] * d2[1] - d1[1] * d2[0], d1 @ d2)
                sharp = abs(bend) > 0.05 if hole is None else (bend > 0.05) if hole else (bend < -0.05)
                if sharp:  # The field is infinitely steep at an inner corner.
                    places.append(c["a"][None])
                    sizes.append(np.array([0.02 * min(self.coarse, _long(p), _long(c))]))
        self.places, self.sizes = np.concatenate(places), np.maximum(np.concatenate(sizes), 2e-4 * self.size)
        keep = self.sizes < self.coarse
        self.places, self.sizes = self.places[keep], self.sizes[keep]

    def finer_at(self, places):
        for p in places:
            self.places = np.concatenate([self.places, np.asarray(p, float)[None]])
            self.sizes = np.append(self.sizes, 0.04 * self.coarse)

    def fine(self, points):
        out = np.full(len(points), self.coarse)
        for i in range(0, len(points), 4000):
            if len(self.places):
                d = np.linalg.norm(points[i:i + 4000, None] - self.places[None], axis=2)
                out[i:i + 4000] = np.minimum(self.coarse, (self.sizes + 0.3 * d).min(1))
        return out

    def mesh(self):
        """Corner points, triangles, labelled sides and zone of each triangle."""
        points, sides = [], []  # Sides: (i, j, curve).
        known: dict[tuple, int] = {}

        def add(p):
            key = tuple(np.round(p / (1e-9 * self.size)).astype(np.int64))
            if key not in known:
                known[key] = len(points)
                points.append(np.array(p, float))
            return known[key]
        marks = {k: np.asarray(v, float) for k, v in self.marks.items()}
        chains = []
        for k, c in enumerate(self.curves):
            fine = np.linspace(0, 1, 2001)
            density = _long(c) / self.fine(_along(c, fine))
            count = np.concatenate([[0], np.cumsum((density[1:] + density[:-1]) / 2 * np.diff(fine))])
            n = max(1 if "a" in c else 2, int(math.ceil(count[-1])))
            t = np.interp(np.linspace(0, count[-1], n + 1), count, fine)
            for p in marks.values():  # A place asked for on the border becomes a corner of the mesh.
                if self._gap(p[None], [c])[0] < 1e-9 * self.size:
                    s = ((math.atan2(*(p - c["centre"])[::-1]) - c["from"]) % (2 * math.pi)) / (c["to"] - c["from"]) if "centre" in c else (p - c["a"]) @ (c["b"] - c["a"]) / _long(c) ** 2
                    if 1e-9 < s < 1 - 1e-9:
                        i = int(np.argmin(np.abs(t[1:-1] - s))) + 1 if len(t) > 2 else None
                        if i is not None and abs(t[i] - s) < 0.6 * min(t[i] - t[i - 1], t[i + 1] - t[i]):
                            t[i] = s
                        else:
                            t = np.sort(np.append(t, s))
            chains.append((k, list(t)))
        for attempt in range(12):
            points.clear()
            known.clear()
            sides.clear()
            for k, t in chains:
                ids = [add(p) for p in _along(self.curves[k], np.array(t))]
                sides += [(a, b, k) for a, b in zip(ids, ids[1:])]
            border = len(points)
            for p in marks.values():
                if not self._holds(p[None])[0] and self._gap(p[None], self.walls)[0] > 1e-9 * self.size:
                    raise core.Refused("a place that was asked for is outside the region")
                add(p)
            fixed = len(points)
            inner = self._fill(np.array(points))
            everything = np.concatenate([np.array(points), inner])
            for _ in range(5):
                tri = Delaunay(everything).simplices
                everything = self._relax(everything, tri, fixed)
            tri = Delaunay(everything).simplices
            a, b, c = (everything[tri[:, i]] for i in range(3))
            double = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
            tri = np.where((double < 0)[:, None], tri[:, [0, 2, 1]], tri)
            longest = np.maximum(np.maximum(((a - b) ** 2).sum(1), ((b - c) ** 2).sum(1)), ((c - a) ** 2).sum(1))
            tri = tri[np.abs(double) > 1e-7 * longest]
            tri = tri[self._holds(everything[tri].mean(1), chains)]
            edges = {tuple(sorted(e)) for t in tri.tolist() for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))}
            missing = [(a, b, k) for a, b, k in sides if tuple(sorted((a, b))) not in edges]
            if not missing:
                break
            lost: dict[int, list] = {}
            for a, b, k in missing:
                lost.setdefault(k, []).append((a, b))
            for k, t in chains:
                if k in lost:
                    ids = [add(p) for p in _along(self.curves[k], np.array(t))]
                    broken = set(lost[k])
                    t += [(t[i] + t[i + 1]) / 2 for i in range(len(ids) - 1) if (ids[i], ids[i + 1]) in broken]
                    t.sort()
        else:
            raise core.Refused("the region could not be divided: look for outlines that almost touch")
        used = np.unique(tri)
        if border and not np.isin(np.arange(border), used).all():
            raise core.Refused("the region could not be divided: some outline is outside")
        number = np.full(len(everything), -1)
        number[used] = np.arange(len(used))
        centres = everything[tri].mean(1)
        zone = np.zeros(len(tri), int)
        for i, r in enumerate(self.rings[1 + len(self.holes):], 1):
            zone[_inside(centres, self._exact(self.zones[i - 1], chains))] = i
        return Mesh(self.curves, everything[used], number[tri], [(number[a], number[b], k) for a, b, k in sides], zone, {k: number[known[tuple(np.round(p / (1e-9 * self.size)).astype(np.int64))]] for k, p in marks.items()})

    def _exact(self, group, chains):
        at = {id(self.curves[k]): t for k, t in chains}
        return np.concatenate([_along(c, np.array(at.get(id(c), [0, 1])[:-1])) for c in group])

    def _holds(self, points, chains=None):
        rings = self.rings if chains is None else [self._exact(g, chains) for g in (self.outer, *self.holes)]
        out = _inside(points, rings[0])
        for r in rings[1:1 + len(self.holes)]:
            out &= ~_inside(points, r)
        return out

    def _fill(self, border):
        """Points of triangular grids of several sizes, each used where that size is wanted."""
        low, high = self.rings[0].min(0), self.rings[0].max(0)
        smallest = min(self.coarse, float(self.sizes.min()) if len(self.sizes) else self.coarse)
        out, level = [], 0
        while True:
            step = self.coarse / 2 ** (level / 2)
            boxes = [(low, high)] if level < 6 else [(np.maximum(low, p - 4 * step), np.minimum(high, p + 4 * step)) for p, s in zip(self.places, self.sizes) if s < step * 1.5]
            for lo, hi in boxes:
                i0, i1 = math.floor((lo[1] - low[1]) / (step * 0.8660254)), math.ceil((hi[1] - low[1]) / (step * 0.8660254))
                j0, j1 = math.floor((lo[0] - low[0]) / step), math.ceil((hi[0] - low[0]) / step)
                if (i1 - i0 + 1) * (j1 - j0 + 1) > 4_000_000:
                    raise core.Refused("the region has details too small for its size")
                i, j = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1), indexing="ij")
                grid = np.stack([(low[0] + (j + 0.5 * (i % 2) + 0.25) * step).ravel(), (low[1] + (i + 0.5) * step * 0.8660254).ravel()], 1)
                want = self.fine(grid)
                last = step / 2 ** 0.5 < smallest
                out.append(grid[(want <= step * 1.19) & ((want > step / 1.19) | last)])
            if step < smallest or level > 40:
                break
            level += 1
        inner = np.unique(np.round(np.concatenate(out), 14), axis=0) if out else np.zeros((0, 2))
        inner = inner[self._holds(inner)] if len(inner) else inner
        if not len(inner):
            return inner
        want = self.fine(inner)
        inner = inner[cKDTree(border).query(inner)[0] > 0.65 * want]
        # Grids of different sizes overlap: a point too close to an earlier one is left out.
        order = np.argsort(self.fine(inner), kind="stable") if len(inner) else []
        inner = inner[order]
        want = self.fine(inner) if len(inner) else inner
        keep = np.ones(len(inner), bool)
        tree = cKDTree(inner) if len(inner) else None
        for i in range(len(inner)):
            if keep[i]:
                for j in tree.query_ball_point(inner[i], 0.62 * want[i]):
                    if j > i:
                        keep[j] = False
        return inner[keep]

    def _relax(self, points, tri, fixed):
        """Move the inner points to the middle of their neighbours."""
        total, count = np.zeros_like(points), np.zeros(len(points))
        for a, b in ((0, 1), (1, 2), (2, 0)):
            for i, j in ((a, b), (b, a)):
                np.add.at(total, tri[:, i], points[tri[:, j]])
                np.add.at(count, tri[:, i], 1)
        moved = points.copy()
        middle = total[fixed:] / np.maximum(count[fixed:], 1)[:, None]
        good = self._holds(middle) & (self._gap(middle, self.curves) > 0.4 * self.fine(middle)) if len(middle) else []
        moved[fixed:][good] = middle[good]
        return moved


class Mesh:
    """Triangles with six points: the corners and the middle of each side, which lies on the curve when there is one."""

    def __init__(self, curves, points, tri, sides, zone, marks):
        self.curves, self.corners, self.tri, self.zone, self.marks = curves, points, tri, zone, marks
        ends = np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), axis=1)
        self.edges, back = np.unique(ends, axis=0, return_inverse=True)
        back = back.reshape(3, -1).T
        n = len(points)
        self.six = np.concatenate([tri, n + back], axis=1)
        middle = (points[self.edges[:, 0]] + points[self.edges[:, 1]]) / 2
        index = {(a, b): i for i, (a, b) in enumerate(self.edges.tolist())}
        self.sides = []
        for a, b, k in sides:
            e = index[(a, b) if a < b else (b, a)]
            c = curves[k]
            if "centre" in c:
                d = middle[e] - c["centre"]
                middle[e] = c["centre"] + d * c["radius"] / np.linalg.norm(d)
            self.sides.append((a, b, n + e, k))
        self.points = np.concatenate([points, middle])

    def split(self) -> "Mesh":
        s = self.six
        tri = np.concatenate([s[:, [0, 3, 5]], s[:, [3, 1, 4]], s[:, [5, 4, 2]], s[:, [3, 4, 5]]])
        sides = [p for a, b, m, k in self.sides for p in ((a, m, k), (m, b, k))]
        return Mesh(self.curves, self.points, tri, sides, np.tile(self.zone, 4), self.marks)

    def on(self, name: str) -> list[tuple]:
        """The sides of an outline, or of one of its pieces."""
        return [s for s in self.sides if name in (self.curves[s[3]]["label"], self.curves[s[3]]["side"])]


# Seven places inside a triangle that integrate polynomials of degree 5 exactly.
_A, _B = (6 - math.sqrt(15)) / 21, (6 + math.sqrt(15)) / 21
SPOTS = np.array([[1 / 3, 1 / 3], [_A, _A], [1 - 2 * _A, _A], [_A, 1 - 2 * _A], [_B, _B], [1 - 2 * _B, _B], [_B, 1 - 2 * _B]])
WEIGHTS = np.array([9 / 80] + [(155 - math.sqrt(15)) / 2400] * 3 + [(155 + math.sqrt(15)) / 2400] * 3)


def shapes(at):
    """Values and slopes of the six functions of a triangle: corners 0, 1, 2 and the middles of 01, 12 and 20."""
    x, y = at[:, 0], at[:, 1]
    z = 1 - x - y
    o = np.zeros_like(x)
    value = np.stack([z * (2 * z - 1), x * (2 * x - 1), y * (2 * y - 1), 4 * z * x, 4 * x * y, 4 * y * z], 1)
    dx = np.stack([1 - 4 * z, 4 * x - 1, o, 4 * (z - x), 4 * y, -4 * y], 1)
    dy = np.stack([1 - 4 * z, o, 4 * y - 1, -4 * x, 4 * x, 4 * (z - y)], 1)
    return value, np.stack([dx, dy], 2)


def geometry(mesh: Mesh):
    """At each spot of each triangle: place, slopes of the functions in x and y, and weight."""
    value, slope = shapes(SPOTS)
    p = mesh.points[mesh.six]
    where = np.einsum("qi,tix->tqx", value, p)
    jac = np.einsum("qid,tix->tqxd", slope, p)
    det = jac[..., 0, 0] * jac[..., 1, 1] - jac[..., 0, 1] * jac[..., 1, 0]
    if not (det > 0).all():
        raise core.Refused("a curved triangle is folded: the outline bends too sharply for its size")
    inverse = np.stack([np.stack([jac[..., 1, 1], -jac[..., 0, 1]], -1), np.stack([-jac[..., 1, 0], jac[..., 0, 0]], -1)], -2) / det[..., None, None]
    return where, np.einsum("qid,tqdx->tqix", slope, inverse), det * WEIGHTS, value


LINE = np.array([-math.sqrt(0.6), 0, math.sqrt(0.6)]), np.array([5, 8, 5]) / 9


def side_rule(mesh: Mesh, sides):
    """Along each side: its three points, the values of their functions, the places and the lengths."""
    ids = np.array([[a, b, m] for a, b, m, _ in sides])
    s = LINE[0]
    value = np.stack([s * (s - 1) / 2, s * (s + 1) / 2, 1 - s * s], 1)
    slope = np.stack([s - 0.5, s + 0.5, -2 * s], 1)
    p = mesh.points[ids]
    where = np.einsum("qi,tix->tqx", value, p)
    length = np.linalg.norm(np.einsum("qi,tix->tqx", slope, p), axis=2) * LINE[1]
    return ids, value, where, length
