"""Second program: shares no code with model.py.

It follows the temperatures of the shield and the coil in time, and adds the field ring by ring with the
Biot-Savart law. python -m benchmarks.coldcoast.second DESIGNS.json OUT.json
"""
import json
import math
import sys

import numpy as np

# Its own tables, typed again from the sources
CU = np.array([[20, 6.7], [30, 27], [40, 60], [50, 99], [60, 137], [80, 205], [100, 254], [200, 356], [300, 385]])
ICE = np.array([[20, 90], [30, 180], [40, 270], [50, 350], [60, 418], [80, 561], [100, 676], [200, 1170]])
AL = np.array([[50, 142], [100, 481], [150, 684], [200, 797], [300, 902]])


def heat(table, t):
    return float(np.interp(t, table[:, 0], table[:, 1]))


def cold_power(t):
    """CryoTel GTLT below 50 K and GT above."""
    return float(np.interp(t, [27.5, 30, 35, 50], [0, 1, 3, 9]) if t <= 50 else np.interp(t, [35, 77, 150], [0, 16, 37]))


def layers_flux(n, hot, cold):
    m = 0.5 * (hot + cold)
    a = 2.4e-4 * (0.017 + 7e-6 * (800 - m) + 0.0228 * math.log(m)) * 10**2.63 * (hot - cold)
    return 3 * (a + 5.39e-10 * 0.031 * (hot**4.67 - cold**4.67)) / n


def field(d, r, z, segments=720, nr=24, nz=32):
    """|B| at (r, z) from straight pieces of wire. The point must not lie on a wire."""
    phi = (np.arange(segments) + 0.5) * 2 * math.pi / segments
    dr, dz = (d["a2"] - d["a1"]) / nr, 2 * d["b"] / nz
    total = np.zeros(3)
    for i in range(nr):
        a = d["a1"] + dr * (i + 0.5)
        for k in range(nz):
            h = -d["b"] + dz * (k + 0.5)
            x, y = r - a * np.cos(phi), -a * np.sin(phi)
            w = z - h
            cube = (x * x + y * y + w * w) ** 1.5
            tx, ty = -np.sin(phi), np.cos(phi)
            piece = np.array([(ty * w / cube).sum(), (-tx * w / cube).sum(), ((tx * y - ty * x) / cube).sum()])
            total += 1e-7 * d["j"] * dr * dz * piece * a * 2 * math.pi / segments
    return total


def follow(d, cycles=12, dt=20.0, strength=1.0, contact=1.0):
    """Mean wall power and highest coil temperature. The control only looks at the coil thermometer.
    strength: lift of the cooler against the published one. contact: W/K of the pressed joint."""
    copper, ice, shield_ice = d["mass"] + 0.5, d["ice"], d["shield_ice"]
    # leaks of the design at its reference temperatures, split by how they change with temperature
    p, s = d["parts"], d["shield_parts"]
    t1, ts1, ts2 = d["t1"], d["ts1"], d["ts2"]
    area_in = p["insulation"] / layers_flux(d["inner"], ts2, t1)
    area_out = s["insulation"] / layers_flux(d["outer"], 300, ts1)
    r_shield = (d["mass_inside"] - d["cold_mass"] - 1.15 * shield_ice)
    coil, shield = d["t2"] - 0.5, ts2
    trigger = d["t2"] - 0.3                       # starts a little before the limit
    energy = clock = 0.0
    hottest, start = 0.0, None
    phase, tip = "off", 300.0
    done = 0
    while done < cycles:
        step = dt if phase != "off" else 5 * dt
        into_shield = (area_out * layers_flux(d["outer"], 300, shield) + s["hole"]
                       + (s["supports"] + s["wires"]) * (300 - shield) / (300 - ts1) + s["cooler joint"])
        down = (area_in * layers_flux(d["inner"], shield, coil) + p["hole"] * (shield / ts2) ** 4
                + (p["supports"] + p["wires"]) * (shield - coil) / (ts2 - t1))
        into_coil = down + p["joints"] + p["cooler joint"]
        out_shield = out_coil = 0.0
        if phase == "tip":                        # cools the bare tip and its block, 0.3 kg
            # above 150 K the lift stays at its last published value
            tip -= strength * cold_power(tip) * step / (0.3 * heat(CU, tip))
            if tip <= shield:
                phase = "shield"
        elif phase == "shield":
            tip += (contact * (shield - tip) - strength * cold_power(tip)) * step / (0.3 * heat(CU, tip) + contact * step)
            out_shield = contact * (shield - tip)
            if shield <= ts1:
                phase = "coil"
        elif phase == "coil":
            tip += ((contact * (coil - tip) if tip < coil else 0) - strength * cold_power(tip)) * step / (0.3 * heat(CU, max(tip, 28)) + contact * step)
            out_coil = contact * max(0.0, coil - tip)
            if coil <= t1:
                phase, tip = "off", 300.0
                done += 1
                if done == 2:
                    start = (clock, energy)
        elif coil >= trigger:
            phase = "tip"
        shield += (into_shield - down - out_shield) * step / (r_shield * heat(AL, shield) + shield_ice * heat(ICE, shield))
        coil += (into_coil - out_coil) * step / (copper * heat(CU, coil) + ice * heat(ICE, coil))
        hottest = max(hottest, coil)
        energy += step * (0.3 + (240 / 0.85 + 10 if phase != "off" else 0))
        clock += step
    return {"power": (energy - start[1]) / (clock - start[0]), "hottest": hottest,
            "period_h": (clock - start[0]) / 3600 / (cycles - 2)}


def main(files, out):
    rows = []
    for name in files:
        for r in json.load(open(name, encoding="utf-8")):
            if r["kind"] == "visit" and r["cooler"] == "GTLT":
                d = r["detail"]
                centre = field(d, 0.0, 0.0)[2]
                sphere = [np.linalg.norm(field(d, 0.005 * math.sin(a), 0.005 * math.cos(a))) for a in (0, math.pi / 4, math.pi / 2)]
                far = [float(np.linalg.norm(field(d, 0, q, 90, 6, 8))) for q in (0.5, 1.0)]
                row = {"case": f"{r['hole'] * 1e3:.0f} mm, {r['field']:g} T", "model": r["power"], **follow(d),
                       "centre_T": centre, "spread_10mm": (max(sphere + [centre]) - min(sphere + [centre])) / centre,
                       "mT_at_0.5_and_1_m": [1e3 * f for f in far]}
                rows.append(row)
                print(row)
    with open(out, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(rows, handle, indent=1, default=float)
        handle.write("\n")


if __name__ == "__main__":
    main(sys.argv[2:], sys.argv[1])
