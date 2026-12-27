"""Check and print the results of benchmarks/LEVITATION.md, from the stored designs.

  python -m benchmarks.levitation_report            # table, second program and errors that are not in the rules
  python -m benchmarks.levitation_report tied       # the rival with three magnets and 12 free numbers, about a minute
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from . import levitation as lev, levitation_settle as settle

STORE = Path(__file__).parent / "levitation" / "designs.json"


def plates_limit(least=lev.STIFF_Z + 2 * lev.STIFF_X):
    """No magnet of any shape floats farther (mm) than this from two wide graphite plates with these rules. See LEVITATION.md."""
    chi = (lev.CHI_Z + lev.CHI_R) / 2
    return 1e3 * math.sqrt(chi * lev.BR ** 2 * math.exp(-2) / (2 * lev.MU0 * least * lev.MAGNET * 1e6 * lev.G))


def plates_disc(radius, height, gap):
    """Stiffness (1/m) for each newton of its own weight that wide, very thick plates give to a disc magnetized along its axis."""
    from scipy.special import j1
    k = (np.arange(40000) + 0.5) * 12 / gap / 40000
    b = lev.BR * radius * j1(k * radius) / (2 * k) * (1 - np.exp(-k * height))  # T mm2
    stiff = 2 * (lev.CHI_Z + lev.CHI_R) / 2 * math.pi / lev.MU0 * (4 * k * k * b * b * np.exp(-2 * k * gap)).sum() * (k[1] - k[0]) * 1e-3
    return stiff / (math.pi * radius ** 2 * height * lev.MAGNET * 1e-3 * lev.G)


def tied(payload, start):
    """Three magnets as wide as the device: two rings with the same hole, and a solid cylinder. A small magnet as tall as wide. 12 numbers with the width."""
    def full(u):
        g, a, t, zm, w, hole, wide, b1, t1, b2, t2, b3, t3 = np.asarray(u) * settle.SCALE
        return np.array([g, a, t, zm, 1.0, hole, w, b1, t1, 0.0, wide, b2, t2, hole, w, b3, t3])
    signs = np.array([1.0, 1.0, -1.0])
    x, _ = settle.vector_of(start)
    u = np.array([start_gap(start, payload) * 0.8, x[1], x[2], x[3], 50, x[5], x[10], x[7], x[8], x[11], x[12], x[15], x[16]]) / settle.SCALE
    bounds = [(0.1, 6), (0.2, 4.8), (0.03, 3), (-7.5, 7.5), (1, 5), (0, 4.8), (0.4, 5)] + [(-7.5, 7.5)] * 6
    best = (0.0, None)
    rng = np.random.default_rng(0)
    for k in range(40):
        first = u if k == 0 else (u if best[1] is None else best[1]) + rng.normal(0, 0.15, len(u)) * (k > 0)
        out = minimize(lambda v: -v[0], first, method="SLSQP", bounds=bounds, constraints={"type": "ineq", "fun": lambda v: settle.rules(full(v), signs, payload, 8)}, options={"maxiter": 150, "ftol": 1e-8})
        v = settle.value(full(out.x), signs, payload, 12)
        if v > best[0]:
            best = (v, out.x)
    return best[0], settle.parts_of(full(best[1]), signs)


def start_gap(parts, payload):
    return float(lev.study(*lev.build(parts), 12, payload=payload)[0])


def sideways(parts, payload, volume, step=0.1):
    """Largest shift of the body (mm) when one fixed magnet is `step` mm off the axis and nothing else is adjusted. Second program."""
    from . import levitation_second as second
    body, rings = lev.build(parts)
    return max(abs(second.shift(body, rings, volume, i, step)) for i in range(len(rings)))


def main():
    rows = json.loads(STORE.read_text())
    if sys.argv[1:] == ["tied"]:
        for r in rows:
            if r["magnets"] == 3 and not r.get("tied"):
                print(json.dumps({"payload": r["payload"], "magnets": 3, "tied": True, "design": tied(r["payload"], r["design"])[1]}))
        return
    from . import levitation_second as second
    print(f"magnet between two graphite plates, limit for any shape: {plates_limit():.2f} mm")
    best = max((plates_disc(r, h, plates_limit()), r, h) for r in np.geomspace(2, 40, 14) for h in np.geomspace(1, 20, 12))
    print(f"  best disc at that gap: {best[0]:.2f} of the {lev.STIFF_Z + 2 * lev.STIFF_X:g} /m needed")
    print("payload magnets  gap  stiffness (1/m) height, side: first and second program | with errors | shift mm for 0.1 mm off axis | magnets kg")
    for r in rows:
        body, rings = lev.build(r["design"])
        s = lev.study(body, rings, 12, payload=r["payload"])
        full = lev.score(body, rings, 12, payload=r["payload"], full=True)
        w, kz, kx = second.study(body, rings, s[1], r["payload"])
        kilos = sum(math.pi * (b * b - a * a) * (h - l) for a, b, l, h, _ in rings) * lev.MAGNET / 1e3
        print(f"{r['payload']:5g} {r['magnets']}{' tied' if r.get('tied') else '     '} {s[0]:6.2f}  {s[3]/s[2]:6.2f} {s[4]/s[2]:6.2f}  {kz/w:6.2f} {kx/w:6.2f} | {full[1]:5.2f} {full[2]:5.2f} |"
              f" {sideways(r['design'], r['payload'], s[1]):6.2f} | {kilos:5.2f}  body {s[2]/lev.G*1e3:5.2f} g, weight error {abs(w/s[2]-1):.1e}")


if __name__ == "__main__":
    main()
