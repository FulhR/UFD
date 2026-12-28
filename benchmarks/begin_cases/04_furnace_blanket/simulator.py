"""Steady heat flow through a lining of ceramic-fibre blankets, for one square metre of wall."""

_SIGMA = 5.67e-8
_EXTINCTION = 45.0       # specific extinction of the fibre [m2/kg]
_KELVIN = 273.15


def lining(layers, furnace_temperature, room_temperature=25.0, film=11.0):
    """Heat loss, outside temperature and mass of a lining.

    layers               list of (thickness [m], density [kg/m3]), hot side first
    furnace_temperature  of the inner face [degC]
    room_temperature     [degC]
    film                 convection + radiation outside [W/m2 K]

    The conductivity of a blanket is that of the still air, plus the fibres (which grows
    with the density), plus radiation (which falls with the density and grows with T^3).
    The mean over the temperatures of each layer is exact.
    """
    if not layers:
        raise ValueError("the lining needs at least one layer")
    if any(t <= 0 or d <= 0 for t, d in layers):
        raise ValueError("thickness and density must be positive")

    hot = furnace_temperature + _KELVIN
    room = room_temperature + _KELVIN

    # interface temperatures by successive substitution, from a straight line
    n = len(layers)
    faces = [hot + (room - hot) * i / (n + 1) for i in range(n + 1)]
    flux = 0.0
    for _ in range(200):
        resistances = [t / _mean_conductivity(a, b, d)
                       for (t, d), a, b in zip(layers, faces, faces[1:])]
        new = (hot - room) / (sum(resistances) + 1 / film)
        faces = [hot]
        for r in resistances:
            faces.append(faces[-1] - new * r)
        if abs(new - flux) < 1e-9 * new:
            break
        flux = new

    return {"heat_loss": new,                                    # [W/m2]
            "outside_temperature": faces[-1] - _KELVIN,          # [degC]
            "mass": sum(t * d for t, d in layers)}               # [kg/m2]


def _mean_conductivity(t1, t2, density):
    """Mean between two temperatures [K] of 0.026 (T/300)^0.8 + 1e-4 rho + 16 s T^3 / (3 e rho)."""
    if abs(t1 - t2) < 1e-6:
        t1 = t2 + 1e-6
    air = 0.026 * 300 / 1.8 * ((t1 / 300) ** 1.8 - (t2 / 300) ** 1.8) / (t1 - t2)
    cubes = (t1 + t2) * (t1 * t1 + t2 * t2) / 4
    return air + 1e-4 * density + 16 * _SIGMA * cubes / (3 * _EXTINCTION * density)
