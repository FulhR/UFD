"""The nozzle of case C against `ufd_redteam.py`: python tools/ufd_redteam.py ../benchmarks/nozzle_redteam.py --out report.json

The second program is left out because the tool would optimize the rival in it, and each score takes 15 seconds. Use `nozzle second` for that check.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np

from benchmarks import nozzle as z

CASE = os.environ.get("NOZZLE_CASE", "C")
DESIGNS = json.loads((z.HERE / "designs.json").read_text())[CASE]
FREE, RIVAL = DESIGNS["free"], DESIGNS["rival"]
MESH = {1: (84, 252, 1500, .04), 2: (126, 252, 3000, .02), 4: (168, 300, 6000, .01)}


def score(kind, x, mesh):
    strips, fine, count, step = MESH[mesh]
    return z.score(kind, x, CASE, strips, fine, count=count, step=step, shift=.7)


def on_axis():
    one = np.array([1.0])
    return z.field(one, 0 * one, 1e6 * one, 1e-8 * one, 0.01 * one, 0.5 * one)[0] / (z.MU0 * 1e6 / 2 / 1.25 ** 1.5)


case = {
    "name": f"Magnetic nozzle, case {CASE}", "claim": FREE["efficiency"] / RIVAL["efficiency"] - 1,
    "design": FREE["x"], "design_score": lambda d, mesh: score("free", d, mesh),
    "rival": RIVAL["x"], "rival_score": lambda r, mesh: score(RIVAL["kind"], r, mesh),
    "rival_bounds": [[-.9, 0], [.2, 2], [-.5, 3], [0, 2], [-1.5, 2], [-.5, 5], [0, 2], [-1.5, 2], [-1.5, 1.5]],
    "meshes": [1, 2, 4],
    "published": [{"name": "field near the axis of one loop", "compute": on_axis, "value": 1, "tolerance": 0.001},
                  {"name": "published nozzle, spectrum known to 10 %", "compute": lambda: z.published(place_=.75, beam=10), "value": 0.85, "tolerance": 0.10}],
    "samples": [{"name": f"pions {k}", "design_score": lambda d, k=k: z.final("free", d, CASE, count=1500, shift=k / 9 + .02),
                 "rival_score": lambda r, k=k: z.final(RIVAL["kind"], r, CASE, count=1500, shift=k / 9 + .02)} for k in range(8)],
    "build": [{"name": "12 T at the conductor", "margin": lambda d: z.PEAK * 1.001 - z.magnet("free", d, CASE, 168, 336)["peak"]}],
}
