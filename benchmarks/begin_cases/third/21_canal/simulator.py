"""Uniform flow in an unlined trapezoidal canal (Manning, SI units)."""
import math


def canal_flow(bottom_width, depth, side_slope, bed_slope, roughness=0.025):
    """Normal flow in a trapezoidal section.

    The section is `bottom_width` metres across at the bed, the water stands
    `depth` metres deep and the banks lean back `side_slope` metres
    horizontally for each metre of rise (0 is a vertical wall).
    `bed_slope` is the fall of the canal in metres per metre and `roughness`
    is Manning's n, 0.025 for clean earth.

    Returns a dictionary with the discharge in m3/s, the mean velocity in
    m/s, the area of the water section in m2, the wetted perimeter in m and
    the Froude number.
    """
    if bottom_width < 0 or depth <= 0 or side_slope < 0:
        raise ValueError("not a canal section")
    area = (bottom_width + side_slope * depth) * depth
    perimeter = bottom_width + 2 * depth * math.sqrt(1 + side_slope ** 2)
    velocity = (area / perimeter) ** (2 / 3) * math.sqrt(bed_slope) / roughness
    surface = bottom_width + 2 * side_slope * depth
    return {
        "discharge": velocity * area,
        "velocity": velocity,
        "area": area,
        "perimeter": perimeter,
        "froude": velocity / math.sqrt(9.81 * area / surface),
    }
