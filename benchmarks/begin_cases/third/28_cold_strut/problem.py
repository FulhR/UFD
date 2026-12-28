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
    positions = [p[0] for _, p in d]
    temperatures = [p[1] for _, p in d]
    try:
        r = simulator.strut_load(positions, temperatures, length=0.3, section=0.0004)
    except ValueError:
        return 0.0
    broken = _over(len(d), 2) + sum(_under(t, 15) for t in temperatures)
    return 100 / r["power"] * math.exp(-50 * broken)


problem = {"name": "cold_strut",
           "parts": {"clamp": {"position": [0.005, 0.295], "temperature": [15, 290]}},
           "score": score,
           "rivals": [[["clamp", {}]], [["clamp", {}]] * 2],
           "most": 2, "ordered": False}
