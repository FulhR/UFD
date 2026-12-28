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
    if not d or len(d) > 3:
        return 0.0
    try:
        r = simulator.ro_train([{"membrane": kind, "area": v[0], "boost": v[1]} for kind, v in d],
                               feed_flow=100, feed_salinity=10, temperature=20)
    except ValueError:
        return 0.0
    broken = (_under(r["product_flow"], 75) + _over(r["product_salinity"], 0.4)
              + _over(r["peak_pressure"], 60) + _over(sum(v[0] for _, v in d), 3000))
    return 1 / r["specific_energy"] * math.exp(-50 * broken)


problem = {"name": "desalination",
           "parts": {"tight": {"area": [50, 3000], "boost": [0, 60]},
                     "loose": {"area": [50, 3000], "boost": [0, 60]}},
           "score": score,
           "rivals": [[["tight", {}]], [["loose", {}]]],
           "most": 3, "ordered": True}
