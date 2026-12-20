"""Necessary momentum-budget checks for steady radiative support in SI units.

See OpenStax University Physics II, section 16.4 (radiation momentum), and
https://physics.nist.gov/cuu/Constants/Value/c.html (exact vacuum speed).
"""
from __future__ import annotations

import math
from fractions import Fraction


C = 299_792_458
_SI = {
    "G": (-1, 3, -2), "M": (1, 0, 0), "g": (0, 1, -2), "c": (0, 1, -1),
}
_REQUIRED = {"regime", "mass_kg", "gravity_m_s2", "power_cap_w"}


def dimensions(powers: dict[str, int]) -> dict[str, int]:
    """Return SI exponents of a monomial in G, M, g and c."""
    if not isinstance(powers, dict) or any(
        symbol not in _SI or type(power) is not int for symbol, power in powers.items()
    ):
        raise ValueError("use integer powers of G, M, g and c")
    return {unit: sum(_SI[symbol][i] * p for symbol, p in powers.items())
            for i, unit in enumerate(("kg", "m", "s"))}


def _number(value: object, key: str) -> Fraction:
    if type(value) not in (int, float) or (type(value) is float and not math.isfinite(value)):
        raise ValueError(f"{key} must be a finite number")
    # Use decimal input values for decisions at a strict budget boundary.
    return Fraction(str(value))


def _display(value: Fraction) -> float:
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError("result exceeds finite display range") from exc
    if value and not result:
        raise ValueError("result below finite display range")
    return result


def analyze(spec: dict) -> dict:
    """Screen an upper bound on time-averaged radiated power.

    outgoing_maxwell explicitly adopts all assumptions listed in the report.
    general_geometry shows the same flat-space comparison for reference only.
    A smaller axial efficiency upper bound needs independent justification.
    """
    if not isinstance(spec, dict) or not _REQUIRED <= spec.keys():
        raise ValueError("require regime, mass_kg, gravity_m_s2 and power_cap_w")
    if spec.keys() - _REQUIRED - {"axial_efficiency_upper"}:
        raise ValueError("unknown momentum parameter")
    regime = spec["regime"]
    if regime not in ("outgoing_maxwell", "general_geometry"):
        raise ValueError("choose outgoing_maxwell or general_geometry")
    mass = _number(spec["mass_kg"], "mass_kg")
    gravity = _number(spec["gravity_m_s2"], "gravity_m_s2")
    cap = _number(spec["power_cap_w"], "power_cap_w")
    eta = _number(spec.get("axial_efficiency_upper", 1), "axial_efficiency_upper")
    if mass <= 0 or gravity <= 0 or cap < 0 or not 0 <= eta <= 1:
        raise ValueError("require positive M and g, nonnegative cap and efficiency in [0, 1]")

    force = mass * gravity
    deficit = force * C - cap * eta
    applies = regime == "outgoing_maxwell"
    excluded = applies and deficit > 0
    if not applies:
        reason = "The flat-space momentum balance has not been established for this geometry."
    elif excluded:
        reason = "The maximum available upward recoil is strictly below the required force."
    else:
        reason = "The necessary axial momentum inequality leaves the candidate undecided."

    power = dimensions({"M": 1, "g": 1, "c": 1})
    correction = dimensions({"G": 1, "M": 2, "g": 1, "c": -3})
    return {
        "regime": regime,
        "status": "excluded_under_assumptions" if excluded else "inconclusive",
        "reason": reason,
        "required_force_n": _display(force),
        "power_cap_w": _display(cap),
        "photon_power_floor_w": _display(force * C / eta) if eta else None,
        "photon_recoil_ceiling_n": _display(cap * eta / C),
        "axial_efficiency_upper": _display(eta),
        "bound_applies": applies,
        "inequality": "M*g*c <= axial_efficiency_upper * power_cap_w",
        "derivation": [
            "An outgoing element of power dP at polar angle theta contributes -cos(theta)*dP/c to upward recoil.",
            "Integration gives Fz <= eta*P/c, with eta=1 valid for any nonnegative outgoing angular distribution.",
            "Steady support requires Fz=M*g. Compare M*g*c to eta times the radiated power cap.",
        ],
        "assumptions": [
            "Flat-space Maxwell radiation in vacuum with a prescribed downward load M*g.",
            "Outgoing radiation is the only source of sustained support. No incoming beam, material support, mass outflow or other momentum transfer.",
            "The stored field momentum has zero long-time average derivative.",
            "The specified eta bounds the upward fraction of outgoing recoil. At eta=0 no finite power suffices.",
        ],
        "limitations": [
            "For general geometry the photon numbers are conditional reference values only.",
            "This screen does not test stability, torque, realizability, field energy, nonlinear electrodynamics or gravitational momentum exchange.",
        ],
        "dimension_check": {
            "power_si": power,
            "correction": "G*M^2*g/c^3",
            "correction_si": correction,
            "compatible_with_power": correction == power,
            "interpretation": "This term has momentum units. A dimensionless coefficient cannot turn it into a power correction.",
        },
    }
