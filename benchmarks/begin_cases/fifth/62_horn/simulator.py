"""
Horn for a compression driver, built up from short turned sections.

1-D (Webster) theory, no wall losses. Each section starts with the radius at which
the one before it ended; the first one starts at the driver throat. The mouth radiates
like a piston in a large baffle. Fine below the first cross mode, take the top octave
with a pinch of salt.
"""
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

_C = 343.0
_RHO = 1.204
_T = (np.arange(48) + 0.5) * np.pi / 48


@dataclass
class Cone:
    """Straight-sided section."""
    length: float        # m
    end_radius: float    # m, at the end nearer the mouth


@dataclass
class Exponential:
    """Section whose radius grows (or shrinks) exponentially."""
    length: float        # m
    end_radius: float    # m, at the end nearer the mouth


class HornResult(NamedTuple):
    worst_transmission: float   # smallest fraction of the driver's power that gets out, 0..1
    mean_transmission: float    # average over the same frequencies
    length: float               # m, throat to mouth
    mouth_radius: float         # m


def _piston(ka):
    """Radiation impedance of a baffled piston over rho*c."""
    x = 2 * ka
    arg = np.outer(x, np.sin(_T))
    j1 = (np.sin(arg) * np.sin(_T)).mean(axis=1)
    j0 = np.cos(arg).mean(axis=1)
    # Struve H1, Aarts & Janssen approximation
    h1 = 2 / np.pi - j0 + (16 / np.pi - 5) * np.sin(x) / x + (12 - 36 / np.pi) * (1 - np.cos(x)) / x**2
    return 1 - 2 * j1 / x + 2j * h1 / x


def horn(sections, f_low, f_high, throat_radius=0.0127, points=60):
    """Work out how well a horn made of `sections` (throat first) couples a driver to the
    room between f_low and f_high (Hz). The driver is taken as a matched plane-wave source
    the size of the throat."""
    if not sections:
        raise ValueError("a horn needs at least one section")
    if not 0 < f_low < f_high:
        raise ValueError("bad frequency range")
    k = 2 * np.pi * np.geomspace(f_low, f_high, points) / _C

    starts = [throat_radius] + [s.end_radius for s in sections[:-1]]
    a = sections[-1].end_radius
    if min(starts) <= 0 or a <= 0 or min(s.length for s in sections) <= 0:
        raise ValueError("lengths and radii must be positive")

    # Travel from mouth to throat with psi = p * radius, which obeys psi'' = -q^2 psi.
    psi = np.ones(points, complex) * a
    dp = -1j * k / _piston(k * a)          # dp/dx for p = 1 at the mouth
    for a1, s in zip(reversed(starts), reversed(sections)):
        a2, L = s.end_radius, s.length
        if isinstance(s, Exponential):
            h = np.log(a2 / a1) / L
            slope1, slope2 = h * a1, h * a2
            q = np.sqrt(k**2 - h**2 + 0j)
        else:
            slope1 = slope2 = (a2 - a1) / L
            q = k + 0j
        p2 = psi / a2
        dpsi = dp * a2 + p2 * slope2
        sn = L * np.sinc(q * L / np.pi)    # sin(qL)/q
        cs = np.cos(q * L)
        psi, dpsi = psi * cs - dpsi * sn, psi * q**2 * sn + dpsi * cs
        dp = (dpsi - psi / a1 * slope1) / a1

    z = -1j * k * (psi / throat_radius) / dp       # throat impedance over rho*c
    t = 4 * z.real / np.abs(1 + z) ** 2
    return HornResult(float(t.min()), float(t.mean()), float(sum(s.length for s in sections)), float(a))
