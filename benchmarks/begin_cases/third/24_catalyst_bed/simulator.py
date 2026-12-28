"""Isothermal fixed bed with a first-order gas reaction A -> B."""
import math

# gas and catalyst, 520 K
VISCOSITY = 2.8e-5        # Pa s
DENSITY_IN = 3.4          # kg/m3 at the inlet
VOIDS = 0.40              # void fraction of the bed
K_PELLET = 3.3            # 1/s, per volume of pellet
DIFFUSIVITY = 6.0e-7      # m2/s, effective, inside the pellet
PELLET_DENSITY = 1200.0   # kg/m3


def _effectiveness(diameter):
    # sphere, Thiele modulus on the radius
    phi = diameter / 2 * math.sqrt(K_PELLET / DIFFUSIVITY)
    if phi < 1e-3:
        return 1.0
    return 3 / phi ** 2 * (phi / math.tanh(phi) - 1)


def run_bed(layers, velocity, inlet_pressure=5.0e5):
    """Follow the gas down a bed packed in layers.

    Args:
        layers: list of (depth, pellet) tuples from the top down, the depth of
            the layer in m and the diameter of its pellets in mm.
        velocity: superficial gas velocity at the inlet, m/s.
        inlet_pressure: absolute, Pa.

    Returns:
        dict: "conversion" (0 to 1), "pressure_drop" (kPa), "catalyst" (kg per
        m2 of bed).

    Raises:
        ValueError: if the pressure runs out before the bottom of the bed.
    """
    p = p0 = inlet_pressure
    exponent = 0.0
    catalyst = 0.0
    for depth, pellet in layers:
        if depth <= 0 or pellet <= 0:
            raise ValueError("depth and pellet diameter must be positive")
        d = pellet / 1000
        # Ergun gradient at inlet density; it grows as p0/p further down
        slope = (150 * VISCOSITY * (1 - VOIDS) ** 2 * velocity / (VOIDS ** 3 * d ** 2)
                 + 1.75 * DENSITY_IN * (1 - VOIDS) * velocity ** 2 / (VOIDS ** 3 * d))
        square = p ** 2 - 2 * p0 * slope * depth
        if square <= 0:
            raise ValueError("no pressure left")
        p_next = math.sqrt(square)
        # integral of p dz over the layer: the gas slows down where p is high
        pressure_depth = (p ** 3 - p_next ** 3) / (3 * p0 * slope)
        rate = K_PELLET * (1 - VOIDS) * _effectiveness(d)
        exponent += rate * pressure_depth / (velocity * p0)
        catalyst += PELLET_DENSITY * (1 - VOIDS) * depth
        p = p_next
    return {"conversion": 1 - math.exp(-exponent),
            "pressure_drop": (p0 - p) / 1000,
            "catalyst": catalyst}
