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
        # Same total capacitance for every design: 10 microfarad.
        k = 1e-5 / sum(v[1] for _, v in d)
        r = simulator.cpe_network([v[0] for _, v in d], [k * v[1] for _, v in d], 20, 5000, -45)
    except ValueError:
        return 0.0
    broken = 0.0
    return 10 / r["phase_error"] * math.exp(-50 * broken)


problem = {"name": "constant_phase",
           "parts": {"branch": {"resistor": [1, 1e5], "capacitor": [1e-8, 1e-5]}},
           "score": score,
           "rivals": [[["branch", {}]]],
           "most": 4, "ordered": False}
