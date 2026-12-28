from dataclasses import dataclass
from math import pi

import numpy as np

MU0 = 4e-7 * pi


@dataclass(frozen=True)
class Coil:
    """Short circular winding, treated as a single loop carrying all its turns."""
    radius: float     #: mean radius [m]
    position: float   #: along the common axis, 0 is the middle of the sample [m]
    turns: float      #: may be fractional while sizing [-]


def coil_set(coils: list[Coil], current: float, half_zone: float = 0.01,
             points: int = 21) -> dict:
    """Axial field of coaxial coils wired in series.

    current    in every turn [A]
    half_zone  the field is examined from -half_zone to +half_zone [m]
    points     number of places examined on the axis

    Gives
      field        at the middle of the sample [mT]
      ripple       largest departure from the middle value in the zone [%]
      wire         length of wire [m]
    """
    if not coils:
        raise ValueError("no coils")
    z = np.linspace(-half_zone, half_zone, points)
    r = np.array([c.radius for c in coils])
    x = np.array([c.position for c in coils])
    n = np.array([c.turns for c in coils])
    if (r <= 0).any() or (n <= 0).any():
        raise ValueError("radius and turns must be positive")

    def along(at):
        distance = at[:, None] - x[None, :]
        return MU0 * current / 2 * (n * r**2 / (r**2 + distance**2) ** 1.5).sum(axis=1)

    centre = along(np.zeros(1))[0]
    ripple = np.abs(along(z) / centre - 1).max()
    return {"field": float(centre * 1e3), "ripple": float(ripple * 100),
            "wire": float((2 * pi * r * n).sum())}
