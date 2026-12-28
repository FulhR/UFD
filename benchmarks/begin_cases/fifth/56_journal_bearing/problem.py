import sys
from math import exp
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
import simulator  # noqa: E402


def score(d, mesh=1):
    if len(d) != 1:
        return 0.0
    diameter, length, clearance = d[0][1]
    try:
        r = simulator.journal_bearing(diameter, length, clearance, 8000.0, 3000.0)
    except ValueError:
        return 0.0
    bad = (max(0, 1 - r["film"] / 25) + max(0, r["temperature_rise"] / 15 - 1)
           + max(0, r["specific_load"] / 3.0 - 1) + max(0, 1 - diameter / 60)
           + max(0, 1 - clearance / 30) + max(0, clearance / 90 - 1))
    return 100 / r["friction_power"] * exp(-50 * min(bad, 10))


problem = {"name": "journal_bearing",
           "parts": {"bearing": {"diameter": [60, 150], "length": [15, 150],
                                 "clearance": [30, 90]}},
           "score": score,
           "rivals": [[["bearing", {}]]],
           "most": 1, "ordered": False}
