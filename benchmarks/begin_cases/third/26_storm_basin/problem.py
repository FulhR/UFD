"""The same problem written by hand for a search that maximizes."""
import importlib
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
simulator = importlib.import_module("simulator")


def _over(value, limit):
    return max(0.0, value / limit - 1)


def _under(value, limit):
    return max(0.0, 1 - value / limit)


def score(d, mesh=1):
    openings = [getattr(simulator, kind)(*p) for kind, p in d]
    try:
        r = simulator.route_storms(openings, floor_area=6000)
    except ValueError:
        return 0.0
    broken = _over(r["small_release"], 0.15) + _over(r["large_release"], 1.1)
    broken += _over(len(d), 3)
    for kind, p in d:
        if kind == "Orifice":
            broken += _under(p[0], 0.1) + _over(p[0], 0.4)
        else:
            broken += _over(p[0], 5)
    return 1 / r["max_level"] * math.exp(-50 * broken)


problem = {"name": "storm_basin",
           "parts": {"Orifice": {"diameter": [0.1, 0.4], "invert": [0, 3]},
                     "Weir": {"length": [0.05, 5], "crest": [0, 3]}},
           "score": score,
           "rivals": [[["Orifice", {}]], [["Orifice", {"invert": 0}], ["Weir", {}]]],
           "most": 3, "ordered": False}
