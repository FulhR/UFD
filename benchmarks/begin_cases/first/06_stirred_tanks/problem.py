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
    volumes = [p[0] for _, p in d]
    temperatures = [p[1] for _, p in d]
    try:
        x = simulator.conversion(volumes, temperatures, 2.5)
    except ValueError:
        return 0.0
    broken = (over(sum(volumes), 5) + over(len(d), 3)
              + sum(over(t, 403.15) + under(t, 293.15) for t in temperatures))
    return x * math.exp(-50 * broken)


problem = {"name": "stirred tanks",
           "parts": {"tank": {"volumes": [0.05, 5], "temperatures": [293.15, 403.15]}},
           "score": score,
           "rivals": [[["tank", {}]], [["tank", {}], ["tank", {}]]],
           "most": 3, "ordered": True}
