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
    layers = [tuple(p) for _, p in d]
    if not layers:
        return 0.0
    try:
        r = simulator.run_bed(layers, velocity=0.8)
    except ValueError:
        return 0.0
    broken = _under(r["conversion"], 0.95) + _over(sum(h for h, _ in layers), 3)
    broken += sum(_under(h, 0.3) for h, _ in layers)
    return 100 / r["pressure_drop"] * math.exp(-50 * broken)


problem = {"name": "catalyst_bed",
           "parts": {"layer": {"depth": [0.3, 5], "pellet": [0.5, 30]}},
           "score": score,
           "rivals": [[["layer", {}]], [["layer", {}]] * 2],
           "most": 5, "ordered": True}
