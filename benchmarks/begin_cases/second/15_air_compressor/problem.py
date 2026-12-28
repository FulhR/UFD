import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
import simulator


def over(value, limit):
    """Relative violation of value <= limit."""
    return max(0.0, value / limit - 1)


def under(value, limit):
    """Relative violation of value >= limit."""
    return max(0.0, 1 - value / limit)


def score(d, mesh):
    try:
        r = simulator.compressor([v[0] for _, v in d], [v[1] for _, v in d], flow=0.6, inlet_temperature=293.15)
    except ValueError:
        return 0.0
    broken = (under(r["delivery_pressure"], 25e5) + over(r["hottest"], 433.15)
              + over(r["delivery_temperature"], 308.15))
    return 1e5 / r["yearly_cost"] * math.exp(-50 * broken)


problem = {"name": "air compressor",
           "parts": {"stage": {"ratio": [1.1, 10], "area": [0.5, 60]}},
           "score": score,
           "rivals": [[["stage", {}]], [["stage", {}], ["stage", {}]]],
           "most": 6, "ordered": True}
