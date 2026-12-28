#!/usr/bin/env python3
"""Simulate anything that changes with time by known rules: motion, orbits, circuits, reactions, populations.

The rules are ordinary differential equations written as formulas, with units that are checked. It needs only the
standard library. Smooth problems use extrapolation of the modified midpoint rule, and stiff ones, such as reactions
with very different speeds, extrapolation of the linearly implicit Euler rule.
"""
from __future__ import annotations

import math
from typing import Any, Callable

try:
    from . import ufd_sim_core as core
except ImportError:
    import ufd_sim_core as core

EXPLICIT = (2, 4, 6, 8, 10, 12, 14)
IMPLICIT = (1, 2, 3, 4, 5, 6, 7, 8)
STEPS = 200_000

ABOUT = {
    "title": "Anything that changes with time by known rules: motion, orbits, circuits, reactions, populations",
    "input": {
        "start": "variable -> value at the beginning, such as {\"x\": \"2 m\", \"v\": 0}",
        "rates": "variable -> formula of its rate of change, such as {\"x\": \"v\", \"v\": \"-g\"}. t is the time",
        "constants": "optional: name -> value, with its unit if you want the units checked",
        "until": "time at which it stops, such as \"10 s\"",
        "stop": "optional: stops when this formula crosses zero, such as \"y\". It is found exactly",
        "report": "optional: name -> formula, given at the end",
        "conserved": "optional: name -> formula that must not change, such as the energy. Its drift is reported",
        "valid": "optional: name -> formula that must stay positive for the rules to apply, such as {\"slower than sound\": \"340 - v\"}"},
    "values": "each variable at the end, its smallest and largest value on the way, end_time, and each formula of report",
    "assumes": ["The rules are the ones you wrote. The simulator cannot know whether nature follows them",
                "No chance and no delays: the same start always gives the same end",
                "Smallest and largest values are found where the slope changes sign, looking twice in each step"],
    "needs": "standard library",
}


def _solve(matrix: list[list[float]], size: int) -> tuple[list[list[float]], list[int]]:
    """LU factors with exchange of rows, in place."""
    order = list(range(size))
    for k in range(size):
        best = max(range(k, size), key=lambda i: abs(matrix[i][k]))
        if not abs(matrix[best][k]) > 0:
            raise ArithmeticError("singular step")
        if best != k:
            matrix[k], matrix[best] = matrix[best], matrix[k]
            order[k], order[best] = order[best], order[k]
        pivot = matrix[k]
        for i in range(k + 1, size):
            row = matrix[i]
            if row[k]:
                factor = row[k] = row[k] / pivot[k]
                for j in range(k + 1, size):
                    row[j] -= factor * pivot[j]
    return matrix, order


def _back(factors, right: list[float]) -> list[float]:
    lu, order = factors
    n = len(right)
    x = [right[i] for i in order]
    for i in range(n):
        x[i] -= sum(lu[i][j] * x[j] for j in range(i))
    for i in reversed(range(n)):
        x[i] = (x[i] - sum(lu[i][j] * x[j] for j in range(i + 1, n))) / lu[i][i]
    return x


def _table(rows: list[list[list[float]]], counts: tuple, power: int, scale: list[float]) -> tuple[list[float], float]:
    """Add a row to the table of extrapolation. The best value, and how much the last two orders differ, against the scale."""
    k = len(rows) - 1
    row = rows[-1]
    for j in range(1, k + 1):
        ratio = (counts[k] / counts[k - j]) ** power - 1
        row.append([a + (a - b) / ratio for a, b in zip(row[j - 1], rows[k - 1][j - 1])])
    if k == 0:
        return row[0], math.inf
    return row[-1], math.sqrt(sum(((a - b) / s) ** 2 for a, b, s in zip(row[-1], row[-2], scale)) / len(scale))


def _midpoint(f, t, y, h, scale):
    """One step. It gives up early if the first rows do not approach each other."""
    rows, slope, best = [], f(t, y), None
    for n in EXPLICIT:
        d = h / n
        old, new = y, [a + d * s for a, s in zip(y, slope)]
        for i in range(1, n):
            old, new = new, [a + 2 * d * s for a, s in zip(old, f(t + i * d, new))]
        rows.append([[(a + b + d * s) / 2 for a, b, s in zip(old, new, f(t + h, new))]])
        value, error = _table(rows, EXPLICIT, 2, scale)
        if best is None or error < best[1] or error <= 1:
            best = value, error, len(rows)
        if error <= 1:
            break
        if len(rows) == 4 and error > 1e6:
            break
    return best


def _euler(f, t, y, h, scale):
    rows, best, n = [], None, len(y)
    base, slope = f(t, y), []
    for j in range(n):
        step = 1e-7 * max(abs(y[j]), scale[j], 1e-30) * (1 if y[j] >= 0 else -1)
        moved = list(y)
        moved[j] += step
        slope.append([(a - b) / (moved[j] - y[j]) for a, b in zip(f(t, moved), base)])
    for count in IMPLICIT:
        d = h / count
        factors = _solve([[(1.0 if i == j else 0.0) - d * slope[j][i] for j in range(n)] for i in range(n)], n)
        z = y
        for i in range(count):
            z = [a + b for a, b in zip(z, _back(factors, [d * s for s in f(t + (i + 1) * d, z)]))]
        rows.append([z])
        value, error = _table(rows, IMPLICIT, 1, scale)
        if best is None or error < best[1] or error <= 1:
            best = value, error, len(rows)
        if error <= 1:
            break
    return best


def integrate(f: Callable, y: list[float], end: float, tolerance: float, stop: Callable | None = None, look: Callable | None = None,
              natural: list[float] | None = None, own: bool = False) -> dict[str, Any]:
    """Follow the rules from 0 to `end`. With `own`, each value counts against itself and not against its largest one. `look` sees both ends of each step and the rule used, and `stop(t, y)` ends it when it crosses zero."""
    t, stiff, steps, refused = 0.0, False, 0, 0
    largest = [max(abs(a), n) for a, n in zip(y, natural or [0.0] * len(y))]
    speed = f(0.0, y)
    size = [abs(a) or 1.0 for a in largest]
    h = min(end, 0.01 * min((s / abs(v) for s, v in zip(size, speed) if v), default=end))
    before = stop(t, y) if stop else None
    recent = []
    while t < end:
        if end - t <= 1e-14 * end:
            break
        steps += 1
        if steps > STEPS:
            raise core.Refused(f"it needs more than {STEPS} steps: shorten the time or check the rules")
        h = min(h, end - t)
        if t + h <= t:
            raise core.Refused(f"the solution grows without limit or breaks near t = {t:g}")
        if stiff or own:  # Reactions run down to tiny amounts that still matter, so each value counts against itself.
            scale = [max(tolerance * abs(a), 1e-15 * big, 1e-300) for big, a in zip(largest, y)]
        else:
            scale = [tolerance * max(big, abs(a), 1e-300) for big, a in zip(largest, y)]
        step = _euler if stiff else _midpoint
        try:
            new, error, used = step(f, t, y, h, scale)
            good = error <= 1 and all(math.isfinite(a) for a in new)
        except (ArithmeticError, ValueError):
            new, error, used, good = y, math.inf, 9, False
        if not good:
            refused += 1
            h *= 0.25 if not math.isfinite(error) or error > 1e4 else 0.5
            continue
        if stop:
            after = stop(t + h, new)
            if before and after * before <= 0:
                low, high, value = 0.0, h, new
                fl, fh = before, after
                for _ in range(200):  # Illinois rule: each trial repeats the step from its beginning.
                    if high - low <= 1e-15 * max(t + h, h) or fh == 0:
                        break
                    middle = high - fh * (high - low) / (fh - fl) if fh != fl else (low + high) / 2
                    if not low < middle < high:
                        middle = (low + high) / 2
                    trial = step(f, t, y, middle, scale)[0]
                    fm = stop(t + middle, trial)
                    if fm * fh < 0:
                        low, fl = high, fh
                        low, high = sorted((low, middle))
                        fl, fh = (fh, fm) if low != middle else (fm, fh)
                    elif middle > low:
                        if (fm < 0) == (fl < 0):
                            low, fl = middle, fm
                            fh /= 2
                        else:
                            high, fh, value = middle, fm, trial
                            fl /= 2
                value = step(f, t, y, high, scale)[0]
                if look:
                    look(t, y, t + high, value, step)
                return {"t": t + high, "y": value, "steps": steps, "stiff": stiff, "stopped": True}
            before = after if after else before
        if look:
            look(t, y, t + h, new, step)
        recent.append(h)
        t, y = t + h, new
        largest = [max(a, abs(b)) for a, b in zip(largest, y)]
        cap = len(IMPLICIT) if stiff else len(EXPLICIT)
        h *= 2.0 if used <= cap - 3 else 1.3 if used <= cap - 2 else 1.0 if used < cap else 0.7
        # A smooth solution that needs thousands of steps is held back by stability, not by its shape.
        if not stiff and steps % 1500 == 0 and t < 0.9 * end and _held_back(f, t, y, recent[-1]):
            stiff, h = True, recent[-1]
    return {"t": t, "y": y, "steps": steps, "stiff": stiff, "stopped": False}


def _held_back(f, t, y, h) -> bool:
    """Is some way of returning to balance much faster than the change of the solution itself?"""
    base = f(t, y)
    size = math.sqrt(sum(a * a for a in y)) or 1.0
    v = [1e-3 * size * ((i % 3) - 1 or 0.5) + a for i, a in enumerate(base)]
    rate = along = 0.0
    for _ in range(30):
        norm = math.sqrt(sum(a * a for a in v)) or 1.0
        unit, shift = [a / norm for a in v], 1e-7 * size
        moved = f(t, [a + shift * b for a, b in zip(y, unit)])
        v = [(a - b) / shift for a, b in zip(moved, base)]
        rate, along = math.sqrt(sum(a * a for a in v)), sum(a * b for a, b in zip(v, unit))
    return rate * h > 1.0 and along < -0.5 * rate


def prepare(raw: Any) -> dict[str, Any]:
    core.keys(raw, "input", ("start", "rates", "until"), ("constants", "stop", "report", "conserved", "valid"))
    names = list(raw["start"]) if isinstance(raw["start"], dict) else []
    if not 1 <= len(names) <= 60 or not isinstance(raw["rates"], dict) or set(raw["rates"]) != set(names):
        raise core.Refused("start and rates must have the same 1 to 60 variables")
    fixed_raw = raw.get("constants", {})
    groups = {k: raw.get(k, {}) for k in ("report", "conserved", "valid")}
    if not isinstance(fixed_raw, dict) or not all(isinstance(g, dict) for g in groups.values()):
        raise core.Refused("constants, report, conserved and valid must be objects")
    for n in [*names, *fixed_raw]:
        if not str(n).isidentifier() or n == "t" or n in core.FUNCTIONS or n in core.CONSTANTS:
            raise core.Refused(f"'{n}' cannot be a name")
    if set(names) & set(fixed_raw):
        raise core.Refused("a name is both a variable and a constant")
    if set(groups["report"]) & (set(names) | {"end_time"}):
        raise core.Refused("a formula of report has the name of a variable")
    values, units = {}, {}
    for n, v in {**raw["start"], **fixed_raw}.items():
        values[n], units[n] = core.quantity(v, n)
    until, units["t"] = core.quantity(raw["until"], "until")
    core.number(until, "until", 0, open_low=True)
    everything = [*names, *fixed_raw, "t"]
    trees = {n: core.parse(raw["rates"][n], everything, "rate of " + n) for n in names}
    checked = units["t"] is not None and any(u is not None for n, u in units.items() if n != "t")
    out_units: dict[str, dict | None] = {}
    if checked:
        for n in names:
            got = core.dimensions(trees[n], units, "rate of " + n)
            if got is not None and units[n] is not None:
                want = {k: v for k, v in {k: units[n].get(k, 0) - (k == "s") for k in {*units[n], "s"}}.items() if v and k != "angle"}
                if got != want:
                    raise core.Refused(f"rate of {n}: its units are {got} and they should be {want}")
    more = {}
    for kind, group in groups.items():
        more[kind] = {n: core.parse(v, everything, f"{kind} {n}") for n, v in group.items()}
        if checked:
            for n, tree in more[kind].items():
                out_units[n] = core.dimensions(tree, units, f"{kind} {n}")
    stop = core.parse(raw["stop"], everything, "stop") if raw.get("stop") is not None else None
    order = ["t", *names]
    make = lambda tree: core.compiled([tree], order, values, unpack="y")  # noqa: E731
    return {"names": names, "y": [values[n] for n in names], "until": until,
            "f": core.compiled([trees[n] for n in names], order, values, unpack="y"),
            "stop": make(stop) if stop is not None else None, "report": {n: make(v) for n, v in more["report"].items()},
            "conserved": {n: make(v) for n, v in more["conserved"].items()}, "valid": {n: make(v) for n, v in more["valid"].items()},
            "units": {**units, **out_units}, "checked": checked}


def _once(p: dict, tolerance: float, own: bool = False) -> dict[str, Any]:
    n = len(p["names"])
    low, high = list(p["y"]), list(p["y"])
    start = {k: g(0.0, p["y"])[0] for k, g in p["conserved"].items()}
    drift, broken = {k: 0.0 for k in start}, {}
    for k, g in p["valid"].items():
        if not g(0.0, p["y"])[0] > 0:
            broken[k] = 0.0
    f = p["f"]

    def look(t0, y0, t1, y1, step):
        h = t1 - t0
        places = [(0.0, y0, f(t0, y0)), (h, y1, f(t1, y1))]
        if step is _midpoint:  # Its steps are long enough to hide a rise and a fall.
            middle = follow(t0, y0, h / 2, step)
            places.insert(1, (h / 2, middle, f(t0 + h / 2, middle)))
        for i in range(n):
            for _, y, _ in places[1:]:
                low[i], high[i] = min(low[i], y[i]), max(high[i], y[i])
            for (a, _, sa), (b, _, sb) in zip(places, places[1:]):
                sa, sb = sa[i], sb[i]
                if sa * sb < 0:  # A turn: where the slope is zero. The value changes with the square of the error in time.
                    for _ in range(30):
                        r = b - sb * (b - a) / (sb - sa)
                        y = follow(t0, y0, r, step)
                        low[i], high[i] = min(low[i], y[i]), max(high[i], y[i])
                        s = f(t0 + r, y)[i]
                        if s * sb < 0:
                            a, sa = b, sb
                        else:
                            sa /= 2
                        near = abs(b - r) <= 1e-7 * h
                        b, sb = r, s
                        if near or not s:
                            break
        for k, g in p["conserved"].items():
            drift[k] = max(drift[k], abs(g(t1, y1)[0] - start[k]))
        for k, g in p["valid"].items():
            if k not in broken and not g(t1, y1)[0] > 0:
                broken[k] = t1

    def follow(t0, y0, r, step):
        scale = [tolerance * max(1e-12 * max(abs(a), abs(b)), abs(c), 1e-300) if own else tolerance * max(abs(a), abs(b), 1e-300) for a, b, c in zip(low, high, y0)]
        try:
            return step(f, t0, y0, r, scale)[0]
        except (ArithmeticError, ValueError):
            return y0
    done = integrate(f, p["y"], p["until"], tolerance, (lambda t, y: p["stop"](t, y)[0]) if p["stop"] else None, look, own=own)
    values = dict(zip(p["names"], done["y"]))
    values.update({"end_time": done["t"]})
    values.update({k: g(done["t"], done["y"])[0] for k, g in p["report"].items()})
    values.update({"smallest_" + a: v for a, v in zip(p["names"], low)})
    values.update({"largest_" + a: v for a, v in zip(p["names"], high)})
    return {"values": values, "drift": drift, "start": start, "broken": broken, **{k: done[k] for k in ("steps", "stiff", "stopped")}}


def simulate(raw: Any) -> dict[str, Any]:
    p = prepare(raw)
    try:
        loose, tight = _once(p, 1e-8), _once(p, 1e-11)
        if any(abs(tight["values"][n] - loose["values"][n]) > 1e-3 * max(abs(tight["values"]["largest_" + n]), abs(tight["values"]["smallest_" + n])) for n in p["names"]):
            # Something may fall almost to nothing and grow again, as a population does. Then what is left of it matters.
            try:
                loose, tight = _once(p, 1e-8, True), _once(p, 1e-11, True)
            except (ArithmeticError, ValueError):
                pass
    except (ArithmeticError, ValueError) as error:
        if isinstance(error, core.Refused):
            raise
        raise core.Refused(f"a formula has no value on the way: {error}") from None
    values, warnings, inside = {}, [], True
    for name, v in tight["values"].items():
        gap = abs(v - loose["values"][name])
        base = name.removeprefix("smallest_").removeprefix("largest_")
        reach = max(abs(tight["values"].get("largest_" + base, v)), abs(tight["values"].get("smallest_" + base, v)), abs(v))
        values[name] = {"value": v, "error": gap + 1e-11 * reach, "unit": p["units"].get("t" if name == "end_time" else base)}
    for k, d in tight["drift"].items():
        limit = 1e-6 * max(abs(tight["start"][k]), 1e-300)
        values["drift_of_" + k] = {"value": d, "error": abs(d - loose["drift"][k]), "unit": p["units"].get(k)}
        if d > limit and tight["start"][k]:
            inside = False
            warnings.append(f"{k} should not change and it changes by {d / abs(tight['start'][k]):.2g} of its value: the rules do not conserve it")
    for k, when in tight["broken"].items():
        inside = False
        warnings.append(f"the rules stop being valid at t = {when:.6g}: {k}")
    for name in p["names"]:
        row = values[name]
        reach = max(abs(values["largest_" + name]["value"]), abs(values["smallest_" + name]["value"]))
        if row["error"] > 1e-3 * reach > 0:
            inside = False
            warnings.append(f"the end depends so much on the smallest detail that {name} cannot be predicted at that time")
    if p["stop"] and not tight["stopped"]:
        warnings.append("the condition of stop was not reached")
    if not p["checked"]:
        warnings.append("units were not checked, because none were given")
    return {"values": values, "inside": inside, "warnings": warnings, "detail": {"steps": tight["steps"], "stiff": tight["stiff"]}}


_BODY3 = {f"{a}{i}": v for i, (x, y, u, v_) in enumerate(((0.97000436, -0.24308753, 0.93240737 / 2, 0.86473146 / 2),
          (-0.97000436, 0.24308753, 0.93240737 / 2, 0.86473146 / 2), (0.0, 0.0, -0.93240737, -0.86473146)), 1)
          for a, v in (("x", x), ("y", y), ("u", u), ("v", v_))}
_PULL = "+".join("({c}{j}-{c}{i})/hypot(x{j}-x{i},y{j}-y{i})**3".replace("{j}", s) for s in ("{p}", "{q}"))
_EIGHT = {"start": _BODY3, "until": 6.32591398, "rates": {}}
for _i, _p, _q in ((1, 2, 3), (2, 1, 3), (3, 1, 2)):
    _EIGHT["rates"].update({f"x{_i}": f"u{_i}", f"y{_i}": f"v{_i}", f"u{_i}": _PULL.format(c="x", i=_i, p=_p, q=_q), f"v{_i}": _PULL.format(c="y", i=_i, p=_p, q=_q)})

_ROBER = {"start": {"a": 1, "b": 0, "c": 0}, "until": 1e11,
          "rates": {"a": "-0.04*a + 1e4*b*c", "b": "0.04*a - 1e4*b*c - 3e7*b*b", "c": "3e7*b*b"}}
_ARENSTORF = {"start": {"x": 0.994, "y": 0, "u": 0, "v": -2.00158510637908252240537862224}, "until": 17.0652165601579625588917206249,
              "constants": {"m": 0.012277471, "e": 1 - 0.012277471},
              "rates": {"x": "u", "y": "v", "u": "x+2*v-e*(x+m)/hypot(x+m,y)**3-m*(x-e)/hypot(x-e,y)**3",
                        "v": "y-2*u-e*y/hypot(x+m,y)**3-m*y/hypot(x-e,y)**3"}}
# One turn of Mercury from its nearest point to the next, with the first correction of general relativity (test particle,
# harmonic coordinates). Orbit: a = 57.909e9 m and e = 0.20563, from the planetary fact sheet of NASA.
_MERCURY = {"start": {"x": "4.6001172330e10 m", "y": "0 m", "u": "0 m/s", "v": "58976.3 m/s"}, "until": "1.2e7 s", "stop": "x*u+y*v",
            "constants": {"gm": "1.32712440018e20 m^3/s^2", "c": "299792458 m/s"},
            "rates": {"x": "u", "y": "v",
                      "u": "-gm*x/hypot(x,y)**3 + gm/(c**2*hypot(x,y)**3)*((4*gm/hypot(x,y)-u*u-v*v)*x + 4*(x*u+y*v)*u)",
                      "v": "-gm*y/hypot(x,y)**3 + gm/(c**2*hypot(x,y)**3)*((4*gm/hypot(x,y)-u*u-v*v)*y + 4*(x*u+y*v)*v)"},
            "report": {"half_turn_advance": "atan(y/x)"}}
CHECKS = [
    {"name": "Robertson's reaction at t = 1e11", "input": _ROBER, "source": "https://archimede.uniba.it/~testset/report/rober.pdf",
     "expect": {"a": (0.2083340149701255e-7, 1e-16), "b": (0.8333360770334713e-13, 1e-22), "c": (0.9999999791665050, 1e-12)}},
    {"name": "Arenstorf's orbit closes after its period", "input": _ARENSTORF, "source": "https://people.sc.fsu.edu/~jburkardt/py_src/arenstorf_ode/arenstorf_ode.py",
     "expect": {"x": (0.994, 1e-7), "y": (0.0, 1e-7)}},
    {"name": "Three bodies on a figure of eight return after 6.32591398", "input": _EIGHT, "source": "https://arxiv.org/abs/math/0011268",
     "expect": {"x1": (0.97000436, 2e-7), "y1": (-0.24308753, 2e-7), "x3": (0.0, 2e-7), "y3": (0.0, 2e-7)}},
    {"name": "Extra turn of the orbit of Mercury, arcseconds in a century", "input": _MERCURY, "source": "https://arxiv.org/abs/1802.05304",
     "derive": lambda v: {"advance": 2 * v["half_turn_advance"] * 180 / math.pi * 3600 * 36525 / 87.9691}, "measured": True,
     "expect": {"advance": (43.0, 0.5)}},
]
