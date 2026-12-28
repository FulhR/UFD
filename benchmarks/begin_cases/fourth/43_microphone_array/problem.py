import math
import sys
from pathlib import Path

sys.modules.pop("simulator", None)
sys.path.insert(0, str(Path(__file__).parent))
import simulator

sys.path.pop(0)


def _over(value, limit):
    return max(0.0, value / limit - 1)


def _under(value, limit):
    return max(0.0, 1 - value / limit)


def score(d, mesh=1):
    try:
        r = simulator.line_array([v[0] for _, v in d], [v[1] for _, v in d], frequency=4000.0)
    except ValueError:
        return 0.0
    broken = _over(r.beamwidth, 12) + abs(len(d) - 8) / 8
    # the side lobes are never above the main beam, so -dB is not negative
    return max(-r.sidelobe, 0.0) * math.exp(-50 * min(broken, 10))


problem = {"name": "microphone_array",
           "parts": {"microphone": {"position": [-0.3, 0.3], "weight": [0.1, 1]}},
           "score": score,
           "rivals": [[["microphone", {}]] * 8, [["microphone", {"weight": 1}]] * 8],
           "most": 8, "ordered": False}
