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
    if len(d) != 1:
        return 0.0
    try:
        out = simulator.hot_water_tank(*d[0][1], 75, 12)
    except ValueError:
        return 0.0
    bad = _under(out["volume"], 3000) + _over(out["price"], 3800)
    return 10 / out["heat_loss"] * math.exp(-50 * bad)


problem = {"name": "hot_water_tank",
           "parts": {"tank": {"diameter": [0.5, 4], "height": [0.3, 1.4], "insulation": [0.01, 1.0]}},
           "score": score,
           "rivals": [[["tank", {}]]],
           "most": 1, "ordered": False}
