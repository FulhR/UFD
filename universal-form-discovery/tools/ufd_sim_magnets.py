#!/usr/bin/env python3
"""Simulate coils, wires and permanent magnets in empty space: field, force, torque and mutual inductance.

It needs only the standard library. A coil or a magnet is a set of thin cylindrical sheets of current, whose field has
an exact formula with elliptic integrals (Derby and Olbert, 2010), so only the thickness and the target are divided.
"""
from __future__ import annotations

import math
from typing import Any

try:
    from . import ufd_sim_core as core
except ImportError:
    import ufd_sim_core as core

MU0 = 1.25663706127e-6  # CODATA 2022.
KNOWN = 2e-10  # How well it is known, as a fraction.
T = {"kg": 1, "s": -2, "A": -1}
N = {"kg": 1, "m": 1, "s": -2}
NM = {"kg": 1, "m": 2, "s": -2}
H = {"kg": 1, "m": 2, "s": -2, "A": -2}

ABOUT = {
    "title": "Coils, wires and permanent magnets in empty space: field, force, torque and mutual inductance",
    "input": {
        "parts": "name -> part. All sizes in metres or with a unit, such as \"12 mm\". Each has kind, at (centre, default [0,0,0]) and axis (default [0,0,1]):\n"
                 "  loop: radius, current, turns (default 1)\n  coil: inner, outer (radii), length, current, turns\n"
                 "  magnet: radius, inner (optional, for a ring), length, remanence in T, magnetized along its axis\n"
                 "  wire: points (list of [x,y,z]), current",
        "field_at": "optional: name -> [x, y, z], where the field is wanted",
        "force_on": "optional: list of parts. Force and torque about the centre of the part, from all the other parts",
        "inductance": "optional: list of pairs of loops or coils, as [[\"a\", \"b\"]]"},
    "values": "NAME_bx, _by, _bz and _b for each point; PART_fx, _fy, _fz, _tx, _ty, _tz; m_A_B; and PART_current_density for coils",
    "assumes": ["There is no iron, no superconductor and nothing else that answers to the field",
                "Magnets are uniformly magnetized and keep their magnetization. Real neodymium magnets have a permeability of about 1.05, so expect a few percent of error",
                "Currents are steady and spread evenly over the winding"],
    "needs": "standard library",
}


def cel(kc: float, p: float, c: float, s: float) -> float:
    """The complete elliptic integral of Bulirsch, which contains the other three."""
    if kc == 0:
        return math.inf
    k, pp, cc, ss, em = abs(kc), p, c, s, 1.0
    if p > 0:
        pp = math.sqrt(p)
        ss = s / pp
    else:
        f = kc * kc
        q = 1 - f
        g = 1 - pp
        f -= pp
        q *= ss - c * pp
        pp = math.sqrt(f / g)
        cc = (c - ss) / g
        ss = -q / (g * g * pp) + cc * pp
    f = cc
    cc += ss / pp
    g = k / pp
    ss = 2 * (ss + f * g)
    pp += g
    g = em
    em += k
    kk = k
    while abs(g - k) > g * 1e-15:
        k = 2 * math.sqrt(kk)
        kk = k * em
        f = cc
        cc += ss / pp
        g = kk / pp
        ss = 2 * (ss + f * g)
        pp += g
        g = em
        em += k
    return math.pi / 2 * (ss + cc * em) / (em * (em + pp))


def sheet(a: float, half: float, rho: float, z: float) -> tuple[float, float]:
    """Radial and axial field of a cylindrical sheet with one ampere per metre, times 1/mu0."""
    up, down = z + half, z - half
    su, sd = math.hypot(up, rho + a), math.hypot(down, rho + a)
    ku, kd = math.hypot(up, a - rho) / su, math.hypot(down, a - rho) / sd
    if ku == 0 or kd == 0:
        raise core.Refused("a point lies on the edge of a sheet of current, where the field is infinite")
    radial = a / math.pi * (cel(ku, 1, 1, -1) / su - cel(kd, 1, 1, -1) / sd)
    g = (a - rho) / (a + rho)
    if g == 0:  # On the sheet itself: the mean of both sides.
        axial = (sheet(a, half, rho * (1 + 1e-9), z)[1] + sheet(a, half, rho * (1 - 1e-9), z)[1]) / 2
        return radial, axial
    axial = a / (math.pi * (a + rho)) * (up / su * cel(ku, g * g, 1, g) - down / sd * cel(kd, g * g, 1, g))
    return radial, axial


def ring(a: float, rho: float, z: float) -> tuple[float, float]:
    """Radial and axial field of a loop with one ampere, times 1/mu0."""
    far, near = z * z + (a + rho) ** 2, z * z + (a - rho) ** 2
    if near <= 1e-24 * far:
        raise core.Refused("a point lies on a wire, where the field is infinite")
    kc = math.sqrt(near / far)
    k, e = cel(kc, 1, 1, 1), cel(kc, 1, 1, kc * kc)
    root = 2 * math.pi * math.sqrt(far)
    axial = (k + (a * a - rho * rho - z * z) / near * e) / root
    radial = z / rho * (-k + (a * a + rho * rho + z * z) / near * e) / root if rho > 1e-9 * a else 0.75 * a * a * rho * z / (a * a + z * z) ** 2.5
    return radial, axial


def potential(a: float, rho: float, z: float) -> float:
    """The vector potential around a loop with one ampere, times 1/mu0."""
    if rho < 1e-9 * a:
        return a * a * rho / 4 / (a * a + z * z) ** 1.5
    far = z * z + (a + rho) ** 2
    m = 4 * a * rho / far
    kc = math.sqrt((z * z + (a - rho) ** 2) / far)
    if kc < 1e-12:
        raise core.Refused("two windings touch, where the inductance of thin wires is infinite")
    # (2-m)K - 2E written without the difference of two almost equal numbers.
    return math.sqrt(far) / (4 * math.pi * rho) * m * cel(kc, 1, -1, 1)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _length(raw, name, positive=True):
    value, unit = core.quantity(raw, name)
    if unit is not None and unit != {"m": 1}:
        raise core.Refused(f"{name} must be a length")
    return core.number(value, name, 0, open_low=positive) if positive else value


def _with(raw, name, dims, words):
    value, unit = core.quantity(raw, name)
    if unit is not None and unit != dims:
        raise core.Refused(f"{name} must be in {words}")
    return value


def _place(raw, name):
    if not isinstance(raw, (list, tuple)) or len(raw) != 3:
        raise core.Refused(f"{name} must be a list of 3 lengths")
    return [_length(v, name, positive=False) for v in raw]


class Part:
    def __init__(self, name: str, raw: Any):
        kinds = {"loop": ({"radius", "current"}, {"turns"}), "coil": ({"inner", "outer", "length", "current", "turns"}, set()),
                 "magnet": ({"radius", "length", "remanence"}, {"inner"}), "wire": ({"points", "current"}, set())}
        kind = raw.get("kind") if isinstance(raw, dict) else None
        if kind not in kinds:
            raise core.Refused(f"{name}: kind must be one of " + ", ".join(kinds))
        core.keys(raw, name, {"kind", *kinds[kind][0]}, kinds[kind][1] | ({"at", "axis"} if kind != "wire" else set()))
        self.name, self.kind = name, kind
        self.current = _with(raw["current"], name + ": current", {"A": 1}, "amperes") if kind != "magnet" else 0.0
        self.sheets: list[tuple[float, float]] = []  # Radius and amperes per metre, for magnets.
        self.remanence = self.density = None
        if kind == "wire":
            points = raw["points"]
            if not isinstance(points, list) or not 2 <= len(points) <= 5000:
                raise core.Refused(f"{name}: points must have between 2 and 5000 places")
            self.points = [_place(p, name + ": points") for p in points]
            self.at = [sum(p[i] for p in self.points) / len(self.points) for i in range(3)]
            return
        self.at = _place(raw.get("at", [0, 0, 0]), name + ": at")
        axis = core.point(raw.get("axis", [0, 0, 1]), name + ": axis", 3)
        size = math.sqrt(_dot(axis, axis))
        if not size:
            raise core.Refused(f"{name}: axis cannot be zero")
        self.w = [v / size for v in axis]
        other = [1.0, 0, 0] if abs(self.w[0]) < 0.9 else [0, 1.0, 0]
        u = _cross(other, self.w)
        size = math.sqrt(_dot(u, u))
        self.u = [v / size for v in u]
        self.v = _cross(self.w, self.u)
        self.turns = core.number(raw.get("turns", 1), name + ": turns", 0, open_low=True)
        if kind == "loop":
            self.radius = _length(raw["radius"], name + ": radius")
            self.half = 0.0
            self.inner = self.radius
        else:
            self.half = _length(raw["length"], name + ": length") / 2
            self.radius = _length(raw["outer" if kind == "coil" else "radius"], name + ": radius")
            self.inner = _length(raw.get("inner", 0), name + ": inner", positive=False)
            if not 0 <= self.inner < self.radius:
                raise core.Refused(f"{name}: the inner radius must be smaller than the outer one")
        if kind == "coil":
            self.density = self.turns * self.current / (2 * self.half * (self.radius - self.inner))
        if kind == "magnet":
            self.remanence = _with(raw["remanence"], name + ": remanence", T, "tesla")
            self.sheets = [(self.radius, self.remanence / MU0)] + ([(self.inner, -self.remanence / MU0)] if self.inner else [])

    def local(self, p):
        d = [a - b for a, b in zip(p, self.at)]
        return _dot(d, self.u), _dot(d, self.v), _dot(d, self.w)

    def world(self, a, b, c):
        return [self.at[i] + a * self.u[i] + b * self.v[i] + c * self.w[i] for i in range(3)]

    def layers(self, n):
        """Radius and amperes per metre of the sheets that replace the part."""
        if self.kind == "magnet":
            return self.sheets
        xs, ws = _gauss(n)
        middle, wide = (self.radius + self.inner) / 2, (self.radius - self.inner) / 2
        return [(middle + wide * x, w * wide * self.density) for x, w in zip(xs, ws)]

    def field(self, p, n):
        if self.kind == "wire":
            total = [0.0, 0.0, 0.0]
            for a, b in zip(self.points, self.points[1:]):
                r1, r2, along = [x - y for x, y in zip(p, a)], [x - y for x, y in zip(p, b)], [y - x for x, y in zip(a, b)]
                l1, l2 = math.sqrt(_dot(r1, r1)), math.sqrt(_dot(r2, r2))
                base = l1 * l2 * (l1 * l2 + _dot(r1, r2))
                turn = _cross(r1, r2)
                if base <= 1e-24 * (l1 * l2) ** 2 or l1 * l2 == 0:
                    if _dot(along, along) == 0:
                        continue
                    raise core.Refused("a point lies on a wire, where the field is infinite")
                f = self.current / (4 * math.pi) * (l1 + l2) / base
                total = [t + f * c for t, c in zip(total, turn)]
            return total
        x, y, z = self.local(p)
        rho = math.hypot(x, y)
        if self.kind == "loop":
            radial, axial = ring(self.radius, rho, z)
            radial, axial = radial * self.current * self.turns, axial * self.current * self.turns
        else:
            radial = axial = 0.0
            for a, k in self._split(rho, z, n):
                r, s = sheet(a, self.half, rho, z)
                radial, axial = radial + k * r, axial + k * s
        cx, cy = (x / rho, y / rho) if rho else (0.0, 0.0)
        return [radial * (cx * self.u[i] + cy * self.v[i]) + axial * self.w[i] for i in range(3)]

    def _split(self, rho, z, n):
        """A point inside the winding divides it, because the field bends there."""
        if self.kind == "magnet" or not self.inner < rho < self.radius:
            return self.layers(n)
        xs, ws = _gauss(n)
        out = []
        for low, high in ((self.inner, rho), (rho, self.radius)):
            middle, wide = (low + high) / 2, (high - low) / 2
            out += [(middle + wide * x, w * wide * self.density) for x, w in zip(xs, ws)]
        return out

    def threads(self, n, around):
        """Pieces of current as (place, direction times length times amperes), to add up the force."""
        if self.kind == "wire":
            xs, ws = _gauss(n)
            for a, b in zip(self.points, self.points[1:]):
                d = [y - x for x, y in zip(a, b)]
                for x, w in zip(xs, ws):
                    yield [p + (1 + x) / 2 * q for p, q in zip(a, d)], [w / 2 * self.current * q for q in d]
            return
        if self.kind == "loop":
            loops = [(self.radius, 0.0, self.current * self.turns)]
        else:
            xs, ws = _crowded(n)
            loops = [(a, self.half * x, k * w * self.half) for a, k in self.layers(max(2, n // 2)) for x, w in zip(xs, ws)]
        for i in range(around):
            angle = 2 * math.pi * (i + 0.5) / around
            c, s = math.cos(angle), math.sin(angle)
            for a, z, amp in loops:
                f = 2 * math.pi * a / around * amp
                yield self.world(a * c, a * s, z), [f * (-s * self.u[j] + c * self.v[j]) for j in range(3)]

    def holds(self, p):
        if self.kind in ("wire", "loop"):
            return False
        x, y, z = self.local(p)
        return abs(z) < self.half * (1 - 1e-9) and self.inner * (1 + 1e-9) < math.hypot(x, y) < self.radius * (1 - 1e-9)

    def body(self):
        """Places spread over the material of the part."""
        if self.kind in ("wire", "loop"):
            return [p for p, _ in self.threads(4, 12)]
        return [self.world(r * math.cos(a), r * math.sin(a), z * self.half) for r in (self.inner + (self.radius - self.inner) * q for q in (0.02, 0.35, 0.7, 0.98))
                for z in (-0.98, -0.5, 0.0, 0.5, 0.98) for a in (2 * math.pi * (i + 0.5) / 12 for i in range(12))]

    def reach(self):
        return max(math.dist(p, self.at) for p in self.points) if self.kind == "wire" else math.hypot(self.radius, self.half)

    def moment(self):
        """Magnetic moment, only to know when a force is zero for practical purposes."""
        if self.kind == "wire":
            total = [0.0, 0.0, 0.0]
            for a, b in zip(self.points, self.points[1:]):
                total = [t + c for t, c in zip(total, _cross(a, b))]
            return abs(self.current) * math.sqrt(_dot(total, total)) / 2
        if self.kind == "loop":
            return abs(self.current * self.turns) * math.pi * self.radius ** 2
        return sum(abs(k) * 2 * self.half * math.pi * a * a for a, k in self.layers(2))


_RULES: dict[int, Any] = {}


def _gauss(n):
    if n not in _RULES:
        _RULES[n] = core.legendre(n)
    return _RULES[n]


def _crowded(n):
    """The same rule with the points crowded towards the ends, where two parts that almost touch pull hardest."""
    xs, ws = _gauss(n)
    return [(3 * x - x ** 3) / 2 for x in xs], [w * 1.5 * (1 - x * x) for x, w in zip(xs, ws)]


def _coaxial(a: Part, b: Part) -> bool:
    if "wire" in (a.kind, b.kind):
        return False
    d = [x - y for x, y in zip(a.at, b.at)]
    off = _cross(d, a.w)
    size = max(a.radius, b.radius)
    return math.sqrt(_dot(off, off)) < 1e-12 * size and abs(abs(_dot(a.w, b.w)) - 1) < 1e-14


def _force(target: Part, others: list[Part], n: int, around: int) -> list[float]:
    force, torque = [0.0] * 3, [0.0] * 3
    for other in others:
        together = _coaxial(target, other)
        fine = 2 * n if together else n
        for p, i in target.threads(fine, 1 if together else around):
            b = [MU0 * v for v in other.field(p, max(2, fine // 2))]
            f = _cross(i, b)
            if together:  # Only the pull along the axis is left after a whole turn.
                along = _dot(f, target.w)
                f = [along * v for v in target.w]
                force = [x + y for x, y in zip(force, f)]
                continue
            arm = [x - y for x, y in zip(p, target.at)]
            force = [x + y for x, y in zip(force, f)]
            torque = [x + y for x, y in zip(torque, _cross(arm, f))]
    return force + torque


def _mutual(a: Part, b: Part, n: int, around: int) -> float:
    """Flux of one ampere of `a` through the turns of `b`."""
    xs, ws = _gauss(n)

    def loops(part, count):
        if part.kind == "loop":
            return [(part.radius, 0.0, part.turns)]
        gx, gw = _gauss(count)
        middle, wide = (part.radius + part.inner) / 2, (part.radius - part.inner) / 2
        return [(middle + wide * x, part.half * y, part.turns * v * w / 4) for x, v in zip(gx, gw) for y, w in zip(gx, gw)]
    source, aim = loops(a, n), loops(b, n + 1)
    total, turns = 0.0, 1 if _coaxial(a, b) else around
    for r, z, count in aim:
        for i in range(turns):
            angle = 2 * math.pi * (i + 0.5) / turns
            c, s = math.cos(angle), math.sin(angle)
            x, y, h = a.local(b.world(r * c, r * s, z))
            rho = math.hypot(x, y)
            if not rho:
                continue
            tangent = [-s * b.u[j] + c * b.v[j] for j in range(3)]
            along = (-y * _dot(tangent, a.u) + x * _dot(tangent, a.v)) / rho
            total += count * 2 * math.pi * r / turns * along * sum(k * potential(q, rho, h - g) for q, g, k in source)
    return MU0 * total


def simulate(raw: Any) -> dict[str, Any]:
    core.keys(raw, "input", ("parts",), ("field_at", "force_on", "inductance"))
    if not isinstance(raw["parts"], dict) or not 1 <= len(raw["parts"]) <= 200:
        raise core.Refused("parts must have between 1 and 200 parts")
    parts = {str(n): Part(str(n), p) for n, p in raw["parts"].items()}
    places = {str(n): _place(p, "field_at " + str(n)) for n, p in (raw.get("field_at") or {}).items()}
    targets, pairs = raw.get("force_on") or [], raw.get("inductance") or []
    if not places and not targets and not pairs:
        raise core.Refused("ask for field_at, force_on or inductance")
    values, warnings, inside = {}, [], True

    def add(name, levels, unit, floor=0.0, constant=0.0):
        value, error, settled = core.settle(levels, floor)
        values[name] = {"value": value, "error": error + constant, "unit": unit}
        if not settled:
            warnings.append(f"{name} has not settled: its error bar is a guess")
    for name, p in places.items():
        rows = [[sum(c) * MU0 for c in zip(*(part.field(p, n) for part in parts.values()))] for n in (8, 16, 32)]
        rows = [r + [math.sqrt(_dot(r, r))] for r in rows]
        run = MU0 * math.sqrt(sum(sum(c) ** 2 for c in zip(*(part.field(p, 32) for part in parts.values() if part.kind != "magnet"))))
        for i, tail in enumerate(("bx", "by", "bz", "b")):
            add(f"{name}_{tail}", [r[i] for r in rows], T, 1e-13 * rows[-1][3], KNOWN * run)
    for name in targets:
        if name not in parts:
            raise core.Refused(f"force_on: there is no part '{name}'")
        target, others = parts[name], [p for n, p in parts.items() if n != name]
        if not others:
            raise core.Refused("a force needs at least two parts")
        rows = [_force(target, others, n, k) for n, k in ((4, 12), (8, 24), (16, 48))]
        big = max(max(abs(v) for v in rows[-1][:3]), 1e-30)
        arm = max(target.radius, target.half) if target.kind != "wire" else max(math.dist(p, target.at) for p in target.points)
        for i, tail in enumerate(("fx", "fy", "fz", "tx", "ty", "tz")):
            add(f"{name}_{tail}", [r[i] for r in rows], N if i < 3 else NM, 1e-12 * (big if i < 3 else big * arm), KNOWN * (big if i < 3 else big * arm))
    for pair in pairs:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2 or any(p not in parts for p in pair) or pair[0] == pair[1]:
            raise core.Refused("inductance must be a list of pairs of different parts")
        a, b = (parts[p] for p in pair)
        if a.kind not in ("loop", "coil") or b.kind not in ("loop", "coil"):
            raise core.Refused("inductance is only for loops and coils")
        rows = [_mutual(a, b, n, k) for n, k in ((3, 12), (6, 24), (12, 48))]
        add(f"m_{a.name}_{b.name}", rows, H, 0.0, KNOWN * abs(rows[-1]))
    every = list(parts.values())
    for i, a in enumerate(every):
        for b in every[:i]:
            if math.dist(a.at, b.at) < a.reach() + b.reach() and (any(b.holds(p) for p in a.body()) or any(a.holds(p) for p in b.body())):
                inside = False
                warnings.append(f"{b.name} and {a.name} occupy the same space")
    for part in parts.values():
        if part.kind == "coil":
            values[part.name + "_current_density"] = {"value": part.density, "error": 1e-12 * abs(part.density), "unit": {"A": 1, "m": -2}}
            if abs(part.density) > 1e7:
                warnings.append(f"{part.name} carries {part.density / 1e6:.3g} A/mm2: ordinary copper overheats without strong cooling above about 10")
        if part.kind == "magnet" and len(parts) > 1:
            against = max(-_dot([sum(c) * MU0 for c in zip(*(o.field(part.world(0.5 * (part.radius + part.inner), 0, s * part.half), 8)
                                                            for o in parts.values() if o is not part))], part.w) * (1 if part.remanence >= 0 else -1) for s in (-0.99, 0, 0.99))
            if against > abs(part.remanence):
                inside = False
                warnings.append(f"the others press on {part.name} with {against:.2g} T against its magnetization, enough to demagnetize common magnets")
    return {"values": values, "inside": inside, "warnings": warnings, "detail": {}}


def _nbs(a, b, d):
    return {"parts": {"a": {"kind": "loop", "radius": a / 100, "current": 1}, "b": {"kind": "loop", "radius": b / 100, "current": 1, "at": [0, 0, d / 100]}}, "inductance": [["a", "b"]]}


# They calculated by hand with logarithms of seven digits: exact arithmetic differs from them by 5 parts in ten million.
_NBS = "Rosa and Grover, Bulletin of the Bureau of Standards 8 (1912), https://nvlpubs.nist.gov/nistpubs/bulletin/08/nbsbulletinv8n1p1_A2b.pdf, example "
CHECKS = [
    {"name": "Mutual inductance of two equal loops, in nH", "input": _nbs(25, 25, 20), "source": _NBS + "1", "derive": lambda v: {"m": v["m_a_b"] * 1e9}, "expect": {"m": (167.08562, 2e-4)}},
    {"name": "Mutual inductance of two different loops, in nH", "input": _nbs(25, 20, 10), "source": _NBS + "4", "derive": lambda v: {"m": v["m_a_b"] * 1e9}, "expect": {"m": (248.7875, 2.5e-4)}},
    {"name": "Mutual inductance of two distant loops, in nH", "input": _nbs(10, 10, 100), "source": _NBS + "6", "derive": lambda v: {"m": v["m_a_b"] * 1e9}, "expect": {"m": (0.19164962, 2e-7)}},
    {"name": "Force between two touching magnets, in N", "input": {"parts": {
        "a": {"kind": "magnet", "radius": "12.5 mm", "length": "75 mm", "remanence": 1.206}, "b": {"kind": "magnet", "radius": "12.5 mm", "length": "75 mm", "remanence": -1.206, "at": [0, 0, "75 mm"]}}, "force_on": ["b"]},
     "source": "Cheedket and Sirisathitkul (2021), https://core.ac.uk/download/479937607.pdf, model F3. Its remanence has 4 digits, so the force is known to 0.08%",
     "derive": lambda v: {"f": v["b_fz"]}, "expect": {"f": (277.2, 0.3)}},
]
