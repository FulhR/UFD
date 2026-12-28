"""Voltage drop in the two-wire feeder of a string of LED lamps spread evenly along it."""
from dataclasses import dataclass

COPPER_RESISTIVITY = 1.80e-8      # at about 30 degC [ohm m]
COPPER_DENSITY = 8940.0           # [kg/m3]


@dataclass
class Run:
    """A run of cable of one size."""
    length: float        # along the street [m]
    section: float       # copper of each of the two conductors [mm2]


def feeder(runs, amps_per_metre):
    """Follow the feeder from the supply cabinet to the last lamp.

    runs            list of Run, starting at the cabinet
    amps_per_metre  current taken by the lamps (constant-current drivers) [A/m]

    The current falls evenly from the cabinet, where it is that of all the lamps, to zero
    at the far end.  Returns a dictionary with
        voltage_drop  between the cabinet and the last lamp, both conductors [V]
        copper        mass of both conductors [kg]
        heat          power lost in the cable [W]
    """
    remaining = sum(run.length for run in runs)
    drop = mass = heat = 0.0
    for run in runs:
        if run.length <= 0 or run.section <= 0:
            raise ValueError("length and section must be positive")
        area = run.section * 1e-6
        start, end = remaining, remaining - run.length
        per_metre = 2 * COPPER_RESISTIVITY / area                     # out and back [ohm/m]
        drop += per_metre * amps_per_metre * (start ** 2 - end ** 2) / 2
        heat += per_metre * amps_per_metre ** 2 * (start ** 3 - end ** 3) / 3
        mass += 2 * COPPER_DENSITY * area * run.length
        remaining = end
    return {"voltage_drop": drop, "copper": mass, "heat": heat}
