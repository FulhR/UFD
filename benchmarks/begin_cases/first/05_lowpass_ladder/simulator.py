"""Insertion loss of an LC ladder between equal resistances (ideal components)."""
from collections import namedtuple

import numpy as np

Losses = namedtuple("Losses", ["passband_loss", "stopband_loss"])


def ladder_losses(elements, passband_edge, stopband_edge, resistance=50.0, points=60):
    """Worst insertion loss in the pass band and least one in the stop band, in dB.

    elements: list of (kind, value) from the source to the load, where kind is
        "L"  inductor in series with the line, value in nH
        "C"  capacitor from the line to ground, value in pF
    passband_edge, stopband_edge: in MHz.  The pass band starts at DC, the stop band is
        followed for a decade.
    points: frequencies in each band.
    """
    low = np.linspace(passband_edge / points, passband_edge, points)
    high = np.geomspace(stopband_edge, 10 * stopband_edge, points)
    loss = _insertion_loss(elements, np.concatenate((low, high)), resistance)
    return Losses(float(loss[:points].max()), float(loss[points:].min()))


def _insertion_loss(elements, megahertz, resistance):
    s = 2j * np.pi * megahertz * 1e6
    # from the load backwards: voltage and current for 1 V on the load
    v = np.ones_like(s)
    i = v / resistance
    for kind, value in reversed(elements):
        if value <= 0:
            raise ValueError("component values must be positive")
        if kind == "L":
            v = v + s * value * 1e-9 * i
        elif kind == "C":
            i = i + s * value * 1e-12 * v
        else:
            raise ValueError("kind must be 'L' or 'C'")
    return 20 * np.log10(np.abs(v + resistance * i) / 2)
