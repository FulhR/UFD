import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
import simulator


def over(value, high):
    """Relative amount by which value is above high."""
    return max(0.0, value / high - 1)


def under(value, low):
    """Relative amount by which value is below low."""
    return max(0.0, 1 - value / low)



def score(d, mesh=None):
    if not d:
        return 0.0
    total = sum(p[0] for _, p in d)
    runs = [simulator.Run(p[0] * 240.0 / total, p[1]) for _, p in d]
    try:
        r = simulator.feeder(runs, 0.05)
    except ValueError:
        return 0.0
    # the drop goes as one over the copper, so their product compares shapes at equal copper
    return 1000.0 / (r["voltage_drop"] * r["copper"]) * math.exp(-50 * over(len(d), 4))


problem = {"name": "lamp feeder",
           "parts": {"Run": {"length": [2, 240], "section": [1, 60]}},
           "score": score,
           "rivals": [[["Run", {}]], [["Run", {}], ["Run", {}]]],
           "most": 4, "ordered": True}
