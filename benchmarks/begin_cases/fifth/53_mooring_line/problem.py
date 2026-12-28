import sys
from math import exp
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
import simulator  # noqa: E402


def score(d, mesh=1):
    if not d:
        return 0.0
    line = [(simulator.Chain if k == "Chain" else simulator.Rope)(*v) for k, v in d]
    try:
        r = simulator.mooring_line(line, 400.0, 110.0)
    except ValueError:
        return 0.0
    bad = (max(0, 1 - r["grounded"] / 20) + r["rope_grounded"] / 10
           + max(0, 1 - r["safety"] / 3))
    for k, v in d:
        low, high = (0.03, 0.09) if k == "Chain" else (0.05, 0.16)
        bad += max(0, 1 - v[1] / low) + max(0, v[1] / high - 1)
    return 1e4 / r["cost"] * exp(-50 * min(bad, 10))


problem = {"name": "mooring_line",
           "parts": {"Chain": {"length": [5, 900], "diameter": [0.03, 0.09]},
                     "Rope": {"length": [5, 900], "diameter": [0.05, 0.16]}},
           "score": score,
           "rivals": [[["Chain", {}]], [["Chain", {}], ["Rope", {}]],
                      [["Chain", {}], ["Chain", {}], ["Rope", {}]]],
           "most": 5, "ordered": True}
