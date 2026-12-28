from math import pi, sqrt


def trace_beam(elements, w0, wavelength=1.064e-3):
    """Follow a TEM00 beam through thin lenses and air gaps (complex q, paraxial).

    elements is the list of things the beam meets, in that order, as pairs:
        ("lens", P)   thin lens of power P in dioptres, P < 0 diverging
        ("gap", d)    d millimetres of air
    w0 is the 1/e^2 radius (mm) of the incoming beam, whose waist is at the first
    element. wavelength in mm.

    Returns {"radius": 1/e^2 radius after the last element (mm),
             "curvature": wavefront curvature there (1/m, > 0 means spreading),
             "widest": largest beam radius met at any element (mm),
             "length": total length of the set-up (mm)}
    """
    q_inv = complex(0.0, -wavelength / (pi * w0 ** 2))   # 1/q = 1/R - i lambda/(pi w^2)
    length = 0.0
    widest = w0
    for what, value in elements:
        if what == "lens":
            q_inv -= value * 1e-3                        # dioptre -> 1/mm
        elif what == "gap":
            if value < 0:
                raise ValueError("negative gap")
            q_inv = q_inv / (1 + value * q_inv)
            length += value
        else:
            raise ValueError("unknown element %r" % (what,))
        widest = max(widest, sqrt(-wavelength / (pi * q_inv.imag)))
    return {
        "radius": sqrt(-wavelength / (pi * q_inv.imag)),
        "curvature": q_inv.real * 1e3,
        "widest": widest,
        "length": length,
    }
