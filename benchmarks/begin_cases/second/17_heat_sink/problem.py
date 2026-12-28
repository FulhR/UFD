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
    if len(d) != 1:
        return 0.0
    spacing, thickness, height = d[0][1]
    try:
        r = simulator.heat_sink(spacing, thickness, height, power=35, ambient=40, width=0.12, length=0.20)
    except ValueError:
        return 0.0
    broken = over(height, 0.045) + under(thickness, 0.0012)
    return 10 / (r.temperature - 40) * math.exp(-50 * broken)


problem = {"name": "heat sink",
           "parts": {"heat_sink": {"spacing": [0.001, 0.05], "fin_thickness": [0.0012, 0.02],
                                   "fin_height": [0.002, 0.045]}},
           "score": score,
           "rivals": [[["heat_sink", {}]]],
           "most": 1, "ordered": True}
