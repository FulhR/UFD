"""Hydraulics and cost of the welded steel gravity main from the spring to the town tank.

The ground levels are those of the survey.  Losses follow Darcy-Weisbach with the
Swamee-Jain friction factor; bends and valves are taken as 5 % of the friction.
"""
import numpy as np

# survey: distance from the spring chamber [m], ground level [m above sea]
_CHAINAGE = np.array([0.0, 400.0, 900.0, 1500.0, 2100.0, 2600.0, 3000.0])
_GROUND = np.array([312.0, 306.0, 300.0, 214.0, 221.0, 243.0, 240.0])
_WATER = 316.0          # level kept in the spring chamber [m above sea]

_G = 9.81
_RHO = 1000.0
_NU = 1.2e-6            # water at about 13 degC [m2/s]
_ROUGHNESS = 1.0e-4     # welded steel, some years old [m]
_STEEL = 7850.0         # [kg/m3]
_ALLOWABLE = 110e6      # hoop stress [Pa]


def _friction_factor(velocity, diameter):
    reynolds = velocity * diameter / _NU
    return 0.25 / np.log10(_ROUGHNESS / (3.7 * diameter) + 5.74 / reynolds ** 0.9) ** 2


def gravity_main(lengths, diameters, flow, points=121):
    """Pressure along the main and its cost.

    lengths    length of each stretch, from the spring downwards [m]
    diameters  inside diameter of each stretch [m]
    flow       water carried [m3/s]
    points     stations at which the pressure is looked at

    Returns a dictionary:
      cost           pipe, trench and laying [EUR]
      delivery_head  pressure left at the lower end [m of water]
      lowest_head    smallest pressure anywhere along the main [m of water]
      top_velocity   highest velocity [m/s]

    The wall is chosen for the static pressure (valve shut at the tank), plus 3 mm.
    """
    lengths = np.asarray(lengths, dtype=float)
    diameters = np.asarray(diameters, dtype=float)
    if lengths.size == 0 or lengths.size != diameters.size:
        raise ValueError("one diameter is needed for each stretch")
    if lengths.min() <= 0 or diameters.min() <= 0:
        raise ValueError("lengths and diameters must be positive")

    velocity = flow / (np.pi * diameters ** 2 / 4)
    slope = 1.05 * _friction_factor(velocity, diameters) * velocity ** 2 / (2 * _G * diameters)
    ends = np.concatenate(([0.0], np.cumsum(lengths)))
    lost = np.concatenate(([0.0], np.cumsum(slope * lengths)))

    x = np.linspace(0.0, ends[-1], points)
    ground = np.interp(x, _CHAINAGE, _GROUND)
    head = _WATER - np.interp(x, ends, lost) - ground

    # cost, integrated with the midpoints of the stations
    middle = 0.5 * (x[1:] + x[:-1])
    which = np.minimum(np.searchsorted(ends, middle, side="right") - 1, lengths.size - 1)
    d = diameters[which]
    static = _WATER - np.interp(middle, _CHAINAGE, _GROUND)
    wall = 0.003 + _RHO * _G * static * d / (2 * _ALLOWABLE)
    steel = _STEEL * np.pi * (d + wall) * wall               # [kg/m]
    per_metre = 2.4 * steel + 45.0 + 160.0 * d               # steel + trench and laying
    cost = float(per_metre.mean() * ends[-1])

    return {"cost": cost,
            "delivery_head": float(head[-1]),
            "lowest_head": float(head.min()),
            "top_velocity": float(velocity.max())}
