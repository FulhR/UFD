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
    if not d or len(d) > 1:
        return 0.0
    try:
        r = simulator.cyclone(*d[0][1], gas_flow=0.8, particle_density=1450)
    except ValueError:
        return 0.0
    broken = _over(r["pressure_drop"], 1100) + _over(r["inlet_velocity"], 22)
    return 1 / r["cut_size"] * math.exp(-50 * broken)


problem = {"name": "cyclone",
           "parts": {"cyclone": {"body_diameter": [0.4, 1.0], "inlet_height": [0.05, 1.0], "inlet_width": [0.03, 0.4],
                                 "outlet_diameter": [0.08, 0.8], "cylinder_height": [0.1, 2.3],
                                 "total_height": [0.5, 2.4]}},
           "score": score,
           "rivals": [[["cyclone", {}]]],
           "most": 1, "ordered": False}
