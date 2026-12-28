"""Both designs with real foils in Geant4 instead of thinned tungsten: python -m benchmarks.slowpositrons.foils <folder with staircase_*.npz and rival_*.npz>

The files come from shower.py with the cases below and seeds 1001 to 1008. Every stop is weighted with its own depth in the foil and its own height. Writes foils.json.
"""
import json
import sys
from pathlib import Path
import numpy as np
from .channel import escape
from .design import HERE, RIVAL, STAIRCASE

COMMON = dict(N=500000, fine=.5, spot=1.06, wall=50, zmin=0, zmax=20, zgun=.01)
FIRST = 2.6                                             # mm, where the stack begins
FOILS = {"staircase": (5.6, 26.8), "rival": (11.7, 56.4)}   # um, foil and period: within 6 % of the final designs


def case(name, height, seed):
    foil, period = FOILS[name]
    return dict(COMMON, seed=seed, tag=name, parts=[["conv", .1, 2.1, 0, 5, "W", 1], ["comb", FIRST, 19.6, -10, height, f"foils:{foil}:{period}", 1]])


def reach(z, foil, period, L):
    """Chance of reaching a face, from the depth of the stop."""
    u, L = np.abs(((z - FIRST) * 1e3) % period - period / 2), L * 1e-3
    return np.where(u <= foil / 2 + .01, np.cosh(np.minimum(u, foil / 2) / L) / np.cosh(foil / 2 / L), 0.)


if __name__ == "__main__":
    folder, out = Path(sys.argv[1]), {}
    for L in (55, 135):
        rows = {}
        for name, d in {"staircase": STAIRCASE, "rival": RIVAL}.items():
            channel, (foil, period), values = {k: v for k, v in d.items() if k != "fill"}, FOILS[name], []
            out_of = np.mean([escape(**channel, seed=s) for s in range(4)], 0)
            for file in sorted(folder.glob(f"{name}_*.npz")):
                q = np.load(file)
                r = q["r"][q["r"][:, 3] == 1]
                chance, place = reach(r[:, 2] + q["z"], foil, period, L), ((r[:, 1] / d["height"] + .5) * 20).astype(int).clip(0, 19)
                values.append([len(r), chance.sum(), (chance * (out_of[place] + out_of[::-1][place]) / 2).sum() * .33 * d["cover"] * 1e6])      # up and down are the same
            v = np.array(values) / COMMON["N"]
            mean, error = v.mean(0), v.std(0, ddof=1) / len(v)**.5
            uniform = 2 * L * 1e-3 / foil * np.tanh(foil / (2 * L * 1e-3))
            rows[name] = dict(runs=len(v), stops=round(mean[0], 5), stops_error=round(error[0], 5), reach_over_uniform=round(mean[1] / mean[0] / uniform, 2),
                              per_million=round(mean[2], 2), error=round(error[2], 2))
        a, b = rows["staircase"], rows["rival"]
        ratio = a["per_million"] / b["per_million"]
        out[f"L {L} nm"] = dict(over_rival=round(ratio, 2), ratio_error=round(ratio * float(np.hypot(a["error"] / a["per_million"], b["error"] / b["per_million"])), 2), **rows)
    (HERE / "foils.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))
