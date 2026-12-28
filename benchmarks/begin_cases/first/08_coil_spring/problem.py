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
    if len(d) != 1:
        return 0.0
    try:
        r = simulator.compression_spring(*d[0][1], force=600)
    except ValueError:
        return 0.0
    broken = (over(r["rate"], 32) + under(r["rate"], 28) + over(r["stress"], 800)
              + over(r["outside"], 36) + over(r["free_length"], 56) + under(r["index"], 5))
    return 100.0 / r["mass"] * math.exp(-50 * broken)


problem = {"name": "coil spring",
           "parts": {"spring": {"wire": [1, 10], "coil": [8, 60], "turns": [1, 25]}},
           "score": score,
           "rivals": [[["spring", {}]]],
           "most": 1, "ordered": False}
