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
    layers = [getattr(simulator, kind)(*v) for kind, v in d]
    try:
        r = simulator.absorber(layers, lowest=250, highest=2000)
    except ValueError:
        return 0.0
    broken = (over(sum(x.thickness for x in layers), 0.09) + over(len(d), 4)
              + sum(under(x.thickness, 0.01) for x in layers))
    return max(0.0, r.mean_absorption) * math.exp(-50 * broken)


problem = {"name": "wall absorber",
           "parts": {"Wool": {"thickness": [0.01, 0.15], "resistivity": [14000, 25000]},
                     "AirGap": {"thickness": [0.01, 0.15]}},
           "score": score,
           "rivals": [[["Wool", {}]], [["Wool", {}], ["AirGap", {}]]],
           "most": 4, "ordered": True}
