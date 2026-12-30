#!/usr/bin/env python3
"""Find where material should be, from the loads and the free space alone. Needs NumPy and SciPy.

  ufd_topology.py example [layout|density]   print a specification to start from
  ufd_topology.py run SPEC --out ARTIFACT    find the structure
  ufd_topology.py verify ARTIFACT            check it from its stored numbers

Two methods:
  layout    Which bars (and flat panels), out of all that fit between a set of points, carry several loads with the least mass.
            It is a linear program, so the answer comes with a lower bound: no choice among those bars can weigh less.
            It can ask that the structure still holds with some bars gone. Bars keep their buckling limit if a tube diameter is given.
            It assumes that forces can share out freely, as in ductile metal. Check the result afterwards with the frames model of ufd_simulate.
  density   Which cells of a block are filled, for the most stiffness with a given amount of material (the SIMP method).
            It finds a good shape, not the best one with a proof, and it knows nothing of strength or buckling.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

try:
    from . import ufd_sim_core as core
except ImportError:
    import ufd_sim_core as core

EXAMPLES = {
    "layout": {"method": "layout", "input": {
        "grid": {"from": [0, 0], "to": [2, 1], "step": 0.25}, "reach": 1.5, "avoid": [{"box": [[0.9, 0.4], [1.1, 0.6]]}],
        "supports": [{"at": [0, 0]}, {"at": [2, 0], "hold": ["y"]}],
        "loads": {"down": [{"at": [1, 0], "force": [0, -1000]}], "side": [{"at": [1, 0], "force": [300, -500]}]},
        "material": {"tension": 250e6, "compression": 250e6, "density": 7850, "young": 210e9}, "tube": 0.03, "buckling_factor": 1.5}},
    "density": {"method": "density", "input": {
        "cells": [60, 20], "fraction": 0.5, "radius": 2.4, "filter": "sensitivity",
        "supports": [{"from": [0, 0], "to": [0, 20], "hold": ["x"]}, {"from": [60, 0], "to": [60, 0], "hold": ["y"]}],
        "loads": {"push": [{"from": [0, 20], "to": [0, 20], "force": [0, -1]}]}}},
}


# ---------------------------------------------------------------- layout

def panel_corners(directions: int = 8):
    """Corners of the set of plane forces (nx, ny, nxy) whose pull in every one of these directions is between -1 and 1."""
    import numpy as np
    from scipy.spatial import HalfspaceIntersection
    t = np.arange(directions) * math.pi / directions
    rows = np.c_[np.cos(t) ** 2, np.sin(t) ** 2, 2 * np.sin(t) * np.cos(t)]
    points = HalfspaceIntersection(np.c_[np.r_[rows, -rows], -np.ones(2 * directions)], np.zeros(3)).intersections
    return rows, points


class Ground:
    """Points, bars and panels that the structure may use, with the loads that it must hold.

    bars: pairs of points. panels: triples. tied: a number for each bar (then each panel), and those with the same number have the same size.
    least: smallest size of each bar (then each panel), for parts that must be there anyway.
    loads: list of forces, one row per point. gone: for each load, the tie numbers that are missing in it.
    pull, push: allowed stress of each bar. skin: allowed stress of the panels. cost of a bar: kg per m and m^2; of a panel: kg per m^2 and m.
    """

    def __init__(self, points, bars, loads, held=(), pull=1.0, push=1.0, cost=1.0, panels=(), skin=1.0, panel_cost=1.0, tied=None, gone=None, least=None, directions=8):
        import numpy as np
        from scipy import sparse
        self.np = np
        self.x = np.asarray(points, float)
        self.dim = self.x.shape[1]
        self.bars = np.asarray(bars, int).reshape(-1, 2)
        self.panels = np.asarray(panels, int).reshape(-1, 3)
        n, d, m, p = len(self.x), self.dim, len(self.bars), len(self.panels)
        span = self.x[self.bars[:, 1]] - self.x[self.bars[:, 0]]
        self.length = np.linalg.norm(span, axis=1)
        if m and self.length.min() <= 0:
            raise core.Refused("a bar has no length")
        way = span / self.length[:, None] if m else span
        self.pull, self.push = (np.broadcast_to(np.asarray(v, float), (m,)).copy() for v in (pull, push))
        self.price = np.broadcast_to(np.asarray(cost, float), (m,)) * self.length
        rows = (self.bars[:, :, None] * d + np.arange(d)).reshape(m, -1)
        # A bar that pulls brings its ends together: force on the first end along the bar, on the second against it.
        self.B = sparse.csr_matrix((np.c_[way, -way].ravel(), (rows.ravel(), np.repeat(np.arange(m), 2 * d))), shape=(n * d, m))
        self.skin = float(skin)
        self.rows, self.corners = panel_corners(directions) if p else (np.zeros((0, 3)), np.zeros((0, 3)))
        r, c, v, area = [], [], [], np.zeros(p)
        for k, tri in enumerate(self.panels):
            a, b, e = self.x[tri]
            if d == 3:
                u = (b - a) / np.linalg.norm(b - a)
                w = np.cross(np.cross(b - a, e - a), u)
                w /= np.linalg.norm(w)
                axes = np.array([u, w])
            else:
                axes = np.eye(2)
            q = (self.x[tri] - a) @ axes.T
            twice = (q[1, 0] - q[0, 0]) * (q[2, 1] - q[0, 1]) - (q[2, 0] - q[0, 0]) * (q[1, 1] - q[0, 1])
            area[k] = abs(twice) / 2
            for i in range(3):
                j, h = (i + 1) % 3, (i + 2) % 3
                gx, gy = (q[j, 1] - q[h, 1]) / twice, (q[h, 0] - q[j, 0]) / twice
                push_back = -area[k] * axes.T @ np.array([[gx, 0, gy], [0, gy, gx]])
                for s in range(d):
                    for g in range(3):
                        r.append(tri[i] * d + s)
                        c.append(3 * k + g)
                        v.append(push_back[s, g])
        self.P = sparse.csr_matrix((v, (r, c)), shape=(n * d, 3 * p))
        self.area = area
        self.price = np.r_[self.price, area * np.broadcast_to(np.asarray(panel_cost, float), (p,))]
        ties = np.arange(m + p) if tied is None else np.asarray(tied, int)
        names, self.tie = np.unique(ties, return_inverse=True)
        self.groups = len(names)
        self.group_price = np.bincount(self.tie, self.price, self.groups)
        self.least = np.zeros(self.groups)
        if least is not None:
            np.maximum.at(self.least, self.tie, np.broadcast_to(np.asarray(least, float), (m + p,)))
        self.loads = np.asarray(loads, float).reshape(-1, n * d)
        self.free = np.ones(n * d, bool)
        self.free[list(held)] = False
        gone = [()] * len(self.loads) if gone is None else gone
        self.there = np.array([~np.isin(names, list(g)) for g in gone])  # load x group

    def use(self, moves):
        """What each group would earn from these movements, per unit of size. The bound and the choice of new bars rest on it."""
        np = self.np
        m, total = len(self.bars), np.zeros(self.groups)
        for u, there in zip(moves, self.there):
            u = np.where(self.free, u, 0.0)
            e = -(self.B.T @ u)  # How much each bar stretches.
            gain = np.maximum(self.pull * e, -self.push * e)
            if len(self.panels):
                e = -(self.P.T @ u).reshape(-1, 3)
                gain = np.r_[gain, self.skin * (e @ self.corners.T).max(axis=1)]
            total += np.bincount(self.tie, gain, self.groups) * there
        return total

    def bound(self, moves):
        """No structure made of these bars and panels weighs less. It uses only the numbers of `moves`, however they were found."""
        np = self.np
        use = self.use(moves)
        worst = float((use / self.group_price).max())
        if worst <= 0:
            return float(self.group_price @ self.least)
        work = float((np.where(self.free, moves, 0.0) * self.loads).sum())
        # The movements may be shrunk so that no part earns more than it costs. What a compulsory part does not earn is paid anyway.
        return max(float(work * k + (self.group_price - k * use) @ self.least) for k in (0.0, 1 / max(worst, 1.0), 1 / worst))

    def program(self, on):
        """The linear program for the groups in `on`."""
        np = self.np
        from scipy import sparse
        m, cases, free = len(self.bars), len(self.loads), np.flatnonzero(self.free)
        place = np.full(self.groups, -1)
        place[on] = np.arange(len(on))
        bars = np.flatnonzero(place[self.tie[:m]] >= 0)
        panels = np.flatnonzero(place[self.tie[m:]] >= 0)
        size_b = sparse.csr_matrix((np.ones(len(bars)), (np.arange(len(bars)), place[self.tie[bars]])), shape=(len(bars), len(on)))
        flat = (panels[:, None] * 3 + np.arange(3)).ravel()
        k = len(self.rows)
        limit = sparse.kron(sparse.eye(len(panels)), self.rows, format="csr") if len(panels) else sparse.csr_matrix((0, 0))
        size_p = sparse.csr_matrix((np.full(len(panels) * k, self.skin), (np.arange(len(panels) * k), np.repeat(place[self.tie[m + panels]], k))), shape=(len(panels) * k, len(on)))
        Bf, Pf = self.B[free][:, bars], self.P[free][:, flat]
        width = len(bars) + len(flat)
        eq, eb, ub = [], [], []
        for c in range(cases):
            hb, hp = self.there[c][self.tie[bars]].astype(float), self.there[c][self.tie[m + panels]].astype(float)
            row = [sparse.csr_matrix((len(free), len(on)))] + [None] * cases
            row[1 + c] = sparse.hstack([Bf @ sparse.diags(hb), Pf @ sparse.diags(np.repeat(hp, 3))]) if width else None
            eq.append(row)
            eb.append(-self.loads[c][free])
            E = sparse.eye(len(bars), width, format="csr")
            for sign, s in ((1, self.pull[bars]), (-1, self.push[bars])):
                row = [-sparse.diags(s) @ size_b] + [None] * cases
                row[1 + c] = sign * E
                ub.append(row)
            if len(panels):
                S = sparse.hstack([sparse.csr_matrix((limit.shape[0], len(bars))), limit])
                for sign in (1, -1):
                    row = [-size_p] + [None] * cases
                    row[1 + c] = sign * S
                    ub.append(row)
        cost = np.r_[self.group_price[on], np.zeros(cases * width)]
        return cost, sparse.bmat(ub, format="csr"), sparse.bmat(eq, format="csr"), np.concatenate(eb), free, bars, flat, width

    def solve(self, start=None, note=None, rounds=60, tolerance=1e-6):
        """Least mass. Starts with the groups in `start` and adds those that would pay, until none does."""
        np = self.np
        from scipy.optimize import linprog
        on = np.arange(self.groups) if start is None else np.union1d(np.asarray(start, int), np.flatnonzero(self.least > 0))
        scale_f = np.abs(self.loads).max() or 1.0
        scale_a = scale_f / np.r_[self.pull, self.push, [self.skin] if len(self.panels) else []].max()
        best, best_moves = 0.0, np.zeros_like(self.loads)
        # Help from outside, at a high price, so that a first choice of bars that holds nothing still tells which bars to add.
        m = len(self.bars)
        rate = max(np.r_[self.price[:m] / self.length / np.minimum(self.pull, self.push), self.price[m:] / np.maximum(self.area, 1e-300) / self.skin])
        help_price = 20 * float(np.linalg.norm(np.ptp(self.x, axis=0))) * rate
        for turn in range(rounds):
            cost, A, E, b, free, bars, flat, width = self.program(on)
            from scipy import sparse
            real = len(cost)
            rows = E.shape[0]
            cost = np.r_[cost, np.full(2 * rows, help_price)]
            E = sparse.hstack([E, sparse.eye(rows), -sparse.eye(rows)], format="csr")
            A = sparse.hstack([A, sparse.csr_matrix((A.shape[0], 2 * rows))], format="csr")
            shape = np.r_[np.full(len(on), scale_a), np.full(len(cost) - len(on), scale_f)]
            D = sparse.diags(shape)
            unit = float((cost * shape)[:real].max()) or 1.0
            for method in ("highs-ipm", "highs-ds"):  # The first is some ten times faster; the second is there if it stops.
                r = linprog(cost * shape / unit, A_ub=A @ D / scale_f, b_ub=np.zeros(A.shape[0]), A_eq=E @ D / scale_f, b_eq=b / scale_f,
                            bounds=[(v / scale_a, None) for v in self.least[on]] + [(None, None)] * (real - len(on)) + [(0, None)] * (2 * rows), method=method)
                if r.status in (0, 2):
                    break
            if r.status != 0:
                raise core.Refused(f"the solver stopped: {r.message}")
            x = r.x * shape
            moves = np.zeros_like(self.loads)
            moves[:, free] = -np.asarray(r.eqlin.marginals).reshape(len(self.loads), -1) * unit / scale_f
            use, proved = self.use(moves) / self.group_price, self.bound(moves)
            if proved > best:
                best, best_moves = proved, moves
            mass = float(cost[:real] @ x[:real])
            helped = float(x[real:].sum()) > 1e-6 * scale_f
            if note:
                note(turn, len(on), mass, best)
            new = np.setdiff1d(np.flatnonzero(use > 1 + tolerance), on)
            if not helped and (not len(new) or best >= mass * (1 - 1e-6)):
                break
            if turn == rounds - 1 or not len(new):
                if helped and (turn == rounds - 1 or help_price > 1e6 * rate * float(np.linalg.norm(np.ptp(self.x, axis=0)))):
                    raise core.Refused("no structure made of these bars can hold the loads: it needs more points, longer bars or more supports")
                if not helped:
                    break
                help_price *= 100
                continue
            on = np.union1d(on, new[np.argsort(-use[new])][:max(200, len(on) // 2)])
        size = np.zeros(self.groups)
        size[on] = np.maximum(x[:len(on)], 0)
        force = np.zeros((len(self.loads), len(self.bars)))
        plane = np.zeros((len(self.loads), 3 * len(self.panels)))
        for c in range(len(self.loads)):
            q = x[len(on) + c * width:len(on) + (c + 1) * width]
            force[c, bars], plane[c, flat] = q[:len(bars)], q[len(bars):]
        there = self.there[:, self.tie]
        m = len(self.bars)
        return {"mass": mass, "bound": best, "size": size[self.tie], "force": force * there[:, :m], "plane": plane * np.repeat(there[:, m:], 3, axis=1), "moves": best_moves}

    def spare(self, size, load, gone=()):
        """How many times `load` fits in a structure of these sizes with some groups gone. Forces may share out freely."""
        np = self.np
        from scipy import sparse
        from scipy.optimize import linprog
        size, m, k = np.asarray(size, float), len(self.bars), len(self.rows)
        ok = (size > 1e-9 * max(size.max(), 1e-300)) & ~np.isin(self.tie, list(gone))
        b, p = np.flatnonzero(ok[:m]), np.flatnonzero(ok[m:])
        free = np.flatnonzero(self.free)
        top = np.abs(load).max()
        s = max(float((size[b] * self.pull[b]).max(initial=0)), float((size[m + p] * self.skin).max(initial=0)), 1e-300)
        A = sparse.hstack([self.B[free][:, b], self.P[free][:, (p[:, None] * 3 + np.arange(3)).ravel()], sparse.csr_matrix(np.asarray(load, float).ravel()[free, None] / top)], format="csr")
        limits = [(-self.push[i] * size[i] / s, self.pull[i] * size[i] / s) for i in b] + [(None, None)] * (3 * len(p)) + [(0, None)]
        extra = {}
        if len(p):
            S = sparse.hstack([sparse.csr_matrix((k * len(p), len(b))), sparse.kron(sparse.eye(len(p)), self.rows), sparse.csr_matrix((k * len(p), 1))], format="csr")
            extra = {"A_ub": sparse.vstack([S, -S]), "b_ub": np.tile(np.repeat(size[m + p] * self.skin / s, k), 2)}
        cost = np.zeros(A.shape[1])
        cost[-1] = -1
        r = linprog(cost, A_eq=A, b_eq=np.zeros(len(free)), bounds=limits, method="highs", **extra)
        return float(r.x[-1]) * s / top if r.status == 0 else 0.0

    def audit(self, size, force, plane=None):
        """How far the forces are from balancing the loads, and the largest use of the allowed stress. Needs no solver."""
        np = self.np
        size, m = np.asarray(size, float), len(self.bars)
        left = worst = 0.0
        for c, f in enumerate(np.asarray(force, float)):
            there = self.there[c][self.tie]
            total = self.B @ (f * there[:m]) + self.loads[c]
            n = np.zeros((0, 3))
            if len(self.panels):
                n = np.asarray(plane[c], float).reshape(-1, 3) * there[m:, None]
                total = total + self.P @ n.ravel()
            left = max(left, float(np.abs(total[self.free]).max() / max(np.abs(self.loads[c]).max(), 1e-300)))
            need = np.r_[np.maximum(f / self.pull, -f / self.push) * there[:m], np.abs(n @ self.rows.T).max(axis=1) / self.skin if len(n) else []]
            floor = 1e-9 * max(size.max(), 1e-300)
            worst = max(worst, float((need / np.maximum(size, floor)).max()))
        return {"unbalanced": left, "stress_use": worst}


def connect(points, reach, blocked=None):
    """Every pair of points no further apart than `reach`, without those that pass through another point."""
    import numpy as np
    from scipy.spatial import cKDTree
    x = np.asarray(points, float)
    tree = cKDTree(x)
    pairs = tree.query_pairs(reach * (1 + 1e-9), output_type="ndarray")
    pairs = pairs[np.lexsort((pairs[:, 1], pairs[:, 0]))]
    a, b = x[pairs[:, 0]], x[pairs[:, 1]]
    far = np.linalg.norm(b - a, axis=1)
    keep = np.ones(len(pairs), bool)
    near = tree.query_ball_point((a + b) / 2, far / 2 * (1 - 1e-9))
    for i, group in enumerate(near):
        group = [g for g in group if g not in pairs[i]]
        if group:
            v = x[group] - a[i]
            u = (b[i] - a[i]) / far[i]
            keep[i] = np.linalg.norm(v - np.outer(v @ u, u), axis=1).min() > 1e-9 * far[i]
    pairs = pairs[keep]
    if blocked is not None:
        pairs = pairs[[not blocked(x[i], x[j]) for i, j in pairs]]
    return pairs


def crosses_box(a, b, low, high):
    """Whether the segment from a to b enters the open box."""
    t0, t1 = 0.0, 1.0
    for p, q, lo, hi in zip(a, b, low, high):
        d = q - p
        if abs(d) < 1e-15:
            if p <= lo + 1e-12 or p >= hi - 1e-12:
                return False
        else:
            s, e = sorted(((lo - p) / d, (hi - p) / d))
            t0, t1 = max(t0, s), min(t1, e)
    return t1 - t0 > 1e-9


def euler_push(length, young, diameter, factor=1.0):
    """Stress at which a thin tube of this diameter, free to turn at its ends, buckles, divided by `factor`. It does not depend on its wall."""
    return math.pi ** 2 * young * diameter ** 2 / 8 / length ** 2 / factor


def _layout_ground(raw):
    import numpy as np
    core.keys(raw, "input", ("supports", "loads", "material"), ("grid", "points", "reach", "avoid", "tube", "buckling_factor", "gone"))
    if ("grid" in raw) == ("points" in raw):
        raise core.Refused("give either grid or points")
    if "grid" in raw:
        g = core.keys(raw["grid"], "grid", ("from", "to", "step"))
        dim = len(g["from"]) if isinstance(g["from"], list) else 0
        if dim not in (2, 3):
            raise core.Refused("grid: from must be [x, y] or [x, y, z]")
        low, high, step = core.point(g["from"], "from", dim), core.point(g["to"], "to", dim), core.number(g["step"], "step", 0, open_low=True)
        count = [round((h - l) / step) for l, h in zip(low, high)]
        if min(count) < 0 or max(count) < 1 or any(abs(l + c * step - h) > 1e-9 * max(1, abs(h)) for l, h, c in zip(low, high, count)) or math.prod(c + 1 for c in count) > 5000:
            raise core.Refused("grid: the step must divide the box, with at most 5000 points")
        x = np.stack(np.meshgrid(*[l + step * np.arange(c + 1) for l, c in zip(low, count)], indexing="ij"), -1).reshape(-1, dim)
    else:
        if not isinstance(raw["points"], list) or not 2 <= len(raw["points"]) <= 5000 or not isinstance(raw["points"][0], list) or len(raw["points"][0]) not in (2, 3):
            raise core.Refused("points must be 2 to 5000 places")
        dim = len(raw["points"][0])
        x = np.array([core.point(p, "point", dim) for p in raw["points"]])
    boxes = []
    for i, b in enumerate(raw.get("avoid", [])):
        core.keys(b, f"avoid {i + 1}", ("box",))
        if not isinstance(b["box"], list) or len(b["box"]) != 2:
            raise core.Refused("avoid: a box is [lowest corner, highest corner]")
        boxes.append([core.point(c, "box", dim) for c in b["box"]])
    x = x[[not any(all(l + 1e-12 < v < h - 1e-12 for v, l, h in zip(p, lo, hi)) for lo, hi in boxes) for p in x]]
    reach = core.number(raw.get("reach", 1e9), "reach", 0, open_low=True)
    bars = connect(x, min(reach, float(np.linalg.norm(np.ptp(x, axis=0)))), (lambda a, b: any(crosses_box(a, b, lo, hi) for lo, hi in boxes)) if boxes else None)
    if not len(bars):
        raise core.Refused("no bar fits: raise the reach")
    if len(bars) > 2_000_000:
        raise core.Refused("too many possible bars: use a larger step or a shorter reach")

    def index(at, name):
        at = np.array(core.point(at, name, dim))
        i = int(np.argmin(((x - at) ** 2).sum(1)))
        if np.linalg.norm(x[i] - at) > 1e-6:
            raise core.Refused(f"{name}: there is no point of the structure at {at.tolist()}")
        return i
    held = set()
    for s in raw["supports"]:
        core.keys(s, "support", ("at",), ("hold",))
        for h in s.get("hold", "xyz"[:dim]):
            if h not in "xyz"[:dim]:
                raise core.Refused("support: hold must list x, y or z")
            held.add(index(s["at"], "support") * dim + "xyz".index(h))
    m = core.keys(raw["material"], "material", ("tension", "compression", "density"), ("young",))
    pull, push, rho = (core.number(core.quantity(m[k], k)[0], k, 0, open_low=True) for k in ("tension", "compression", "density"))
    length = np.linalg.norm(x[bars[:, 1]] - x[bars[:, 0]], axis=1)
    push = np.full(len(bars), push)
    if "tube" in raw:
        if "young" not in m:
            raise core.Refused("tube: the material needs young, to know when the bars buckle")
        push = np.minimum(push, euler_push(length, core.number(core.quantity(m["young"], "young")[0], "young", 0, open_low=True), core.number(core.quantity(raw["tube"], "tube")[0], "tube", 0, open_low=True), core.number(raw.get("buckling_factor", 1.0), "buckling_factor", 0, open_low=True)))
    if not isinstance(raw["loads"], dict) or not raw["loads"]:
        raise core.Refused("loads must be an object with a name for each case")
    names, loads = [], []
    for n, case in raw["loads"].items():
        f = np.zeros((len(x), dim))
        for one in case:
            core.keys(one, f"load {n}", ("at", "force"))
            f[index(one["at"], f"load {n}")] += [core.quantity(v, "force")[0] for v in one["force"]]
        names.append(n)
        loads.append(f)
    return x, bars, loads, names, held, pull, push, rho


def with_damage(ground, part, start=None, note=None, rounds=40):
    """Least mass that holds every load, and `part` of every load with any one group gone.

    Damage is added only where the present answer fails, so the bound stays valid: more cases can only add mass.
    Returns the grown problem, its answer and the damaged cases as (load, group)."""
    import copy
    np = ground.np
    base, there, added = ground.loads.copy(), ground.there.copy(), []
    g = copy.copy(ground)
    r = g.solve(start)
    for turn in range(rounds):
        size, use = np.zeros(g.groups), g.use(r["moves"]) / g.group_price
        np.maximum.at(size, g.tie, r["size"])
        used = np.flatnonzero(size > 1e-6 * size.max())
        left = sorted((g.spare(r["size"], base[c], [i]), c, int(i)) for i in used for c in range(len(base)))
        new = [(c, i) for f, c, i in left if f < part * (1 - 1e-6) and (c, i) not in added][:12]  # The worst first: they often cure the rest.
        if note:
            note(turn, r["mass"], len(added), len(new))
        if not new:
            return g, r, added
        added += new
        g = copy.copy(ground)
        g.loads = np.vstack([base] + [part * base[c] for c, _ in added])
        g.there = np.vstack([there] + [(there[c] & (np.arange(g.groups) != i)) for c, i in added])
        try:
            r = g.solve(np.union1d(used, np.flatnonzero(use > 0.8)))
        except core.Refused:  # With so few bars nothing holds the damaged cases.
            r = g.solve(start)
    raise core.Refused("the damaged cases did not settle")


def layout(raw: Any) -> dict[str, Any]:
    import numpy as np
    x, bars, loads, names, held, pull, push, rho = _layout_ground(raw)
    part = core.number(raw.get("gone", 0), "gone", 0, 1)
    length = np.linalg.norm(x[bars[:, 1]] - x[bars[:, 0]], axis=1)
    start = np.flatnonzero(length <= np.quantile(length, min(1.0, 2000 / len(bars))) * (1 + 1e-9))
    g, added = Ground(x, bars, loads, held, pull, push, rho), []
    try:
        g.solve(start)
    except core.Refused:
        start = np.arange(len(bars))
    if part:
        g, r, added = with_damage(g, part, start)
    else:
        r = g.solve(start)
    used = np.flatnonzero(r["size"] > 1e-7 * r["size"].max())
    cases = [{"load": n, "gone": None} for n in names] + [{"load": names[c], "gone": [int(v) for v in bars[i]]} for c, i in added]
    return {"points": x.tolist(), "mass": r["mass"], "bound": r["bound"], "possible_bars": len(bars), "cases": cases,
            "bars": [{"from": int(bars[i, 0]), "to": int(bars[i, 1]), "area": float(r["size"][i]), "force": [float(v) for v in r["force"][:, i]]} for i in used],
            "moves": r["moves"].reshape(len(cases), *x.shape).tolist()}


def _check_layout(raw, out) -> list[str]:
    import numpy as np
    x, bars, loads, names, held, pull, push, rho = _layout_ground(raw)
    if not np.allclose(x, np.array(out["points"])) or len(bars) != out["possible_bars"]:
        return ["the points are not those of the specification"]
    place = {tuple(b): i for i, b in enumerate(bars.tolist())}
    part = raw.get("gone", 0)
    cases, gone = [], []
    for c in out["cases"]:
        cases.append(loads[names.index(c["load"])] * (1 if c["gone"] is None else part))
        gone.append(() if c["gone"] is None else (place[tuple(c["gone"])],))
    if [c["load"] for c in out["cases"][:len(names)]] != names or any(c["gone"] for c in out["cases"][:len(names)]):
        return ["a load of the specification is missing"]
    g = Ground(x, bars, cases, held, pull, push, rho, gone=gone)
    size, force = np.zeros(len(bars)), np.zeros((len(cases), len(bars)))
    for b in out["bars"]:
        i = place.get((b["from"], b["to"]))
        if i is None or b["area"] < 0:
            return ["a bar is not one of those allowed"]
        size[i], force[:, i] = b["area"], b["force"]
    bad, a = [], g.audit(size, force)
    if a["unbalanced"] > 1e-5:
        bad.append(f"the forces do not balance the loads: {a['unbalanced']:.2g} of the largest load is left")
    if a["stress_use"] > 1 + 1e-5:
        bad.append(f"a bar works at {a['stress_use']:.4g} times its allowed stress")
    mass, bound = float(size @ g.price), g.bound(np.array(out["moves"]).reshape(len(cases), -1))
    if abs(mass - out["mass"]) > 1e-6 * mass:
        bad.append(f"the mass is {mass:.6g}, not {out['mass']:.6g}")
    if out["bound"] > bound * (1 + 1e-9):
        bad.append(f"the stored movements prove {bound:.6g}, not {out['bound']:.6g}")
    if part:
        for i in np.flatnonzero(size > 1e-6 * size.max()):
            if any(g.spare(size, f, [i]) < part * (1 - 1e-4) for f in loads):
                bad.append(f"with the bar {bars[i].tolist()} gone it does not hold")
                break
    return bad


# ---------------------------------------------------------------- density

class Block:
    """A block of equal cells, two or three dimensional, for the density method."""

    def __init__(self, cells, poisson=0.3):
        import numpy as np
        self.np, self.cells, self.dim = np, tuple(cells), len(cells)
        d = self.dim
        self.shape = tuple(c + 1 for c in cells)
        number = np.arange(math.prod(self.shape)).reshape(self.shape)
        corners = np.stack(np.meshgrid(*[[0, 1]] * d, indexing="ij"), -1).reshape(-1, d)
        self.nodes = np.stack([number[tuple(slice(o, o + c) for o, c in zip(k, cells))].ravel() for k in corners], 1)
        self.dofs = (self.nodes[:, :, None] * d + np.arange(d)).reshape(len(self.nodes), -1)
        self.count = number.size * d
        g = np.array([-1, 1]) / math.sqrt(3)
        if d == 2:  # Plane stress, thickness 1.
            C = np.array([[1, poisson, 0], [poisson, 1, 0], [0, 0, (1 - poisson) / 2]]) / (1 - poisson ** 2)
            pairs = [(0, 1)]
        else:
            C = np.zeros((6, 6))
            C[:3, :3] = poisson
            C[range(3), range(3)] = 1 - poisson
            C[range(3, 6), range(3, 6)] = (1 - 2 * poisson) / 2
            C /= (1 + poisson) * (1 - 2 * poisson)
            pairs = [(0, 1), (1, 2), (0, 2)]
        side = 2.0 * corners - 1
        K = np.zeros((len(corners) * d,) * 2)
        for q in np.stack(np.meshgrid(*[g] * d, indexing="ij"), -1).reshape(-1, d):
            one = (1 + side * q) / 2
            grad = np.stack([np.prod(np.delete(one, a, 1), 1) * side[:, a] for a in range(d)], 1)  # Unit cells: d/dx = 2 d/dq, times 1/2.
            B = np.zeros((d + len(pairs), len(K)))
            for a in range(d):
                B[a, a::d] = grad[:, a]
            for i, (a, b) in enumerate(pairs):
                B[d + i, a::d], B[d + i, b::d] = grad[:, b], grad[:, a]
            K += B.T @ C @ B / 2 ** d
        self.K = K
        self.rows = np.repeat(self.dofs, len(K), axis=1).ravel()
        self.cols = np.tile(self.dofs, (1, len(K))).ravel()

    def solve(self, stiff, loads, free, guess=None):
        """Movements for each load. Direct in two dimensions, by iterations in three."""
        np = self.np
        from scipy import sparse
        from scipy.sparse.linalg import LinearOperator, cg, splu
        A = sparse.csc_matrix(((stiff[:, None] * self.K.ravel()).ravel(), (self.rows, self.cols)), shape=(self.count,) * 2)
        where = np.flatnonzero(free)
        A = A[where][:, where]
        u = np.zeros_like(loads)
        if self.dim == 2:
            try:
                lu = splu(A, permc_spec="MMD_AT_PLUS_A", options={"SymmetricMode": True})
            except RuntimeError:
                raise core.Refused("the block can move freely: it needs more supports") from None
            for i, f in enumerate(loads):
                u[i, where] = lu.solve(f[where])
            if not np.all(np.isfinite(u)) or np.abs(A @ u[:, where].T - loads[:, where].T).max() > 1e-6 * np.abs(loads).max():
                raise core.Refused("the block can move freely: it needs more supports")
            return u
        A = A.tocsr()
        inverse = 1 / A.diagonal()
        M = LinearOperator(A.shape, matvec=lambda v: inverse * v)
        for i, f in enumerate(loads):
            v, bad = cg(A, f[where], x0=None if guess is None else guess[i, where], rtol=1e-7, maxiter=20000, M=M)
            if bad:
                raise core.Refused("the movements did not settle: the block may need more supports")
            u[i, where] = v
        return u

    def energy(self, u):
        e = u[self.dofs]
        return self.np.einsum("ij,jk,ik->i", e, self.K, e)


def _density_problem(raw):
    import numpy as np
    core.keys(raw, "input", ("cells", "fraction", "supports", "loads"), ("radius", "filter", "penalty", "poisson", "weights", "empty", "full", "steps", "tolerance"))
    c = raw["cells"]
    if not isinstance(c, list) or len(c) not in (2, 3) or any(isinstance(v, bool) or not isinstance(v, int) or v < 1 for v in c) or math.prod(c) > 200_000:
        raise core.Refused("cells must be 2 or 3 whole numbers, with at most 200000 cells in all")
    d = len(c)
    block = Block(c, core.number(raw.get("poisson", 0.3), "poisson", 0, 0.49))
    where = np.stack(np.meshgrid(*[np.arange(n) for n in block.shape], indexing="ij"), -1).reshape(-1, d)

    def pick(one, name):
        lo, hi = np.array(core.point(one["from"], name, d)), np.array(core.point(one["to"], name, d))
        found = np.flatnonzero(np.all((where >= lo - 1e-9) & (where <= hi + 1e-9), axis=1))
        if not len(found):
            raise core.Refused(f"{name}: no corner of a cell is there")
        return found
    free = np.ones(block.count, bool)
    for s in raw["supports"]:
        core.keys(s, "support", ("from", "to"), ("hold",))
        for h in s.get("hold", "xyz"[:d]):
            if h not in "xyz"[:d]:
                raise core.Refused("support: hold must list x, y or z")
            free[pick(s, "support") * d + "xyz".index(h)] = False
    if not isinstance(raw["loads"], dict) or not raw["loads"]:
        raise core.Refused("loads must be an object with a name for each case")
    loads = np.zeros((len(raw["loads"]), block.count))
    for i, (n, case) in enumerate(raw["loads"].items()):
        for one in case:
            core.keys(one, f"load {n}", ("from", "to", "force"))
            at = pick(one, f"load {n}")
            for a, v in enumerate(core.point(one["force"], "force", d)):
                loads[i, at * d + a] += v / len(at)  # The force is shared among the corners.
    weights = np.array([core.number((raw.get("weights") or {}).get(n, 1.0), "weight", 0) for n in raw["loads"]])
    centre = np.stack(np.meshgrid(*[np.arange(n) + 0.5 for n in c], indexing="ij"), -1).reshape(-1, d)
    fixed = np.full(len(centre), np.nan)
    for name, value in (("full", 1.0), ("empty", 0.0)):
        for b in raw.get(name, []):
            core.keys(b, name, ("box",))
            fixed[np.all((centre > np.array(b["box"][0])) & (centre < np.array(b["box"][1])), axis=1)] = value
    return block, free, loads, weights, centre, fixed


def _filter(centre, radius):
    import numpy as np
    from scipy import sparse
    from scipy.spatial import cKDTree
    pairs = cKDTree(centre).query_pairs(radius, output_type="ndarray")
    far = np.linalg.norm(centre[pairs[:, 0]] - centre[pairs[:, 1]], axis=1)
    n = len(centre)
    H = sparse.csr_matrix((np.r_[radius - far, radius - far, np.full(n, radius)], (np.r_[pairs[:, 0], pairs[:, 1], np.arange(n)], np.r_[pairs[:, 1], pairs[:, 0], np.arange(n)])), shape=(n, n))
    return H, np.asarray(H.sum(1)).ravel()


def _stiffness(real, penalty):
    return 1e-9 + real ** penalty * (1 - 1e-9)


def density(raw: Any, note=None) -> dict[str, Any]:
    import numpy as np
    block, free, loads, weights, centre, fixed = _density_problem(raw)
    part = core.number(raw["fraction"], "fraction", 0, 1, open_low=True)
    penalty = core.number(raw.get("penalty", 3), "penalty", 1, 10)
    kind = raw.get("filter", "sensitivity")
    if kind not in ("sensitivity", "density"):
        raise core.Refused("filter must be sensitivity or density")
    H, Hs = _filter(centre, core.number(raw.get("radius", 1.5), "radius", 0, open_low=True))
    known = ~np.isnan(fixed)
    amount = part * len(centre)
    if (fixed == 1).sum() >= amount or (fixed != 0).sum() <= amount:
        raise core.Refused("the full and empty cells leave no room for that fraction")
    smooth = (lambda x: np.asarray(H @ x) / Hs) if kind == "density" else (lambda x: x)

    def real_of(x):
        r = smooth(x)
        r[known] = fixed[known]
        return r
    x = np.where(known, np.nan_to_num(fixed), (amount - (fixed == 1).sum()) / (~known).sum())
    u, change, step, steps = None, 1.0, 0, int(core.number(raw.get("steps", 2000), "steps", 1, 20000))
    stop = core.number(raw.get("tolerance", 0.01), "tolerance", 0)
    while change > stop and step < steps:
        step += 1
        real = real_of(x)
        u = block.solve(_stiffness(real, penalty), loads, free, u)
        slope = sum(w * -penalty * real ** (penalty - 1) * (1 - 1e-9) * block.energy(v) for w, v in zip(weights, u))
        each = np.where(known, 0.0, 1.0)
        if kind == "density":
            slope, each = np.asarray(H.T @ (slope * each / Hs)), np.asarray(H.T @ (each / Hs))
        else:
            slope = np.asarray(H @ (x * slope)) / Hs / np.maximum(1e-3, x)
        lo, hi = 0.0, 1e9 * max(1.0, float(-slope.min()))
        while hi - lo > 1e-6 * (hi + lo) and hi > 1e-40:
            middle = (lo + hi) / 2 if lo else hi / 2 if hi > 1e-30 else 0
            new = np.clip(x * np.sqrt(np.maximum(0, -slope) / np.maximum(each, 1e-30) / middle), np.maximum(0, x - 0.2), np.minimum(1, x + 0.2))
            new[known] = fixed[known]
            total = real_of(new).sum()
            if total > amount:
                lo = middle
            else:
                hi = middle
                if not lo and total < amount * (1 - 1e-12) and hi < 1e-30:
                    break
        change, x = float(np.abs(new - x).max()), new
        if note:
            note(step, change)
    real = np.round(real_of(x), 6)
    out = _measure(block, free, loads, weights, real, penalty)
    return {**out, "steps": step, "settled": change <= stop, "density": real.tolist()}


def _measure(block, free, loads, weights, real, penalty):
    np = block.np
    u = block.solve(_stiffness(real, penalty), loads, free)
    each = [float(f @ v) for f, v in zip(loads, u)]
    return {"compliance": float(weights @ np.array(each)), "compliance_by_load": each, "fraction": float(real.mean()), "grey": float((4 * real * (1 - real)).mean())}


def _check_density(raw, out) -> list[str]:
    import numpy as np
    block, free, loads, weights, centre, fixed = _density_problem(raw)
    real = np.array(out["density"])
    if real.shape != (len(centre),) or real.min() < 0 or real.max() > 1:
        return ["the densities do not match the cells"]
    known = ~np.isnan(fixed)
    bad = ["a cell that had to be full or empty is not"] if np.abs(real[known] - fixed[known]).max(initial=0) > 1e-6 else []
    m = _measure(block, free, loads, weights, real, raw.get("penalty", 3))
    if m["fraction"] > raw["fraction"] * (1 + 1e-4):
        bad.append(f"it uses {m['fraction']:.5g} of the block, more than allowed")
    if abs(m["compliance"] - out["compliance"]) > 1e-4 * m["compliance"]:
        bad.append(f"the compliance is {m['compliance']:.6g}, not {out['compliance']:.6g}")
    return bad


# ---------------------------------------------------------------- command line

def _digest(spec):
    return hashlib.sha256(json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def run(spec: Any) -> dict[str, Any]:
    core.keys(spec, "specification", ("method", "input"))
    if spec["method"] not in EXAMPLES:
        raise core.Refused("method must be layout or density")
    try:
        result = {"layout": layout, "density": density}[spec["method"]](spec["input"])
    except (KeyError, TypeError, IndexError, AttributeError) as error:
        raise core.Refused(f"the input is not well formed: {error!r}") from error
    return {"tool": "ufd_topology", "spec": spec, "digest": _digest(spec), "result": result}


def verify(artifact: Any) -> list[str]:
    """Problems found, or an empty list. The layout is checked without solving it again: balance, stresses and lower bound."""
    try:
        if artifact["digest"] != _digest(artifact["spec"]):
            return ["the specification was changed after the run"]
        return {"layout": _check_layout, "density": _check_density}[artifact["spec"]["method"]](artifact["spec"]["input"], artifact["result"])
    except (KeyError, TypeError, IndexError, ValueError) as error:
        return [f"the file is not complete: {error!r}"]


def story(artifact) -> str:
    r = artifact["result"]
    if artifact["spec"]["method"] == "layout":
        return (f"mass {r['mass']:.6g} kg with {len(r['bars'])} bars out of {r['possible_bars']} possible; no choice of them can weigh less than {r['bound']:.6g} kg\n"
                f"loads checked: {len(r['cases'])}. The forces share out freely, so check it with ufd_simulate (frames) before trusting it")
    return f"compliance {r['compliance']:.6g} with {100 * r['fraction']:.3g}% of the block, in {r['steps']} steps" + ("" if r["settled"] else " (it had not settled)") + f"; undecided cells {100 * r['grey']:.3g}%"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("example").add_argument("method", nargs="?", choices=sorted(EXAMPLES), default="layout")
    one = sub.add_parser("run")
    one.add_argument("spec")
    one.add_argument("--out", required=True)
    sub.add_parser("verify").add_argument("artifact")
    a = parser.parse_args(argv)
    try:
        if a.command == "example":
            print(json.dumps(EXAMPLES[a.method], indent=2))
            return 0
        raw = json.loads(Path(a.spec if a.command == "run" else a.artifact).read_text(encoding="utf-8"))
        if a.command == "run":
            made = run(raw)
            Path(a.out).write_text(json.dumps(made) + "\n", encoding="utf-8")
            print(story(made))
            return 0
        bad = verify(raw)
        print("\n".join(bad) if bad else "verified: " + story(raw))
        return 1 if bad else 0
    except ImportError:
        print("this tool needs NumPy and SciPy", file=sys.stderr)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
