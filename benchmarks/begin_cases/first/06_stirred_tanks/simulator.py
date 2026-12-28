"""Reversible exothermic isomerisation A <-> B in a train of stirred tanks."""
import math

R = 8.314


def conversion(volumes, temperatures, flow):
    """Fraction of A converted at the outlet of the last tank (feed is pure A).

    volumes       working volume of each tank, first to last [m3]
    temperatures  of each tank, held by its jacket [K]
    flow          volumetric feed [m3/h]

    First order both ways; every tank is perfectly mixed and at steady state.
    """
    if len(volumes) != len(temperatures):
        raise ValueError("give one temperature for each volume")
    x = 0.0
    for volume, temperature in zip(volumes, temperatures):
        if volume <= 0 or temperature <= 0:
            raise ValueError("volumes and absolute temperatures must be positive")
        forward, backward = _rates(temperature)
        tau = volume / flow
        # balance on B:  x - x_in = tau * (forward * (1 - x) - backward * x)
        x = (x + tau * forward) / (1 + tau * (forward + backward))
    return x


def _rates(temperature):
    """Forward and backward constants [1/h].  E = 62 kJ/mol, dH = -58 kJ/mol, K = 60 at 350 K."""
    forward = 4.0 * math.exp(-62000 / R * (1 / temperature - 1 / 350))
    equilibrium = 60.0 * math.exp(58000 / R * (1 / temperature - 1 / 350))
    return forward, forward / equilibrium
