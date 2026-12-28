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
    if not d:
        return 0.0
    coils = [simulator.Coil(*p) for _, p in d]
    try:
        r = simulator.coil_set(coils, current=2, half_zone=0.02)
    except ValueError:
        return 0.0
    broken = _under(r["field"], 5) + _over(r["ripple"], 0.1) + _over(len(d), 4)
    broken += sum(_under(c.radius, 0.06) for c in coils)
    return 1000 / r["wire"] * math.exp(-50 * broken)


problem = {"name": "field_coils",
           "parts": {"Coil": {"radius": [0.06, 0.2], "position": [-0.15, 0.15],
                              "turns": [1, 600]}},
           "score": score,
           "rivals": [[["Coil", {"position": 0}]], [["Coil", {}]] * 2],
           "most": 4, "ordered": False}
