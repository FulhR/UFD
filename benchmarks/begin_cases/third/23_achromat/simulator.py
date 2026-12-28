# Thin lenses cemented or stacked in contact: focal length, colour and weight.
import math
from collections import namedtuple

LensGroup = namedtuple("LensGroup", "focal_length colour_shift mass thickness")

# glass: index at the d line, Abbe number, density in g/cm3
_GLASS = {
    "crown": (1.5168, 64.17, 2.51),    # N-BK7
    "flint": (1.6477, 33.85, 3.86),    # SF2
}


def lens_group(elements, diameter, min_thickness=2.0):
    """First-order properties of a group of thin lenses in contact.

    Parameters
    ----------
    elements : list of tuple
        One ``(glass, power)`` per lens. ``glass`` is ``"crown"`` or
        ``"flint"``, ``power`` is in dioptres, negative for a diverging lens.
    diameter : float
        Diameter of the lenses [mm].
    min_thickness : float
        Thinnest place of any lens [mm]: the edge of a converging one, the
        centre of a diverging one.

    Returns
    -------
    LensGroup
        focal_length [mm] in d light, colour_shift [mm] (distance between the
        red C focus and the blue F focus, always positive), mass [g] of the
        glass, thickness [mm] added up over the thickest place of each lens.
    """
    if not elements:
        raise ValueError("no lenses")
    radius = diameter / 2
    power = spread = mass = thickness = 0.0
    for glass, p in elements:
        index, abbe, density = _GLASS[glass]
        power += p
        spread += p / abbe                       # F power minus C power
        sag = abs(p) / 1000 / (index - 1) * radius ** 2 / 2
        volume = math.pi * radius ** 2 * (min_thickness + sag / 2)   # mm3
        mass += density * volume / 1000
        thickness += min_thickness + sag
    if power == 0:
        raise ValueError("the group has no power")
    # C and F powers taken as symmetric about the d power
    blue, red = power + spread / 2, power - spread / 2
    if blue * red <= 0:
        raise ValueError("the group does not focus all colours")
    return LensGroup(1000 / power, abs(1000 / red - 1000 / blue), mass, thickness)
