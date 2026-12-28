import math
import sys
from pathlib import Path

sys.modules.pop("simulator", None)
sys.path.insert(0, str(Path(__file__).parent))
import simulator


def _over(value, limit):
    return max(0.0, value / limit - 1)


def _under(value, limit):
    return max(0.0, 1 - value / limit)


def score(d, mesh=1):
    if not d or len(d) > 4:
        return 0.0
    try:
        r = simulator.horn([getattr(simulator, kind)(*v) for kind, v in d], 800.0, 8000.0, throat_radius=0.0127)
    except ValueError:
        return 0.0
    broken = _under(r.worst_transmission, 0.85) + _over(r.mouth_radius, 0.1)
    return 0.1 / r.length * math.exp(-50 * broken)


problem = {"name": "horn",
           "parts": {"Cone": {"length": [0.015, 0.3], "end_radius": [0.008, 0.1]},
                     "Exponential": {"length": [0.015, 0.3], "end_radius": [0.008, 0.1]}},
           "score": score,
           "rivals": [[["Cone", {}]], [["Exponential", {}]]],
           "most": 4, "ordered": True}
