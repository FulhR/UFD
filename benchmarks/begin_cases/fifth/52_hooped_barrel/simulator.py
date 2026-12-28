import numpy as np


def hooped_barrel(thicknesses, interferences, inner_radius, outer_radius, pressure,
                  E=206e9, density=7850.0, expansion=11.7e-6, clearance=5e-5):
    """
    Elastic stresses in a steel barrel reinforced with shrunk-on hoops.

    The hoops are fitted one after the other, each over everything that is
    already there, and the bore is pressurised once they are all on.

    Parameters
    ----------
    thicknesses : sequence of float
        Radial thickness of each hoop, from the innermost outwards [m].
    interferences : sequence of float
        Radial interference with which each hoop goes on [m]. Same length.
    inner_radius, outer_radius : float
        Radii of the bare barrel [m].
    pressure : float
        Working pressure in the bore [Pa].
    E, density, expansion : float
        Young's modulus, density and thermal expansion, common to all parts.
    clearance : float
        Radial play wanted to slip a hot hoop on [m].

    Returns
    -------
    dict
        ``hoop_mass``     mass of the hoops per metre of barrel [kg/m]
        ``barrel_stress`` highest von Mises stress in the barrel [Pa]
        ``hoop_stress``   highest von Mises stress in any hoop [Pa]
        ``heating``       largest temperature rise needed to fit a hoop [K]

    Notes
    -----
    Lame thick cylinders with open ends (no axial stress). Stresses are taken
    after every shrink and again under pressure, whichever is worse. Since
    sigma_r = A - B/r^2 and sigma_t = A + B/r^2, the von Mises stress is
    sqrt(A^2 + 3 B^2/r^4) and peaks at the inner face of each layer.
    """
    t = np.asarray(thicknesses, dtype=float)
    d = np.asarray(interferences, dtype=float)
    if t.shape != d.shape or t.ndim != 1 or t.size == 0:
        raise ValueError("one thickness and one interference per hoop")
    if np.any(t <= 0) or np.any(d < 0) or not 0 < inner_radius < outer_radius:
        raise ValueError("impossible dimensions")

    a = inner_radius
    r = np.concatenate(([a, outer_radius], outer_radius + np.cumsum(t)))  # faces
    n = t.size + 1                     # layers, the barrel is layer 0
    A, B, worst = np.zeros(n), np.zeros(n), np.zeros(n)

    for k in range(1, n):
        b, c = r[k], r[k + 1]
        p = E * d[k - 1] / b / ((c**2 + b**2) / (c**2 - b**2)
                                + (b**2 + a**2) / (b**2 - a**2))
        squeeze = p * b**2 / (b**2 - a**2)
        A[:k] -= squeeze
        B[:k] -= squeeze * a**2
        stretch = p * b**2 / (c**2 - b**2)
        A[k] = stretch
        B[k] = stretch * c**2
        worst = np.maximum(worst, np.sqrt(A**2 + 3 * B**2 / r[:-1]**4))

    bore = pressure * a**2 / (r[-1]**2 - a**2)
    worst = np.maximum(worst, np.sqrt((A + bore)**2
                                      + 3 * (B + bore * r[-1]**2)**2 / r[:-1]**4))
    return {"hoop_mass": float(density * np.pi * (r[-1]**2 - outer_radius**2)),
            "barrel_stress": float(worst[0]),
            "hoop_stress": float(worst[1:].max()),
            "heating": float(np.max((d + clearance) / (expansion * r[1:-1])))}
