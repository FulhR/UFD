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
    masses = [p[0] for kind, p in d if kind == "leaf"]
    gaps = [p[0] for kind, p in d if kind == "cavity"]
    layers = [{"type": kind, "mass" if kind == "leaf" else "gap": p[0]} for kind, p in d]
    loss = simulator.transmission_loss(layers, frequency=80)
    broken = _over(sum(masses), 50) + _over(sum(gaps), 0.25)
    broken += sum(_under(m, 9) for m in masses) + sum(_under(g, 0.04) for g in gaps)
    return max(0.0, loss) * math.exp(-50 * broken)


problem = {"name": "partition",
           "parts": {"leaf": {"mass": [9, 60]}, "cavity": {"gap": [0.04, 0.3]}},
           "score": score,
           "rivals": [[["leaf", {}]], [["leaf", {}], ["cavity", {}], ["leaf", {}]]],
           "most": 7, "ordered": True}
