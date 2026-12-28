"""Hand-written search problem for this simulator."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
import simulator


def _over(value, limit):
    return max(0.0, value / limit - 1)


def _under(value, limit):
    return max(0.0, 1 - value / limit)


def score(d, mesh=1):
    layers = [{"type": kind, "thickness": v[0]} for kind, v in d]
    try:
        out = simulator.isolator(layers, 900, 49)
    except ValueError:
        return 0.0
    bad = _over(out["height"], 0.2) + _over(out["sag"], 0.015) + _over(out["plate_mass"], 300)
    return 0.1 / out["transmissibility"] * math.exp(-50 * bad)


problem = {"name": "machine_isolator",
           "parts": {"rubber": {"thickness": [0.01, 0.05]}, "steel": {"thickness": [0.005, 0.04]}},
           "score": score,
           "rivals": [[["rubber", {}]],
                      [["rubber", {}], ["rubber", {}]],
                      [["rubber", {}], ["steel", {}], ["rubber", {}]]],
           "most": 6, "ordered": True}
