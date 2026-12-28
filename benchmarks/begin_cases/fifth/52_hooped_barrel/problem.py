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
        r = simulator.hooped_barrel([v[0] for _, v in d], [v[1] for _, v in d],
                                    0.05, 0.07, 250e6)
    except ValueError:
        return 0.0
    bad = (max(0, r["barrel_stress"] / 360e6 - 1) + max(0, r["hoop_stress"] / 480e6 - 1)
           + max(0, r["heating"] / 200 - 1) + max(0, len(d) - 3))
    for _, v in d:
        bad += max(0, 1 - v[0] / 0.008)
    return 100 / r["hoop_mass"] * exp(-50 * min(bad, 10))


problem = {"name": "hooped_barrel",
           "parts": {"hoop": {"thickness": [0.008, 0.06], "interference": [0.0, 3e-4]}},
           "score": score,
           "rivals": [[["hoop", {}]], [["hoop", {}]] * 2, [["hoop", {}]] * 3],
           "most": 3, "ordered": True}
