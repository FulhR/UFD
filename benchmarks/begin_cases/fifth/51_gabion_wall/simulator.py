"""Stability of a stacked gabion wall, per metre run.  Units: m, kN, kPa, degrees."""
import math

STONE = 17.0         # filled gabion, kN/m3 (rock at 26 with about 35 % voids)
MU_BASKET = 0.75     # basket on basket
MU_GROUND = 0.75     # bottom basket on a rough concrete strip


def gabion_wall(courses, friction_angle, surcharge=0.0, soil_weight=19.0):
    """Check a gravity wall made of gabion courses.

    courses: list of dicts, the TOP course first, e.g.
        [{"width": 1.0, "height": 1.0}, {"width": 1.5, "height": 1.0}]
    The back of the wall is one vertical plane against the fill and all the
    steps are on the front face.  Level backfill, drained, Rankine active
    pressure, no passive help in front of the toe.

    friction_angle of the fill in degrees, surcharge on top of it in kPa,
    soil_weight in kN/m3.

    Sliding and overturning are looked at under every course, not only at the
    bottom, and the worst is reported.

    Returns a dict:
        volume       m3 of gabion per metre of wall
        sliding      lowest factor of safety against sliding
        overturning  lowest factor of safety against overturning
        toe_pressure largest pressure under the bottom course, kPa
    """
    if not courses:
        raise ValueError("no courses")
    ka = math.tan(math.radians(45 - friction_angle / 2)) ** 2
    depth = weight = moment = volume = 0.0    # moment of the weight about the back face
    sliding = overturning = math.inf
    for i, c in enumerate(courses):
        w, h = c["width"], c["height"]
        if w <= 0 or h <= 0:
            raise ValueError("course %d has no size" % (i + 1))
        volume += w * h
        weight += STONE * w * h
        moment += STONE * w * h * w / 2
        depth += h
        push = ka * (soil_weight * depth ** 2 / 2 + surcharge * depth)
        tip = ka * (soil_weight * depth ** 3 / 6 + surcharge * depth ** 2 / 2)
        mu = MU_GROUND if i == len(courses) - 1 else MU_BASKET
        sliding = min(sliding, mu * weight / push)
        overturning = min(overturning, (weight * w - moment) / tip)

    # where the resultant meets the ground, measured from the toe
    x = (weight * w - moment - tip) / weight
    x = max(x, 0.001 * w)      # already toppled: just give a silly large pressure
    e = w / 2 - x
    if e > w / 6:
        toe = 2 * weight / (3 * x)
    else:
        toe = weight / w * (1 + 6 * e / w)
    return {"volume": volume, "sliding": sliding,
            "overturning": overturning, "toe_pressure": toe}
