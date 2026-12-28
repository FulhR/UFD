"""Helical compression spring of round wire, ends closed and ground."""
import math

SHEAR_MODULUS = 79300.0      # chrome-silicon steel [N/mm2]
DENSITY = 7.85e-3            # [g/mm3]


def compression_spring(wire, coil, turns, force):
    """Usual spring formulas (Wahl correction).

    wire   wire diameter [mm]
    coil   mean diameter of the coil [mm]
    turns  number of active turns (two more are dead); it may be fractional
    force  largest working force [N]

    Returns a dictionary:
      mass           [g]
      rate           [N/mm]
      stress         corrected shear stress at the working force [N/mm2]
      index          coil / wire
      outside        outside diameter [mm]
      solid_length   length with all the turns touching [mm]
      free_length    unloaded, with 15 % of the travel to spare at the working force [mm]
    """
    index = coil / wire
    if index <= 1.5:
        raise ValueError("the wire does not fit in the coil")
    if turns <= 0:
        raise ValueError("there must be some active turns")
    rate = SHEAR_MODULUS * wire ** 4 / (8 * coil ** 3 * turns)
    wahl = (4 * index - 1) / (4 * index - 4) + 0.615 / index
    solid = (turns + 2) * wire
    return {"mass": DENSITY * math.pi * wire ** 2 / 4 * math.pi * coil * (turns + 2),
            "rate": rate,
            "stress": wahl * 8 * force * coil / (math.pi * wire ** 3),
            "index": index,
            "outside": coil + wire,
            "solid_length": solid,
            "free_length": solid + 1.15 * force / rate}
