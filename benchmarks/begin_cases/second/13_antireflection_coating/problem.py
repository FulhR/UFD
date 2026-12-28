import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.pop("simulator", None)
import simulator


def over(value, limit):
    """Relative violation of value <= limit."""
    return max(0.0, value / limit - 1)


def under(value, limit):
    """Relative violation of value >= limit."""
    return max(0.0, 1 - value / limit)


def score(d, mesh):
    films = [{"material": kind, "thickness_nm": v[0]} for kind, v in d]
    try:
        r = simulator.coating(films, band_start=420, band_end=680, glass_index=1.52)
    except ValueError:
        return 0.0
    broken = (over(sum(f["thickness_nm"] for f in films), 350) + over(len(d), 4)
              + sum(under(f["thickness_nm"], 8) for f in films))
    return 0.01 / r["mean_reflectance"] * math.exp(-50 * broken)


problem = {"name": "antireflection coating",
           "parts": {"magnesium_fluoride": {"thickness_nm": [8, 300]},
                     "titania": {"thickness_nm": [8, 300]}},
           "score": score,
           "rivals": [[["magnesium_fluoride", {}]],
                      [["magnesium_fluoride", {}], ["titania", {}]]],
           "most": 4, "ordered": True}
