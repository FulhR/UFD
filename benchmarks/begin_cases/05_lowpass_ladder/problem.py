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


PARTS = {"L": {"value": [20, 1500]}, "C": {"value": [5, 600]}}


def score(d, mesh=None):
    if not d:
        return 0.0
    try:
        r = simulator.ladder_losses([(kind, p[0]) for kind, p in d], 30, 58, points=mesh or 60)
    except ValueError:
        return 0.0
    broken = (over(r.passband_loss, 0.4) + over(len(d), 5)
              + sum(over(p[0], PARTS[k]["value"][1]) + under(p[0], PARTS[k]["value"][0]) for k, p in d))
    return max(0.0, r.stopband_loss) * math.exp(-50 * broken)


problem = {"name": "lowpass ladder",
           "parts": PARTS,
           "score": score,
           "rivals": [[["C", {}], ["L", {}], ["C", {}]], [["L", {}], ["C", {}], ["L", {}]]],
           "most": 5, "ordered": True}
