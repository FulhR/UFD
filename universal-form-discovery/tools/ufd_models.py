"""Compile finite models to exact rational inequalities A x <= b.

The control model uses a single vector for every supplied scenario. It makes
no claim about unlisted scenarios, nonlinear systems or time evolution.
The beam_balance model checks only planar momentum balance for prescribed directions
in flat vacuum. The beam_wrench model adds 3D torque balance for fixed positions. Neither
covers source realizability or stability.
"""
from __future__ import annotations

import re
from fractions import Fraction


_C = 299_792_458  # m/s, exact SI value
_MAX_VARIABLES = 10
_MAX_ROWS = 128
_NUMBER = re.compile(r"[+-]?(?:[0-9]+/[0-9]+|[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,2})?)")


def _number(value) -> Fraction:
    """Interpret JSON floats by decimal spelling. Use strings to preserve digits."""
    if type(value) is Fraction and max(abs(value.numerator), value.denominator) < 10**64:
        return value
    if type(value) not in (int, float, str) or (type(value) is int and value.bit_length() > 220):
        raise ValueError("expected a bounded integer, decimal or fraction")
    text = str(value)
    if len(text) > 80 or not _NUMBER.fullmatch(text):
        raise ValueError("expected a short rational number")
    try:
        result = Fraction(text)
    except ZeroDivisionError as exc:
        raise ValueError("fraction denominator must be nonzero") from exc
    if max(abs(result.numerator), result.denominator) >= 10**64:
        raise ValueError("rational components must have at most 64 digits")
    return result


def _vector(values, size):
    if not isinstance(values, list) or len(values) != size:
        raise ValueError(f"expected a vector of length {size}")
    return [_number(v) for v in values]


def _axis(size, index):
    return [Fraction(int(i == index)) for i in range(size)]


def _interval(rows, coefficients, lower, upper, label):
    if lower > upper:
        raise ValueError(f"reversed interval for {label}")
    rows.append((coefficients, upper, label + ".upper"))
    rows.append(([-v for v in coefficients], -lower, label + ".lower"))


def _control(spec):
    if set(spec) != {"bounds", "tolerance", "scenarios"}:
        raise ValueError("shared_control requires bounds, tolerance and scenarios")
    bounds, scenarios = spec["bounds"], spec["scenarios"]
    if not isinstance(bounds, list) or not 1 <= len(bounds) <= _MAX_VARIABLES:
        raise ValueError("provide 1 to 10 pairs of control bounds")
    n = len(bounds)
    tolerance = _number(spec["tolerance"])
    if tolerance < 0:
        raise ValueError("tolerance must be nonnegative")
    if not isinstance(scenarios, list) or not 1 <= len(scenarios) <= _MAX_ROWS//2 - n:
        raise ValueError("supply at least one scenario within the row limit")
    rows = []
    names = [f"u[{i}]" for i in range(n)]
    for i, pair in enumerate(bounds):
        lo, hi = _vector(pair, 2)
        _interval(rows, _axis(n, i), lo, hi, names[i])
    for i, scenario in enumerate(scenarios):
        if not isinstance(scenario, dict) or set(scenario) != {"matrix", "target"}:
            raise ValueError("each scenario needs a matrix and a target")
        matrix = scenario["matrix"]
        if not isinstance(matrix, list) or not matrix or len(rows) + 2*len(matrix) > _MAX_ROWS:
            raise ValueError("each matrix must have rows and fit the 128-inequality limit")
        target = _vector(scenario["target"], len(matrix))
        for j, (row, t) in enumerate(zip(matrix, target)):
            _interval(rows, _vector(row, n), t - tolerance, t + tolerance,
                      f"scenario[{i}].output[{j}]")
    return rows, names


def _beams(spec):
    if set(spec) != {"directions", "mass_kg", "gravity_m_s2", "power_cap_w"}:
        raise ValueError("beam_balance requires directions, mass_kg, gravity_m_s2 and power_cap_w")
    directions = spec["directions"]
    if not isinstance(directions, list) or not 1 <= len(directions) <= _MAX_VARIABLES:
        raise ValueError("provide 1 to 10 outgoing unit directions [x,z]")
    mass, gravity, cap = (_number(spec[key]) for key in ("mass_kg", "gravity_m_s2", "power_cap_w"))
    if mass <= 0 or gravity <= 0 or cap < 0:
        raise ValueError("mass and gravity must be positive, power cap nonnegative")
    n = len(directions)
    names = [f"power_w[{i}]" for i in range(n)]
    rows = []
    lateral, vertical = [], []
    for i, direction in enumerate(directions):
        x, z = _vector(direction, 2)
        if x*x + z*z != 1:
            raise ValueError("each outgoing direction must have exact squared norm one")
        # Recoil is opposite to the outgoing beam. Positive z points upward.
        lateral.append(-x)
        vertical.append(-z)
        rows.append(([-v for v in _axis(n, i)], Fraction(0), names[i] + ".lower"))
    rows.append(([Fraction(1)] * n, cap, "total_power_w.upper"))
    # Scale both equilibrium equations by c so all row values are in watts.
    load = mass * gravity * _C
    _interval(rows, lateral, Fraction(0), Fraction(0), "recoil_x_times_c")
    _interval(rows, vertical, load, load, "recoil_z_times_c")
    return rows, names


def build(tool: str, spec: dict) -> tuple[list[list[Fraction]], list[Fraction], list[str], list[str]]:
    """Return A, b, variable names and row labels, preserving input order."""
    if not isinstance(spec, dict):
        raise ValueError("expected a model specification object")
    if tool == "shared_control":
        rows, names = _control(spec)
    elif tool == "beam_balance":
        rows, names = _beams(spec)
    elif tool == "beam_wrench":
        if __package__:
            from .ufd_wrench import build as build_wrench
        else:
            from ufd_wrench import build as build_wrench
        return build_wrench(spec)
    else:
        raise ValueError("expected shared_control, beam_balance or beam_wrench")
    A, b, labels = zip(*rows)
    return list(A), list(b), names, list(labels)
