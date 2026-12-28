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
        r = simulator.stack_to_circular([(kind, *v) for kind, v in d], 450, 700)
    except ValueError:
        return 0.0
    broken = 0.0
    return 0.01 / max(r["wrong_hand"], 1e-12) * math.exp(-50 * broken)


problem = {"name": "circular_polarizer",
           "parts": {"quartz": {"thickness": [0.2, 0.8], "angle": [-90, 90]},
                     "mgf2": {"thickness": [0.2, 0.8], "angle": [-90, 90]}},
           "score": score,
           "rivals": [[["quartz", {}], ["mgf2", {}]], [["quartz", {}]], [["mgf2", {}]]],
           "most": 3, "ordered": True}
