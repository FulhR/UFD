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
    total = sum(p for _, (p,) in d)
    if total == 0:
        return 0.0
    scale = 2 / total                  # 500 mm is 2 dioptres
    if not 0 < scale < 1e3:
        return 0.0
    try:
        r = simulator.lens_group([(glass, p * scale) for glass, (p,) in d], diameter=60)
    except ValueError:
        return 0.0
    broken = _over(r.colour_shift, 0.2) + _over(len(d), 4)
    return 100 / r.mass * math.exp(-50 * broken)


problem = {"name": "achromat",
           "parts": {"crown": {"power": [-15, 15]}, "flint": {"power": [-15, 15]}},
           "score": score,
           "rivals": [[["crown", {}]], [["crown", {}], ["flint", {}]]],
           "most": 4, "ordered": False}
