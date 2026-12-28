import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
import simulator


def over(value, limit):
    """Relative violation of value <= limit."""
    return max(0.0, value / limit - 1)


def under(value, limit):
    """Relative violation of value >= limit."""
    return max(0.0, 1 - value / limit)


def score(d, mesh):
    stages = [{"current": v[0], "resistor": v[1]} for _, v in d]
    try:
        r = simulator.amplifier(stages, source_resistance=300, supply=9)
    except ValueError:
        return 0.0
    broken = (under(r["gain_db"], 66) + under(r["bandwidth"], 2e6) + over(r["noise_db"], 1.2)
              + over(len(d), 3))
    return 0.01 / r["power"] * math.exp(-50 * broken)


problem = {"name": "transistor amplifier",
           "parts": {"stage": {"current": [2e-5, 1e-2], "resistor": [50, 5e4]}},
           "score": score,
           "rivals": [[["stage", {}], ["stage", {}]], [["stage", {}], ["stage", {}], ["stage", {}]]],
           "most": 3, "ordered": True}
