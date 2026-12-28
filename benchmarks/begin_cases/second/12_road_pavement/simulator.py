"""Flexible road pavement by the Odemark-Boussinesq method."""
import math

# modulus Pa, vertical stress that the top of the layer can carry under repeated load Pa, price per m3 in place
_MATERIALS = {
    "asphalt": (3.0e9, 1.5e6, 165.0),
    "crushed_stone": (3.5e8, 3.0e5, 48.0),
    "gravel": (1.3e8, 1.1e5, 23.0),
}
_POISSON = 0.35
_ODEMARK = 0.9


def _under_wheel(depth, radius, pressure, modulus):
    """Vertical stress and strain on the axis of a uniform circular load on a half-space."""
    c = depth / math.hypot(radius, depth)
    vertical = pressure * (1 - c ** 3)
    radial = pressure / 2 * (1 + 2 * _POISSON - 2 * (1 + _POISSON) * c + c ** 3)
    return vertical, (vertical - 2 * _POISSON * radial) / modulus


def pavement(layers, wheel_load, subgrade_modulus, tyre_pressure=7.0e5):
    """Cost and strength of a layered pavement under one wheel.

    layers            list of (material, thickness) from the surface down, thickness in m;
                      material is "asphalt", "crushed_stone" or "gravel"
    wheel_load        load on one wheel, N
    subgrade_modulus  stiffness of the natural ground, Pa
    tyre_pressure     contact pressure, Pa

    The layers above each interface are replaced by an equivalent depth of the material
    below it (Odemark, factor 0.9) and the stress there comes from Boussinesq.

    Returns a dict:
      cost          materials in place, per m2
      stress_ratio  worst vertical stress on top of a layer over what that layer can carry
      rutting_life  load passes until the ground ruts, N = (0.028 / strain)^4 (Shell)
    """
    if not layers:
        raise ValueError("no layers")
    radius = math.sqrt(wheel_load / (math.pi * tyre_pressure))
    cost, stiff_depth, worst = 0.0, 0.0, 0.0     # stiff_depth: sum of h E^(1/3)
    for material, thickness in layers:
        if material not in _MATERIALS:
            raise ValueError(f"unknown material {material}")
        if thickness <= 0:
            raise ValueError("thickness must be positive")
        modulus, strength, price = _MATERIALS[material]
        stress, _ = _under_wheel(_ODEMARK * stiff_depth / modulus ** (1 / 3), radius, tyre_pressure, modulus)
        worst = max(worst, stress / strength)
        stiff_depth += thickness * modulus ** (1 / 3)
        cost += price * thickness
    depth = _ODEMARK * stiff_depth / subgrade_modulus ** (1 / 3)
    _, strain = _under_wheel(depth, radius, tyre_pressure, subgrade_modulus)
    return {"cost": cost, "stress_ratio": worst, "rutting_life": (0.028 / strain) ** 4}
