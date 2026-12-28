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
    if len(d) != 1:
        return 0.0
    try:
        r = simulator.choke(*d[0][1], i_rms=8.0, i_peak=10.0)
    except ValueError:
        return 0.0
    broken = (_under(r["inductance"], 47) + _over(r["flux_density"], 0.32)
              + _over(r["copper_loss"], 2) + _over(r["fill"], 0.4))
    return 100 / r["weight"] * math.exp(-50 * min(broken, 10))


problem = {"name": "storage_choke",
           "parts": {"choke": {"turns": [2, 80], "gap": [0.0, 5], "leg": [3, 30],
                               "win_w": [2, 30], "win_h": [4, 60], "wire": [0.3, 4]}},
           "score": score,
           "rivals": [[["choke", {}]]],
           "most": 1, "ordered": False}
