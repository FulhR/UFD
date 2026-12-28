#!/usr/bin/env python3
"""Simulate light on flat layers and on small spheres. It needs only the standard library.

Layers are added one by one from the bottom, which stays exact for thick absorbing films. Spheres use the series of Mie.
"""
from __future__ import annotations

import cmath
import math
from typing import Any

try:
    from . import ufd_sim_core as core
except ImportError:
    import ufd_sim_core as core

ABOUT = {
    "title": "Light on flat layers (mirrors, coatings, films) and on small spheres (drops, dust, particles)",
    "input": {
        "layers": "a list, from the side of the light, of {index, thickness}. Give layers or sphere",
        "sphere": "or {index, radius}",
        "wavelength": "in vacuum, such as \"550 nm\". Or band, for layers: [\"400 nm\", \"700 nm\"], to average evenly in wavelength",
        "from": "index on the side of the light, default 1. For a sphere, the index around it", "onto": "index behind the layers, default 1",
        "angle": "degrees from the perpendicular, default 0, only for layers", "polarization": "s, p or mixed (default), only for layers",
        "index": "every index is a number, [n, k] with k positive when it absorbs, the name of a material (silica, bk7, mgf2), or {\"table\": [[\"500 nm\", n, k], ...]}"},
    "values": "layers: reflected, transmitted, absorbed (fractions of the power). Sphere: q_ext, q_sca, q_abs, q_back, q_pr (efficiencies), g, and the areas",
    "assumes": ["Layers are flat, wide, smooth and even, and each material responds the same in every direction",
                "The light is coherent over the whole stack: a plate of a millimetre shows ripples that a lamp would not",
                "The light is weak enough not to change the material"],
    "needs": "standard library",
}
# Coefficients and range in micrometres. Malitson 1965; Schott N-BK7; Dodge 1984, ordinary ray.
MATERIALS = {"silica": ([(0.6961663, 0.0684043 ** 2), (0.4079426, 0.1162414 ** 2), (0.8974794, 9.896161 ** 2)], 0.21, 3.71),
             "bk7": ([(1.03961212, 0.00600069867), (0.231792344, 0.0200179144), (1.01046945, 103.560653)], 0.31, 2.325),
             "mgf2": ([(0.48755108, 0.04338408 ** 2), (0.39875031, 0.09461442 ** 2), (2.3120353, 23.793604 ** 2)], 0.20, 7.04)}
M = {"m": 1}


def _length(raw, name):
    value, unit = core.quantity(raw, name)
    if unit is not None and unit != M:
        raise core.Refused(f"{name} must be a length")
    return core.number(value, name, 0, open_low=True)


def index(raw: Any, name: str):
    """A function of the wavelength that gives the complex index, and the range where it is known."""
    if isinstance(raw, str):
        if raw not in MATERIALS:
            raise core.Refused(f"{name}: known materials are " + ", ".join(MATERIALS))
        terms, low, high = MATERIALS[raw]
        return (lambda w: cmath.sqrt(1 + sum(b * (w * 1e6) ** 2 / ((w * 1e6) ** 2 - c) for b, c in terms))), low * 1e-6, high * 1e-6
    if isinstance(raw, dict):
        core.keys(raw, name, ("table",))
        rows = [(_length(r[0], name), *core.point([r[1], r[2] if len(r) > 2 else 0], name, 2)) for r in raw["table"] if isinstance(r, list) and len(r) in (2, 3)]
        if len(rows) < 2 or len(rows) != len(raw["table"]) or any(b[0] <= a[0] for a, b in zip(rows, rows[1:])) or any(r[1] <= 0 or r[2] < 0 for r in rows):
            raise core.Refused(f"{name}: a table needs at least two rows [wavelength, n, k] in increasing order")

        def look(w):
            i = next((i for i in range(1, len(rows) - 1) if w <= rows[i][0]), len(rows) - 1)
            a, b = rows[i - 1], rows[i]
            f = min(1.0, max(0.0, (w - a[0]) / (b[0] - a[0])))
            return complex(a[1] + f * (b[1] - a[1]), a[2] + f * (b[2] - a[2]))
        return look, rows[0][0], rows[-1][0]
    pair = core.point(raw if isinstance(raw, list) else [raw, 0], name, 2)
    if pair[0] <= 0 or pair[1] < 0:
        raise core.Refused(f"{name}: n must be positive, and k zero or positive")
    value = complex(*pair)
    return (lambda w: value), 0.0, math.inf


def stack(indices: list[complex], thickness: list[float], wavelength: float, angle: float, p: bool) -> tuple[float, float]:
    """Reflected and transmitted fractions of the power. The first and last index are those of both sides."""
    side = indices[0] * math.sin(angle)
    cosines = []
    for n in indices:
        c = cmath.sqrt(1 - (side / n) ** 2)
        if (n * c).imag < -1e-14 * abs(n) or (abs((n * c).imag) <= 1e-14 * abs(n) and (n * c).real < 0):
            c = -c  # The wave must fade, or advance, away from the light.
        cosines.append(c)
    r = t = None
    for i in reversed(range(len(indices) - 1)):
        a, b, ca, cb = indices[i], indices[i + 1], cosines[i], cosines[i + 1]
        below = b * ca + a * cb if p else a * ca + b * cb
        r12 = (b * ca - a * cb) / below if p else (a * ca - b * cb) / below
        t12 = 2 * a * ca / below
        if r is None:
            r, t = r12, t12
        else:
            phase = cmath.exp(2j * math.pi * b * cb * thickness[i] / wavelength)
            under = 1 + r12 * r * phase * phase
            r, t = (r12 + r * phase * phase) / under, t12 * t * phase / under
    first, last = indices[0], indices[-1]
    scale = (last * cosines[-1].conjugate() if p else last * cosines[-1]).real / (first.real * cosines[0].real)
    return abs(r) ** 2, scale * abs(t) ** 2


def sphere(x: float, m: complex, extra: int = 0) -> dict[str, float]:
    """Efficiencies of a sphere: x is 2 pi radius over wavelength inside the medium, m its index over that of the medium."""
    last = int(x + 4.05 * x ** (1 / 3) + 8) + extra
    y = m * x
    deep = int(max(last, abs(y)) + 10 * abs(y) ** (1 / 3)) + 20 + extra
    d, down = 0j, [0j] * (last + 1)
    for n in range(deep, 0, -1):
        d = n / y - 1 / (d + n / y)
        if n - 1 <= last:
            down[n - 1] = d
    # The ratios of the regular function are taken downwards, because upwards they lose their digits when n passes x.
    ratio, regular = 0.0, [0.0] * (last + 1)
    for n in range(last + int(20 + 2 * x ** 0.5), 0, -1):
        ratio = 1 / ((2 * n + 1) / x - ratio) if (2 * n + 1) / x != ratio else 1e300
        if n <= last:
            regular[n] = ratio
    ext = sca = asym = 0.0
    back = 0j
    psi0 = math.sin(x)
    small = x < 0.5
    chi_a, chi_b = -math.sin(x), math.cos(x)  # Irregular function of orders -1 and 0. It grows, so upwards is safe.
    psi, before, chain = psi0, None, []
    value = psi0
    up_a, up_b = math.cos(x), math.sin(x)
    for n in range(1, last + 1):
        if n < x and not small:
            up_a, up_b = up_b, (2 * n - 1) * up_b / x - up_a
            value = up_b
        else:
            value = value * regular[n]
        chain.append(value)
    for n in range(1, last + 1):
        chi_a, chi_b = chi_b, (2 * n - 1) * chi_b / x - chi_a
        now = chain[n - 1]
        xi, xi_before = complex(now, -chi_b), complex(psi, -chi_a)
        da, db = down[n] / m + n / x, down[n] * m + n / x
        a = (da * now - psi) / (da * xi - xi_before)
        b = (db * now - psi) / (db * xi - xi_before)
        ext += (2 * n + 1) * (a + b).real
        sca += (2 * n + 1) * (abs(a) ** 2 + abs(b) ** 2)
        back += (2 * n + 1) * (-1) ** n * (a - b)
        if before:
            pa, pb = before
            asym += (n * n - 1) / n * (pa * a.conjugate() + pb * b.conjugate()).real + (2 * n - 1) / (n * (n - 1)) * (pa * pb.conjugate()).real
        before, psi = (a, b), now
        if abs(chi_b) > 1e280:
            break
    pa, pb = before
    asym += (2 * n + 1) / (n * (n + 1)) * (pa * pb.conjugate()).real
    ext, sca = 2 * ext / x ** 2, 2 * sca / x ** 2
    if m.imag == 0:
        ext = sca  # Nothing is absorbed. For tiny spheres the direct sum has lost its digits.
    return {"q_ext": ext, "q_sca": sca, "q_abs": ext - sca if m.imag else 0.0, "q_back": abs(back) ** 2 / x ** 2, "g": 4 * asym / (x * x * sca)}


def simulate(raw: Any) -> dict[str, Any]:
    core.keys(raw, "input", (), ("layers", "sphere", "wavelength", "band", "from", "onto", "angle", "polarization"))
    if ("layers" in raw) == ("sphere" in raw) or ("wavelength" in raw) == ("band" in raw):
        raise core.Refused("give either layers or sphere, and either wavelength or band")
    warnings, inside = [], True
    if "band" in raw:
        if "sphere" in raw or not isinstance(raw["band"], list) or len(raw["band"]) != 2:
            raise core.Refused("band is a list of two wavelengths, only for layers")
        low, high = (_length(v, "band") for v in raw["band"])
        if low >= high:
            raise core.Refused("band must go from the short wavelength to the long one")
    else:
        low = high = _length(raw["wavelength"], "wavelength")
    known: list[tuple[str, float, float]] = []

    def take(value, name):
        f, a, b = index(value, name)
        known.append((name, a, b))
        return f
    outside = take(raw.get("from", 1), "from")
    if outside((low + high) / 2).imag:
        raise core.Refused("from: light cannot arrive from a material that absorbs it")
    values = {}
    if "sphere" in raw:
        if {"onto", "angle", "polarization"} & set(raw):
            raise core.Refused("onto, angle and polarization are only for layers")
        core.keys(raw["sphere"], "sphere", ("index", "radius"))
        radius, material = _length(raw["sphere"]["radius"], "radius"), take(raw["sphere"]["index"], "index")
        around = outside(low).real
        x, m = 2 * math.pi * radius * around / low, material(low) / around
        if x > 1e5 or abs(m) * x > 1e6:
            raise core.Refused("the sphere is too large for its series: use the rules of rays")
        if m == 1:
            raise core.Refused("the sphere has the same index as what surrounds it")
        one, two = sphere(x, m), sphere(x, m, 15)
        one, two = ({**q, "q_pr": q["q_ext"] - q["g"] * q["q_sca"]} for q in (one, two))
        area = math.pi * radius ** 2
        for k in two:
            loss = 1e-13 * (1 + 1 / min(x, 1) ** 3) * abs(m) if k in ("q_abs", "q_pr") and x < 1 else 0.0
            values[k] = {"value": two[k], "error": 3 * abs(two[k] - one[k]) + 1e-12 * (1 + x) * abs(two[k]) + loss * abs(two["q_ext"]), "unit": {}}
        for k in ("ext", "sca", "abs"):
            values["area_" + k] = {"value": values["q_" + k]["value"] * area, "error": values["q_" + k]["error"] * area, "unit": {"m": 2}}
        smallest = 2 * radius
    else:
        layers = raw["layers"]
        if not isinstance(layers, list) or len(layers) > 2000:
            raise core.Refused("layers must be a list of at most 2000 layers")
        rows = [(take(core.keys(v, f"layer {i}", ("index", "thickness"))["index"], f"layer {i}"), _length(v["thickness"], f"layer {i}: thickness")) for i, v in enumerate(layers, 1)]
        behind = take(raw.get("onto", 1), "onto")
        angle = math.radians(core.number(raw.get("angle", 0), "angle", 0, 89.999))
        kind = raw.get("polarization", "mixed")
        if kind not in ("s", "p", "mixed"):
            raise core.Refused("polarization must be s, p or mixed")

        def at(w):
            indices = [outside(w), *(f(w) for f, _ in rows), behind(w)]
            got = [stack(indices, [d for _, d in rows], w, angle, p) for p in {"s": (False,), "p": (True,), "mixed": (False, True)}[kind]]
            r, t = (sum(g[i] for g in got) / len(got) for i in (0, 1))
            return r, t, 1 - r - t
        names = ("reflected", "transmitted", "absorbed")
        if low == high:
            for n, v in zip(names, at(low)):
                values[n] = {"value": v, "error": 1e-13 * (10 + len(rows)), "unit": {}}
        else:
            # A thick stack ripples quickly with the colour, so the number of points follows its thickness.
            ripples = 2 * sum(d * abs(f(low)) for f, d in rows) * (1 / low - 1 / high)
            pieces, levels = int(2 + ripples), []
            if pieces > 3000:
                raise core.Refused("the stack is too thick to average its ripples: use a narrower band")
            for n in (4, 6, 8):
                xs, ws = core.legendre(n)
                total = [0.0] * 3
                for j in range(pieces):
                    for x, w in zip(xs, ws):
                        got = at(low + (high - low) * (j + (1 + x) / 2) / pieces)
                        total = [a + w * b / 2 / pieces for a, b in zip(total, got)]
                levels.append(total)
            for i, n in enumerate(names):
                value, error, settled = core.settle([v[i] for v in levels], 1e-13)
                values[n] = {"value": value, "error": error, "unit": {}}
                if not settled:
                    warnings.append(f"{n} has not settled: its error bar is a guess")
        smallest = min((d for _, d in rows), default=1.0)
        if sum(d for _, d in rows) > 1e-3:
            warnings.append("the stack is thicker than a millimetre: with a lamp the ripples average out, so give a band")
    for name, a, b in known:
        if low < a * (1 - 1e-12) or high > b * (1 + 1e-12):
            inside = False
            warnings.append(f"{name}: its index is only known between {a * 1e9:.0f} and {b * 1e9:.0f} nm")
    if smallest < 2e-9:
        inside = False
        warnings.append("something is thinner than 2 nm, where a material no longer has the index of a large piece")
    return {"values": values, "inside": inside, "warnings": warnings, "detail": {}}


def _drop(m, x):
    return {"sphere": {"index": m, "radius": x / (2 * math.pi)}, "wavelength": 1}


_WISCOMBE = "Wiscombe's MIEV0 test cases, as listed in https://miepython.readthedocs.io/en/v2.4.0/10_basic_tests.html, case "
CHECKS = [
    *({"name": f"Sphere with index {m} and size {x}", "input": _drop(m, x), "source": _WISCOMBE + str(case), "expect": expect}
      for case, m, x, expect in (
        (7, 0.75, 10.0, {"q_sca": (2.232265, 1e-6), "g": (0.896473, 1e-6)}), (8, 0.75, 1000.0, {"q_sca": (1.997908, 1e-6), "g": (0.844944, 1e-6)}),
        (9, [1.33, 1e-5], 1.0, {"q_sca": (0.093923, 1e-6), "g": (0.184517, 1e-6)}), (10, [1.33, 1e-5], 100.0, {"q_sca": (2.096594, 1e-6), "g": (0.868959, 1e-6)}),
        (11, [1.33, 1e-5], 10000.0, {"q_sca": (1.723857, 1e-6), "g": (0.907840, 1e-6)}), (14, [1.5, 1], 1.0, {"q_sca": (0.6634538, 1e-6), "g": (0.192136, 1e-6)}),
        (15, [1.5, 1], 100.0, {"q_ext": (2.097502, 1e-6), "q_sca": (1.283697, 1e-6), "g": (0.850252, 1e-6)}), (16, [1.5, 1], 10000.0, {"q_ext": (2.004368, 1e-6), "q_sca": (1.236575, 1e-6), "g": (0.846309, 1e-6)}),
        (17, [10, 10], 1.0, {"q_sca": (2.049405, 1e-6), "g": (-0.110664, 1e-6)}), (18, [10, 10], 100.0, {"q_sca": (1.836785, 1e-6), "g": (0.556215, 1e-6)}))),
    {"name": "Light that polished silicon reflects at 633 nm", "measured": True,
     "input": {"layers": [], "wavelength": "633 nm", "onto": {"table": [["630 nm", 3.879, 0.016], ["640 nm", 3.861, 0.015]]}},
     "source": "Measured 0.3454, within 1 %: https://pmc.ncbi.nlm.nih.gov/articles/PMC4930019/. Index of Green and Keevers (1995): https://www.pveducation.org/pvcdrom/materials/optical-properties-of-silicon",
     "expect": {"reflected": (0.3454, 0.0001)}}
]
