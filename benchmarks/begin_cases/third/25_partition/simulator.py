import cmath
import math

RHO_C = 415.0     # characteristic impedance of air, Pa s/m
C = 343.0         # speed of sound, m/s


def transmission_loss(layers, frequency, damping=0.03):
    """Sound transmission loss of a multi-leaf partition, in dB.

    Plane wave at normal incidence, limp leaves, transfer matrices.

    layers      what the sound meets on its way, a list of dictionaries:
                  {"type": "leaf", "mass": 12.0}      board, mass in kg/m2
                  {"type": "cavity", "gap": 0.10}     air space, gap in m
                Two leaves in a row are boards screwed together.
    frequency   Hz
    damping     loss factor of the air spaces, 0.03 with some mineral wool
    """
    w = 2 * math.pi * frequency
    a, b, c, d = 1, 0, 0, 1
    for layer in layers:
        if layer["type"] == "leaf":
            z = 1j * w * layer["mass"]
            a, b, c, d = a, a * z + b, c, c * z + d
        elif layer["type"] == "cavity":
            kd = w / C * (1 - 0.5j * damping) * layer["gap"]
            cos, sin = cmath.cos(kd), 1j * cmath.sin(kd)
            a, b, c, d = (a * cos + b * sin / RHO_C, a * sin * RHO_C + b * cos,
                          c * cos + d * sin / RHO_C, c * sin * RHO_C + d * cos)
        else:
            raise ValueError("unknown layer " + str(layer["type"]))
    return 20 * math.log10(abs(a + b / RHO_C + c * RHO_C + d) / 2)
