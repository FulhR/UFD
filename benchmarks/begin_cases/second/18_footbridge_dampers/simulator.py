"""Response of one bending mode of a footbridge with tuned mass dampers at midspan."""
import numpy as np


def footbridge(dampers, modal_mass, natural_frequency, structural_damping=0.005, points=400):
    """Steady response to a harmonic force on the mode.

    dampers             list of (mass, frequency, damping_ratio): kg, Hz of the damper on a fixed
                        support, and fraction of critical
    modal_mass          of the bridge mode, kg
    natural_frequency   of the bare bridge, Hz
    structural_damping  of the bare bridge, fraction of critical
    points              frequencies tried, from 0.6 to 1.5 times the natural one

    Returns a dict:
      peak_amplification  largest bridge deflection over the static one
      worst_travel        largest damper travel relative to the bridge over the static deflection
    """
    w0 = 2 * np.pi * natural_frequency
    w = w0 * np.linspace(0.6, 1.5, points)
    stiffness = modal_mass * w0 ** 2
    dynamic = stiffness - modal_mass * w ** 2 + 2j * structural_damping * modal_mass * w0 * w
    travels = []
    for mass, frequency, ratio in dampers:
        if mass <= 0 or frequency <= 0 or ratio < 0:
            raise ValueError("damper with impossible values")
        wd = 2 * np.pi * frequency
        link = wd ** 2 + 2j * ratio * wd * w
        relative = w ** 2 / (link - w ** 2)             # travel over bridge deflection
        dynamic = dynamic - mass * w ** 2 * (1 + relative)
        travels.append(np.abs(relative))
    bridge = stiffness / np.abs(dynamic)
    return {"peak_amplification": float(bridge.max()),
            "worst_travel": float(max((t * bridge).max() for t in travels)) if travels else 0.0}
