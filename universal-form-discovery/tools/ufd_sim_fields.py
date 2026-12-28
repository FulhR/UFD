#!/usr/bin/env python3
"""Simulate steady fields in a plane or around an axis: heat, electricity, slow flow along a duct, torsion, membranes.

All of them follow -div(conduct * grad u) + absorb * u = source. Needs NumPy and SciPy.
"""
from __future__ import annotations

import math
from typing import Any

try:
    from . import ufd_sim_core as core
except ImportError:
    import ufd_sim_core as core

ABOUT = {
    "title": "Steady fields in a plane or around an axis: heat, electricity, seepage, duct flow, torsion and the tones of a membrane",
    "input": {
        "outer": "the outline: {polygon: [[x, y], ...]}, {rect: [x0, y0, x1, y1]} or {circle: [x, y], radius}, with an optional name. Sides are called outer.1, outer.2..., or outer.bottom, .right, .top and .left",
        "holes": "optional: list of outlines cut out, called hole_1, hole_2... or by their name",
        "zones": "optional: list of outlines of another material, each with conduct, source, absorb or weight",
        "conduct": "how well it conducts, default 1", "source": "what it generates in each unit of volume, default 0", "absorb": "what it loses per unit of u, default 0",
        "weight": "only for tones: mass per area, default 1. conduct is then the tension",
        "borders": "outline or side -> {value: number or formula of x and y}, {flux: what enters per unit of area} or {exchange: h, outside: u0}. A border without a rule lets nothing through",
        "around_axis": "optional: true if x is the distance to an axis of symmetry",
        "points": "optional: name -> [x, y], where u is wanted", "tones": "optional: how many natural tones, instead of a steady field",
        "duct": "optional: true to know the friction of slow flow along a pipe with this section", "torsion": "optional: true to know the torsion constant of a bar with this section"},
    "values": "NAME for each point, mean, largest, smallest, integral, energy (of conduct * grad u^2), through_LABEL (what enters by each border with a value or an exchange, per metre of depth, or in total "
              "around an axis), tone_K (eigenvalue: the frequency is sqrt(tone)/(2 pi)), friction_reynolds (Fanning) and torsion_constant",
    "assumes": ["The materials do not change with u", "Nothing changes along the third direction, or around the axis", "The field has reached its final state"],
    "needs": "NumPy and SciPy",
}


def rule(raw: Any, name: str, kinds: tuple = ("value", "flux", "exchange")):
    """A rule of a border: its kind, and a function of the places."""
    if not isinstance(raw, dict):
        raise core.Refused(f"border {name} must be an object")
    if "exchange" in raw:
        core.keys(raw, f"border {name}", ("exchange", "outside"))
        return "exchange", (core.number(core.quantity(raw["exchange"], name)[0], name, 0, open_low=True), core.quantity(raw["outside"], name)[0])
    if len(raw) != 1 or next(iter(raw)) not in kinds:
        raise core.Refused(f"border {name} must have one of " + ", ".join(kinds))
    kind, value = next(iter(raw.items()))
    return kind, formula(value, name)


def formula(value: Any, name: str):
    """A number, a quantity or a formula of x and y, as a function of a list of places."""
    try:
        amount = core.quantity(value, name)[0]
        return lambda p: [amount] * len(p)
    except core.Refused:
        if not isinstance(value, str):
            raise
    f = core.compiled([core.parse(value, ("x", "y"), f"border {name}")], ["x", "y"], {})

    def each(p):
        try:
            return [core.number(f(float(x), float(y)), f"border {name}") for x, y in p]
        except ArithmeticError as error:
            raise core.Refused(f"border {name}: the formula has no value there") from error
    return each


def choose(region, rules):
    """The rule of each curve: that of its side, or that of its outline."""
    names = {c["label"] for c in region.walls} | {c["side"] for c in region.walls}
    if set(rules) - names:
        raise core.Refused(f"there is no border called {', '.join(sorted(set(rules) - names))}. They are " + ", ".join(sorted(names)[:40]))
    walls = {id(c) for c in region.walls}
    return {i: next((n for n in (c["side"], c["label"]) if n in rules), None) for i, c in enumerate(region.curves) if id(c) in walls}


class Problem:
    def __init__(self, raw: Any):
        core.keys(raw, "input", ("outer",), ("holes", "zones", "conduct", "source", "absorb", "weight", "borders", "around_axis", "points", "tones", "duct", "torsion"))
        import numpy as np
        try:
            from . import ufd_sim_mesh as mesh
        except ImportError:
            import ufd_sim_mesh as mesh
        self.np, self.m = np, mesh
        self.points = {str(k): mesh._at(v, f"point {k}") for k, v in (raw.get("points") or {}).items()}
        self.region = mesh.Region(raw["outer"], raw.get("holes"), raw.get("zones"), self.points)
        self.rules = {str(k): rule(v, k) for k, v in (raw.get("borders") or {}).items()}
        self.which = choose(self.region, self.rules)
        base = {k: core.quantity(raw.get(k, d), k)[0] for k, d in (("conduct", 1), ("source", 0), ("absorb", 0), ("weight", 1))}
        rows = [base] + [{k: core.quantity(z.get(k, base[k]), k)[0] for k in base} for z in raw.get("zones") or []]
        if any(r["conduct"] <= 0 or r["weight"] <= 0 or r["absorb"] < 0 for r in rows):
            raise core.Refused("conduct and weight must be positive, and absorb zero or positive")
        self.table = {k: np.array([r[k] for r in rows]) for k in base}
        self.axis = bool(raw.get("around_axis"))
        if self.axis and self.region.rings[0][:, 0].min() < -1e-9 * self.region.size:
            raise core.Refused("around an axis, x is a distance and cannot be negative")
        self.steep = self._steep()

    def _steep(self):
        """Refine where two rules meet and the field is infinitely steep. Says whether two different values touch."""
        np, jump, places = self.np, False, []
        walls = [(self.region.curves[i], n) for i, n in self.which.items() if "a" in self.region.curves[i]]
        ends: dict[tuple, list] = {}
        for c, n in walls:
            for here, there in ((c["a"], c["b"]), (c["b"], c["a"])):
                ends.setdefault(tuple(np.round(here / (1e-8 * self.region.size)).astype(np.int64)), []).append((here, there - here, n))
        for group in ends.values():
            if len(group) != 2:
                continue
            (p, d1, n1), (_, d2, n2) = group
            k1, k2 = (self.rules[n][0] if n else None for n in (n1, n2))
            if n1 == n2 or "value" not in (k1, k2):
                continue
            if k1 == k2:
                a, b = (self.rules[n][1](p[None])[0] for n in (n1, n2))
                if abs(a - b) > 1e-12 * max(abs(a), abs(b)):
                    jump = True
                    places.append(p)
            elif d1 @ d2 < -0.01 * np.linalg.norm(d1) * np.linalg.norm(d2):
                places.append(p)
        self.region.finer_at(places)
        return jump

    def matrices(self, mesh):
        np = self.np
        from scipy import sparse
        where, slope, weight, value = self.m.geometry(mesh)
        if self.axis:
            weight = weight * 2 * math.pi * where[..., 0]
        t = {k: v[mesh.zone] for k, v in self.table.items()}
        n = len(mesh.points)
        i, j = np.repeat(mesh.six, 6, 1).ravel(), np.tile(mesh.six, 6).ravel()
        stiff = np.einsum("tq,tqix,tqjx->tij", weight, slope, slope, optimize=True) * t["conduct"][:, None, None]
        mass = np.einsum("tq,qi,qj->tij", weight, value, value, optimize=True)
        make = lambda e: sparse.csc_matrix((e.ravel(), (i, j)), shape=(n, n))  # noqa: E731
        plain = weight @ value
        return {"stiff": make(stiff), "absorb": make(mass * t["absorb"][:, None, None]), "weight": make(mass * t["weight"][:, None, None]),
                "load": np.bincount(mesh.six.ravel(), (plain * t["source"][:, None]).ravel(), n), "volume": np.bincount(mesh.six.ravel(), plain.ravel(), n)}

    def groups(self, mesh):
        out: dict[str, list] = {}
        for s in mesh.sides:
            name = self.which.get(s[3])
            if name:
                out.setdefault(name, []).append(s)
        return {n: out[n] for n in self.rules if n in out}

    def fixed(self, mesh):
        """Points with a known value, that value, and the border that owns each one."""
        np = self.np
        value, owner = np.full(len(mesh.points), np.nan), {}
        for name, sides in self.groups(mesh).items():
            kind, f = self.rules[name]
            if kind == "value":
                ids = np.unique([s[:3] for s in sides])
                ids = ids[np.isnan(value[ids])]
                value[ids] = f(mesh.points[ids])
                owner[name] = ids
        return ~np.isnan(value), value, owner

    def steady(self, mesh):
        np = self.np
        from scipy import sparse
        from scipy.sparse.linalg import splu
        a = self.matrices(mesh)
        K, f = a["stiff"] + a["absorb"], a["load"].copy()
        exchanges = {}
        for name, sides in self.groups(mesh).items():
            kind, r = self.rules[name]
            if kind == "value":
                continue
            ids, value, where, length = self.m.side_rule(mesh, sides)
            if self.axis:
                length = length * 2 * math.pi * where[..., 0]
            if kind == "flux":
                amount = np.array(r(where.reshape(-1, 2))).reshape(length.shape)
                np.add.at(f, ids, (length * amount) @ value)
            else:
                h, outside = r
                part = h * np.einsum("sq,qi,qj->sij", length, value, value)
                K = K + sparse.csc_matrix((part.ravel(), (np.repeat(ids, 3, 1).ravel(), np.tile(ids, 3).ravel())), shape=K.shape)
                np.add.at(f, ids, h * outside * length @ value)
                exchanges[name] = (ids, value, length, h, outside)
        held, known, owner = self.fixed(mesh)
        if not held.any() and not exchanges and not (self.table["absorb"] > 0).any():
            raise core.Refused("the field has no fixed level: give a value or an exchange to some border, or absorb")
        u = np.where(held, known, 0.0)
        free = np.flatnonzero(~held)
        if len(free):
            u[free] = splu(K[free][:, free]).solve((f - K @ u)[free])
        back = K @ u - f
        out = {"mean": float(a["volume"] @ u / a["volume"].sum()), "integral": float(a["volume"] @ u), "largest": float(u.max()), "smallest": float(u.min()),
               "energy": float(u @ (a["stiff"] @ u))}
        for name, ids in owner.items():
            out["through_" + name] = float(back[ids].sum())
        for name, (ids, value, length, h, outside) in exchanges.items():
            out["through_" + name] = float(np.sum(length * h * (outside - u[ids] @ value.T)))
        for name, i in mesh.marks.items():
            out[name] = float(u[i])
        return out

    def tones(self, mesh, count):
        np = self.np
        from scipy.sparse.linalg import eigsh
        a = self.matrices(mesh)
        held, known, _ = self.fixed(mesh)
        if held.any() and np.abs(known[held]).max() > 0 or any(k != "value" for k, _ in self.rules.values()):
            raise core.Refused("for tones, a border can only have the value 0 or be free")
        free = np.flatnonzero(~held)
        K, W = (a["stiff"] + a["absorb"])[free][:, free], a["weight"][free][:, free]
        shift = 0.0 if held.any() else -1.0 * float(self.table["conduct"].max() / self.table["weight"].min()) / self.region.size ** 2
        got = np.sort(eigsh(K, count, W, sigma=shift, v0=np.ones(len(free)) + 0.1 * np.sin(np.arange(len(free))), return_eigenvectors=False))
        return {f"tone_{i + 1}": float(v) for i, v in enumerate(got)}


def simulate(raw: Any) -> dict[str, Any]:
    p = Problem(raw)
    count = raw.get("tones")
    if count is not None and (isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 60):
        raise core.Refused("tones must be between 1 and 60")
    shape = raw.get("duct") or raw.get("torsion")
    if shape and (raw.get("borders") or raw.get("source") is not None or raw.get("zones") or count or p.axis):
        raise core.Refused("duct and torsion need only the outline and its holes")
    if raw.get("torsion") and raw.get("holes"):
        raise core.Refused("torsion is only for bars without holes")
    if shape:
        p.table["source"][:] = 1.0
        p.rules = {c["label"]: ("value", lambda q: [0.0] * len(q)) for c in p.region.walls}
        p.which = choose(p.region, p.rules)
    clash = set(p.points) & {"mean", "integral", "largest", "smallest", "energy", "friction_reynolds", "torsion_constant"} or [n for n in p.points if n.startswith(("through_", "tone_"))]
    if clash:
        raise core.Refused("a point has the name of a result")
    mesh, rows = p.region.mesh(), []
    first = len(mesh.tri)
    for level in range(3):
        rows.append(p.tones(mesh, count) if count else p.steady(mesh))
        if shape:
            around = sum(float(p.m.side_rule(mesh, mesh.sides)[3][i].sum()) for i in range(len(mesh.sides)))
            area = p.matrices(mesh)["volume"].sum()
            if raw.get("duct"):
                rows[-1]["friction_reynolds"] = float((4 * area / around) ** 2 / (2 * rows[-1]["mean"]))
            if raw.get("torsion"):
                rows[-1]["torsion_constant"] = 4 * rows[-1]["integral"]
        if level < 2:
            mesh = mesh.split()
    values, warnings = {}, []
    reach = max(abs(rows[-1].get("largest", 0)), abs(rows[-1].get("smallest", 0)))
    for name in rows[-1]:
        plain = name in p.points or name in ("mean", "largest", "smallest")
        v, error, settled = core.settle([r[name] for r in rows], 1e-12 * (reach if plain else abs(rows[-1][name])), 2.0)
        values[name] = {"value": v, "error": error, "unit": None}
        if not settled and error > 1e-6 * max(abs(v), reach if plain else 0):
            warnings.append(f"{name} has not settled" + (": two borders with different values touch, and what flows there is infinite" if p.steep and name.startswith(("through_", "energy")) else ""))
    broken = p.steep and any(n.startswith("through_") for n in values)
    return {"values": values, "inside": not broken, "warnings": warnings, "detail": {"triangles": [first * 4 ** i for i in range(3)]}}


_SHAH = "Shah and London, as listed in https://research.library.mun.ca/2485/, table "


def _polygon(n):
    return {"polygon": [[math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)] for i in range(n)]}


_ELL = {"polygon": [[0, 0], [2, 0], [2, 1], [1, 1], [1, 2], [0, 2]]}


def _line(ratio):
    a = ratio / 2
    return {"outer": {"rect": [-a, -a, a, a]}, "holes": [{"circle": [0, 0], "radius": 0.5}], "borders": {"outer": {"value": 0}, "hole_1": {"value": 1}}}


def _ohms(v):
    """Impedance from the flux for one volt. The source rounds the impedance of vacuum to 60 ohms over 2 pi."""
    return {"ohms": 120 * math.pi / v["through_hole_1"]}


CHECKS = [
    {"name": f"Friction in a duct with the shape of a regular polygon of {n} sides", "input": {"outer": _polygon(n), "duct": True}, "source": _SHAH + "3", "expect": {"friction_reynolds": (e, 0.01)}}
    for n, e in ((3, 13.33), (4, 14.23), (5, 14.73), (6, 15.05))
] + [
    {"name": f"Friction in a rectangular duct of proportion {b}", "input": {"outer": {"rect": [0, 0, 1, b]}, "duct": True}, "source": _SHAH + "1", "expect": {"friction_reynolds": (e, 0.01)}}
    for b, e in ((0.1, 21.17), (0.5, 15.55))
] + [
    {"name": "Tones of a membrane with the shape of an L", "input": {"outer": _ELL, "borders": {"outer": {"value": 0}}, "tones": 6}, "source": "Trefethen and Betcke, https://people.maths.ox.ac.uk/trefethen/publication/PDF/2006_116.pdf",
     "expect": {"tone_1": (9.6397238, 1e-7), "tone_2": (15.197252, 1e-6), "tone_3": (19.739209, 1e-6), "tone_4": (29.521481, 1e-6), "tone_5": (31.912636, 1e-6), "tone_6": (41.474510, 1e-6)}},
] + [
    {"name": f"Impedance in ohms of a round wire inside a square tube {r} times wider", "input": _line(r), "source": "https://w9cf.github.io/articles/square.pdf", "derive": _ohms, "expect": {"ohms": (e, 1e-3)}}
    for r, e in ((1.1, 9.45326), (2.0, 46.12939), (5.0, 101.11196))
]
