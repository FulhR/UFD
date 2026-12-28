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
    (_, (width, depth, slope)), = d
    # any area gives the same best shape: every section is brought to 10 m2
    scale = math.sqrt(10 / ((width + slope * depth) * depth))
    r = simulator.canal_flow(width * scale, depth * scale, slope, bed_slope=0.0004)
    broken = _under(slope, 1.5) + _over(slope, 3)
    return r["discharge"] * math.exp(-50 * broken)


problem = {"name": "canal",
           "parts": {"section": {"bottom_width": [0.05, 10], "depth": [0.2, 5],
                                 "side_slope": [1.5, 3]}},
           "score": score,
           "rivals": [[["section", {}]], [["section", {"side_slope": 1.5}]]],
           "most": 1, "ordered": True}
