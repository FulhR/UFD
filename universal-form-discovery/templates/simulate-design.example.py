"""Rings of current that make a field. The simulator of Arjé does the physics, and the search of Arjé can use it:

python tools/ufd_begin.py templates/simulate-design.example.py --about templates/simulate-design.example.txt --out begun
"""
import ufd_simulate


def coil(places, radii, currents):
    """Rings around the same axis.

    places     of each ring along the axis [m]
    radii      of each ring [m]
    currents   of each ring [A]

    Returns the weakest field along 8 cm of the axis [T] and the amperes of all the rings [A].
    """
    if not places or min(radii) <= 0:
        raise ValueError("a ring needs a radius")
    rings = {f"ring{i}": {"kind": "loop", "at": [0, 0, z], "radius": r, "current": a} for i, (z, r, a) in enumerate(zip(places, radii, currents))}
    points = {f"p{i}": [0, 0, 0.02 * i - 0.04] for i in range(5)}
    # `value` refuses what the model cannot calculate, so the search never feeds on it.
    return {"field": min(ufd_simulate.value("magnets", {"parts": rings, "field_at": points}, p + "_bz") for p in points),  # [T]
            "amperes": sum(map(abs, currents))}  # [A]
