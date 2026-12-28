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
    line = [getattr(simulator, kind)(*v) for kind, v in d]
    try:
        out = simulator.compression_line(line, 2.5, 295.15, 303.15)
    except ValueError:
        return 0.0
    bad = _under(out["delivery_pressure"], 25) + _over(out["hottest"], 433.15)
    return 1000 / out["shaft_power"] * math.exp(-50 * bad) if out["shaft_power"] > 0 else 0.0


problem = {"name": "air_compressor_train",
           "parts": {"Stage": {"ratio": [1.05, 8]}, "Cooler": {"effectiveness": [0.3, 0.99]}},
           "score": score,
           "rivals": [[["Stage", {}]],
                      [["Stage", {}], ["Cooler", {}], ["Stage", {}]],
                      [["Stage", {}], ["Cooler", {}], ["Stage", {}], ["Cooler", {}], ["Stage", {}]]],
           "most": 7, "ordered": True}
