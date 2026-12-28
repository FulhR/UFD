"""Spinning steel disc made of concentric rings, plane stress.

Each ring has constant thickness, so inside it the usual solution holds:

    u(r)   = A r + B / r - (1 - nu^2) rho w^2 r^3 / (8 E)

and A, B follow from continuity of u and of the radial force t * s_r at each
step. The centre is solid (B = 0) and the rim is free. Fillet effects at the
steps are not included.
"""
import math

RHO = 7850.0      # kg/m3
E = 206e9         # Pa
NU = 0.3


def _stresses(a, b, r, w):
    c = RHO * w * w * r * r / 8
    k = E / (1 - NU ** 2)
    inv = b / (r * r) if b else 0.0
    radial = k * ((1 + NU) * a - (1 - NU) * inv) - (3 + NU) * c
    hoop = k * ((1 + NU) * a + (1 - NU) * inv) - (1 + 3 * NU) * c
    return radial, hoop


def flywheel(rings, rpm, points=12):
    """Stored energy, mass and peak stress of a stepped flywheel.

    rings  : [(width, thickness), ...] in metres, from the axis outwards;
             width is measured along the radius, thickness along the axis
    rpm    : running speed
    points : stations per ring where the stress is looked at

    Returns a dict: energy [J], mass [kg], peak_stress [Pa, von Mises].
    """
    if not rings:
        raise ValueError("no rings")
    if any(b <= 0 or t <= 0 for b, t in rings):
        raise ValueError("ring sizes must be positive")
    w = rpm * math.pi / 30
    k = E / (1 - NU ** 2)

    # (A, B) of every ring = homogeneous part * A0 + particular part
    coeffs = [((1.0, 0.0), (0.0, 0.0))]
    r = 0.0
    for (width, t), (_, t_next) in zip(rings, rings[1:]):
        r += width
        (ha, hb), (pa, pb) = coeffs[-1]
        new = []
        for a, b, body in ((ha, hb, 0.0), (pa, pb, 1.0)):
            load = (3 + NU) * RHO * w * w * r * r / 8 * body
            s = k * ((1 + NU) * a - (1 - NU) * b / r ** 2) - load
            s = (s * t / t_next + load) / k           # elastic part, next ring
            disp = a + b / r ** 2                     # u / r, body term cancels
            a2 = (s + (1 - NU) * disp) / 2
            new.append((a2, (disp - a2) * r ** 2))
        coeffs.append(tuple(new))
    r += rings[-1][0]
    (ha, hb), (pa, pb) = coeffs[-1]
    sh = k * ((1 + NU) * ha - (1 - NU) * hb / r ** 2)
    sp = k * ((1 + NU) * pa - (1 - NU) * pb / r ** 2) \
        - (3 + NU) * RHO * w * w * r * r / 8
    a0 = -sp / sh

    mass = inertia = peak = 0.0
    r0 = 0.0
    n = max(int(points), 2)
    for (width, t), ((ha, hb), (pa, pb)) in zip(rings, coeffs):
        r1 = r0 + width
        mass += RHO * math.pi * t * (r1 ** 2 - r0 ** 2)
        inertia += RHO * math.pi * t * (r1 ** 4 - r0 ** 4) / 2
        a, b = ha * a0 + pa, hb * a0 + pb
        for i in range(n):
            x = r0 + width * i / (n - 1)
            sr, sh = _stresses(a, b if x > 0 else 0.0, max(x, 1e-12), w)
            peak = max(peak, math.sqrt(sr * sr - sr * sh + sh * sh))
        r0 = r1
    return {"energy": inertia * w * w / 2, "mass": mass, "peak_stress": peak}
