from math import pi
from typing import NamedTuple

G = 9.81
GRADE = 1770e6        # wire grade, Pa
FILL = 0.60           # metal area / area of the circumscribed circle
SPIN = 0.85           # strength lost by laying the wires
LAY = 1.15            # extra weight from lay angle and core
STEEL = 7850.0
E_ROPE = 105e9        # Pa on the metal area


class Rope(NamedTuple):
    rope_mass: float      # kg
    safety_factor: float  # smallest breaking load / working load
    stretch: float        # m, at the cage, acceleration included


def hoist_rope(lengths, diameters, payload, acceleration=0.8):
    """Check a stepped winding rope hanging in a mine shaft, cage at the bottom.

    lengths[i] and diameters[i] (m) belong to the i-th piece counted from the
    headframe down. payload is the cage plus its contents in kg, acceleration
    the upward one at start in m/s2. Splices weigh nothing here. Drum bending
    and dynamic bouncing are left out: they are covered by the factor.
    """
    if len(lengths) != len(diameters):
        raise ValueError("one diameter for each length, please")
    if min(lengths, default=0) <= 0 or min(diameters) <= 0:
        raise ValueError("lengths and diameters must be positive")
    pull = G + acceleration
    hanging = payload
    rope = stretch = 0.0
    worst = float("inf")
    for length, d in zip(reversed(lengths), reversed(diameters)):
        metal = FILL * pi * d ** 2 / 4
        piece = LAY * STEEL * metal * length
        stretch += (hanging + piece / 2) * pull * length / (E_ROPE * metal)
        hanging += piece
        rope += piece
        worst = min(worst, SPIN * GRADE * metal / (hanging * pull))
    return Rope(rope, worst, stretch)
