"""Draw the problems of COMBINE_PROTOCOL.md. The seed is the commit that froze the tool, so nobody chooses them.

  python -m benchmarks.combine_cases COMMIT      writes benchmarks/combine/problems.json
"""
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "universal-form-discovery"))
from tools import ufd_combine as tool  # noqa: E402

OUT = Path(__file__).resolve().parent / "combine" / "problems.json"
POOL = None
AMOUNT = {"electricity": 10, "cooling": 40, "heat": 40, "hydrogen": 3, "water": 30, "light": 3000}


def sources(case):
    """Ways of getting electricity that are sold or in service today."""
    out = {}
    if case["sun"]:
        out |= {"silicon panels": ["pv", "battery"], "concentrator cells": ["cpv", "battery"], "trough and organic cycle": ["trough", "organic_cycle", "heat_store"],
                "trough and Stirling": ["trough", "stirling", "heat_store"], "dish and Stirling": ["dish", "stirling", "battery"]}
    if case["waste"]:
        heat = {"organic cycle": ["organic_cycle"], "thermoelectric modules": ["thermoelectric"], "Stirling engine": ["stirling"]}
        # With both sources anybody would put one machine on each, side by side.
        out = heat | out | {f"{a} beside {b}": [*x, *y] for a, x in out.items() for b, y in heat.items()}
    return out


def ordinary(product, case, want):
    """What somebody would buy today for each product. Written before the draw."""
    power, out = sources(case), {}

    def each(name, *parts):
        for source, first in power.items():
            out[f"{source}, {name}"] = [*first, *parts]
    if product == "electricity":
        out = dict(power)
    elif product == "cooling":
        each("compressor", "compressor", "heat_store")
        each("absorption", "absorption", "heat_store")
        if case["salt_water"]:
            each("compressor with cooling tower", "compressor", "evaporation", "osmosis")
        if case["sun"]:
            out |= {"vacuum collector, absorption, panels": ["vacuum", "absorption", "pv", "battery", "heat_store"], "flat collector, adsorption, panels": ["flat", "adsorption", "pv", "battery", "heat_store"],
                    "trough, two effects, panels": ["trough", "absorption2", "pv", "battery", "heat_store"]}
        out["white roof"] = ["sky_white"]
    elif product == "heat":
        each("heat pump", "compressor", "heat_store")
        if case["sun"]:
            out |= {f"{c} collector and store": [c, "heat_store"] for c in ("flat", "vacuum", "trough", "dish")}
        out["heat used directly"] = ["heat_store"]
    elif product == "hydrogen":
        each("alkaline electrolyser", "alkaline")
        each("PEM electrolyser", "pem")
    elif product == "water" and case["salt_water"]:
        each("reverse osmosis", "osmosis")
        each("distillation", "distillation")
        if case["sun"]:
            out |= {"still": ["still"], "vacuum collector, distillation, panels": ["vacuum", "distillation", "pv"]}
    elif product == "water":
        each("compressor and cold plate", "compressor", "condenser")
        each("sorbent", "sorbent1")
        out["plate that faces the sky"] = ["sky_cover", "condenser", "thermoelectric"]
        if case["sun"]:
            out |= {"flat collector, sorbent, panels": ["flat", "sorbent1", "pv"], "vacuum collector, sorbent, panels": ["vacuum", "sorbent1", "pv"]}
    elif product == "light":
        each("lamps", "led")
        if case["sun"] and want["light_when"] == "day":
            out["light guide"] = ["fibre"]
    return out


def problem(rng):
    kind = rng.choice(["sun", "waste", "sun and waste"])
    humid, air, sea = rng.uniform(0.15, 0.85), rng.uniform(278, 316), rng.random() < 0.4
    case = {"area": 1.0, "sun": round(rng.uniform(250, 750)) if "sun" in kind else 0, "direct": round(rng.uniform(0.3, 0.85), 2), "air_day": round(air),
            "air_night": round(air - rng.uniform(3, 18)), "humidity_day": round(humid, 2), "humidity_night": round(min(humid + 0.1, 0.95), 2),
            "sky_window": round(0.1 + 0.6 * humid, 2), "waste": round(rng.uniform(100, 1000)) if "waste" in kind else 0, "waste_from": round(rng.uniform(340, 800)),
            "salt_water": sea, "sea": round(rng.uniform(280, 300)) if sea else 0}
    products = rng.sample(sorted(AMOUNT), 1 if rng.random() < 0.4 else 2)
    want = {"products": {p: float(f"{(1 if p == 'water' and not sea else AMOUNT[p]) * 2 ** rng.uniform(-1, 1):.2g}") for p in products},
            "cold": rng.choice([263, 275, 280, 288]), "hot": rng.choice([340, 365, 400, 450, 520]), "light_when": rng.choice(["day", "night"])}
    rows = [ordinary(p, case, want) for p in products]
    # Anybody can add a battery and a tank to an ordinary solution, so every rival has both.
    rows = [{name: sorted({*parts, "battery", "heat_store"}) for name, parts in row.items()} for row in rows]
    rivals = rows[0] if len(rows) == 1 else {f"{a} + {b}": sorted(set(x) | set(y)) for a, x in rows[0].items() for b, y in rows[1].items()}
    # A rival whose parts are all in another rival cannot beat it, so only the largest sets are kept.
    rivals = {k: v for k, v in rivals.items() if not any(set(v) < set(w) for w in rivals.values())}
    rivals = {k: v for i, (k, v) in enumerate(rivals.items()) if v not in list(rivals.values())[:i]}
    return {"name": " and ".join(products) + " from " + kind, "case": case, "want": want, "parts": rng.randint(3, 6), "rivals": rivals}


def value(job):
    return tool.solve(tool.normalize(job[0]), tool.nominal(), job[1])


def draw(seed, count=12):
    rng, out = random.Random(seed), []
    while len(out) < count:
        raw = problem(rng)
        # The best rival must be able to do it at all, or there is nothing to compare with.
        best = max(POOL.map(value, [(raw, parts) for parts in raw["rivals"].values()], chunksize=4), key=lambda r: r["value"])
        if best["value"] > 1e-3:
            raw["parts"] = max(raw["parts"], len(best["parts"]))  # nobody gets fewer kinds of parts than the best rival uses
            out.append(raw)
    return out


if __name__ == "__main__":
    POOL = ProcessPoolExecutor()
    OUT.write_text(json.dumps({"seed": sys.argv[1], "problems": draw(sys.argv[1])}, indent=1) + "\n", encoding="utf-8")
    print("\n".join(f"{i + 1}. {p['name']}: {p['want']['products']}, at most {p['parts']} kinds of parts" for i, p in enumerate(json.loads(OUT.read_text())["problems"])))
