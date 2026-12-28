"""A stronger rival, and what the main number does not see. python -m benchmarks.coldcoast.extras OUT.json"""
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.special import ellipe, ellipk

from . import model, search

HERE = Path(__file__).parent / "results"


def energy(d, n=20):
    """Joules in the field: half of current times flux, with rings of finite section."""
    dr, dz = (d["a2"] - d["a1"]) / n, 2 * d["b"] / n
    r = d["a1"] + dr * (np.arange(n) + 0.5)
    z = -d["b"] + dz * (np.arange(n) + 0.5)
    rr, zz = (v.ravel() for v in np.meshgrid(r, z))
    current = d["j"] * dr * dz
    a, p = rr[None, :], rr[:, None]
    gap = np.hypot(zz[None, :] - zz[:, None], np.where(a == p, 0, 0))
    same = np.eye(len(rr), dtype=bool)
    h = np.where(same, 0.2235 * (dr + dz), gap)   # mean distance inside one section
    m = 4 * a * p / ((a + p) ** 2 + h**2)
    k = np.sqrt(m)
    mutual = model.MU0 * np.sqrt(a * p) * ((2 / k - k) * ellipk(m) - 2 / k * ellipe(m))
    return 0.5 * current**2 * mutual.sum()


def once(d):
    """Hours and joules at the wall to cool everything from room temperature with the same cooler."""
    seconds = 0.0
    for t in np.arange(d["t1"], 300, 5.0) + 2.5:
        c = (d["mass"] + 0.5) * model.interp(t, model.T_CU, model.C_CU)
        if t > d["ts1"]:
            area_mass = d["mass_inside"] - d["cold_mass"] - 1.15 * d["shield_ice"]
            c += area_mass * model.interp(t, model.T_AL, model.C_AL) + d["shield_ice"] * (
                2100 if t > 273 else model.interp(t, model.T_ICE, model.C_ICE))
        seconds += c * 5 / (model.heat_flow(d["cooler"], t, model.NOMINAL) - 0.5)
    return seconds / 3600, seconds * model.wall(d["cooler"]) + 334e3 * d["shield_ice"] / 30 * model.wall(d["cooler"])


def bolted(job):
    hole, field, name, cooler = job
    base = {"nominal": model.NOMINAL, "pessimistic": model.PESSIMISTIC}[name]
    return hole, field, name, search.optimize(hole, field, "cycle", cooler, {**base, "contact": 10.0})[0]


if __name__ == "__main__":
    out = {"bolted": [], "designs": []}
    cases = [*((0.02, float(f), "nominal") for f in (3, 5, 7, 10, 12, 15)), (0.07, 6.0, "nominal"), (0.02, 5.0, "pessimistic")]
    with Pool() as pool:
        for row in pool.map(bolted, [(*c, "GTLT") for c in cases], chunksize=1):
            print("bolted cooler going on and off", row)
            out["bolted"].append(row)
    for f in sorted(HERE.glob("nominal-*.json")):
        d = next(r for r in json.load(open(f)) if r["kind"] == "visit" and r["cooler"] == "GTLT")["detail"]
        e = energy(d)
        ind = 2 * e / d["current"] ** 2
        hours, joules = once(d)
        row = {"case": f.stem, "stored_kJ": e / 1e3, "decay_percent_per_day":
               100 * 86400 * d["pancakes"] * 10e-9 / ind, "first_cooling_h": hours, "first_cooling_kWh": joules / 3.6e6,
               "stress_MPa": d["stress"] / 1e6, "hold_without_power_h": d["period_h"],
               "J_per_kg": e / d["mass"], "diameter_mm": 2e3 * d["outside"][0], "length_mm": 1e3 * d["outside"][1],
               "kg_inside": d["mass_inside"], "tape_m": d["tape_m"], "A": d["current"]}
        out["designs"].append(row)
        print({k: v if isinstance(v, str) else round(float(v), 3) for k, v in row.items()})
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as handle:
        json.dump(out, handle, indent=1, default=float)
        handle.write("\n")
