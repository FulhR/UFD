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
    layers = [(kind, v[0]) for kind, v in d]
    try:
        r = simulator.pavement(layers, wheel_load=50e3, subgrade_modulus=40e6)
    except ValueError:
        return 0.0
    broken = (under(r["rutting_life"], 2e7) + over(r["stress_ratio"], 1)
              + under(sum(t for _, t in layers), 0.55) + over(len(d), 4)
              + sum(under(t, 0.04) for _, t in layers))
    return 100 / r["cost"] * math.exp(-50 * broken)


problem = {"name": "road pavement",
           "parts": {"asphalt": {"thickness": [0.04, 0.6]},
                     "crushed_stone": {"thickness": [0.04, 0.8]},
                     "gravel": {"thickness": [0.04, 1.2]}},
           "score": score,
           "rivals": [[["asphalt", {}]],
                      [["asphalt", {}], ["crushed_stone", {}]],
                      [["asphalt", {}], ["gravel", {}]]],
           "most": 4, "ordered": True}
