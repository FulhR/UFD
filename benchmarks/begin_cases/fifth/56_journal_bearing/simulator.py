from math import pi, sqrt


def journal_bearing(diameter: float, length: float, clearance: float, load: float,
                    rpm: float, viscosity: float = 0.018) -> dict:
    """Plain journal bearing, full 360 degrees, short-bearing (Ocvirk) solution.

    Args:
        diameter: of the shaft, mm.
        length: axial length of the bush, mm.
        clearance: radial clearance, micrometres.
        load: steady radial load, N.
        rpm: speed of the shaft, rev/min.
        viscosity: of the oil at its working temperature, Pa s.

    Returns:
        film: thinnest oil film, micrometres.
        friction_power: W.
        temperature_rise: of the oil that leaves at the sides, K.
        specific_load: load over projected area, MPa.
        eccentricity: ratio, 0 centred, 1 touching.

    Raises:
        ValueError: if the bush is longer than the diameter, where the short
            solution is no good any more, or if a size is not positive.
    """
    if min(diameter, length, clearance, load, rpm) <= 0:
        raise ValueError("everything has to be positive")
    if length > diameter:
        raise ValueError("length/diameter above 1: short-bearing theory does not hold")
    r, l, c = diameter / 2000, length / 1000, clearance * 1e-6
    u = 2 * pi * rpm / 60 * r

    # load capacity grows steadily with the eccentricity, so bisect
    target = load * 4 * c ** 2 / (viscosity * u * l ** 3)
    lo, hi = 0.0, 1.0
    for _ in range(50):
        e = (lo + hi) / 2
        if e * sqrt(16 * e * e + pi ** 2 * (1 - e * e)) < target * (1 - e * e) ** 2:
            lo = e
        else:
            hi = e
    e = lo

    drag = 2 * pi * r * l * viscosity * u / (c * sqrt(1 - e * e))
    power = drag * u
    side_flow = u * l * c * e
    return {
        "film": c * (1 - e) * 1e6,
        "friction_power": power,
        "temperature_rise": power / (870.0 * 1950.0 * side_flow),
        "specific_load": load / (diameter * length),
        "eccentricity": e,
    }
