import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
import simulator


def over(value, high):
    """Relative amount by which value is above high."""
    return max(0.0, value / high - 1)


def under(value, low):
    """Relative amount by which value is below low."""
    return max(0.0, 1 - value / low)


PARTS = {"pipe": {"length": [0.01, 0.7], "diameter": [0.04, 0.16]},
         "resonator": {"neck_diameter": [0.01, 0.04], "neck_length": [0.01, 0.06],
                       "volume": [1e-4, 1.5e-3]}}


def score(d, mesh=None):
    if not d:
        return 0.0
    elements = [dict(zip(PARTS[kind], p), type=kind) for kind, p in d]
    try:
        r = simulator.silencer(elements, 350, 120, 480, points=mesh or 101)
    except ValueError:
        return 0.0
    broken = (over(sum(e.get("length", 0.0) for e in elements), 0.7) + over(len(d), 5)
              + sum(over(e[n], hi) + under(e[n], lo)
                    for e in elements for n, (lo, hi) in PARTS[e["type"]].items() if n != "length"))
    return max(0.0, r["lowest_loss"]) * math.exp(-50 * broken)


problem = {"name": "exhaust silencer",
           "parts": PARTS,
           "score": score,
           "rivals": [[["pipe", {"diameter": 0.16}]],
                      [["pipe", {"diameter": 0.16}], ["pipe", {"diameter": 0.04}], ["pipe", {"diameter": 0.16}]],
                      [["resonator", {}], ["pipe", {}], ["resonator", {}]]],
           "most": 5, "ordered": True}
