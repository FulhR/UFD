"""Devices written by hand with the original method (references/OUTCOME.md), before the experimental tool ran on these problems.

  python -m benchmarks.combine.hands        results and, for the best one, the price of each balance
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "universal-form-discovery"))
from tools import ufd_combine as tool  # noqa: E402

SHORT = {"orc": "organic_cycle", "store": "heat_store", "hp": "compressor", "teg": "thermoelectric", "soec": "steam_electrolysis", "ro": "osmosis",
         "cold": "condenser", "vac": "vacuum", "glass": "pvt_glass", "med": "distillation", "evap": "evaporation"}
FIRST = {
    1: ["pv led store orc hp battery", "pvt led store orc hp battery", "pv vac led store orc", "fibre led store hp vac", "cpv led store hp orc", "pv led transformer store orc", "glass led store hp orc", "split led store orc"],
    2: ["sorbent1 orc", "sorbent1 orc transformer", "sorbent1 orc hp", "sorbent1 teg hp", "sorbent3 orc hp", "sorbent1 orc transformer hp"],
    3: ["orc hp cold", "stirling hp cold orc", "orc absorption2 cold", "orc absorption2 absorption cold", "sorbent3 orc", "sorbent3 sorbent1 orc", "sorbent3 orc hp cold stirling", "sky_cover absorption2 cold orc"],
    4: ["pv orc stirling ro store", "pvt orc stirling ro store", "pvt med ro orc stirling", "cpv orc stirling ro store", "pv orc stirling ro med", "pvt orc stirling ro teg store"],
    5: ["pv orc alkaline", "pv orc transformer soec", "pv orc hp soec", "pvt orc hp soec", "pvt orc transformer soec", "split orc soec", "pv vac orc soec", "pv trough orc soec", "pvt orc alkaline"],
    6: ["pv led alkaline", "cpv led soec hp", "split led soec", "pv trough led soec", "cpv trough led soec", "fibre cpv soec hp", "pvt led soec hp", "pv led soec hp store"],
    7: ["orc led store", "orc led store battery", "orc teg led store", "orc led store evap ro", "orc teg led store battery"],
    8: ["pv battery", "pvt battery", "pvt battery orc", "pvt battery teg", "vac orc store", "glass orc battery store", "cpv orc battery store"],
    9: ["pvt ro soec hp", "cpv ro soec hp", "split ro soec", "pv trough ro soec", "glass med ro soec hp", "pvt med ro soec hp", "cpv med ro soec hp"],
    10: ["orc hp store", "ammonia orc store", "ammonia hp orc store", "absorption hp orc store", "adsorption hp orc store", "sky_cover hp orc store", "adsorption absorption hp orc store"],
    11: ["pv battery alkaline", "pvt battery soec hp", "cpv battery soec hp", "split battery soec", "cpv trough battery soec", "cpv battery soec hp orc", "pvt battery soec hp store"],
    12: ["pv led battery", "cpv led battery", "pvt led battery", "split led battery", "cpv led orc", "trough led orc"],
}
SECOND = {  # written after seeing the results, the flows and the prices of the first ones
    1: ["cpv pvt led store hp orc battery", "cpv led store hp orc teg battery", "cpv pv led store hp orc", "cpv led store hp orc transformer", "cpv dish led store hp orc"],
    2: ["sorbent1 orc hp sky_cover", "sorbent1 orc hp sorbent3", "sorbent1 orc hp teg", "sorbent1 orc hp salt_engine", "sorbent1 orc hp store"],
    3: ["stirling hp cold orc absorption2", "sky_cover hp cold orc stirling", "absorption2 hp cold orc", "absorption hp cold orc stirling", "stirling absorption2 cold orc sky_cover"],
    4: ["pvt orc stirling ro teg sky_cover", "pvt cpv orc stirling ro teg", "pvt orc stirling ro teg med", "pvt orc stirling ro teg battery", "pvt trough orc stirling ro teg"],
    5: ["pvt orc hp transformer soec", "pvt cpv orc hp soec", "pvt orc hp soec teg", "pvt trough orc hp soec", "pvt vac orc hp soec"],
    6: ["pvt trough led soec hp", "pvt vac led soec hp", "pvt fibre led soec hp", "pvt orc led soec hp", "pvt cpv led soec hp"],
    7: ["orc teg led store battery", "orc teg led store battery sky_cover", "orc led store battery sky_cover", "orc led store battery sky_white", "orc teg led battery adsorption"],
    8: ["pvt battery sky_cover teg", "pvt cpv battery", "pvt vac orc battery", "pvt glass orc battery store", "pvt trough orc battery store"],
    9: ["pvt trough ro soec hp", "pvt vac ro soec hp", "pvt glass med ro soec hp", "pvt vac med ro soec hp", "pvt cpv ro soec hp"],
    10: ["sky_cover ammonia hp orc store", "sky_cover adsorption hp orc store", "sky_cover sky_white hp orc store", "sky_cover hp orc store battery", "sky_cover teg hp orc store battery"],
    11: ["pvt trough battery soec hp", "pvt vac battery soec hp", "pvt battery soec hp sky_cover orc", "pvt battery soec hp orc", "pvt cpv battery soec hp"],
    12: ["fibre pv battery", "fibre cpv battery", "fibre pvt battery", "pv led orc", "pv led store"],
}


def parts(text):
    return [SHORT.get(p, p) for p in text.split()]


def problems():
    return json.loads((Path(__file__).parent / "problems.json").read_text(encoding="utf-8"))["problems"]


def hands(number, raw):
    out = {t: parts(t) for t in FIRST[number] + SECOND.get(number, [])}
    for name, p in out.items():
        if len(p) > raw["parts"]:
            raise SystemExit(f"{number}, {name}: too many kinds of parts")
    return out


def one(number):
    raw = problems()[number - 1]
    r = tool.run(raw | {"hands": hands(number, raw)}, search=False)["result"]
    lines = [f"{number}. {raw['name']}, at most {raw['parts']}"]
    top = max(r["rivals"].items(), key=lambda x: x[1]["value"])
    lines.append(f"  RIVAL {top[1]['value']:.4g} {top[0]}: {top[1]['parts']}")
    rank = sorted(r["hands"].items(), key=lambda x: -x[1]["value"])
    lines += [f"  {d['value']:.4g} {name} -> uses {' '.join(d['parts'])}" for name, d in rank]
    best = rank[0][1]
    if "-v" not in sys.argv:
        return "\n".join(lines[:6])
    lines += ["    " + "; ".join(f"{u[0]}, {u[1]}: {u[2]:.3g}" for u in best["use"] if u[0] not in ("fall",))]
    price = best.get("prices", {})
    base = max(abs(v) for k, v in price.items()) if price else 1
    lines += ["    prices: " + ", ".join(f"{k} {v / base:.2f}" for k, v in price.items() if json.loads(k)[0] in ("E", "H2", "water", "light", "Q") and (json.loads(k)[0] != "Q" or json.loads(k)[1] in (263, 260, 275, 280, 285, 300, 320, 340, 360, 380, 400, 430, 500, 600)))]
    return "\n".join(lines)


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        print("\n".join(pool.map(one, range(1, 13))))
