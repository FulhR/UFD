"""Hand-written search problem for this simulator."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
import simulator


def _over(value, limit):
    return max(0.0, value / limit - 1)


def _under(value, limit):
    return max(0.0, 1 - value / limit)


def score(d, mesh=1):
    try:
        out = simulator.flywheel([tuple(v) for _, v in d], 9000)
    except ValueError:
        return 0.0
    bad = _over(out["peak_stress"], 2.5e8) + _over(sum(v[0] for _, v in d), 0.35)
    return out["energy"] / out["mass"] / 1000 * math.exp(-50 * bad)


problem = {"name": "flywheel_disc",
           "parts": {"ring": {"width": [0.005, 0.3], "thickness": [0.01, 0.15]}},
           "score": score,
           "rivals": [[["ring", {}]], [["ring", {}], ["ring", {}]]],
           "most": 5, "ordered": True}
