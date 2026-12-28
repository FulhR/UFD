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
    total = sum(v[0] for _, v in d)
    try:
        out = simulator.hoist_rope([v[0] * 1600 / total for _, v in d],
                                   [v[1] for _, v in d], 18000, 1.2)
    except (ValueError, ZeroDivisionError):
        return 0.0
    return 1e4 / out.rope_mass * math.exp(-50 * _under(out.safety_factor, 6.5))


problem = {"name": "hoist_rope",
           "parts": {"piece": {"length": [50, 1600], "diameter": [0.02, 0.07]}},
           "score": score,
           "rivals": [[["piece", {}]], [["piece", {}], ["piece", {}]]],
           "most": 4, "ordered": True}
