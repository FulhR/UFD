"""Beam pattern of a line of microphones (delay-free, looking broadside)."""
from collections import namedtuple

import numpy as np

Pattern = namedtuple("Pattern", "beamwidth sidelobe noise_gain")

CAPSULE = 0.012  # m, housing diameter


def line_array(positions, weights, frequency, c=343.0, n_angles=721):
    """
    Far-field pattern of omnidirectional microphones on a straight line whose
    signals are weighted and added.

    Parameters
    ----------
    positions : sequence of float
        Where each microphone sits along the line [m].
    weights : sequence of float
        Gain given to each microphone (same length as positions).
    frequency : float
        Frequency of the plane wave [Hz].
    c : float
        Speed of sound [m/s].
    n_angles : int
        Directions evaluated between broadside and the axis of the line.

    Returns
    -------
    Pattern
        beamwidth  : full width of the main beam at -3 dB [deg]
        sidelobe   : highest level beyond the first dip, relative to the main beam [dB]
                     (-100 if the pattern has no dip)
        noise_gain : improvement against uncorrelated self noise [dB]

    Raises
    ------
    ValueError
        If the lists do not match, all the gains cancel or two housings overlap.
    """
    x = np.asarray(positions, float)
    g = np.asarray(weights, float)
    if x.size == 0 or x.shape != g.shape:
        raise ValueError("positions and weights must have the same, non-zero length")
    if x.size > 1 and np.min(np.diff(np.sort(x))) < CAPSULE:
        raise ValueError("microphone housings overlap")
    if abs(g.sum()) < 1e-9:
        raise ValueError("gains add up to nothing")

    theta = np.linspace(0.0, np.pi / 2, n_angles)
    phase = 2 * np.pi * frequency / c * np.outer(np.sin(theta), x)
    # real gains: |response| is the same on both sides of broadside
    level = np.hypot(np.cos(phase) @ g, np.sin(phase) @ g) / abs(g.sum())

    below = np.nonzero(level < np.sqrt(0.5))[0]
    if below.size:
        i = below[0]
        f = (level[i - 1] - np.sqrt(0.5)) / (level[i - 1] - level[i])
        half = theta[i - 1] + f * (theta[i] - theta[i - 1])
    else:
        half = np.pi / 2

    rising = np.nonzero(np.diff(level) > 0)[0]
    side = level[rising[0]:].max() if rising.size else 0.0

    return Pattern(
        beamwidth=float(np.degrees(2 * half)),
        sidelobe=float(20 * np.log10(max(side, 1e-5))),
        noise_gain=float(10 * np.log10(g.sum() ** 2 / (g @ g))),
    )
