import sys
from math import exp
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
import simulator  # noqa: E402


def score(d, mesh=1):
    if not d:
        return 0.0
    try:
        r = simulator.cooling_line([(k, v[0], v[1]) for k, v in d], 500.0, 0.02)
    except ValueError:
        return 0.0
    bad = (max(0, r["exit_temperature"] / 80 - 1) + max(0, r["peak_rate"] / 1.5 - 1)
           + max(0, r["line_length"] / 10 - 1) + max(0, len(d) - 4))
    for k, v in d:
        low, high = (5, 30) if k == "air" else (0.2, 5)
        bad += max(0, 1 - v[1] / low) + max(0, v[1] / high - 1)
    return 10 / r["running_cost"] * exp(-50 * min(bad, 10))


problem = {"name": "cooling_line",
           "parts": {"air": {"length": [0.05, 10], "speed": [5, 30]},
                     "spray": {"length": [0.05, 10], "flux": [0.2, 5]}},
           "score": score,
           "rivals": [[["air", {}]], [["air", {}], ["spray", {}]],
                      [["air", {}], ["spray", {}], ["spray", {}]]],
           "most": 4, "ordered": True}
