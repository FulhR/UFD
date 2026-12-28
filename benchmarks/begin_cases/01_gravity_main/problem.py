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
    if not d:
        return 0.0
    total = sum(p[0] for _, p in d)
    lengths = [p[0] * 3000.0 / total for _, p in d]
    diameters = [p[1] for _, p in d]
    try:
        r = simulator.gravity_main(lengths, diameters, 0.095, points=mesh or 121)
    except ValueError:
        return 0.0
    broken = (under(r["delivery_head"], 18) + under(r["lowest_head"], 3)
              + over(r["top_velocity"], 3) + over(len(d), 3)
              + sum(over(x, 0.6) + under(x, 0.15) for x in diameters))
    return 1e6 / r["cost"] * math.exp(-50 * broken)


problem = {"name": "gravity main",
           "parts": {"stretch": {"lengths": [50, 3000], "diameters": [0.15, 0.6]}},
           "score": score,
           "rivals": [[["stretch", {}]], [["stretch", {}], ["stretch", {}]]],
           "most": 3, "ordered": True}
