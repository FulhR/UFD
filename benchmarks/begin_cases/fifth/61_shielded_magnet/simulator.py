"""Resistive magnet with its own active shield (coaxial copper coils, no iron)."""
import math
from dataclasses import dataclass

_MU0 = 4e-7 * math.pi
_RHO_CU = 2.0e-8       # ohm m, copper at about 60 C
_DENSITY_CU = 8960.0   # kg/m3


@dataclass
class Coil:
    """One bundle of turns, treated as a thin loop at the middle of its cross-section."""
    radius: float         # m, mean radius
    position: float       # m, along the axis, 0 is the centre of the magnet
    ampere_turns: float   # A, negative = wound the other way


def _loop_field(a, d, rho, z):
    """(Brho, Bz) in T per ampere of a loop of radius a at height d (exact, AGM integrals)."""
    z = z - d
    if rho < 1e-9 * a:
        return 0.0, _MU0 * a * a / (2 * (a * a + z * z) ** 1.5)
    outer = (a + rho) ** 2 + z * z
    inner = (a - rho) ** 2 + z * z
    x, y, c = 1.0, math.sqrt(inner / outer), math.sqrt(4 * a * rho / outer)
    s, w = 0.5 * c * c, 1.0
    while abs(c) > 1e-10:
        x, y, c = (x + y) / 2, math.sqrt(x * y), (x - y) / 2
        s += w * c * c
        w *= 2
    K = math.pi / (2 * x)
    E = K * (1 - s)
    f = _MU0 / (2 * math.pi * math.sqrt(outer))
    bz = f * (K + (a * a - rho * rho - z * z) / inner * E)
    br = f * z / rho * (-K + (a * a + rho * rho + z * z) / inner * E)
    return br, bz


def shielded_magnet(coils, fence_distance, current_density=3.0):
    """Centre field, fringe field and running cost figures of a set of coaxial coils.

    coils            list of Coil, in any order
    fence_distance   m, radius of the sphere around the magnet on which the fringe
                     field is looked at (must lie outside every coil)
    current_density  A/mm2 in the copper, the same for every coil

    Returns a dict:
        centre_field  T, along the axis, at the centre
        fringe_field  T, largest magnitude found on the sphere
        power         W, dissipated in the copper
        copper        kg
    """
    if not coils:
        raise ValueError("no coils")
    for c in coils:
        if c.radius <= 0:
            raise ValueError("coil radius must be positive")
        if math.hypot(c.radius, c.position) >= 0.95 * fence_distance:
            raise ValueError("coil reaches the fence")

    centre = sum(c.ampere_turns * _loop_field(c.radius, c.position, 0.0, 0.0)[1] for c in coils)

    fringe = 0.0
    for k in range(13):                       # pole to pole in 15 degree steps
        t = math.pi * k / 12
        rho, z = fence_distance * math.sin(t), fence_distance * math.cos(t)
        br = bz = 0.0
        for c in coils:
            r1, z1 = _loop_field(c.radius, c.position, rho, z)
            br += c.ampere_turns * r1
            bz += c.ampere_turns * z1
        fringe = max(fringe, math.hypot(br, bz))

    j = current_density * 1e6
    amp_metres = sum(2 * math.pi * c.radius * abs(c.ampere_turns) for c in coils)
    return {"centre_field": centre, "fringe_field": fringe,
            "power": _RHO_CU * j * amp_metres, "copper": _DENSITY_CU * amp_metres / j}
