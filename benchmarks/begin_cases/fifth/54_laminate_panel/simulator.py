"""Buckling of a laminated panel, CLT. N and mm everywhere (so MPa)."""
from collections import namedtuple
from math import cos, pi, radians, sin

Panel = namedtuple("Panel", "buckling_load axial_modulus shear_modulus thickness")


def panel_buckling(layup, length, width, E1=135e3, E2=9.5e3, G12=5.0e3, nu12=0.3):
    # layup = [(angle, thickness), ...] from the outside skin to the mid-plane.
    # It is mirrored about the mid-plane, so give HALF the laminate only.
    # An angle of 30 means a woven-in +30/-30 pair sharing that thickness, hence
    # no 16/26 terms anywhere. 0 deg = along the length = direction of the load.
    # All four edges simply supported.
    #
    # buckling_load is N per mm of width, the moduli are laminate averages.
    if not layup or any(t <= 0 for _, t in layup):
        raise ValueError("bad layup")
    q = 1 - nu12 * nu12 * E2 / E1
    Q11, Q22, Q12, Q66 = E1 / q, E2 / q, nu12 * E2 / q, G12

    A = [0.0] * 4      # 11 22 12 66
    D = [0.0] * 4
    z = half = sum(t for _, t in layup)
    for angle, t in layup:
        c, s = cos(radians(angle)), sin(radians(angle))
        c2, s2 = c * c, s * s
        Q = (Q11 * c2 * c2 + 2 * (Q12 + 2 * Q66) * c2 * s2 + Q22 * s2 * s2,
             Q11 * s2 * s2 + 2 * (Q12 + 2 * Q66) * c2 * s2 + Q22 * c2 * c2,
             (Q11 + Q22 - 4 * Q66) * c2 * s2 + Q12 * (c2 * c2 + s2 * s2),
             (Q11 + Q22 - 2 * Q12 - 2 * Q66) * c2 * s2 + Q66 * (c2 * c2 + s2 * s2))
        below = z - t
        for i in range(4):
            A[i] += 2 * Q[i] * t
            D[i] += 2 / 3 * Q[i] * (z ** 3 - below ** 3)
        z = below

    # m half waves along the length, one across
    N = min((pi / width) ** 2 * (D[0] * (m * width / length) ** 2
                                 + 2 * (D[2] + 2 * D[3])
                                 + D[1] * (length / (m * width)) ** 2)
            for m in range(1, 41))
    h = 2 * half
    return Panel(N, (A[0] - A[2] ** 2 / A[1]) / h, A[3] / h, h)
