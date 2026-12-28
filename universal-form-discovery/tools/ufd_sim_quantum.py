#!/usr/bin/env python3
"""Simulate the states of a particle held by any potential: one dimension, or the distance to a centre.

It solves the equation of Schrodinger with polynomials of degree 7 on pieces that follow the jumps of the potential.
Needs NumPy and SciPy.
"""
from __future__ import annotations

import math
from typing import Any

try:
    from . import ufd_sim_core as core
except ImportError:
    import ufd_sim_core as core

HBAR, ELECTRON, CHARGE = 1.054571817e-34, 9.1093837139e-31, 1.602176634e-19
KINETIC = HBAR ** 2 / (2 * ELECTRON) / CHARGE * 1e18  # hbar^2/2m for one electron, in eV nm^2.
COULOMB = 1.43996454784  # e^2/(4 pi epsilon0), in eV nm.
DEGREE = 7

ABOUT = {
    "title": "States of a particle held by any potential: wells, molecules, atoms with one electron, quantum dots",
    "input": {
        "potential": "formula of x in eV, with x in nm. coulomb = 1.43996 eV nm is known, so hydrogen is \"-coulomb/x\". Or a list of {from, to, potential} for a potential with jumps",
        "between": "[a, b], in nm: where to look. Wide enough for the states to fade before its ends",
        "states": "how many, from the lowest, default 1", "mass": "in electron masses, default 1", "constants": "optional: name -> number",
        "around_centre": "optional: angular momentum l = 0, 1, 2... Then x is the distance to the centre, and between begins at 0",
        "walls": "optional: true if the ends are real walls. Otherwise it checks that they do not matter",
        "plain_units": "optional: true for the equation -u'' + V u = E u, without units"},
    "values": "energy_K in eV, middle_K (mean place) and spread_K (its deviation) in nm",
    "assumes": ["One particle, or two seen from each other with their reduced mass. No effect of relativity, of spin or of other particles", "Nothing changes with time"],
    "needs": "NumPy and SciPy",
}


def _rule(np):
    """Points and weights of the pieces, and the slopes of their polynomials."""
    from numpy.polynomial import legendre
    ends = legendre.Legendre.basis(DEGREE).deriv().roots()
    nodes = np.concatenate([[-1.0], np.sort(ends.real), [1.0]])
    at, weight = legendre.leggauss(DEGREE + 3)
    inverse = np.linalg.inv(legendre.legvander(nodes, DEGREE))
    value = legendre.legvander(at, DEGREE) @ inverse
    slope = np.stack([legendre.legval(at, legendre.legder(np.eye(DEGREE + 1)[i])) for i in range(DEGREE + 1)], 1) @ inverse
    return nodes, at, weight, value, slope


def _states(np, pieces, kinetic, l, count, parts, steep):
    """The lowest states with `parts` elements in all."""
    from scipy import sparse
    from scipy.linalg import eigh
    from scipy.sparse.linalg import eigsh
    nodes, at, weight, value, slope = _rule(np)
    whole = pieces[-1][1] - pieces[0][0]
    edges, which = [pieces[0][0]], []
    for k, (a, b, _) in enumerate(pieces):
        n = max(2, math.ceil(parts * (b - a) / whole))
        t = np.linspace(0, 1, n + 1)[1:]
        if steep and k == 0:
            t = t ** 2  # Smaller pieces near the centre.
        edges += list(a + (b - a) * t)
        which += [k] * n
    size = len(which) * DEGREE + 1
    H, W, X, XX = (np.zeros((len(which), DEGREE + 1, DEGREE + 1)) for _ in range(4))
    for e, k in enumerate(which):
        a, b = edges[e], edges[e + 1]
        x, w = a + (b - a) * (1 + at) / 2, weight * (b - a) / 2
        try:
            v = np.array([core.number(pieces[k][2](float(q)), "potential") for q in x])
        except ArithmeticError as error:
            raise core.Refused(f"the potential has no value between {a:g} and {b:g}") from error
        if l:
            v = v + kinetic * l * (l + 1) / x ** 2
        d = slope * 2 / (b - a)
        H[e] = kinetic * (d.T * w) @ d + (value.T * (w * v)) @ value
        W[e], X[e], XX[e] = (value.T * w) @ value, (value.T * (w * x)) @ value, (value.T * (w * x * x)) @ value
    ids = np.arange(len(which))[:, None] * DEGREE + np.arange(DEGREE + 1)
    i, j = np.repeat(ids, DEGREE + 1, 1).ravel(), np.tile(ids, DEGREE + 1).ravel()
    make = lambda m: sparse.csc_matrix((m.ravel(), (i, j)), shape=(size, size))[1:-1][:, 1:-1]  # noqa: E731
    H, W, X, XX = map(make, (H, W, X, XX))
    if size < 900:
        e, u = eigh(H.toarray(), W.toarray(), subset_by_index=[0, count - 1])
    else:
        scale = 1 / np.sqrt(W.diagonal())
        low = float((H.diagonal() * scale ** 2).min())
        e, u = eigsh(H, count, W, sigma=min(low, min(float(p[2](float(q))) for p in pieces for q in np.linspace(p[0], p[1], 400)[1:-1])) - 1e-3 * abs(low) - 1e-9, v0=np.ones(size - 2))
        order = np.argsort(e)
        e, u = e[order], u[:, order]
    out = []
    for k in range(count):
        v = u[:, k]
        norm, mean, square = v @ (W @ v), v @ (X @ v), v @ (XX @ v)
        out.append((float(e[k]), float(mean / norm), math.sqrt(max(0.0, float(square / norm - (mean / norm) ** 2)))))
    return out


def simulate(raw: Any) -> dict[str, Any]:
    core.keys(raw, "input", ("potential", "between"), ("states", "mass", "constants", "around_centre", "walls", "plain_units"))
    import numpy as np
    low, high = core.point(raw["between"], "between", 2)
    if low >= high:
        raise core.Refused("between must go from the smallest to the largest")
    count, l = raw.get("states", 1), raw.get("around_centre")
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 40:
        raise core.Refused("states must be between 1 and 40")
    if l is not None and (isinstance(l, bool) or not isinstance(l, int) or not 0 <= l <= 50 or low != 0):
        raise core.Refused("around_centre must be 0, 1, 2..., and then between begins at 0")
    fixed = {"coulomb": COULOMB, **{str(k): core.number(v, str(k)) for k, v in (raw.get("constants") or {}).items()}}
    if "x" in fixed or not all(k.isidentifier() for k in fixed):
        raise core.Refused("a constant has a name that cannot be used")
    plain = bool(raw.get("plain_units"))
    kinetic = (1.0 if plain else KINETIC) / core.number(raw.get("mass", 1), "mass", 0, open_low=True)
    make = lambda text: core.compiled([core.parse(text, ["x", *fixed], "potential")], ["x"], fixed)  # noqa: E731
    if isinstance(raw["potential"], list):
        pieces = [(core.number(p["from"], "from"), core.number(p["to"], "to"), make(p["potential"])) for p in (core.keys(p, "potential", ("from", "to", "potential")) for p in raw["potential"])]
        if not pieces or abs(pieces[0][0] - low) > 1e-12 * (high - low) or abs(pieces[-1][1] - high) > 1e-12 * (high - low) or any(a[1] != b[0] for a, b in zip(pieces, pieces[1:])) or any(a >= b for a, b, _ in pieces):
            raise core.Refused("the pieces of the potential must follow each other from one end of between to the other")
    else:
        pieces = [(low, high, make(raw["potential"]))]
    steep = l is not None
    start = max(6, 2 * count)
    rows = [_states(np, pieces, kinetic, l or 0, count, start * 2 ** i, steep) for i in range(3)]
    while start < 200 and any(core.settle([r[k][0] for r in rows])[1] > 1e-9 * max(abs(rows[-1][k][0]), 1e-12) for k in range(count)):
        start *= 2
        rows = rows[1:] + [_states(np, pieces, kinetic, l or 0, count, start * 4, steep)]
    # The same with the ends further away, to see whether they matter.
    far = None
    if not raw.get("walls"):
        extra = 0.25 * (high - low)
        wider = [list(p) for p in pieces]
        wider[-1][1] += extra
        if not steep:
            wider[0][0] -= extra
        try:
            far = _states(np, [tuple(p) for p in wider], kinetic, l or 0, count, start * 5, steep)
        except core.Refused:
            far = None
    values, warnings, inside = {}, [], True
    span = high - low
    scale = max(abs(rows[-1][k][0]) for k in range(count))
    for k in range(count):
        for i, name in enumerate(("energy", "middle", "spread")):
            v, error, _ = core.settle([r[k][i] for r in rows], 1e-13 * scale if i == 0 else 1e-10 * span)
            if i == 0:
                error += 3e-13 * start * scale
            if far:
                moved = abs(far[k][i] - v)
                error += 2 * moved
                if i == 0 and moved > max(1e-6 * abs(v), 1e-9 * scale):
                    inside = False
                    warnings.append(f"state {k + 1} touches the ends of the region: make it wider, or say that they are walls")
            values[f"{name}_{k + 1}"] = {"value": v, "error": error, "unit": None if plain else {"eV": 1} if i == 0 else {"nm": 1}}
    if not raw.get("walls") and far is None:
        warnings.append("the potential has no value beyond the ends, so their effect was not checked")
    if not plain:
        # Speeds from the mean kinetic energy, which is at most the energy above the lowest potential near the state.
        for k in range(count):
            e, middle, spread = rows[-1][k]
            around = [p[2](float(x)) for p in pieces for x in np.linspace(max(p[0], middle - spread), min(p[1], middle + spread), 20) if p[0] < x < p[1]]
            rest = 510998.95 * core.number(raw.get("mass", 1), "mass")
            if around and (e - float(np.mean(around))) > 0.01 * rest:
                inside = False
                warnings.append(f"state {k + 1} moves so fast that relativity changes it")
                break
    return {"values": values, "inside": inside, "warnings": warnings, "detail": {"pieces": start * 4}}


_CM = 1.239841984e-4  # eV for each inverse centimetre.
_LEVELS = {1: 0.0, 2: 82258.9544, 3: 97492.2217}
_LIMIT = 109678.7717
CHECKS = [
    {"name": "Particle in x^4", "input": {"potential": "x**4", "between": [-7, 7], "states": 3, "plain_units": True}, "source": "https://arxiv.org/abs/0807.0655, section IV",
     "expect": {"energy_1": (1.0603620904841829, 1e-16), "energy_3": (7.4556979379867384, 1e-16)}},
    {"name": "Particle in x^2 + x^4", "input": {"potential": "x**2 + x**4", "between": [-7, 7], "states": 2, "plain_units": True}, "source": "https://arxiv.org/abs/quant-ph/0305128, table 1",
     "expect": {"energy_1": (1.392351641530291856, 1e-16), "energy_2": (4.648812704212077536, 1e-16)}},
    {"name": "Particle in x^2 + x^4 between walls at -1 and 1", "input": {"potential": "x**2 + x**4", "between": [-1, 1], "plain_units": True, "walls": True}, "source": "https://arxiv.org/abs/quant-ph/0305128, table 1",
     "expect": {"energy_1": (2.6365802, 1e-7)}},
    {"name": "Levels of hydrogen 1s, 2s and 3s, in eV", "input": {"potential": "-coulomb/x", "between": [0, 3], "states": 3, "around_centre": 0, "mass": 1 / (1 + 1 / 1836.152673426)}, "measured": True,
     "source": "NIST, https://pml.nist.gov/PhysRefData/Handbook/Tables/hydrogentable5.htm", "expect": {f"energy_{n}": ((v - _LIMIT) * _CM, 1e-7) for n, v in _LEVELS.items()}},
]
