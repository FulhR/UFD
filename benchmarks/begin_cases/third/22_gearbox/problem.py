"""The same problem written by hand for a search that maximizes."""
import importlib
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
simulator = importlib.import_module("simulator")


def _over(value, limit):
    return max(0.0, value / limit - 1)


def _under(value, limit):
    return max(0.0, 1 - value / limit)


def score(d, mesh=1):
    n = len(d)
    if not n:
        return 0.0
    ratios, diameters, widths = (list(v) for v in zip(*(p for _, p in d)))
    scale = (25 / math.prod(ratios)) ** (1 / n)
    try:
        r = simulator.gear_train([u * scale for u in ratios], diameters, widths,
                                 input_torque=40)
    except ValueError:
        return 0.0
    broken = _over(r["contact_stress"], 600) + _over(n, 3)
    broken += sum(_under(b, 20) + _over(b, 60) for b in widths)
    return 100 / r["mass"] * math.exp(-50 * broken)


problem = {"name": "gearbox",
           "parts": {"stage": {"ratio": [1, 30], "pinion_diameter": [15, 300],
                               "face_width": [20, 60]}},
           "score": score,
           "rivals": [[["stage", {}]], [["stage", {}]] * 2, [["stage", {}]] * 3],
           "most": 3, "ordered": True}
