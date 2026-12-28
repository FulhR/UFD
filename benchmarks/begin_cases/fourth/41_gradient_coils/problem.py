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
        r = simulator.gradient_coils([simulator.Winding(*v) for _, v in d], current=5.0)
    except ValueError:
        return 0.0
    broken = (_under(r["gradient"], 100) + _over(r["nonlinearity"], 1.5)
              + _over(r["offset"], 0.05) + max(0, len(d) - 4))
    return 1 / max(r["power"], 1e-3) * math.exp(-50 * min(broken, 10))


problem = {"name": "gradient_coils",
           "parts": {"Winding": {"radius": [30, 80], "z": [-60, 60], "turns": [-60, 60]}},
           "score": score,
           "rivals": [[["Winding", {}], ["Winding", {}]],
                      [["Winding", {"radius": 30}], ["Winding", {"radius": 30}]]],
           "most": 4, "ordered": False}
