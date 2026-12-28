import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
import simulator


def over(value, high):
    """Relative amount by which value is above high."""
    return max(0.0, value / high - 1)


def under(value, low):
    """Relative amount by which value is below low."""
    return max(0.0, 1 - value / low)



def score(d, mesh=None):
    layers = [tuple(p) for _, p in d]
    try:
        r = simulator.lining(layers, 1000, 25)
    except ValueError:
        return 0.0
    broken = (over(r["outside_temperature"], 70) + over(sum(t for t, _ in layers), 0.2)
              + over(len(layers), 4))
    return 10.0 / r["mass"] * math.exp(-50 * broken)


problem = {"name": "furnace blanket",
           "parts": {"layer": {"thickness": [0.002, 0.2], "density": [15, 500]}},
           "score": score,
           "rivals": [[["layer", {}]], [["layer", {}], ["layer", {}]]],
           "most": 4, "ordered": True}
