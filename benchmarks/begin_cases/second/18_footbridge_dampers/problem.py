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
        r = simulator.footbridge([tuple(v) for _, v in d], modal_mass=38000, natural_frequency=1.9,
                                 structural_damping=0.005)
    except ValueError:
        return 0.0
    broken = over(sum(v[0] for _, v in d), 760) + over(len(d), 3)
    return 10 / r["peak_amplification"] * math.exp(-50 * broken)


problem = {"name": "footbridge dampers",
           "parts": {"damper": {"mass": [20, 1500], "frequency": [1.2, 2.6], "damping_ratio": [0.005, 0.4]}},
           "score": score,
           "rivals": [[["damper", {}]], [["damper", {}], ["damper", {}], ["damper", {}]]],
           "most": 3, "ordered": False}
