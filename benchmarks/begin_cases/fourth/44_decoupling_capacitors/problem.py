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
    try:
        r = simulator.rail([{"uF": v[0], "case": v[1]} for _, v in d], f_lo=1e5, f_hi=2e7)
    except ValueError:
        return 0.0
    if not d:
        return 0.0
    broken = (_over(r["z_peak"], 0.03) + _under(sum(v[0] for _, v in d), 80)
              + max(0, len(d) - 10))
    return 10 / r["area"] * math.exp(-50 * min(broken, 10))


problem = {"name": "decoupling_capacitors",
           "parts": {"capacitor": {"uF": [0.01, 150], "case": [1.0, 3.2]}},
           "score": score,
           "rivals": [[["capacitor", {}]] * 4,
                      [["capacitor", {}], ["capacitor", {"case": 1.0}], ["capacitor", {"case": 1.0}]]],
           "most": 10, "ordered": False}
