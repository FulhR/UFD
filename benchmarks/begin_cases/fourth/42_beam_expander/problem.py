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
        r = simulator.trace_beam([(k, v[0]) for k, v in d], w0=0.5, wavelength=1.064e-3)
    except ValueError:
        return 0.0
    broken = (_under(r["radius"], 2.45) + _over(r["radius"], 2.55)
              + _over(abs(r["curvature"]), 0.05) + max(0, len(d) - 3))
    return 100 / max(r["length"], 1.0) * math.exp(-50 * min(broken, 10))


problem = {"name": "beam_expander",
           "parts": {"lens": {"P": [-40, 40]}, "gap": {"d": [0, 400]}},
           "score": score,
           "rivals": [[["lens", {}], ["gap", {}], ["lens", {}]],
                      [["lens", {"P": 40}], ["gap", {}], ["lens", {}]]],
           "most": 3, "ordered": True}
