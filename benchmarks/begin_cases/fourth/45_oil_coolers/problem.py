import math
import sys
from pathlib import Path

sys.modules.pop("simulator", None)
sys.path.insert(0, str(Path(__file__).parent))
import simulator

sys.path.pop(0)


def _over(value, limit):
    return max(0.0, value / limit - 1)


def _under(value, limit):
    return max(0.0, 1 - value / limit)


def score(d, mesh=1):
    if not d:
        return 0.0
    try:
        r = simulator.cooling_train([getattr(simulator, k)(*v) for k, v in d],
                                    oil_flow=6.0, oil_inlet=95.0)
    except ValueError:
        return 0.0
    # temperatures relative to the coldest water, 6 degC
    broken = (_over(r.outlet_temp - 6, 20 - 6) + _over(r.return_temp - 6, 45 - 6)
              + max(0, len(d) - 4))
    return 1e4 / r.yearly_cost * math.exp(-50 * min(broken, 10))


problem = {"name": "oil_coolers",
           "parts": {"TowerCooler": {"area": [1, 300], "water": [0.5, 60]},
                     "ChilledCooler": {"area": [1, 300], "water": [0.2, 60]}},
           "score": score,
           "rivals": [[["ChilledCooler", {}]],
                      [["TowerCooler", {}], ["ChilledCooler", {}]]],
           "most": 4, "ordered": True}
