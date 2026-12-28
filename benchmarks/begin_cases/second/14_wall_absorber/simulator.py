"""Sound absorption of layers of mineral wool and air in front of a hard wall."""
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

_RHO, _C = 1.21, 343.0          # air at 20 degC


@dataclass
class Wool:
    thickness: float            # m
    resistivity: float          # static air flow resistivity, Pa s/m2


@dataclass
class AirGap:
    thickness: float            # m


class Absorption(NamedTuple):
    mean_absorption: float      # average over the band, 0 to 1
    lowest_absorption: float    # worst frequency in the band


def absorber(layers, lowest=250.0, highest=2000.0, points=60):
    """Normal-incidence absorption, from the surface impedance.

    layers            Wool and AirGap objects, the first one faces the room and the last one touches the wall
    lowest, highest   band, Hz, sampled evenly in the logarithm of the frequency
    points            number of frequencies

    Wool follows the Miki equations, good for frequency / resistivity between 0.01 and 1.
    """
    f = np.geomspace(lowest, highest, points)
    k0, z0 = 2 * np.pi * f / _C, _RHO * _C
    admittance = np.zeros(points, complex)              # hard wall
    for layer in reversed(layers):
        if layer.thickness <= 0:
            raise ValueError("layers need a positive thickness")
        if isinstance(layer, Wool):
            x = f / layer.resistivity
            z = z0 * (1 + 0.070 * x ** -0.632 - 0.107j * x ** -0.632)
            k = k0 * (1 + 0.109 * x ** -0.618 - 0.160j * x ** -0.618)
        else:
            z, k = z0, k0 + 0j
        t = 1j * np.tan(k * layer.thickness)
        admittance = (t / z + admittance) / (1 + admittance * z * t)
    y = admittance * z0
    alpha = 1 - np.abs((1 - y) / (1 + y)) ** 2
    return Absorption(float(alpha.mean()), float(alpha.min()))
