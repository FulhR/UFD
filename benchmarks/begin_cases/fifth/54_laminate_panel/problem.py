import sys
from math import exp
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
import simulator  # noqa: E402


def score(d, mesh=1):
    if not d:
        return 0.0
    scale = 1.5 / sum(v[1] for _, v in d)
    layup = [(v[0], v[1] * scale) for _, v in d]
    try:
        r = simulator.panel_buckling(layup, 600.0, 300.0)
    except ValueError:
        return 0.0
    bad = max(0, 1 - r.axial_modulus / 60e3) + max(0, 1 - r.shear_modulus / 15e3)
    for angle, t in layup:
        bad += max(0, 1 - t / 0.25) + max(0, -angle / 90) + max(0, angle / 90 - 1)
    return r.buckling_load / 10 * exp(-50 * min(bad, 10))


problem = {"name": "laminate_panel",
           "parts": {"ply": {"angle": [0.0, 90.0], "thickness": [0.25, 1.5]}},
           "score": score,
           "rivals": [[["ply", {}]], [["ply", {"angle": 45.0}], ["ply", {"angle": 0.0}]],
                      [["ply", {}]] * 3],
           "most": 6, "ordered": True}
