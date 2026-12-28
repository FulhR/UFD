#!/usr/bin/env python3
"""Simulate frames and trusses in space: movement, stress, natural frequencies and buckling. Needs NumPy and SciPy.

Members are straight. Between two joints the formulas of a beam are exact when it is still, and vibration and buckling
divide each member until the result settles.
"""
from __future__ import annotations

import math
from typing import Any

try:
    from . import ufd_sim_core as core
except ImportError:
    import ufd_sim_core as core

ABOUT = {
    "title": "Frames, trusses and beams in space: movement, stress, natural frequencies and buckling",
    "input": {
        "nodes": "name -> [x, y, z], in metres or with a unit",
        "members": "list of {from, to, section, material}, and optional joint: rigid (default), bar (turns freely at both ends and only pulls or pushes), "
                   "pin_from or pin_to; up: a direction that fixes how the section is turned, default [0,0,1]; load: [qx,qy,qz] in N/m",
        "sections": "name -> {round: diameter, inner: optional}, {rect: [width, height]}, {box: [width, height, wall]} or {area, iy, iz, j, cy, cz, shear}. "
                    "Height is measured along up. For a bar only the area is needed",
        "materials": "name -> {young, density, poisson (default 0.3), strength (optional)}",
        "supports": "node -> \"fixed\", \"pinned\" or a list of what is held: x, y, z, rx, ry, rz",
        "loads": "optional: node -> [fx, fy, fz] or [fx, fy, fz, mx, my, mz]", "gravity": "optional: [gx, gy, gz] in m/s^2, for the weight of the members",
        "masses": "optional: node -> kg", "modes": "optional: how many natural frequencies", "buckling": "optional: true to know how many times the loads fit before it buckles",
        "plane": "optional: xy, xz or yz, to allow movement only in that plane",
        "shear": "optional: false for the classical theory, which ignores the shape change by shear"},
    "values": "NODE_ux ... NODE_rz, NODE_fx ... (reactions), mass, force_K (tension of member K, counted from 1), stress_K and stress_max, frequency_K, buckling_factor",
    "assumes": ["Materials are elastic and movements small", "Joints are perfectly rigid or perfectly free, and sections do not deform",
                "Stress is that of stretching and bending. It leaves out shear, torsion and what joints and holes add", "There is no damping"],
    "needs": "NumPy and SciPy",
}
AXES = ("x", "y", "z", "rx", "ry", "rz")
M = {"m": 1}


def _size(raw, name, dims, low=0.0):
    value, unit = core.quantity(raw, name)
    if unit is not None and unit != dims:
        raise core.Refused(f"{name} has the wrong unit")
    return core.number(value, name, low, open_low=True)


def section(raw: Any, name: str, poisson: float = 0.3) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise core.Refused(f"{name} must be an object")
    if "round" in raw:
        core.keys(raw, name, ("round",), ("inner",))
        d, i = _size(raw["round"], name, M), _size(raw["inner"], name, M) if raw.get("inner") else 0.0
        if i >= d:
            raise core.Refused(f"{name}: the inner diameter must be smaller")
        second, q = math.pi * (d ** 4 - i ** 4) / 64, (i / d) ** 2
        area = math.pi * (d * d - i * i) / 4
        # Shear coefficient of a hollow circle (Cowper, 1966). It is 6(1+v)/(7+6v) when solid.
        k = 6 * (1 + poisson) * (1 + q) ** 2 / ((7 + 6 * poisson) * (1 + q) ** 2 + (20 + 12 * poisson) * q)
        return {"area": area, "iy": second, "iz": second, "j": 2 * second, "cy": d / 2, "cz": d / 2, "shear": (k * area, k * area), "round": True}
    if "rect" in raw or "box" in raw:
        kind = "rect" if "rect" in raw else "box"
        core.keys(raw, name, (kind,))
        if not isinstance(raw[kind], list) or len(raw[kind]) != (2 if kind == "rect" else 3):
            raise core.Refused(f"{name}: write {kind} as [width, height{', wall' if kind == 'box' else ''}]")
        b, h, *t = (_size(v, name, M) for v in raw[kind])
        if kind == "box":
            t = t[0]
            if 2 * t >= min(b, h):
                raise core.Refused(f"{name}: the wall is too thick")
            bi, hi = b - 2 * t, h - 2 * t
            area = b * h - bi * hi
            middle = (b - t) * (h - t)
            return {"area": area, "iy": (b * h ** 3 - bi * hi ** 3) / 12, "iz": (h * b ** 3 - hi * bi ** 3) / 12, "j": 2 * t * middle ** 2 / (b + h - 2 * t),
                    "cy": b / 2, "cz": h / 2, "shear": (2 * t * b, 2 * t * h), "round": False}
        long, short = max(b, h), min(b, h)
        j = long * short ** 3 * (1 / 3 - 64 / math.pi ** 5 * short / long * sum(math.tanh((2 * i + 1) * math.pi * long / (2 * short)) / (2 * i + 1) ** 5 for i in range(20)))
        return {"area": b * h, "iy": b * h ** 3 / 12, "iz": h * b ** 3 / 12, "j": j, "cy": b / 2, "cz": h / 2, "shear": (5 / 6 * b * h,) * 2, "round": False}
    core.keys(raw, name, ("area",), ("iy", "iz", "j", "cy", "cz", "shear"))
    out = {"area": _size(raw["area"], name, {"m": 2}), "round": False}
    for k in ("iy", "iz", "j"):
        out[k] = _size(raw[k], name, {"m": 4}) if k in raw else None
    for k in ("cy", "cz"):
        out[k] = _size(raw[k], name, M) if k in raw else None
    out["shear"] = (_size(raw["shear"], name, {"m": 2}),) * 2 if "shear" in raw else None
    return out


def _matrices(np, L, s, E, G, rho, axial, shear):
    """Stiffness, mass and effect of the axial force of one piece, in its own axes."""
    A, Iy, Iz, J = s["area"], s["iy"], s["iz"], s["j"]
    k, m, g = np.zeros((12, 12)), np.zeros((12, 12)), np.zeros((12, 12))
    for i, j, v in ((0, 0, 1), (6, 6, 1), (0, 6, -1), (6, 0, -1)):
        k[i, j] += E * A / L * v
        k[i + 3, j + 3] += G * J / L * v
        m[i, j] += rho * A * L / 6 * (2 if i == j else 1)
        m[i + 3, j + 3] += rho * (Iy + Iz) * L / 6 * (2 if i == j else 1)
    for I, area, (v1, t1, v2, t2), sign in ((Iz, 0, (1, 5, 7, 11), 1), (Iy, 1, (2, 4, 8, 10), -1)):
        phi = 12 * E * I / (G * s["shear"][area] * L * L) if shear and s["shear"] else 0.0
        at = np.ix_((v1, t1, v2, t2), (v1, t1, v2, t2))
        flip = np.diag([1, sign, 1, sign])
        base = np.array([[12, 6 * L, -12, 6 * L], [6 * L, (4 + phi) * L * L, -6 * L, (2 - phi) * L * L], [-12, -6 * L, 12, -6 * L], [6 * L, (2 - phi) * L * L, -6 * L, (4 + phi) * L * L]])
        k[at] += flip @ base @ flip * E * I / (L ** 3 * (1 + phi))
        # Shapes of the movement and the turn along the piece, exact for the shear, integrated with four points.
        x = 0.5 + 0.5 * np.array([-0.861136311594053, -0.339981043584856, 0.339981043584856, 0.861136311594053])
        w = 0.5 * np.array([0.347854845137454, 0.652145154862546, 0.652145154862546, 0.347854845137454])
        f = 1 / (1 + phi)
        move = f * np.array([1 - 3 * x ** 2 + 2 * x ** 3 + phi * (1 - x), L * (x - 2 * x ** 2 + x ** 3 + phi * (x - x ** 2) / 2), 3 * x ** 2 - 2 * x ** 3 + phi * x, L * (-x ** 2 + x ** 3 - phi * (x - x ** 2) / 2)])
        slope = f / L * np.array([-6 * x + 6 * x ** 2 - phi, L * (1 - 4 * x + 3 * x ** 2 + phi * (1 - 2 * x) / 2), 6 * x - 6 * x ** 2 + phi, L * (-2 * x + 3 * x ** 2 - phi * (1 - 2 * x) / 2)])
        turn = f / L * np.array([-6 * x + 6 * x ** 2, L * (1 - 4 * x + 3 * x ** 2 + phi * (1 - x)), 6 * x - 6 * x ** 2, L * (-2 * x + 3 * x ** 2 + phi * x)])
        m[at] += flip @ (rho * A * L * (move * w) @ move.T + (rho * I * L * (turn * w) @ turn.T if shear else 0)) @ flip
        g[at] += flip @ (axial * L * (slope * w) @ slope.T) @ flip
    return k, m, g


class Frame:
    def __init__(self, raw: Any):
        import numpy as np
        core.keys(raw, "input", ("nodes", "members", "sections", "materials", "supports"), ("loads", "gravity", "masses", "modes", "buckling", "shear", "plane"))
        self.np = np
        if not isinstance(raw["nodes"], dict) or not 2 <= len(raw["nodes"]) <= 2000:
            raise core.Refused("nodes must have between 2 and 2000 places")
        self.names = [str(n) for n in raw["nodes"]]
        self.place = {}
        for n, p in raw["nodes"].items():
            if not isinstance(p, list) or len(p) != 3:
                raise core.Refused(f"node {n} must be [x, y, z]")
            self.place[str(n)] = np.array([core.quantity(v, f"node {n}")[0] for v in p])
        self.shear = raw.get("shear", True) is not False
        if raw.get("plane") not in (None, "xy", "xz", "yz"):
            raise core.Refused("plane must be xy, xz or yz")
        out = {None: None, "xy": 2, "xz": 1, "yz": 0}[raw.get("plane")]
        self.flat = [] if out is None else [out, *(3 + i for i in range(3) if i != out)]
        self.materials = {}
        for n, m in raw["materials"].items():
            core.keys(m, f"material {n}", ("young", "density"), ("poisson", "strength"))
            pa = {"kg": 1, "m": -1, "s": -2}
            young, nu = _size(m["young"], f"material {n}", pa), core.number(m.get("poisson", 0.3), f"material {n}: poisson", 0, 0.5)
            self.materials[n] = {"E": young, "G": young / 2 / (1 + nu), "nu": nu, "rho": core.quantity(m["density"], f"material {n}")[0], "strength": _size(m["strength"], f"material {n}", pa) if "strength" in m else None}
        self.members = []
        if not isinstance(raw["members"], list) or not 1 <= len(raw["members"]) <= 5000:
            raise core.Refused("members must be a list of 1 to 5000 members")
        for i, r in enumerate(raw["members"], 1):
            core.keys(r, f"member {i}", ("from", "to", "section", "material"), ("joint", "up", "load"))
            a, b, joint = str(r["from"]), str(r["to"]), r.get("joint", "rigid")
            if a not in self.place or b not in self.place or r["material"] not in self.materials or r["section"] not in raw["sections"] or joint not in ("rigid", "bar", "pin_from", "pin_to"):
                raise core.Refused(f"member {i}: its nodes, material, section or joint are not known")
            along = self.place[b] - self.place[a]
            L = float(np.linalg.norm(along))
            if L <= 0:
                raise core.Refused(f"member {i} has no length")
            s = section(raw["sections"][r["section"]], f"section {r['section']}", self.materials[r["material"]]["nu"])
            if joint != "bar" and None in (s["iy"], s["iz"], s["j"]):
                raise core.Refused(f"member {i} bends, so its section needs iy, iz and j")
            x = along / L
            up = np.array(core.point(r.get("up", [0, 0, 1]), f"member {i}: up", 3), float)
            y = np.cross(up, x)
            if np.linalg.norm(y) < 1e-6 * max(np.linalg.norm(up), 1e-30):
                y = np.cross([0, 1.0, 0] if abs(x[1]) < 0.9 else [1.0, 0, 0], x)
            y /= np.linalg.norm(y)
            load = np.array(core.point(r.get("load", [0, 0, 0]), f"member {i}: load", 3))
            self.members.append({"a": a, "b": b, "L": L, "s": s, "m": self.materials[r["material"]], "joint": joint, "R": np.array([x, y, np.cross(x, y)]), "load": load})
        self.gravity = np.array(core.point(raw.get("gravity", [0, 0, 0]), "gravity", 3))
        self.held = {}
        for n, h in raw["supports"].items():
            h = {"fixed": list(AXES), "pinned": ["x", "y", "z"]}.get(h, h) if isinstance(h, str) else h
            if str(n) not in self.place or not isinstance(h, list) or not set(h) <= set(AXES):
                raise core.Refused(f"support {n} must be fixed, pinned or a list of " + ", ".join(AXES))
            self.held[str(n)] = {AXES.index(v) for v in h}
        self.loads = {}
        for n, f in (raw.get("loads") or {}).items():
            if str(n) not in self.place or not isinstance(f, list) or len(f) not in (3, 6):
                raise core.Refused(f"load {n} must have 3 or 6 numbers and be at a node")
            self.loads[str(n)] = np.array([core.quantity(v, f"load {n}")[0] for v in f] + [0.0] * (6 - len(f)))
        self.masses = {str(n): core.number(core.quantity(v, f"mass {n}")[0], f"mass {n}", 0) for n, v in (raw.get("masses") or {}).items()}
        if not set(self.masses) <= set(self.place):
            raise core.Refused("a mass is not at a node")

    def build(self, pieces: int, axial=None):
        """Join the pieces. Returns the matrices, the loads and which unknowns each piece uses."""
        np = self.np
        from scipy import sparse
        count = 6 * len(self.names)
        first = {n: 6 * i for i, n in enumerate(self.names)}
        rows, cols, ks, ms, gs, used = [], [], [], [], [], []
        load = np.zeros(6 * len(self.names))
        extra = []
        for n, f in self.loads.items():
            load[first[n]:first[n] + 6] += f
        for i, e in enumerate(self.members):
            parts = 1 if e["joint"] == "bar" else pieces
            L, s, m = e["L"] / parts, e["s"], e["m"]
            q = e["load"] + m["rho"] * s["area"] * self.gravity
            ends = [list(range(first[e["a"]], first[e["a"]] + 6))]
            for _ in range(parts - 1):
                ends.append(list(range(count, count + 6)))
                count += 6
            ends.append(list(range(first[e["b"]], first[e["b"]] + 6)))
            for end, joint in ((0, "pin_from"), (-1, "pin_to")):
                if e["joint"] == joint:  # The end gets turns of its own.
                    ends[end] = ends[end][:3] + list(range(count, count + 3))
                    count += 3
            if e["joint"] == "bar":
                k, mm, g = np.zeros((12, 12)), np.zeros((12, 12)), np.zeros((12, 12))
                for a in range(3):
                    for u, v, w in ((a, a, 2), (a + 6, a + 6, 2), (a, a + 6, 1), (a + 6, a, 1)):
                        mm[u, v] = m["rho"] * s["area"] * L / 6 * w
                        if a == 0:
                            k[u, v] = m["E"] * s["area"] / L * (1 if w == 2 else -1)
                        elif axial is not None:
                            g[u, v] = axial[i] / L * (1 if w == 2 else -1)
            else:
                k, mm, g = _matrices(np, L, s, m["E"], m["G"], m["rho"], 0.0 if axial is None else axial[i], self.shear)
            T = np.kron(np.eye(4), e["R"])
            local = e["R"] @ q
            f = np.zeros(12)
            f[[0, 1, 2, 6, 7, 8]] = np.tile(local * L / 2, 2)
            if e["joint"] != "bar":
                f[[5, 11]] = np.array([1, -1]) * local[1] * L * L / 12
                f[[4, 10]] = np.array([-1, 1]) * local[2] * L * L / 12
            k, mm, g, f = T.T @ k @ T, T.T @ mm @ T, T.T @ g @ T, T.T @ f
            for a, b in zip(ends, ends[1:]):
                at = np.array(a + b)
                rows.append(np.repeat(at, 12))
                cols.append(np.tile(at, 12))
                ks.append(k.ravel())
                ms.append(mm.ravel())
                gs.append(g.ravel())
                extra.append((at, f))
            used.append((ends, T, local, L))
        full = np.zeros(count)
        full[:len(load)] = load
        for at, f in extra:
            np.add.at(full, at, f)
        make = lambda v: sparse.csc_matrix((np.concatenate(v), (np.concatenate(rows), np.concatenate(cols))), shape=(count, count))  # noqa: E731
        K, Mm, Gm = make(ks), make(ms), make(gs)
        point = np.zeros(count)
        for n, v in self.masses.items():
            point[first[n]:first[n] + 3] += v
        Mm = Mm + sparse.diags(point)
        free = np.ones(count, bool)
        for n, h in self.held.items():
            for a in h:
                free[first[n] + a] = False
        for i in self.flat:
            free[i:len(self.names) * 6:6] = False
        for ends, *_ in used:  # Joints inside a member, and ends that turn by themselves.
            for end in ends:
                for i in self.flat:
                    free[end[i]] = False
        stiff = K.diagonal()
        idle = stiff <= 1e-12 * stiff.max()  # Turns of a node where only bars meet.
        if np.any(idle & (np.abs(full) > 0) & free):
            raise core.Refused("a moment or a sideways load acts where nothing resists it")
        return K, Mm, Gm, full, free & ~idle, first, used

    def still(self):
        """Movement under the loads, forces along each member and reactions."""
        np = self.np
        import warnings
        from scipy.sparse.linalg import splu
        K, _, _, f, free, first, used = self.build(1)
        u = np.zeros(len(f))
        where = np.flatnonzero(free)
        if len(where) and np.any(f[where]):
            part = K[where][:, where]
            scale = 1 / np.sqrt(part.diagonal())
            from scipy import sparse
            even = sparse.csc_matrix(sparse.diags(scale) @ part @ sparse.diags(scale))
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error")
                    lu = splu(even)
            except (RuntimeError, Warning):
                raise core.Refused("the structure can move freely: it needs more supports or members") from None
            right = scale * f[where]
            x = lu.solve(right)
            x += lu.solve(right - even @ x)
            left = np.linalg.norm(right - even @ x) / np.linalg.norm(right)
            pivots = np.abs(lu.U.diagonal())
            if not np.all(np.isfinite(x)) or pivots.min() < 1e-13 or left > 1e-6:
                raise core.Refused("the structure can move freely: it needs more supports or members")
            u[where] = scale * x
            self.trust = max(left, 2.3e-16 / pivots.min())
        else:
            self.trust = 1e-15
        reaction = K @ u - f
        inner = []
        for e, (ends, T, local, L) in zip(self.members, used):
            at = np.array(ends[0] + ends[1])
            d = T @ u[at]
            if e["joint"] == "bar":
                n = e["m"]["E"] * e["s"]["area"] / L * (d[6] - d[0])
                inner.append({"N": [n - 0 * local[0]], "end": np.array([-n] + [0.0] * 5), "q": local, "L": L})
                continue
            k = _matrices(np, L, e["s"], e["m"]["E"], e["m"]["G"], 0, 0, self.shear)[0]
            fixed = np.zeros(6)
            fixed[:3] = local * L / 2
            fixed[5], fixed[4] = local[1] * L * L / 12, -local[2] * L * L / 12
            inner.append({"end": k[:6] @ d - fixed, "q": local, "L": L})
        return u, reaction, inner, first

    def stress(self, i, inner, count):
        """Largest stress of a member at `count` places along it."""
        np = self.np
        e, s = self.members[i], self.members[i]["s"]
        x = np.linspace(0, inner["L"], count)
        f, q = inner["end"], inner["q"]
        pull = -f[0] - q[0] * x if e["joint"] != "bar" else np.full(count, -f[0])
        total = np.abs(pull) / s["area"]
        if e["joint"] == "bar":
            return float(total.max())
        mz, my = -f[5] + f[1] * x + q[1] * x * x / 2, -f[4] - f[2] * x - q[2] * x * x / 2
        if s["cy"] is None or s["cz"] is None:
            return None
        by, bz = np.abs(my) * s["cz"] / s["iy"], np.abs(mz) * s["cy"] / s["iz"]
        return float((total + (np.hypot(by, bz) if s["round"] else by + bz)).max())

    def frequencies(self, count, pieces):
        np = self.np
        from scipy import linalg, sparse
        from scipy.sparse.linalg import eigsh
        K, Mm, _, _, free, _, _ = self.build(pieces)
        where = np.flatnonzero(free)
        K, Mm = K[where][:, where], Mm[where][:, where]
        if len(where) <= max(600, 4 * count):
            if count > len(where):
                raise core.Refused("it asks for more frequencies than the structure has")
            w = linalg.eigh(K.toarray(), Mm.toarray(), eigvals_only=True, subset_by_index=[0, count - 1])
        else:
            size = K.diagonal().max() / Mm.diagonal().max()
            shift = -1e-9 * size
            w = np.sort(eigsh(sparse.csc_matrix(K), count, sparse.csc_matrix(Mm), sigma=shift, v0=np.ones(len(where)), return_eigenvectors=False))
        top = K.diagonal().max() / Mm.diagonal().max()
        return [math.sqrt(max(0.0, v)) / 2 / math.pi if v > 1e-10 * top or v > 1e-6 * w[-1] else 0.0 for v in w]

    def buckle(self, pieces, axial):
        np = self.np
        from scipy import linalg, sparse
        from scipy.sparse.linalg import eigsh
        K, _, G, _, free, _, _ = self.build(pieces, axial)
        where = np.flatnonzero(free)
        K, G = K[where][:, where], -G[where][:, where]
        if len(where) <= 600:
            top = linalg.eigh(G.toarray(), K.toarray(), eigvals_only=True, subset_by_index=[len(where) - 1] * 2)[0]
        else:
            top = eigsh(sparse.csc_matrix(G), 1, sparse.csc_matrix(K), which="LA", v0=np.ones(len(where)), return_eigenvectors=False)[0]
        return 1 / top if top > 1e-12 else math.inf


def simulate(raw: Any) -> dict[str, Any]:
    f = Frame(raw)
    np = f.np
    u, reaction, inner, first = f.still()
    values, warnings, inside = {}, [], True
    newton, metre = {"kg": 1, "m": 1, "s": -2}, {"m": 1}
    reach = max(float(np.ptp([p[i] for p in f.place.values()])) for i in range(3)) or max(e["L"] for e in f.members)
    big = float(np.abs(u.reshape(-1)[:6 * len(f.names)].reshape(-1, 6)[:, :3]).max())
    turn = float(np.abs(u[:6 * len(f.names)].reshape(-1, 6)[:, 3:]).max())
    pushes = float(np.abs(reaction).max())
    trust = max(1e-12, 100 * f.trust)
    for n in f.names:
        for i, a in enumerate(AXES):
            j = first[n] + i
            values[f"{n}_{'u' + a if i < 3 else a}"] = {"value": float(u[j]), "error": trust * (big if i < 3 else turn), "unit": metre if i < 3 else {"angle": 1}}
        for i in sorted(f.held.get(n, ())):
            values[f"{n}_{'f' + AXES[i] if i < 3 else 'm' + AXES[i][1]}"] = {"value": float(reaction[first[n] + i]), "error": trust * pushes, "unit": newton if i < 3 else {"kg": 1, "m": 2, "s": -2}}
    mass = sum(e["m"]["rho"] * e["s"]["area"] * e["L"] for e in f.members) + sum(f.masses.values())
    values["mass"] = {"value": mass, "error": 1e-13 * mass, "unit": {"kg": 1}}
    worst, broken = None, []
    axial = []
    pa = {"kg": 1, "m": -1, "s": -2}
    for i, (e, r) in enumerate(zip(f.members, inner)):
        # A load along a member makes its force change, and the middle value is the one that counts for buckling.
        force = -float(r["end"][0]) - (float(r["q"][0]) * r["L"] / 2 if e["joint"] != "bar" else 0.0)
        axial.append(force)
        values[f"force_{i + 1}"] = {"value": force, "error": trust * pushes, "unit": newton}
        levels = [f.stress(i, r, c) for c in (33, 65, 129)]
        if None not in levels:
            v, error, _ = core.settle(levels, trust * pushes / e["s"]["area"])
            error += 0 if e["joint"] == "bar" else trust * v
            values[f"stress_{i + 1}"] = {"value": v, "error": error, "unit": pa}
            if worst is None or v > worst["value"]:
                worst = values[f"stress_{i + 1}"]
            if e["m"]["strength"] and v > e["m"]["strength"]:
                broken.append(i + 1)
    if worst:
        values["stress_max"] = dict(worst)
    if broken:
        inside = False
        warnings.append(f"members {', '.join(map(str, broken[:10]))} pass their strength: a real one would yield or break")
    if big > 0.1 * reach:
        inside = False
        warnings.append(f"it moves {big:.3g} m, more than a tenth of its size, and the calculation is for small movements")
    slender = [i + 1 for i, e in enumerate(f.members) if e["joint"] != "bar" and (not f.shear or not e["s"]["shear"]) and e["L"] < 10 * math.sqrt(max(e["s"]["iy"], e["s"]["iz"]) * 12 / e["s"]["area"])]
    if slender:
        warnings.append(f"members {', '.join(map(str, slender[:10]))} are short and thick, and the shape change by shear is left out")
    modes = raw.get("modes") or 0
    if modes:
        if isinstance(modes, bool) or not isinstance(modes, int) or not 1 <= modes <= 100:
            raise core.Refused("modes must be between 1 and 100")
        only = all(e["joint"] == "bar" for e in f.members)
        rows = [f.frequencies(modes, 1)] * 3 if only else [f.frequencies(modes, p) for p in (4, 8, 16)]
        if any(e["joint"] == "bar" for e in f.members):
            warnings.append("bars are heavy but do not vibrate sideways by themselves here")
        for i in range(modes):
            v, error, settled = core.settle([r[i] for r in rows], 1e-9 * rows[-1][-1])
            values[f"frequency_{i + 1}"] = {"value": v, "error": error, "unit": {"s": -1}}
            if not settled:
                warnings.append(f"frequency_{i + 1} has not settled")
    if raw.get("buckling"):
        alone = [math.pi ** 2 * e["m"]["E"] * min(e["s"]["iy"], e["s"]["iz"]) / e["L"] ** 2 / -n for e, n in zip(f.members, axial) if e["joint"] == "bar" and n < 0 and e["s"]["iy"] and e["s"]["iz"]]
        if any(e["joint"] == "bar" and n < 0 and not (e["s"]["iy"] and e["s"]["iz"]) for e, n in zip(f.members, axial)):
            warnings.append("a bar is pushed and its section has no iy and iz, so its own buckling is not checked")
        rows = [min([f.buckle(p, axial), *alone]) for p in (2, 4, 8)]
        if math.isfinite(rows[-1]):
            v, error, settled = core.settle(rows, 1e-9 * rows[-1])
            values["buckling_factor"] = {"value": v, "error": error, "unit": {}}
            if v < 1:
                inside = False
                warnings.append(f"it buckles at {v:.3g} times these loads, so the still result does not describe it")
        else:
            warnings.append("these loads do not make it buckle")
    return {"values": values, "inside": inside, "warnings": warnings, "detail": {}}


def ten_bar(areas: list[float]) -> dict[str, Any]:
    """The classical truss of ten bars, load case 1: 360 inches a side, 100 000 pounds at each lower joint."""
    inch, pound = 0.0254, 4.4482216152605
    nodes = {str(i): [x * 360 * inch, y * 360 * inch, 0] for i, (x, y) in enumerate(((2, 1), (2, 0), (1, 1), (1, 0), (0, 1), (0, 0)), 1)}
    ends = ((5, 3), (3, 1), (6, 4), (4, 2), (3, 4), (1, 2), (5, 4), (6, 3), (3, 2), (4, 1))
    return {"nodes": nodes, "members": [{"from": str(a), "to": str(b), "section": f"s{i}", "material": "al", "joint": "bar"} for i, (a, b) in enumerate(ends)],
            "sections": {f"s{i}": {"area": a * inch ** 2} for i, a in enumerate(areas)}, "materials": {"al": {"young": 1e7 * pound / inch ** 2, "density": 0.1 * 0.45359237 / inch ** 3}},
            "supports": {"5": "pinned", "6": "pinned", **{str(i): ["z"] for i in range(1, 5)}}, "loads": {"2": [0, -1e5 * pound, 0], "4": [0, -1e5 * pound, 0]}}


def _cross():
    # The reference ignores the stretching of the arms, so the centre is held.
    ends = {"n": [0, 5, 0], "s": [0, -5, 0], "e": [5, 0, 0], "w": [-5, 0, 0]}
    return {"nodes": {"c": [0, 0, 0], **ends}, "members": [{"from": "c", "to": k, "section": "q", "material": "steel"} for k in ends], "sections": {"q": {"rect": [0.125, 0.125]}},
            "materials": {"steel": {"young": 200e9, "density": 8000}}, "supports": {"c": ["x", "y"], **{k: ["x", "y"] for k in ends}}, "plane": "xy", "modes": 8, "shear": False}


def _square():
    nodes = {"a": [0, 0, 0], "b": [10, 0, 0], "c": [10, 10, 0], "d": [0, 10, 0]}
    return {"nodes": nodes, "members": [{"from": a, "to": b, "section": "q", "material": "steel"} for a, b in ("ab", "bc", "cd", "da")], "sections": {"q": {"rect": [0.25, 0.25]}},
            "materials": {"steel": {"young": 200e9, "density": 8000, "poisson": 0.29}}, "supports": {}, "plane": "xy", "modes": 11, "shear": False}


def _strip():
    return {"nodes": {"a": [0, 0, 0], "b": [0.5, 0, 0]}, "members": [{"from": "a", "to": "b", "section": "q", "material": "steel"}], "sections": {"q": {"rect": ["50 mm", "4 mm"]}},
            "materials": {"steel": {"young": "200 GPa", "density": 7850}}, "supports": {"a": "fixed"}, "modes": 2}


_POUND = 1 / 0.45359237
CHECKS = [
    {"name": "Best known truss of ten bars: weight in pounds and largest movement in inches", "input": ten_bar([30.5091, 0.1, 23.2004, 15.1926, 0.1, 0.5559, 7.4612, 21.0714, 21.4731, 0.1]),
     "source": "https://arxiv.org/abs/1306.1454, case 1: 5058.66 lb with a limit of 2 inches",
     "derive": lambda v: {"weight": v["mass"] * _POUND, "sag": max(-v["1_uy"], -v["2_uy"]) / 0.0254}, "expect": {"weight": (5058.66, 0.1), "sag": (2.0, 0.002)}},
    {"name": "NAFEMS cross with four pinned ends, in Hz", "input": _cross(), "source": "https://ferscloud.com/nafems, FV1", "expect": {"frequency_1": (11.336, 1e-3), "frequency_2": (17.709, 1e-3), "frequency_5": (45.345, 1e-3), "frequency_6": (57.390, 1e-3)}},
    {"name": "NAFEMS free square frame, in Hz", "input": _square(), "source": "https://ferscloud.com/nafems, FV3",
     "expect": {"frequency_4": (3.262, 1e-3), "frequency_5": (5.665, 1e-3), "frequency_6": (11.142, 1e-3), "frequency_8": (12.820, 1e-3), "frequency_9": (24.600, 1e-3), "frequency_10": (28.666, 1e-3)}},
    {"name": "Steel strip held at one end, in Hz", "input": _strip(), "measured": True, "source": "https://www.iieta.org/download/file/fid/124341, table 5", "expect": {"frequency_1": (15.12, 0.01), "frequency_2": (89.53, 0.01)}},
]
