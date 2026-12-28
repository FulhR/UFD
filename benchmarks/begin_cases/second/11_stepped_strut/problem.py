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


LENGTH = 1.8


def score(d, mesh):
    lengths = [v[0] for _, v in d]
    diameters = [v[1] for _, v in d]
    scale = LENGTH / sum(lengths)
    try:
        r = simulator.strut([scale * x for x in lengths], diameters)
    except ValueError:
        return 0.0
    # The load grows with the square of the volume, so this is the gain over a plain rod of the same volume.
    plain = math.pi ** 2 * 210e9 * (r["volume"] / LENGTH) ** 2 / (4 * math.pi) / LENGTH ** 2
    return r["buckling_load"] / plain * math.exp(-50 * over(len(d), 5))


problem = {"name": "stepped strut",
           "parts": {"step": {"length": [0.03, 1.8], "diameter": [0.008, 0.06]}},
           "score": score,
           "rivals": [[["step", {}]], [["step", {}], ["step", {}], ["step", {}]]],
           "most": 5, "ordered": True}
