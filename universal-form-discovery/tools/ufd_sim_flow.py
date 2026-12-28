#!/usr/bin/env python3
"""Simulate steady flow of a viscous liquid, or of a slow gas, in a plane: drag, lift, pressure and speed.

It solves the equations of Navier and Stokes with the elements of Taylor and Hood and the method of Newton, and then asks
whether that steady flow would survive a small push. Needs NumPy and SciPy.
"""
from __future__ import annotations

import math
from typing import Any

try:
    from . import ufd_sim_core as core
    from . import ufd_sim_fields as fields
except ImportError:
    import ufd_sim_core as core
    import ufd_sim_fields as fields

ABOUT = {
    "title": "Steady flow of a liquid, or of a slow gas, in a plane: drag, lift, pressure and speed",
    "input": {
        "outer": "the outline: {polygon: [[x, y], ...]}, {rect: [x0, y0, x1, y1]} or {circle: [x, y], radius}. Sides are called outer.1, outer.2..., or outer.bottom, .right, .top and .left",
        "holes": "optional: list of outlines of the bodies in the flow, called hole_1, hole_2... or by their name",
        "density": "kg/m^3", "viscosity": "Pa*s",
        "borders": "outline or side -> \"wall\", \"open\" (leaves freely, pressure about 0), \"slip\" (a straight horizontal or vertical side that is not crossed) or {velocity: [u, v]}, with numbers or formulas of x and y. "
                   "A border without a rule is a wall",
        "points": "optional: name -> [x, y], where speed and pressure are wanted",
        "sound": "optional: speed of sound, 1500 m/s for water or 340 m/s for air, to check that the fluid does not compress"},
    "values": "LABEL_fx, LABEL_fy (force on each hole, in N per metre of depth), NAME_u, NAME_v, NAME_p for each point (without an open border, the mean pressure is zero), through_LABEL (m2/s that leave), fastest, reynolds (of the smallest body, or of the region), "
              "and growth (1/s: when positive, a small push grows and the real flow is not steady)",
    "assumes": ["Nothing changes along the third direction", "The fluid keeps its density and its viscosity", "The flow is steady. The simulator checks it against small pushes in the plane, not against large ones or out of the plane"],
    "needs": "NumPy and SciPy",
}


ORDER = "COLAMD"


class Flow:
    def __init__(self, raw: Any):
        core.keys(raw, "input", ("outer", "density", "viscosity", "borders"), ("holes", "points", "sound"))
        import numpy as np
        try:
            from . import ufd_sim_mesh as mesh
        except ImportError:
            import ufd_sim_mesh as mesh
        self.np, self.m = np, mesh
        self.points = {str(k): mesh._at(v, f"point {k}") for k, v in (raw.get("points") or {}).items()}
        self.rho = core.number(core.quantity(raw["density"], "density")[0], "density", 0, open_low=True)
        self.mu = core.number(core.quantity(raw["viscosity"], "viscosity")[0], "viscosity", 0, open_low=True)
        self.rules: dict[str, Any] = {}
        for name, r in raw["borders"].items():
            if r in ("wall", "open", "slip"):
                self.rules[name] = r
            elif isinstance(r, dict) and set(r) == {"velocity"} and isinstance(r["velocity"], list) and len(r["velocity"]) == 2:
                self.rules[name] = tuple(fields.formula(v, name) for v in r["velocity"])
            else:
                raise core.Refused(f"border {name} must be wall, open, slip or {{velocity: [u, v]}}")
        self.closed = not any(r == "open" for r in self.rules.values())
        speed = max((abs(v) for r in self.rules.values() if isinstance(r, tuple) for f in r for v in f(self._border(raw))), default=0.0)
        rough = self._make(raw, math.inf)
        # Near a wall the speed changes over a layer that gets thinner as the flow gets faster.
        self.region = self._make(raw, 1.5 * self._least(rough) / math.sqrt(max(1.0, speed * self._least(rough) * self.rho / self.mu)))
        self._wakes(raw)
        self.which = fields.choose(self.region, self.rules)
        for i, n in self.which.items():
            c = self.region.curves[i]
            if n and self.rules[n] == "slip" and ("a" not in c or min(abs(c["b"] - c["a"])) > 1e-9 * self.region.size):
                raise core.Refused(f"border {n}: slip is only for straight horizontal or vertical sides")
        self.length = self._least(self.region)

    def _make(self, raw, wall):
        return self.m.Region(raw["outer"], raw.get("holes"), None, self.points, detail=16.0, bend=0.08, wall=wall, solid=self._solid)

    def _wakes(self, raw):
        """Finer behind each body, where the flow turns back and where it may begin to oscillate."""
        np = self.np
        arrive = [np.array([f(p)[0] for f in r]) for r in self.rules.values() if isinstance(r, tuple) for p in self._border(raw)[:, None]]
        way = np.sum(arrive, axis=0) if arrive else np.zeros(2)
        if self.closed or not np.linalg.norm(way):
            return
        way = way / np.linalg.norm(way)
        for ring in self.region.rings[1:]:
            wide = float(max(np.ptp(ring, 0)))
            line = (ring.max(0) + ring.min(0)) / 2 + way * wide * np.arange(1, 13)[:, None]
            line = line[self.region._holds(line)]
            self.region.places = np.concatenate([self.region.places, line])
            self.region.sizes = np.append(self.region.sizes, np.full(len(line), 0.3 * wide))

    def _solid(self, curve):
        r = self.rules.get(curve["side"], self.rules.get(curve["label"], "wall"))
        return r == "wall" or (isinstance(r, tuple) and self.closed)

    def _border(self, raw):
        """Some places of the borders, to know how fast the flow is."""
        return self.np.concatenate([self.m._along(c, self.np.linspace(0, 1, 21)) for i, o in enumerate([raw["outer"], *(raw.get("holes") or [])]) for c in self.m._outline(o, str(i))])

    def _least(self, region):
        sizes = [float(max(self.np.ptp(r, 0))) for r in region.rings[1:]]
        return min(sizes) if sizes else region.size

    def set_up(self, mesh):
        """Everything of the equations that does not depend on the flow."""
        np = self.np
        from scipy import sparse
        _, slope, weight, value = self.m.geometry(mesh)
        n = len(mesh.points)
        corners = len(mesh.corners)
        linear = np.stack([1 - self.m.SPOTS.sum(1), self.m.SPOTS[:, 0], self.m.SPOTS[:, 1]], 1)
        i, j = np.repeat(mesh.six, 6, 1).ravel(), np.tile(mesh.six, 6).ravel()
        stiff = sparse.csr_matrix((np.einsum("tq,tqix,tqjx->tij", weight, slope, slope, optimize=True).ravel(), (i, j)), shape=(n, n))
        mass = sparse.csr_matrix((np.einsum("tq,qi,qj->tij", weight, value, value, optimize=True).ravel(), (i, j)), shape=(n, n))
        div = [sparse.csr_matrix((-np.einsum("tq,qk,tqj->tkj", weight, linear, slope[..., d], optimize=True).ravel(), (np.repeat(mesh.tri, 6, 1).ravel(), np.tile(mesh.six, 3).ravel())), shape=(corners, n)) for d in (0, 1)]
        volume = np.bincount(mesh.tri.ravel(), (weight @ linear).ravel(), corners)
        known = np.full((n, 2), np.nan)
        order = sorted({v or "" for v in self.which.values()}, key=lambda v: {"slip": 0, "open": 0}.get(self.rules.get(v, "wall"), 2 if self.rules.get(v, "wall") == "wall" else 1) if isinstance(self.rules.get(v, "wall"), str) else 1)
        for name in order:  # Walls go last, so a corner with a moving lid belongs to the wall.
            ids = [s for s in mesh.sides if s[3] in self.which and (self.which[s[3]] or "") == name]
            r = self.rules.get(name, "wall")
            if not ids or r == "open":
                continue
            nodes = np.unique([s[:3] for s in ids])
            if r == "wall":
                known[nodes] = 0.0
            elif r == "slip":
                for s in ids:
                    c = self.region.curves[s[3]]
                    known[list(s[:3]), 1 if abs(c["b"][0] - c["a"][0]) > abs(c["b"][1] - c["a"][1]) else 0] = 0.0
            else:
                known[nodes] = np.stack([r[0](mesh.points[nodes]), r[1](mesh.points[nodes])], 1)
        return {"mesh": mesh, "n": n, "corners": corners, "slope": slope, "weight": weight, "value": value, "i": i, "j": j, "stiff": stiff, "mass": mass, "div": div, "known": known, "volume": volume}

    def moving(self, s, u):
        """The terms of the flow that carries itself: the force, and its change with the flow."""
        np = self.np
        from scipy import sparse
        six, w, N, D = s["mesh"].six, s["weight"], s["value"], s["slope"]
        at = np.einsum("qi,tid->tqd", N, u[six])
        grad = np.einsum("tqix,tid->tqdx", D, u[six])
        force = np.zeros((s["n"], 2))
        push = np.einsum("tqdx,tqx->tqd", grad, at)
        for d in (0, 1):
            force[:, d] = np.bincount(six.ravel(), np.einsum("tq,qi,tq->ti", w, N, push[..., d], optimize=True).ravel(), s["n"])
        carry = np.einsum("tqjx,tqx->tqj", D, at)
        make = lambda e: sparse.csr_matrix((e.ravel(), (s["i"], s["j"])), shape=(s["n"], s["n"]))  # noqa: E731
        along = make(np.einsum("tq,qi,tqj->tij", w, N, carry, optimize=True))
        bend = [[make(np.einsum("tq,qi,qj,tq->tij", w, N, N, grad[..., a, b], optimize=True)) for b in (0, 1)] for a in (0, 1)]
        return force, along, bend

    def solve(self, s, start, nu):
        """Newton, from the slowest flow or from that of the coarser mesh. The unknowns are speed and pressure over density."""
        np = self.np
        from scipy import sparse
        from scipy.sparse.linalg import splu
        n, corners = s["n"], s["corners"]
        fixed = np.concatenate([~np.isnan(s["known"][:, 0]), ~np.isnan(s["known"][:, 1]), np.zeros(corners, bool)])
        if self.closed:
            fixed[2 * n] = True
        free = np.flatnonzero(~fixed)
        u, p = (start[0].copy(), start[1].copy()) if start else (np.zeros((n, 2)), np.zeros(corners))
        held = ~np.isnan(s["known"])
        u[held] = s["known"][held]
        size = max(float(np.abs(u[held]).max()) if held.any() else 0.0, 1e-300)
        if size == 1e-300:
            raise core.Refused("nothing moves the fluid: give a velocity to some border")
        steps, lu = [], None
        for turn in range(25 if start else 14):
            force, along, bend = self.moving(s, u)
            if start is None and turn == 0:
                force, along, bend = force * 0, along * 0, [[b * 0 for b in r] for r in bend]
            rest = np.concatenate([nu * (s["stiff"] @ u[:, 0]) + force[:, 0] + s["div"][0].T @ p, nu * (s["stiff"] @ u[:, 1]) + force[:, 1] + s["div"][1].T @ p, s["div"][0] @ u[:, 0] + s["div"][1] @ u[:, 1]])
            slow = len(steps) > 1 and steps[-1] > 0.2 * steps[-2]
            if lu is not None and start and steps[-1] < 0.05 and not slow:  # The last factors still serve.
                d = lu.solve(-rest[free])
            else:
                J = sparse.bmat([[nu * s["stiff"] + along + bend[0][0], bend[0][1], s["div"][0].T], [bend[1][0], nu * s["stiff"] + along + bend[1][1], s["div"][1].T], [s["div"][0], s["div"][1], None]], format="csc")
                try:
                    lu = splu(J[free][:, free], permc_spec=ORDER)
                except RuntimeError:
                    raise core.Refused("the flow has no single answer with these borders") from None
                d = lu.solve(-rest[free])
            full = np.zeros(2 * n + corners)
            full[free] = d
            step = np.stack([full[:n], full[n:2 * n]], 1)
            u, p = u + step, p + full[2 * n:]
            steps.append(float(np.abs(step).max()) / size)
            if not math.isfinite(steps[-1]) or steps[-1] > 1e3 or (turn > 6 and steps[-1] > 1):
                return None
            if steps[-1] < 1e-10 and (turn or start):
                return u, p, rest, J, free
        return None

    def reach(self, s):
        """The flow on the first mesh, by raising the speed little by little if it does not come at once."""
        nu = self.mu / self.rho
        got = self.solve(s, None, nu)
        if got:
            return got
        speed = float(self.np.nanmax(self.np.abs(s["known"])))
        thick, start = max(nu, speed * self.length / 20), None
        for _ in range(60):
            got = self.solve(s, start, thick)
            if not got:
                break
            if thick == nu:
                return got
            start, thick = got[:2], max(nu, thick / 1.6)
        raise core.Refused("no steady flow was found: it is probably too fast, and a real one would be turbulent")

    def growth(self, s, got, speed):
        """How quickly the fastest small push grows. Looks near several rhythms that wakes and vortices have."""
        np = self.np
        from scipy import sparse
        from scipy.sparse.linalg import LinearOperator, eigs, splu
        J, free = got[3], got[4]
        n = s["n"]
        zero = sparse.csr_matrix((s["corners"], s["corners"]))
        B = sparse.block_diag([s["mass"], s["mass"], zero], format="csc")[free][:, free]
        A = J[free][:, free]
        best = -math.inf
        beat = speed / self.length
        for turn in (0.0, 0.4, 0.8, 1.6, 3.2):
            lu = splu(sparse.csc_matrix(A + 1j * turn * beat * B))
            op = LinearOperator(A.shape, matvec=lambda x: lu.solve(B @ x.astype(complex)), dtype=complex)
            v0 = np.ones(len(free)) + 0.3 * np.sin(1.7 * np.arange(len(free)))
            found = eigs(op, 6, v0=v0.astype(complex), return_eigenvectors=False, tol=1e-6, maxiter=400)
            rates = 1j * turn * beat - 1 / found[np.abs(found) > 1e-14]
            best = max(best, float(rates.real.max()))
        return best

    def read(self, s, got):
        np = self.np
        u, p, _, _, _ = got
        nu, n = self.mu / self.rho, s["n"]
        if self.closed:  # Only differences of pressure mean something in a closed region: the mean is made zero.
            p = p - float(s["volume"] @ p) / float(s["volume"].sum())
        force, _, _ = self.moving(s, u)
        rest = np.stack([nu * (s["stiff"] @ u[:, d]) + force[:, d] + s["div"][d].T @ p for d in (0, 1)], 1)
        out = {}
        for hole in self.region.holes:
            nodes = np.unique([t[:3] for t in s["mesh"].on(hole[0]["label"])])
            out[hole[0]["label"] + "_fx"], out[hole[0]["label"] + "_fy"] = (-self.rho * float(rest[nodes, d].sum()) for d in (0, 1))
        for name, i in s["mesh"].marks.items():
            out[name + "_u"], out[name + "_v"], out[name + "_p"] = float(u[i, 0]), float(u[i, 1]), self.rho * float(p[i])
        for name in self.rules:
            sides = s["mesh"].on(name)
            if sides and self.rules[name] != "wall" and self.rules[name] != "slip":
                ids, value, _, _ = self.m.side_rule(s["mesh"], sides)
                q = self.m.LINE
                slope = np.stack([q[0] - 0.5, q[0] + 0.5, -2 * q[0]], 1)
                t = np.einsum("qi,six->sqx", slope, s["mesh"].points[ids])
                v = np.einsum("qi,six->sqx", value, u[ids])
                flux = float(np.sum((v[..., 0] * t[..., 1] - v[..., 1] * t[..., 0]) * q[1]))
                hole = any(name.split(".")[0] == h[0]["label"] for h in self.region.holes)
                ring = self.region.rings[0] if not hole else next(r for h, r in zip(self.region.holes, self.region.rings[1:]) if h[0]["label"] == name.split(".")[0])
                turn = np.sign(np.sum(ring[:, 0] * np.roll(ring[:, 1], -1) - ring[:, 1] * np.roll(ring[:, 0], -1)))
                out["through_" + name] = flux * float(turn) * (-1 if hole else 1)
        out["fastest"] = float(np.linalg.norm(u, axis=1).max())
        return out


def simulate(raw: Any) -> dict[str, Any]:
    f = Flow(raw)
    np = f.np
    mesh, rows, got, speed, growth = f.region.mesh(), [], None, 0.0, 0.0
    first = len(mesh.tri)
    if first > 5000:
        raise core.Refused("the region has details too small for its size")
    known = f.set_up(mesh)
    for level in range(3):
        s = known if level == 0 else f.set_up(mesh)
        if level == 0:
            got = f.reach(s)
        else:  # The coarser flow, read at the points of this mesh, is already close.
            got = f.solve(s, _finer(np, before, got), f.mu / f.rho)
            if not got:
                raise core.Refused("no steady flow was found on the finer mesh: it is probably too fast")
        speed = float(np.nanmax(np.linalg.norm(np.nan_to_num(s["known"]), axis=1)))
        rows.append(f.read(s, got))
        flows = [v for k, v in rows[-1].items() if k.startswith("through_")]
        if f.closed and flows and abs(sum(flows)) > 0.01 * max(map(abs, flows)) and abs(sum(flows)) > 1e-3 * speed * f.length:
            raise core.Refused("more fluid enters than leaves, or the reverse: open a border or balance the velocities")
        if level == 0:
            growth = f.growth(s, got, speed)
        before = mesh
        if level < 2:
            mesh = mesh.split()
    values, warnings, inside = {}, [], True
    nu = f.mu / f.rho
    push = max(f.rho * speed ** 2 * f.length, f.mu * speed)
    units = {"u": {"m": 1, "s": -1}, "p": {"kg": 1, "m": -1, "s": -2}}
    for name in rows[-1]:
        end = name.rsplit("_", 1)[-1]
        floor = 1e-9 * (push if end in ("fx", "fy") else push / f.length if end == "p" else speed * (f.region.size if name.startswith("through_") else 1))
        v, error, settled = core.settle([r[name] for r in rows], floor, 4.0)
        unit = {"kg": 1, "s": -2} if end in ("fx", "fy") else units["p"] if end == "p" else {"m": 2, "s": -1} if name.startswith("through_") else units["u"]
        values[name] = {"value": v, "error": error, "unit": unit}
        if not settled and error > 1e6 * floor:
            warnings.append(f"{name} has not settled: its error bar is a guess")
    for name in list(values):  # One component can settle by accident, but hardly both at once.
        for a, b in (("_u", "_v"), ("_v", "_u"), ("_fx", "_fy"), ("_fy", "_fx")):
            if name.endswith(a) and name[:-len(a)] + b in values:
                values[name]["error"] = max(values[name]["error"], 0.5 * values[name[:-len(a)] + b]["error"])
    re = speed * f.length / nu
    values["reynolds"] = {"value": re, "error": 1e-12 * re, "unit": {}}
    values["growth"] = {"value": growth, "error": 0.05 * abs(growth) + 1e-3 * speed / f.length, "unit": {"s": -1}}
    if growth > 1e-3 * speed / f.length:
        inside = False
        warnings.append("a small push grows: the real flow oscillates or becomes turbulent, and these values are not what would be measured")
    if raw.get("sound") is not None:
        mach = rows[-1]["fastest"] / core.quantity(raw["sound"], "sound")[0]
        if mach > 0.3:
            inside = False
            warnings.append(f"it reaches {mach:.2g} times the speed of sound, and the fluid would compress")
    return {"values": values, "inside": inside, "warnings": warnings, "detail": {"triangles": [first * 4 ** i for i in range(3)]}}


def _finer(np, mesh, got):
    """The flow of a mesh at the points of the next one, whose corners are all the points of the first."""
    u, p = got[0], got[1]
    after = mesh.split()
    # New points are the middles of the sides of the small triangles. Each is found from the six of its old triangle.
    spot = {(0, 3): (0.25, 0), (1, 3): (0.75, 0), (1, 4): (0.75, 0.25), (2, 4): (0.25, 0.75), (2, 5): (0, 0.75), (0, 5): (0, 0.25), (3, 5): (0.25, 0.25), (3, 4): (0.5, 0.25), (4, 5): (0.25, 0.5)}
    try:
        from . import ufd_sim_mesh as m
    except ImportError:
        import ufd_sim_mesh as m
    n0 = len(mesh.points)
    out = np.zeros((len(after.points), 2))
    out[:n0] = u
    key = after.edges[:, 0].astype(np.int64) * n0 + after.edges[:, 1]
    for (a, b), at in spot.items():
        ends = np.sort(mesh.six[:, [a, b]], 1)
        where = np.searchsorted(key, ends[:, 0].astype(np.int64) * n0 + ends[:, 1])
        value, _ = m.shapes(np.array([at]))
        out[n0 + where] = np.einsum("i,tid->td", value[0], u[mesh.six])
    press = np.concatenate([p, (p[mesh.edges[:, 0]] + p[mesh.edges[:, 1]]) / 2])
    return out, press


_CHANNEL = {"outer": {"rect": [0, 0, 2.2, 0.41]}, "holes": [{"circle": [0.2, 0.2], "radius": 0.05, "name": "cylinder"}], "density": 1, "viscosity": 0.001,
            "borders": {"outer.left": {"velocity": ["4*0.3*y*(0.41-y)/0.41**2", 0]}, "outer.right": "open"}, "points": {"front": [0.15, 0.2], "back": [0.25, 0.2]}}


def _cavity(re, points):
    return {"outer": {"rect": [0, 0, 1, 1]}, "density": 1, "viscosity": 1 / re, "borders": {"outer.top": {"velocity": [-1, 0]}}, "points": points}


def _free(re):
    """A cylinder of diameter 1 in a wide stream."""
    far = {"velocity": [1, 0]}
    return {"outer": {"rect": [-20, -20, 40, 20]}, "holes": [{"circle": [0, 0], "radius": 0.5, "name": "cylinder"}], "density": 1, "viscosity": 1 / re,
            "borders": {"outer.left": far, "outer.top": "slip", "outer.bottom": "slip", "outer.right": "open"}}


_BOTELLA = "Botella and Peyret (1998), http://cats2d.com/documentation/botellapeyret98.pdf, table "
CHECKS = [
    {"name": "Cylinder in a channel, benchmark DFG 2D-1", "input": _CHANNEL, "source": "https://wwwold.mathematik.tu-dortmund.de/~featflow/en/benchmarks/cfdbenchmarking/flow/dfg_benchmark1_re20.html",
     "derive": lambda v: {"drag": 500 * v["cylinder_fx"], "lift": 500 * v["cylinder_fy"], "drop": v["front_p"] - v["back_p"]}, "parts": {"drag": {"cylinder_fx": 500}, "lift": {"cylinder_fy": 500}, "drop": {"front_p": 1, "back_p": 1}},
     "expect": {"drag": (5.57953523384, 1e-10), "lift": (0.010618948146, 1e-11), "drop": (0.11752016697, 1e-11)}},
    {"name": "Square box with a moving lid at Reynolds 100", "input": _cavity(100, {"a": [0.5, 0.4581], "b": [0.7630, 0.5], "c": [0.1896, 0.5]}), "source": _BOTELLA + "2",
     "expect": {"a_u": (0.2140424, 1e-6), "b_v": (0.1795728, 1e-6), "c_v": (-0.2538030, 1e-6)}},
    {"name": "Square box with a moving lid at Reynolds 1000", "input": _cavity(1000, {"a": [0.5, 0.1717], "b": [0.8422, 0.5], "c": [0.0908, 0.5], "d": [0.5, 0.5]}), "source": _BOTELLA + "9 and 11",
     "expect": {"a_u": (0.3885698, 1e-6), "b_v": (0.3769447, 1e-6), "c_v": (-0.5270771, 1e-6), "d_u": (0.0620561, 1e-7)}},
    {"name": "Drag of a cylinder in a wide stream at Reynolds 20", "input": _free(20), "measured": True, "source": "Tritton (1959), as listed in https://www.wolfdynamics.com/wiki/tut_2D_cylinder.pdf",
     "derive": lambda v: {"drag": 2 * v["cylinder_fx"]}, "expect": {"drag": (2.22, 0.01)}},
    {"name": "Drag of a cylinder in a wide stream at Reynolds 40", "input": _free(40), "measured": True, "source": "Tritton (1959), as listed in https://arxiv.org/abs/1310.6641",
     "derive": lambda v: {"drag": 2 * v["cylinder_fx"]}, "expect": {"drag": (1.48, 0.01)}},
]
