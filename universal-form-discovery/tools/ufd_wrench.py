"""Compile instantaneous 3-D rigid-body equilibrium for ideal outgoing beams.

Positions are offsets from the center of mass, in the same right-handed
frame as the outgoing unit vectors. Gravity acts at the center along -z.
There are no other loads. Balance alone says nothing about stability,
realizable sources, or evolution over time.
"""
from __future__ import annotations

from fractions import Fraction

if __package__:
    from . import ufd_models as models
else:
    import ufd_models as models


def build(spec: dict) -> tuple[list[list[Fraction]], list[Fraction], list[str], list[str]]:
    """Return A, b, power names and row labels for A P <= b in input order."""
    fields = ("mass_kg", "gravity_m_s2", "power_cap_w")
    if not isinstance(spec, dict) or set(spec) != {*fields, "beams"}:
        raise ValueError("expected mass_kg, gravity_m_s2, power_cap_w and beams")
    mass, gravity, cap = (models._number(spec[k]) for k in fields)
    if mass <= 0 or gravity <= 0 or cap < 0:
        raise ValueError("mass and gravity must be positive, power cap nonnegative")
    beams = spec["beams"]
    if not isinstance(beams, list) or not 1 <= len(beams) <= models._MAX_VARIABLES:
        raise ValueError("provide 1 to 10 outgoing beams")

    n = len(beams)
    names = [f"power_w[{i}]" for i in range(n)]
    rows, forces, torques = [], [], []
    zero = Fraction(0)
    required = {"direction", "position_m"}
    for i, beam in enumerate(beams):
        if not isinstance(beam, dict) or set(beam) - {"max_power_w"} != required:
            raise ValueError(f"beam {i} requires direction, position_m and optionally max_power_w")
        x, y, z = models._vector(beam["direction"], 3)
        if x*x + y*y + z*z != 1:
            raise ValueError(f"beam {i} direction must have exact squared norm one")
        a, b, d = models._vector(beam["position_m"], 3)
        # Multiply both balances by c. Each column is -n and r cross (-n).
        forces.append((-x, -y, -z))
        torques.append((d*y - b*z, a*z - d*x, b*x - a*y))
        axis = models._axis(n, i)
        rows.append(([-v for v in axis], zero, names[i] + ".lower"))
        if "max_power_w" in beam:
            maximum = models._number(beam["max_power_w"])
            if maximum < 0:
                raise ValueError(f"beam {i} max_power_w must be nonnegative")
            rows.append((axis, maximum, names[i] + ".upper"))
    rows.append(([Fraction(1)] * n, cap, "total_power_w.upper"))
    load = mass * gravity * models._C
    for axis, row, target in zip("xyz", zip(*forces), (zero, zero, load)):
        models._interval(rows, list(row), target, target, f"recoil_{axis}_times_c")
    for axis, row in zip("xyz", zip(*torques)):
        models._interval(rows, list(row), zero, zero, f"torque_{axis}_times_c")
    A, b, labels = zip(*rows)
    return list(A), list(b), names, list(labels)
