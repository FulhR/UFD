"""Second program for benchmarks/levitation.py. It shares no code with it: fields from magpylib, and the energy of the whole
body, moved and tilted in three dimensions, differentiated numerically.

Needs magpylib 5.
"""
from __future__ import annotations

import math

import magpylib
import numpy as np

MU0 = 4e-7 * math.pi


def _source(rings):
    parts = []
    for r1, r2, z1, z2, axial in rings:
        for r, s in ((r2, 1), (r1, -1)):
            if r > 0:
                parts.append(magpylib.magnet.Cylinder(polarization=(0, 0, s * axial), dimension=(2e-3 * r, 1e-3 * (z2 - z1)),
                                                      position=(0, 0, 5e-4 * (z1 + z2))))
    return magpylib.Collection(*parts)


def _cylinder(radius, height, nr, na, nz):
    """Points and volumes of a solid cylinder, in metres."""
    x, w = np.polynomial.legendre.leggauss(nr)
    y, v = np.polynomial.legendre.leggauss(nz)
    r, wr = radius / 2 * (1 + x), w * radius / 2
    z, wz = height / 2 * y, v * height / 2
    f = 2 * math.pi * (np.arange(na) + 0.5) / na
    R, F, Z = np.meshgrid(r, f, z, indexing="ij")
    W = (wr * r)[:, None, None] * (2 * math.pi / na) * wz[None, None, :] * np.ones_like(F)
    return np.stack([R * np.cos(F), R * np.sin(F), Z], -1).reshape(-1, 3) * 1e-3, W.reshape(-1) * 1e-9


def _energy(floater, rings, volume, payload, br, moved=None, by=0.0):
    """Energy (J) as a function of the place and tilt of the body. One fixed magnet can be moved sideways."""
    a, t, zm, slim = floater
    r = (volume / (2 * math.pi * slim)) ** (1 / 3)
    source = _source(rings)
    if moved is not None:
        source = magpylib.Collection(*[_source([ring]).move((by * 1e-3 * (i == moved), 0, 0)) for i, ring in enumerate(rings)])
    disc, dv = _cylinder(a, t, 6, 12, 6)
    small, sv = _cylinder(r, 2 * r * slim, 6, 12, 6)
    small = small + [0, 0, zm * 1e-3]
    masses = [math.pi * a * a * t * 2.2e-6, math.pi * max(0, abs(zm) - t / 2) * 1.6e-6, volume * 7.5e-6, payload * 1e-3]
    com = (masses[1] * zm / 2 + masses[2] * zm) / sum(masses) * 1e-3
    centre = np.array([0, 0, com])
    blocks = []
    for r1, r2, z1, z2, *_ in rings:
        x, w = np.polynomial.legendre.leggauss(10)
        rr, zz = (r1 + r2) / 2 + (r2 - r1) / 2 * x, (z1 + z2) / 2 + (z2 - z1) / 2 * x
        f = 2 * math.pi * np.arange(16) / 16
        R, F, Z = np.meshgrid(rr, f, zz, indexing="ij")
        W = (w * rr * (r2 - r1) / 2)[:, None, None] * (w * (z2 - z1) / 2)[None, None, :] * (2 * math.pi / 16) * np.ones_like(F)
        blocks.append((np.stack([R * np.cos(F), R * np.sin(F), Z], -1).reshape(-1, 3) * 1e-3, W.reshape(-1) * 1e-9))
    blocks = np.concatenate([b[0] for b in blocks]), np.concatenate([b[1] for b in blocks])
    force = source.getB([[0, 0, zm * 1e-3 + h] for h in (1e-4, -1e-4)])[:, 2]
    sign = math.copysign(1, force[0] - force[1])

    def energy(x, z, tilt):
        c, s = math.cos(tilt), math.sin(tilt)
        turn = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        move = lambda p: (p - centre) @ turn.T + centre + [x, 0, z]
        axis = turn @ [0, 0, 1]
        b = source.getB(move(disc))
        along = b @ axis
        out = ((45e-5 * along ** 2 + 8.5e-5 * ((b ** 2).sum(1) - along ** 2)) * dv).sum() / (2 * MU0)
        out -= sign * br / MU0 * ((source.getB(move(small)) @ axis) * sv).sum()
        d = blocks[0] - move(np.array([[0, 0, zm * 1e-3]]))
        n = np.linalg.norm(d, axis=1)
        moment = br / MU0 * volume * 1e-9
        field2 = (1e-7 * moment) ** 2 * (3 * (d @ axis) ** 2 / n ** 2 + 1) / n ** 6
        return out - 0.05 / (2 * MU0) * (field2 * blocks[1]).sum()

    return energy


def shift(floater, rings, volume, moved, by, payload=1.0):
    """How far (mm) the body goes sideways when one fixed magnet is `by` mm off the axis. For small shifts."""
    energy = _energy(floater, rings, volume, payload, 1.45, moved, by)
    h, q = 3e-4, 5e-3
    e0 = energy(0, 0, 0)
    force = np.array([(energy(h, 0, 0) - energy(-h, 0, 0)) / (2 * h), (energy(0, 0, q) - energy(0, 0, -q)) / (2 * q)])
    mixed = (energy(h, 0, q) - energy(h, 0, -q) - energy(-h, 0, q) + energy(-h, 0, -q)) / (4 * h * q)
    stiff = np.array([[(energy(h, 0, 0) + energy(-h, 0, 0) - 2 * e0) / h ** 2, mixed], [mixed, (energy(0, 0, q) + energy(0, 0, -q) - 2 * e0) / q ** 2]])
    return float(-np.linalg.solve(stiff, force)[0] * 1e3)


def study(floater, rings, volume, payload, br=1.45):
    """Weight that the magnets hold (N) and stiffness in height and sideways with free tilt (N/m), for a given volume of the small magnet."""
    energy = _energy(floater, rings, volume, payload, br)
    h, q = 3e-4, 5e-3
    e0 = energy(0, 0, 0)
    up, down = energy(0, h, 0), energy(0, -h, 0)
    weight = -(up - down) / (2 * h)
    kz = (up + down - 2 * e0) / h ** 2
    kx = 2 * (energy(h, 0, 0) - e0) / h ** 2
    turn = 2 * (energy(0, 0, q) - e0) / q ** 2
    mixed = (energy(h, 0, q) - energy(h, 0, -q)) / (2 * h * q)
    return weight, kz, kx - mixed ** 2 / turn


def travel(floater, rings, volume, payload=1.0, step=0.25, most=15.0):
    """How far (mm) the body can be pushed up, down and sideways, with free tilt, and still be pulled back."""
    energy = _energy(floater, rings, volume, payload, 1.45)
    h = 1e-4
    weight = -(energy(0, h, 0) - energy(0, -h, 0)) / (2 * h)

    def tilted(x):  # the tilt that the body takes, by Newton's method
        t = 0.0
        for _ in range(8):
            a, b, c = energy(x, 0, t - 2e-3), energy(x, 0, t), energy(x, 0, t + 2e-3)
            bend = (a + c - 2 * b) / 4e-6
            if bend <= 0:
                return None
            t -= max(-0.1, min(0.1, (c - a) / 4e-3 / bend))
        return t
    out = []
    for way in ("up", "down", "side"):
        d = step
        while d <= most:
            if way == "side":
                t = tilted(d * 1e-3)
                back = t is not None and energy(d * 1e-3 + h, 0, t) > energy(d * 1e-3 - h, 0, t)
            else:
                s = 1 if way == "up" else -1
                push = -(energy(0, s * d * 1e-3 + h, 0) - energy(0, s * d * 1e-3 - h, 0)) / (2 * h) - weight
                back = push * s < 0
            if not back:
                break
            d += step
        out.append(d - step)
    return out
