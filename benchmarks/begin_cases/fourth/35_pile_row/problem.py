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
    try:
        out = simulator.check_piles([simulator.Pile(*v) for _, v in d], 2400, 3000)
    except ValueError:
        return 0.0
    bad = _under(out.safety, 2.5) + _under(out.spacing, 3)
    return 10 / out.concrete * math.exp(-50 * bad)


problem = {"name": "pile_row",
           "parts": {"Pile": {"x": [-4, 4], "diameter": [0.15, 0.9], "length": [4, 25]}},
           "score": score,
           "rivals": [[["Pile", {}]] * 2, [["Pile", {}]] * 4,
                      [["Pile", {"diameter": 0.4}]] * 6],
           "most": 8, "ordered": False}
