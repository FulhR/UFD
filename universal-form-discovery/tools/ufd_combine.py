#!/usr/bin/env python3
"""Join effects of different fields of physics into one device, and calculate the whole of it.

  ufd_combine.py laws                          the parts that it can join
  ufd_combine.py run SPEC --out ARTIFACT       the best device with at most N kinds of parts, and its rivals
  ufd_combine.py judge ARTIFACT                the same devices with 300 draws of the uncertain numbers
  ufd_combine.py verify ARTIFACT               check the balances and the limit without the solver

Every part is a small set of balances: what it takes, what it gives, at which temperature. A device is any mixture of parts that
closes all the balances in the day and in the night, so the best one is a linear program and not a list to try one by one.
Needs NumPy and SciPy. Results: benchmarks/COMBINE.md in the repository.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from pathlib import Path
from typing import Any

NUMBERS_FILE = Path(__file__).resolve().parent.parent / "integrations" / "LAW_NUMBERS.json"
_FILE = json.loads(NUMBERS_FILE.read_text(encoding="utf-8"))
NUMBERS: dict[str, list] = _FILE["numbers"]
SCHEMA = "ufd.combine.v1"
GRID = [float(t) for t in [*range(255, 380, 5), *range(380, 480, 10), *range(480, 700, 20), *range(700, 1100, 50), *range(1100, 1701, 100)]]
PERIODS = ("day", "night")
SIGMA = 5.670374419e-8
LHV, HHV = 33.33, 39.39  # kWh/kg of hydrogen
LATENT = 0.68  # kWh/kg, water vapour near room temperature
HOURS = 12.0
FREE = ("dump", "ambient", "fall", "sea", "waste", "product")  # they close balances and are not parts of the device

PARTS = {
    "pv": "silicon panel", "cpv": "concentrator with four junction cells, its heat can be used", "pvt": "bare silicon panel cooled from behind; at night it faces the sky",
    "pvt_glass": "silicon panel under a second glass, cooled from behind", "flat": "flat collector", "vacuum": "flat collector with vacuum",
    "trough": "parabolic trough", "split": "trough that sends some colours to silicon cells and the rest to a hot tube", "dish": "dish with a cavity",
    "sky_white": "white plate that cools towards the sky", "sky_cover": "covered plate that emits only through the window of the air",
    "still": "ten stage still under the sun", "fibre": "sunlight guided to the room; its infrared goes to silicon cells", "thermoelectric": "thermoelectric module",
    "organic_cycle": "organic Rankine cycle", "stirling": "Stirling engine", "sound_engine": "thermoacoustic engine", "light_cells": "thermophotovoltaic cells",
    "liquid_cells": "thermogalvanic cells", "salt_engine": "salt gradient renewed with heat", "compressor": "compression chiller or heat pump",
    "peltier": "thermoelectric cooler", "magnetic_cooler": "magnetic, elastic or electric solid cooler", "absorption": "absorption chiller, one effect",
    "absorption2": "absorption chiller, two effects", "adsorption": "adsorption chiller", "ammonia": "ammonia and water chiller", "ejector": "ejector chiller",
    "transformer": "absorption heat transformer", "evaporation": "evaporative cooling", "alkaline": "alkaline electrolyser", "pem": "PEM electrolyser",
    "steam_electrolysis": "solid oxide electrolyser", "ceria": "thermochemical cycle", "fuel_cell": "PEM fuel cell", "hot_fuel_cell": "solid oxide fuel cell",
    "battery": "battery", "heat_store": "store of heat or cold", "osmosis": "reverse osmosis", "distillation": "multiple effect distillation",
    "condenser": "water from the air on a cold plate", "sorbent3": "water from the air with a sorbent, three stages", "sorbent1": "the same, one stage", "led": "LED lamps",
}
APERTURES = ("pv", "cpv", "pvt", "pvt_glass", "flat", "vacuum", "trough", "split", "dish", "sky_white", "sky_cover", "still", "fibre")
PRODUCTS = {"electricity": "W, mean of the 24 hours, the same by day and by night", "cooling": "W, the same by day and by night, at `cold` kelvin",
            "heat": "W, the same by day and by night, at `hot` kelvin", "hydrogen": "g per day", "water": "kg per day", "light": "lm during the hours of `light_when`"}
PTR80 = [(0, 0), (74, 12), (129, 26), (175, 43), (215, 66), (268, 110), (330, 191), (376, 278), (424, 412), (524, 900), (700, 2600)]  # K over the air, W/m


class Refused(ValueError):
    pass


def nominal() -> dict[str, float]:
    return {k: float(v[0]) for k, v in NUMBERS.items()}


def drawn(rng: random.Random) -> dict[str, float]:
    return {k: rng.triangular(v[1], v[2], v[0]) for k, v in NUMBERS.items()}


def _line(points, x):
    for (a, ya), (b, yb) in zip(points, points[1:]):
        if x <= b:
            return ya + (yb - ya) * max(x - a, 0) / (b - a)
    return points[-1][1] * (x / points[-1][0]) ** 3


def window(t: float) -> float:
    """W/m2 that a black surface emits between 8 and 13 micrometres."""
    total, n, c1, c2 = 0.0, 50, 3.741771852e-16, 0.01438776877
    for i in range(n):
        w = (8 + 5 * (i + 0.5) / n) * 1e-6
        total += c1 / w ** 5 / math.expm1(c2 / (w * t)) * 5e-6 / n
    return total


def wet_bulb(t: float, humidity: float) -> float:
    """Stull 2011, in kelvin."""
    c, r = t - 273.15, humidity * 100
    return 273.15 + c * math.atan(0.151977 * math.sqrt(r + 8.313659)) + math.atan(c + r) - math.atan(r - 1.676331) + 0.00391838 * r ** 1.5 * math.atan(0.023101 * r) - 4.686035


def dew(t: float, humidity: float) -> float:
    g = math.log(humidity) + 17.625 * (t - 273.15) / (t - 30.11)
    return 273.15 + 243.04 * g / (17.625 - g)


def thermoelectric(hot: float, cold: float, zt: float) -> float:
    root = math.sqrt(1 + zt)
    return (1 - cold / hot) * (root - 1) / (root + cold / hot)


def peltier(cold: float, hot: float, zt: float) -> float:
    root = math.sqrt(1 + zt)
    return max(cold / (hot - cold) * (root - hot / cold) / (root + 1), 0.0) if hot > cold else 0.0


# ------------------------------------------------------------------ the case

CASE = {"sun": (0, 1100), "direct": (0, 1), "air_day": (250, 325), "air_night": (250, 325), "humidity_day": (0.02, 1), "humidity_night": (0.02, 1),
        "sky_window": (0.05, 1), "waste": (0, 1e9), "waste_from": (300, 1400), "sea": (0, 320)}


def normalize(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict) or set(raw) - {"name", "question", "case", "want", "parts", "rivals", "hands"}:
        raise Refused("the file accepts name, question, case, want, parts, rivals and hands")
    case = raw.get("case")
    if not isinstance(case, dict) or set(case) - set(CASE) - {"area", "salt_water"}:
        raise Refused("case accepts area, salt_water, " + ", ".join(CASE))
    out: dict[str, Any] = {"area": 1.0, "salt_water": False, "sun": 0, "direct": 0, "waste": 0, "waste_from": 400, "sea": 0, "sky_window": 0.4} | case
    for key, (low, high) in CASE.items():
        value = out.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not (low <= value <= high):
            raise Refused(f"{key} must be a number from {low} to {high}")
    if not isinstance(out["salt_water"], bool) or isinstance(out["area"], bool) or not isinstance(out["area"], (int, float)) or not 0 <= out["area"] <= 1e9:
        raise Refused("area is a number of m2 and salt_water is true or false")
    want = raw.get("want")
    if not isinstance(want, dict) or not isinstance(want.get("products"), dict) or not want["products"] or set(want) - {"products", "cold", "hot", "light_when"}:
        raise Refused("want needs products, and optionally cold, hot and light_when")
    for key, value in want["products"].items():
        if key not in PRODUCTS or isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value < 1e12:
            raise Refused("products are positive amounts of " + ", ".join(PRODUCTS))
    if ("cooling" in want["products"] and not 260 <= want.get("cold", 0) <= 310) or ("heat" in want["products"] and not 300 <= want.get("hot", 0) <= 1300):
        raise Refused("cooling needs cold (260 to 310 K) and heat needs hot (300 to 1300 K)")
    if want.get("light_when", "night") not in PERIODS:
        raise Refused("light_when is day or night")
    limit = raw.get("parts", 4)
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 12:
        raise Refused("parts, the most kinds of parts, goes from 1 to 12")
    groups = {}
    for field in ("rivals", "hands"):
        groups[field] = raw.get(field, {})
        if not isinstance(groups[field], dict):
            raise Refused(f"{field} is an object: a name and its list of parts")
        for name, parts in groups[field].items():
            if not isinstance(parts, list) or not parts or [p for p in parts if p not in PARTS]:
                raise Refused(f"{field}, {name}: use parts from the list of `laws`")
    text = {k: raw[k] for k in ("name", "question") if isinstance(raw.get(k), str)}
    return text | {"case": out, "want": {"cold": None, "hot": None, "light_when": "night"} | want, "parts": limit} | groups


# ------------------------------------------------------------------ the laws: each column is one part working in one way

def columns(spec: dict[str, Any], n: dict[str, float], only: set[str] | None = None) -> list[tuple[str, str, dict]]:
    """(part, how it works, {balance: amount per unit}). Balances: ("Q", kelvin, period), ("E", period), ("H2",), ("water",)..."""
    c, want, cols = spec["case"], spec["want"], []
    cells = range(len(GRID))
    d = n["contact"]

    def has(*names):
        return only is None or any(x in only for x in names)

    def add(part, how, row):
        cols.append((part, how, {k: v for k, v in row.items() if v}))

    def heat(i, p, amount):
        return {("Q", GRID[i], p): amount}

    def join(*rows):
        total: dict = {}
        for row in rows:
            for k, v in row.items():
                total[k] = total.get(k, 0) + v
        return total

    for p in PERIODS:
        air = c["air_" + p]
        rh = c["humidity_" + p]
        sun = c["sun"] if p == "day" else 0.0
        beam = sun * c["direct"]
        e = ("E", p)
        fan = n["fan"]
        # what closes the balances
        for i in cells:
            t = GRID[i]
            if i:
                add("fall", f"{t:g} K to {GRID[i-1]:g} K, {p}", join(heat(i, p, -1), heat(i - 1, p, 1)))
            if t >= air + 8:
                add("dump", f"heat at {t:g} K to the air, {p}", join(heat(i, p, -1), {e: -fan}))
            if t <= air - 8:
                add("ambient", f"heat of the air to {t:g} K, {p}", join(heat(i, p, 1), {e: -fan}))
            if t >= air + 10:
                add("dump", f"heat at {t:g} K to still air, {p}", join(heat(i, p, -1)))
            if t <= air - 10:
                add("ambient", f"heat of still air to {t:g} K, {p}", join(heat(i, p, 1)))
            if c["sea"] and t >= c["sea"] + 4:
                add("sea", f"heat at {t:g} K to the sea, {p}", join(heat(i, p, -1), {e: -0.01}))
            if c["sea"] and t <= c["sea"] - 4:
                add("sea", f"heat of the sea to {t:g} K, {p}", join(heat(i, p, 1), {e: -0.01}))
        # apertures, per m2
        seal = 5.67e-8 * air ** 4
        sky = seal - window(air) * (1 - c["sky_window"])  # what a black plate receives from the sky
        area = lambda part: {("area", part, p): 1.0}
        for i in cells:
            t = GRID[i]
            over = t - air
            if has("pvt") and -25 <= over <= 60 and t < 370:
                el = sun * n["pv_eff"] * (1 - n["pv_temp"] * (t + d - 298.15))
                q = n["pvt_abs"] * sun - el - n["pvt_h"] * (t + d - air) - 0.9 * (SIGMA * (t + d) ** 4 - sky)
                if q > 0 and sun:
                    add("pvt", f"{t:g} K, {p}", join(area("pvt"), {e: el}, heat(i, p, q)))
                # colder than the air: heat of the node goes out through the panel to the sky
                q = 0.9 * (SIGMA * (t - d) ** 4 - sky) + n["pvt_h"] * (t - d - air) - n["pvt_abs"] * sun
                if q > 0 and not sun:
                    add("pvt", f"to the sky from {t:g} K, {p}", join(area("pvt"), heat(i, p, -q)))
            if has("pvt_glass") and sun and 0 <= over <= 80 and t < 370:
                el = sun * n["pvtg_opt"] * n["pv_eff"] * (1 - n["pv_temp"] * (t + d - 298.15))
                q = n["pvtg_opt"] * n["pvt_abs"] * sun - el - n["pvtg_h"] * (t + d - air)
                if q > 0:
                    add("pvt_glass", f"{t:g} K, {p}", join(area("pvt_glass"), {e: el}, heat(i, p, q)))
            for part, a in (("flat", "flat"), ("vacuum", "vac")):
                if has(part) and sun and over >= 0:
                    q = n[a + "_a0"] * sun - n[a + "_a1"] * over - n[a + "_a2"] * over ** 2
                    if q > 0 and t <= 460:
                        add(part, f"{t:g} K, {p}", join(area(part), heat(i, p, q)))
            if beam:
                if has("trough", "split") and 40 <= over and t <= 700:
                    loss = n["trough_loss"] * _line(PTR80, over + d) / 6
                    if has("trough") and n["trough_opt"] * beam > loss:
                        add("trough", f"{t:g} K, {p}", join(area("trough"), heat(i, p, n["trough_opt"] * beam - loss)))
                    if has("split"):
                        cell = min((j for j in cells if GRID[j] >= air + 25), key=lambda j: GRID[j])
                        drop = 1 - n["pv_temp"] * (GRID[cell] + d - 298.15)
                        light = n["trough_opt"] / 0.95 * n["split_filter"] * beam
                        # share of the light and efficiency of silicon in it: below 700 nm, and from 700 to 1100 nm
                        scale = n["pv_eff"] / 0.249
                        for name, parts in (("near infrared", ((0.33, 0.41),)), ("all that silicon sees", ((0.33, 0.41), (0.47, 0.26)))):
                            el = light * sum(s * f for s, f in parts) * drop * scale * 0.95
                            took = light * sum(s for s, _ in parts)
                            q = 0.95 * (light - took) - loss
                            if q > 0:
                                add("split", f"{name} to the cells, tube at {t:g} K, {p}", join(area("split"), {e: el}, heat(cell, p, 0.85 * took - el), heat(i, p, q)))
                if has("dish") and t >= 450:
                    q = n["dish_opt"] * beam - (SIGMA * (t ** 4 - air ** 4) + 20 * over) / n["dish_conc"]
                    if q > 0:
                        add("dish", f"{t:g} K, {p}", join(area("dish"), heat(i, p, q)))
                if has("cpv") and 10 <= over and t <= 365:
                    el = beam * n["cpv_eff"] * (1 - 0.0005 * max(t + d - 335, 0))
                    add("cpv", f"cooled at {t:g} K, {p}", join(area("cpv"), {e: el}, heat(i, p, max(beam * n["cpv_heat"] - 0.5 * over, 0))))
            if has("sky_white") and -30 <= over <= 40:
                s = t - d / 2
                q = n["cool_emis"] * (SIGMA * s ** 4 - sky) + n["cool_h"] * (s - air) - (1 - n["cool_refl"]) * sun
                if q > 0:
                    add("sky_white", f"{t:g} K, {p}", join(area("sky_white"), heat(i, p, -q)))
            if has("sky_cover") and -45 <= over <= 40:
                s = t - d / 2
                q = n["sel_emis"] * (window(s) - c["sky_window"] * window(air)) + n["sel_h"] * (s - air) - (1 - n["sel_refl"]) * sun
                if q > 0:
                    add("sky_cover", f"{t:g} K, {p}", join(area("sky_cover"), heat(i, p, -q)))
        if has("pv") and sun:
            add("pv", p, join(area("pv"), {e: sun * n["pv_eff"] * (1 - n["pv_temp"] * (air + n["pv_noct"] * sun - 298.15))}))
        if has("cpv") and beam:
            add("cpv", f"cooled by the air, {p}", join(area("cpv"), {e: beam * n["cpv_eff"]}))
        if has("still") and sun and c["salt_water"]:
            add("still", p, join(area("still"), {("water",): sun / 1000 * n["still_gor"] / LATENT * HOURS}))
        if has("fibre") and beam:
            add("fibre", p, join(area("fibre"), {("light", p): beam * n["sun_lm"] * n["fibre"], e: 0.75 * beam * 0.33 * 0.41 * n["pv_eff"] / 0.249}))
        # heat to electricity, per W of heat
        for i in cells:
            hot = GRID[i] - d
            for j in range(i):
                cold = GRID[j] + d
                if hot <= cold + 4 or GRID[j] > air + 130 and GRID[j] > 480:
                    continue
                carnot = 1 - GRID[j] / GRID[i]  # these shares were measured between the outer temperatures, contacts included
                for part, low, high, eff in (
                        ("thermoelectric", 0, 850, thermoelectric(hot, cold, n["teg_zt"])), ("organic_cycle", 335, 620, n["orc_carnot"] * carnot),
                        ("stirling", 550, 1050, n["stir_carnot"] * carnot), ("sound_engine", 420, 950, n["tac_carnot"] * carnot),
                        ("liquid_cells", 300, 370, n["galv_carnot"] * (1 - cold / hot)), ("salt_engine", 333, 370, n["red_eff"] if hot - cold > 20 else 0)):
                    if eff > 0 and has(part) and low <= GRID[i] <= high:
                        add(part, f"{GRID[i]:g} K to {GRID[j]:g} K, {p}", join(heat(i, p, -1), heat(j, p, 1 - eff), {e: eff}))
            if has("light_cells") and GRID[i] >= 1200:
                j = min(j for j in cells if GRID[j] >= air + 15)
                eff = n["tpv_cold"] + (n["tpv_hot"] - n["tpv_cold"]) * min((GRID[i] - 1273) / 1100, 1)
                add("light_cells", f"{GRID[i]:g} K, {p}", join(heat(i, p, -1), heat(j, p, 1 - eff), {e: eff}))
        # electricity moves heat up, per W taken from the cold side
        for i in cells:
            for j in cells:
                low, high = GRID[i] - d, GRID[j] + d
                if j <= i or GRID[j] > 435 or GRID[j] - GRID[i] > 110:
                    continue
                ideal = GRID[i] / (GRID[j] - GRID[i])
                for part, cop in (("compressor", n["vcc_carnot"] * ideal), ("magnetic_cooler", n["mag_carnot"] * ideal if high - low < 45 else 0),
                                  ("peltier", peltier(low, high, n["teg_zt"]) if high < 400 else 0)):
                    cop = min(cop, 25)
                    if cop > 0.05 and has(part):
                        add(part, f"{GRID[i]:g} K to {GRID[j]:g} K, {p}", join(heat(i, p, -1), heat(j, p, 1 + 1 / cop), {e: -1 / cop}))
        # heat moves heat, per W of driving heat
        for part, cap, low, high, coldest in (("absorption", n["abs1_cop"], 345, 390, 277), ("absorption2", n["abs2_cop"], 410, 460, 277),
                                              ("adsorption", n["ads_cop"], 325, 370, 277), ("ammonia", n["nh3_cop"], 350, 440, 240), ("ejector", n["eject_cop"], 350, 440, 277)):
            if not has(part):
                continue
            for h in cells:
                if not low <= GRID[h] <= high:
                    continue
                for m in cells:
                    if not air - 5 <= GRID[m] <= min(air + 45, GRID[h] - 15):
                        continue
                    for k in cells:
                        if not coldest <= GRID[k] < GRID[m] or GRID[k] > 305:
                            continue
                        hot, mid, cold = GRID[h], GRID[m], GRID[k]
                        cop = min(cap, n["abs_ideal"] * (0.6 if part == "ejector" else 1) * (1 - mid / hot) * cold / (mid - cold))
                        if cop > 0.6 * cap:  # below that the real machines stop
                            add(part, f"{GRID[h]:g} K drives {GRID[k]:g} K to {GRID[m]:g} K, {p}", join(heat(h, p, -1), heat(k, p, -cop), heat(m, p, 1 + cop), {e: -0.02}))
        if has("transformer"):
            for m in cells:
                for h in cells:
                    for k in cells:
                        if 333 <= GRID[m] <= 400 and 0 < GRID[h] - GRID[m] <= 50 and air - 5 <= GRID[k] <= air + 25 and GRID[k] < GRID[m] - 20:
                            share = min(n["aht_cop"], 0.65 * (1 - GRID[k] / GRID[m]) / (1 - GRID[k] / GRID[h]))
                            if share > 0.6 * n["aht_cop"]:
                                add("transformer", f"{GRID[m]:g} K to {GRID[h]:g} K and {GRID[k]:g} K, {p}", join(heat(m, p, -1), heat(h, p, share), heat(k, p, 1 - share), {e: -0.01}))
        if has("evaporation"):
            for i in cells:
                if wet_bulb(air, rh) + n["evap_appr"] <= GRID[i] <= air + 60:
                    add("evaporation", f"{GRID[i]:g} K, {p}", join(heat(i, p, -1), {e: -0.01, ("water",): -n["evap_water"] / 1000 * HOURS}))
        # chemistry, per W of electricity or of heat; hydrogen in g per day
        warm = min(i for i in cells if GRID[i] >= 335)
        for part in ("alkaline", "pem"):
            if has(part):
                kwh = n[{"alkaline": "alk_kwh", "pem": "pem_kwh"}[part]]
                add(part, p, join({e: -1, ("H2",): HOURS / kwh}, heat(warm, p, 0.7 * (1 - HHV / kwh))))
        if has("steam_electrolysis"):
            i = min(i for i in cells if GRID[i] >= 425)
            add("steam_electrolysis", p, join({e: -1, ("H2",): HOURS / n["soec_kwh"]}, heat(i, p, -n["soec_heat"] / n["soec_kwh"])))
        if has("ceria"):
            add("ceria", p, join(heat(len(GRID) - 1, p, -1), {("H2",): n["ceria"] * HOURS / LHV}))
        if has("fuel_cell"):
            add("fuel_cell", p, join({("H2",): -HOURS / LHV, e: n["pemfc"]}, heat(warm, p, 0.8 * (1 - n["pemfc"]))))
        if has("hot_fuel_cell"):
            i = min(i for i in cells if GRID[i] >= 600)
            add("hot_fuel_cell", p, join({("H2",): -HOURS / LHV, e: n["sofc"]}, heat(i, p, 0.55 * (1 - n["sofc"]))))
        # stores: from this period to the other one
        q = PERIODS[1 - PERIODS.index(p)]
        if has("battery"):
            add("battery", f"{p} to {q}", {e: -1, ("E", q): n["battery"]})
        if has("heat_store"):
            for i in cells:
                if GRID[i] > air + 5 and i > 1:  # comes back one step colder
                    add("heat_store", f"heat of {GRID[i]:g} K, {p} to {q}", join(heat(i, p, -1), heat(i - 1, q, n["heat_store"])))
                elif GRID[i] < air - 5:
                    add("heat_store", f"cold of {GRID[i]:g} K, {p} to {q}", join(heat(i, p, 1), heat(i + 1, q, -n["heat_store"])))
        # water, kg per day and W
        if c["salt_water"]:
            if has("osmosis"):
                add("osmosis", p, {e: -1, ("water",): HOURS / 1000 / n["ro_kwh"]})
            if has("distillation"):
                for h in cells:
                    for k in cells:
                        gor = min(n["med_gor"] * (GRID[h] - d - GRID[k] - d), 16)
                        if 325 <= GRID[h] <= 390 and GRID[k] >= 285 and gor >= 1:
                            kg = gor / LATENT / 1000 * HOURS
                            add("distillation", f"{GRID[h]:g} K to {GRID[k]:g} K, {p}", join(heat(h, p, -1), heat(k, p, 0.95), {("water",): kg, e: -kg * 1000 / HOURS * n["med_el"]}))
        if has("condenser"):
            for i in cells:
                t = GRID[i] + d
                if 273.15 < t < dew(air, rh) - 1:
                    vapour = lambda x, r: 0.622 * r * 610.94 * math.exp(17.625 * (x - 273.15) / (x - 30.11)) / 101325
                    gained = vapour(air, rh) - vapour(t, 1.0)  # kg per kg of air
                    duty = LATENT + 1.006 / 3600 * (air - t) * 0.5 / gained  # half of the cold of the dry air is recovered
                    add("condenser", f"{GRID[i]:g} K, {p}", join(heat(i, p, duty), {("water",): HOURS / 1000, e: -n["awg_fan"]}))
        need = _line([(0.0, 9.0), (0.2, 3.5), (0.4, 1.81), (0.6, 1.29), (0.8, 1.13), (1.01, 1.13)], rh)
        for part, low, f in (("sorbent3", 430, n["sorb3"]), ("sorbent1", 370, n["sorb1"])):
            if has(part):
                i = min(i for i in cells if GRID[i] >= low)
                j = min(j for j in cells if GRID[j] >= air + 10)
                add(part, p, join(heat(i, p, -1), heat(j, p, 0.95), {("water",): HOURS / 1000 / (need * f), e: -n["awg_fan"] / (need * f)}))
        if has("led"):
            add("led", p, {e: -1, ("light", p): n["led"]})
    # waste heat: a stream that cools down, with the same heat in every kelvin
    if c["waste"]:
        for p in PERIODS:
            air = c["air_" + p]
            top = [i for i in cells if air + 5 < GRID[i] <= c["waste_from"]]
            for i in top:
                add("waste", f"at {GRID[i]:g} K, {p}", {**heat(i, p, 1), ("stream", GRID[i], p): 1.0})
    # what is asked, per unit of the bundle
    row: dict = {}
    for product, amount in want["products"].items():
        for p in PERIODS:
            if product == "electricity":
                row = join(row, {("E", p): -amount})
            elif product == "cooling":
                row = join(row, heat(max(i for i in cells if GRID[i] <= want["cold"]), p, amount))
            elif product == "heat":
                row = join(row, heat(min(i for i in cells if GRID[i] >= want["hot"]), p, -amount))
        if product == "hydrogen":
            row[("H2",)] = row.get(("H2",), 0) - amount
        elif product == "water":
            row[("water",)] = row.get(("water",), 0) - amount
        elif product == "light":
            row[("light", want["light_when"])] = -amount
    cols.append(("product", "bundle", row))
    return cols


def limits(spec: dict[str, Any]) -> dict[tuple, float]:
    """Right side of the rows that are limits: the waste stream in each step of temperature."""
    c, out = spec["case"], {}
    if c["waste"]:
        for p in PERIODS:
            air = c["air_" + p]
            top = [t for t in GRID if air + 5 < t <= c["waste_from"]]
            edges = [*top, c["waste_from"]]
            for t, after in zip(edges, edges[1:]):
                out[("stream", t, p)] = c["waste"] * (after - t) / (c["waste_from"] - air)
    return out


# ------------------------------------------------------------------ the best device

def _program(spec, cols):
    """Rows of the linear program. Heat closes exactly; the rest may be left over."""
    import numpy as np
    from scipy.sparse import csr_matrix
    caps = limits(spec)
    parts = sorted({c[0] for c in cols if c[0] in APERTURES})
    rows: dict[tuple, int] = {}
    data, ri, ci = [], [], []
    for j, (_, _, row) in enumerate(cols):
        for key, value in row.items():
            data.append(value)
            ri.append(rows.setdefault(key, len(rows)))
            ci.append(j)
    for k, part in enumerate(parts):  # the area of a part is the same by day and by night
        for p in PERIODS:
            key = ("area", part, p)
            if key in rows:
                data.append(-1.0)
                ri.append(rows[key])
                ci.append(len(cols) + k)
    if parts:
        rows[("total",)] = len(rows)
        for k in range(len(parts)):
            data.append(1.0)
            ri.append(rows[("total",)])
            ci.append(len(cols) + k)
    matrix = csr_matrix((data, (ri, ci)), shape=(len(rows), len(cols) + len(parts)))
    low, high = np.zeros(len(rows)), np.zeros(len(rows))
    for key, r in rows.items():
        if key[0] in ("E", "H2", "water", "light"):
            high[r] = np.inf
        elif key[0] == "area":
            low[r] = -np.inf
        elif key == ("total",):
            low[r], high[r] = -np.inf, spec["case"]["area"]
        elif key[0] == "stream":
            low[r], high[r] = -np.inf, caps.get(key, 0.0)
    return matrix, low, high, rows, parts


def _scale(spec):
    c = spec["case"]
    return max(c["area"] * max(c["sun"], 150), c["waste"], 1e-9)


def solve(spec, n, only=None, most=None, seconds=300.0, extra=True):
    """The best amount of the bundle. `only`: parts allowed. `most`: how many kinds of parts."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, linprog, milp
    from scipy.sparse import csr_matrix, hstack, vstack
    cols = columns(spec, n, set(only) if only is not None else None)
    matrix, low, high, rows, areas = _program(spec, cols)
    size = matrix.shape[1]
    cost = np.zeros(size)
    cost[len(cols) - 1] = -1.0
    if most is None:
        same = low == high
        up, down = np.isfinite(high) & ~same, np.isfinite(low) & ~same
        a_ub = vstack([matrix[up], -matrix[down]])
        found = linprog(cost, A_ub=a_ub, b_ub=np.concatenate([high[up], -low[down]]), A_eq=matrix[same], b_eq=high[same], method="highs")
        if found.status != 0:
            return {"value": 0.0, "parts": [], "use": [], "bound": 0.0}
        x, bound = found.x, None
        price = np.zeros(len(low))
        price[same] = found.eqlin.marginals
        price[up] = found.ineqlin.marginals[:up.sum()]
        price[down] = -found.ineqlin.marginals[up.sum():]
        prices = {json.dumps(k): float(price[r]) for k, r in rows.items() if price[r]}
    else:
        kinds = sorted({c[0] for c in cols} - set(FREE))
        big = _scale(spec) * 12
        k_of = {k: i for i, k in enumerate(kinds)}
        r, col, val = [], [], []
        for j, (part, _, row) in enumerate(cols):
            if part in k_of:
                r.append(k_of[part])
                col.append(j)
                val.append(1.0 if part not in APERTURES else _scale(spec))
        link = csr_matrix((val, (r, col)), shape=(len(kinds), size))
        binary = -big * np.eye(len(kinds))
        both = vstack([hstack([matrix, csr_matrix((matrix.shape[0], len(kinds)))]), hstack([link, csr_matrix(binary)]),
                       hstack([csr_matrix((1, size)), csr_matrix(np.ones((1, len(kinds))))])]).tocsr()
        lo = np.concatenate([low, np.full(len(kinds), -np.inf), [0]])
        hi = np.concatenate([high, np.zeros(len(kinds)), [most]])
        found = milp(np.concatenate([cost, np.zeros(len(kinds))]), constraints=LinearConstraint(both, lo, hi),
                     integrality=np.concatenate([np.zeros(size), np.ones(len(kinds))]),
                     bounds=Bounds(0, np.concatenate([np.full(size, np.inf), np.ones(len(kinds))])), options={"time_limit": seconds, "mip_rel_gap": 0.002})
        if found.x is None:
            return {"value": 0.0, "parts": [], "use": [], "bound": None}
        chosen = [k for i, k in enumerate(kinds) if found.x[size + i] > 0.5]
        best = solve(spec, n, chosen, None)
        best["bound_with_these_parts_count"] = float(-found.mip_dual_bound) if found.mip_dual_bound is not None else None
        return best
    value = float(x[len(cols) - 1])
    use = [[cols[j][0], cols[j][1], float(x[j])] for j in range(len(cols)) if x[j] > 1e-7 * _scale(spec) and cols[j][0] != "product"]
    kinds = sorted({u[0] for u in use} - set(FREE))
    loss = (1 - n["extra_block"]) ** max(len(kinds) - 2, 0)
    return {"value": value * loss, "parts": kinds, "use": use, "areas": {a: float(x[len(cols) + k]) for k, a in enumerate(areas) if x[len(cols) + k] > 1e-7}, "prices": prices}


# ------------------------------------------------------------------ checks that do not use the solver

def broken_laws(spec, n) -> list[str]:
    """Parts that would make energy, or make order out of nothing. Sunlight and the sky are checked against what they bring."""
    c, issues = spec["case"], []
    for part, how, row in columns(spec, n):
        if part in ("product", "waste", "fall", "dump", "ambient", "sea"):
            continue
        energy = useful = 0.0
        opens = False
        for key, v in row.items():
            if key[0] == "Q":
                energy += v
                useful += v * (1 - c["air_" + key[2]] / key[1])
            elif key[0] == "E":
                energy += v
                useful += v
            elif key[0] == "H2":
                energy += v * LHV / HOURS
                useful += v * 32.6 / HOURS  # free energy of hydrogen, kWh/kg
            elif key[0] == "water" and part in ("osmosis", "distillation", "still"):
                useful += v * 1000 / HOURS * 0.00077  # least work to take fresh water out of the sea
            elif key[0] == "light":
                energy += v / 683
            elif key[0] == "area":
                opens = True
        p = "day" if "day" in how.split(" to ")[0] else "night"
        given = 0.0
        if opens:
            sun, air = (c["sun"] if key_day(row) else 0.0), c["air_day" if key_day(row) else "air_night"]
            down = SIGMA * air ** 4 - window(air) * (1 - c["sky_window"])
            # the sky: work that a cold black plate could give, an upper limit of Landsberg's kind
            t = min((k[1] for k in row if k[0] == "Q"), default=air)
            given = sun + (down + 20 * (air - t) if t < air and energy > sun else 0.0)  # a plate colder than the air also takes its heat
            most = max(SIGMA * t ** 4 - down, window(t) - c["sky_window"] * window(air), 0) + 20 * max(t - air, 0)
            if energy < -most - 1e-6:
                issues.append(f"{part}, {how}: sends {-energy:.1f} W/m2 and black physics allows {most:.1f}")
            useful -= sun + (max(SIGMA * air ** 4 - down, 0) if energy < 0 else 0)
        if part in ("condenser", "sorbent1", "sorbent3", "evaporation", "heat_store", "battery"):
            if part == "condenser":  # the heat comes with the vapour: at least its latent heat has to be taken away
                if energy < 0.6:
                    issues.append(f"{part}, {how}: condenses with too little cold")
                continue
            if part == "evaporation":
                continue  # dry air does the work; its floor is the wet bulb, set in the law
            useful = min(useful, 0)
        if part == "heat_store":
            continue  # gives back less heat and one step nearer to the air
        if energy > given + 1e-9 * max(1, given):
            issues.append(f"{part}, {how}: gives {energy:.4g} more than it takes")
        if useful > 1e-9 * max(1.0, c["sun"]):
            issues.append(f"{part}, {how}: gives {useful:.4g} W of work that nothing pays")
    return issues


def key_day(row) -> bool:
    return any(k[0] == "area" and k[2] == "day" for k in row)


def check_design(spec, n, value, use, tolerance=1e-6) -> list[str]:
    """Add up every balance of a device again, without the solver."""
    table = {(c[0], c[1]): c[2] for c in columns(spec, n)}
    total: dict[tuple, float] = {}
    areas: dict[str, dict[str, float]] = {}
    size = _scale(spec)
    for part, how, amount in [*use, ["product", "bundle", value]]:
        if (part, how) not in table:
            return [f"{part}, {how}: no such way of working"]
        if amount < 0:
            return [f"{part}, {how}: a negative amount"]
        for key, v in table[(part, how)].items():
            if key[0] == "area":
                areas.setdefault(key[1], {}).setdefault(key[2], 0.0)
                areas[key[1]][key[2]] += amount * v
            else:
                total[key] = total.get(key, 0.0) + amount * v
    caps, issues = limits(spec), []
    for key, v in total.items():
        slack = tolerance * size * (1000 if key[0] in ("light", "water", "H2") else 1)
        if key[0] == "Q" and abs(v) > slack or key[0] in ("E", "H2", "water", "light") and v < -slack or key[0] == "stream" and v > caps[key] + slack:
            issues.append(f"{key}: does not close by {v:.4g}")
    if sum(max(a.values()) for a in areas.values()) > spec["case"]["area"] * (1 + 1e-6) + 1e-9:
        issues.append("it needs more area than there is")
    return issues


def limit_from_prices(spec, n, prices: dict[str, float]) -> float | None:
    """What no mixture of the parts can pass, from the price of each balance. Any prices
    give a limit if no part earns more than it pays; that is checked here to one part in a million, not in exact arithmetic."""
    price = {_key(k): v for k, v in prices.items()}
    cols = columns(spec, n)
    slack = 0.0
    worth = 0.0
    kinds: dict[str, float] = {}
    for part, how, row in cols:
        if part == "product":
            worth = -sum(v * price.get(k, 0.0) for k, v in row.items())
            continue
        gain = sum(v * price.get(k, 0.0) for k, v in row.items() if k[0] not in ("area", "stream"))
        stream = [k for k in row if k[0] == "stream"]
        area = [k for k in row if k[0] == "area"]
        if stream:
            continue
        if area:
            key = area[0][1:]
            kinds[key] = max(kinds.get(key, 0.0), gain)  # the most that one m2 can earn in this period
        elif gain > 0:
            slack = max(slack, gain)
    if worth <= 0 or slack > 1e-6 * max(map(abs, price.values())) or any(v < -1e-9 for k, v in price.items() if k[0] in ("E", "H2", "water", "light")):
        return None
    best = max((sum(kinds.get((part, p), 0.0) for p in PERIODS) for part in APERTURES), default=0.0)
    total = best * spec["case"]["area"]
    for (_, t, p), cap in limits(spec).items():
        total += cap * max(price.get(("Q", t, p), 0.0), 0.0)
    return total / worth


def _key(text: str) -> tuple:
    return tuple(json.loads(text))


# ------------------------------------------------------------------ commands

def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def run(raw: Any, search: bool = True, seconds: float = 300.0) -> dict[str, Any]:
    spec, n = normalize(raw), nominal()
    result: dict[str, Any] = {"rivals": {}, "hands": {}}
    for field in ("rivals", "hands"):
        for name, parts in spec[field].items():
            r = solve(spec, n, parts)
            result[field][name] = {"value": r["value"], "parts": r["parts"], "use": r["use"], "prices": r["prices"]} if r["use"] else {"value": 0.0, "parts": [], "use": []}
    if search:
        everything = solve(spec, n)
        result["any_number_of_parts"] = {"value": everything["value"], "parts": everything["parts"], "prices": everything.get("prices", {})}
        result["best"] = solve(spec, n, most=spec["parts"], seconds=seconds)
    artifact = {"schema": SCHEMA, "spec": spec, "numbers_sha256": _digest(_FILE), "result": result,
                "limits": "Balances with published performances. Prices, sizes, weights, start and wear are not counted. A calculation, not a test."}
    artifact["sha256"] = _digest(artifact)
    return artifact


def verify(artifact: Any) -> list[str]:
    if not isinstance(artifact, dict) or artifact.get("schema") != SCHEMA:
        return ["not an artifact of this tool"]
    if artifact.get("numbers_sha256") != _digest(_FILE):
        return ["it was made with other numbers"]
    if artifact.get("sha256") != _digest({k: v for k, v in artifact.items() if k != "sha256"}):
        return ["the file was changed"]
    spec, n = normalize(artifact["spec"]), nominal()
    issues = broken_laws(spec, n)
    r = artifact["result"]
    designs = [(f"{field}, {name}", d) for field in ("rivals", "hands") for name, d in r[field].items()] + ([("best", r["best"])] if "best" in r else [])
    for name, d in designs:
        issues += [f"{name}: {i}" for i in check_design(spec, n, d["value"], d["use"])]
        if name == "best" and len(d["parts"]) > spec["parts"]:
            issues.append("best: too many kinds of parts")
        if set(d["parts"]) != {u[0] for u in d["use"]} - set(FREE):
            issues.append(f"{name}: the list of parts is not that of the device")
    if "best" in r and r["any_number_of_parts"]["prices"]:
        top = limit_from_prices(spec, n, r["any_number_of_parts"]["prices"])
        if top is None or top < r["any_number_of_parts"]["value"] * (1 - 1e-6) or top > r["any_number_of_parts"]["value"] * (1 + 1e-4):
            issues.append(f"the limit does not follow from the prices: {top}")
    return issues


def judge(artifact: Any, draws: int = 300, seed: int = 0) -> dict[str, Any]:
    """The same kinds of parts, sized again in every draw, against the best of the four strongest rivals in that same draw."""
    spec, r = normalize(artifact["spec"]), artifact["result"]
    rivals = sorted(r["rivals"], key=lambda k: -r["rivals"][k]["value"])[:4]
    hands = sorted(r["hands"], key=lambda k: -r["hands"][k]["value"])[:1]
    sets = {("rival", k): spec["rivals"][k] for k in rivals} | {("hand", k): r["hands"][k]["parts"] for k in hands if r["hands"][k]["parts"]}
    if r.get("best", {}).get("parts"):
        sets[("best", "best")] = r["best"]["parts"]
    rng, rows = random.Random(seed), []
    for _ in range(draws):
        n = drawn(rng)
        rows.append({k: solve(spec, n, v)["value"] for k, v in sets.items()})
    out: dict[str, Any] = {"draws": draws, "seed": seed, "rivals": rivals}
    for who, name in sets:
        if who == "rival":
            continue
        ratio = sorted(row[(who, name)] / max(max(row[("rival", k)] for k in rivals), 1e-12) for row in rows)
        out[who] = {"name": name, "median_gain": ratio[len(ratio) // 2] - 1, "ahead_in": sum(x > 1 for x in ratio) / len(ratio), "low": ratio[len(ratio) // 20] - 1}
        out[who]["wins"] = out[who]["median_gain"] >= 0.10 and out[who]["ahead_in"] >= 0.90
    if ("best", "best") in sets and hands and ("hand", hands[0]) in sets:
        ratio = sorted(row[("best", "best")] / max(row[("hand", hands[0])], 1e-12) for row in rows)
        out["best_over_hand"] = {"median_gain": ratio[len(ratio) // 2] - 1, "ahead_in": sum(x > 1 for x in ratio) / len(ratio)}
    return out


def explain(artifact: dict[str, Any]) -> str:
    r, lines = artifact["result"], []
    bundle = " + ".join(f"{v:g} {k}" for k, v in artifact["spec"]["want"]["products"].items())
    lines.append(f"Value: how many times it gives {bundle}")
    for field in ("rivals", "hands"):
        for name, d in sorted(r[field].items(), key=lambda x: -x[1]["value"]):
            lines.append(f"  {field[:-1]} {name}: {d['value']:.4g} with {', '.join(d['parts']) or 'nothing: it cannot'}")
    if "best" in r:
        b = r["best"]
        lines.append(f"BEST with at most {artifact['spec']['parts']} kinds of parts: {b['value']:.4g} with {', '.join(b['parts'])}")
        for part, how, amount in sorted(b["use"], key=lambda u: (u[0] in FREE, u[0], -u[2])):
            if part not in FREE:
                lines.append(f"      {part}, {how}: {amount:.4g}")
        lines.append(f"With any number of parts: {r['any_number_of_parts']['value']:.4g} with {', '.join(r['any_number_of_parts']['parts'])}. No mixture of this library passes it.")
        top = max((d["value"] for d in r["rivals"].values()), default=0)
        if top:
            lines.append(f"Against the best rival: {b['value'] / top - 1:+.1%}. Use `judge` before you say that it wins.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("laws")
    for name in ("run", "judge", "verify"):
        one = sub.add_parser(name)
        one.add_argument("file", type=Path)
        if name == "run":
            one.add_argument("--out", type=Path)
        if name == "judge":
            one.add_argument("--draws", type=int, default=300)
    args = parser.parse_args(argv)
    try:
        if args.command == "laws":
            print("\n".join(f"{k}: {v}" for k, v in PARTS.items()) + "\n\nProducts:\n" + "\n".join(f"{k}: {v}" for k, v in PRODUCTS.items()))
            return 0
        raw = json.loads(args.file.read_text(encoding="utf-8"))
        if args.command == "run":
            artifact = run(raw)
            if args.out:
                with args.out.open("x", encoding="utf-8") as handle:
                    json.dump(artifact, handle, allow_nan=False)
                    handle.write("\n")
            print(explain(artifact))
        elif args.command == "judge":
            print(json.dumps(judge(raw, args.draws), indent=1))
        else:
            issues = verify(raw)
            print("VERIFIED" if not issues else "NOT VERIFIED: " + "; ".join(issues[:10]))
            return int(bool(issues))
        return 0
    except ImportError:
        print("error: this tool needs NumPy and SciPy", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
