"""Buckling of a round strut turned in steps, pinned at both ends."""
import math


def _end_angle(load, lengths, stiffnesses):
    """Phase of the deflected shape at the far pin; it is pi at the first buckling load.

    In each step y'' = -k^2 y, so y = r sin(a), y' = k r cos(a) and the angle a grows by k L.
    At a shoulder y and y' are continuous, which changes tan(a) by the ratio of the k's.
    """
    angle, before = 0.0, None
    for length, stiffness in zip(lengths, stiffnesses):
        k = math.sqrt(load / stiffness)
        if before is not None:
            turns = math.floor(angle / math.pi + 0.5)
            rest = angle - turns * math.pi
            angle = turns * math.pi + math.atan2(k * math.sin(rest), before * math.cos(rest))
        angle += k * length
        before = k
    return angle


def strut(lengths, diameters, modulus=210e9):
    """First Euler buckling load of a solid stepped strut.

    lengths    length of each step from one pin to the other, m
    diameters  diameter of each step, m
    modulus    Young's modulus, Pa (steel unless you say otherwise)

    Returns a dict with
      buckling_load  N, elastic, no imperfections
      volume         material in the strut, m3
      squash_stress  buckling load over the smallest section, Pa
    """
    if len(lengths) != len(diameters) or not lengths:
        raise ValueError("one length and one diameter for each step")
    if min(lengths) <= 0 or min(diameters) <= 0:
        raise ValueError("lengths and diameters must be positive")
    stiffnesses = [modulus * math.pi * d ** 4 / 64 for d in diameters]
    euler = (math.pi / sum(lengths)) ** 2
    low, high = 0.999 * euler * min(stiffnesses), 1.001 * euler * max(stiffnesses)
    for _ in range(45):
        middle = 0.5 * (low + high)
        if _end_angle(middle, lengths, stiffnesses) < math.pi:
            low = middle
        else:
            high = middle
    load = 0.5 * (low + high)
    areas = [math.pi * d * d / 4 for d in diameters]
    return {"buckling_load": load,
            "volume": sum(a * l for a, l in zip(areas, lengths)),
            "squash_stress": load / min(areas)}
