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
    if not d or len(d) > 5:
        return 0.0
    try:
        r = simulator.shielded_magnet([simulator.Coil(*v) for _, v in d], fence_distance=2.5, current_density=3.0)
    except ValueError:
        return 0.0
    broken = _under(r["centre_field"], 0.3) + _over(r["fringe_field"], 5e-5)
    return 1e4 / r["power"] * math.exp(-50 * broken)


problem = {"name": "shielded_magnet",
           "parts": {"coil": {"radius": [0.25, 0.8], "position": [-0.5, 0.5], "ampere_turns": [-2e5, 2e5]}},
           "score": score,
           "rivals": [[["coil", {}]], [["coil", {"position": 0.0}], ["coil", {"position": 0.0}]]],
           "most": 5, "ordered": False}
