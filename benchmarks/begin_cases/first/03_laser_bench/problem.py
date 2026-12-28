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
    total = sum(p[0] for kind, p in d if kind == "Space")
    if total <= 0:
        return 0.0
    bench = [simulator.Lens(p[0]) if kind == "Lens" else simulator.Space(p[0] * 520.0 / total)
             for kind, p in d]
    lenses = [e.focal_length for e in bench if isinstance(e, simulator.Lens)]
    try:
        r = simulator.trace_beam(bench, 1064, 0.7)
    except ValueError:
        return 0.0
    broken = (under(r.working_distance, 110) + over(r.widest_on_lens, 6) + over(len(lenses), 3)
              + sum(over(f, 400) + under(f, 30) for f in lenses))
    return 100.0 / r.spot_radius * math.exp(-50 * broken)


problem = {"name": "laser bench",
           "parts": {"Lens": {"focal_length": [30, 400]}, "Space": {"length": [1, 520]}},
           "score": score,
           "rivals": [[["Space", {}], ["Lens", {}], ["Space", {}]],
                      [["Lens", {"focal_length": 30}], ["Space", {}], ["Lens", {}], ["Space", {}]]],
           "most": 7, "ordered": True}
