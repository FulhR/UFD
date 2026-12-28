"""Axial gradient coils: quick on-axis estimate for a stack of round windings."""
from dataclasses import dataclass
from math import pi

MU0 = 4e-7 * pi
RHO_CU = 1.72e-8      # ohm m, 20 degC


@dataclass
class Winding:
    """One winding, lumped into a single filament.

    radius: mean radius, mm
    z:      axial position of its middle, measured from the sample, mm
    turns:  number of turns; a negative number means wound the other way round
    """
    radius: float
    z: float
    turns: float


def _bz(windings, current, z):
    total = 0.0
    for w in windings:
        r, s = w.radius * 1e-3, z - w.z * 1e-3
        total += MU0 * w.turns * current * r * r / (2 * (r * r + s * s) ** 1.5)
    return total


def gradient_coils(windings, current, wire_area=1.5, half_length=10.0, n_points=21):
    """Field gradient at the sample and what it costs in heat.

    All windings are in series and carry `current` (A).  `wire_area` is the
    copper section in mm2.  The sample extends `half_length` mm to either side of
    z = 0 and is checked at `n_points` points.

    Returns a dict:
        gradient      dBz/dz at z = 0, mT/m
        nonlinearity  worst departure from the straight line through the centre,
                      in percent of the field change from centre to sample end
        offset        size of the field left at z = 0, mT
        power         dissipation in the copper at 20 degC, W
    """
    if not windings:
        raise ValueError("no windings")
    if any(w.radius <= 0 for w in windings):
        raise ValueError("radius must be positive")
    grad = 0.0
    wire = 0.0
    for w in windings:
        r, z0 = w.radius * 1e-3, w.z * 1e-3
        grad += 1.5 * MU0 * w.turns * current * r * r * z0 / (r * r + z0 * z0) ** 2.5
        wire += 2 * pi * r * abs(w.turns)
    b0 = _bz(windings, current, 0.0)
    a = half_length * 1e-3
    worst = 0.0
    for i in range(n_points):
        z = -a + 2 * a * i / (n_points - 1)
        worst = max(worst, abs(_bz(windings, current, z) - b0 - grad * z))
    return {
        "gradient": grad * 1e3,
        "nonlinearity": 100 * worst / max(abs(grad) * a, 1e-12),
        "offset": abs(b0) * 1e3,
        "power": current ** 2 * RHO_CU * wire / (wire_area * 1e-6),
    }
