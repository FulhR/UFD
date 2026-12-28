import sys
from math import exp
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
import simulator  # noqa: E402


def score(d, mesh=1):
    if not 1 <= len(d):
        return 0.0
    scale = 4.0 / sum(v[1] for _, v in d)
    courses = [{"width": v[0], "height": v[1] * scale} for _, v in d]
    try:
        r = simulator.gabion_wall(courses, 32.0, 10.0)
    except ValueError:
        return 0.0
    bad = (max(0, 1 - r["sliding"] / 1.3) + max(0, 1 - r["overturning"] / 2.5)
           + max(0, r["toe_pressure"] / 150 - 1) + max(0, len(d) - 5))
    for c in courses:
        bad += max(0, 1 - c["height"] / 0.5) + max(0, c["height"] - 1)
        bad += max(0, 1 - c["width"] / 0.5) + max(0, c["width"] / 4 - 1)
    return 10 / r["volume"] * exp(-50 * min(bad, 10))


problem = {"name": "gabion_wall",
           "parts": {"course": {"width": [0.5, 4.0], "height": [0.5, 1.0]}},
           "score": score,
           "rivals": [[["course", {}]] * 4, [["course", {}]] * 5],
           "most": 5, "ordered": True}
