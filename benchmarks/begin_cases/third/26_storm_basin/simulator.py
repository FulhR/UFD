"""Routing of two design storms through a detention basin with vertical walls."""
import math
from dataclasses import dataclass

G = 9.81


@dataclass
class Orifice:
    diameter: float   # m
    invert: float     # height of the bottom of the hole above the basin floor, m


@dataclass
class Weir:
    length: float     # m
    crest: float      # height of the sill above the basin floor, m


def _release(openings, level):
    total = 0.0
    for o in openings:
        if isinstance(o, Orifice):
            head = level - o.invert
            if head > 0:
                full = 0.61 * math.pi / 4 * o.diameter ** 2
                if head >= o.diameter:
                    total += full * math.sqrt(2 * G * (head - o.diameter / 2))
                else:
                    # partly full: falls off like a weir, joined at the crown
                    total += full * math.sqrt(G * o.diameter) * (head / o.diameter) ** 1.5
        else:
            head = level - o.crest
            if head > 0:
                total += 1.7 * o.length * head ** 1.5
    return total


def _route(openings, area, peak, rise, fall, steps):
    # explicit steps; the storm is a triangle, followed until it has passed
    dt = 1.5 * (rise + fall) / steps
    level = top = out_max = 0.0
    for i in range(steps):
        t = (i + 0.5) * dt
        if t < rise:
            inflow = peak * t / rise
        else:
            inflow = max(0.0, peak * (1 - (t - rise) / fall))
        out = _release(openings, level)
        if out > out_max:
            out_max = out
        level = max(0.0, level + dt * (inflow - out) / area)
        if level > top:
            top = level
    return top, out_max


def route_storms(openings, floor_area, small_peak=0.6, large_peak=2.5,
                 rise=3600.0, fall=6000.0, steps=250):
    """Send a frequent and a rare storm through the basin.

    openings is a list of Orifice and Weir objects cut in the outlet wall, in
    any order; floor_area is the plan area of the basin (m2). The inflow of
    each storm climbs to its peak (m3/s) in `rise` seconds and dies out in
    `fall` seconds. The basin is empty before each storm.

    Returns a dict:
        max_level      deepest water in the rare storm, m
        small_release  largest outflow in the frequent storm, m3/s
        large_release  largest outflow in the rare storm, m3/s
    """
    for o in openings:
        if min(vars(o).values()) < 0:
            raise ValueError("openings cannot be below the floor or negative")
    _, small = _route(openings, floor_area, small_peak, rise, fall, steps)
    level, large = _route(openings, floor_area, large_peak, rise, fall, steps)
    return {"max_level": level, "small_release": small, "large_release": large}
