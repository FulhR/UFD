"""For tools/ufd_redteam.py: does the staggered staircase keep its advantage when the rival is optimized again?"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from benchmarks.slowpositrons.channel import escape
from benchmarks.slowpositrons.design import FILLS, HEIGHTS, LIMITS, RIVAL, STAIRCASE, slow_yield, thickness


def design(v, stagger):                    # height (mm), fill, gap / height (um/mm), pitch / gap, cover
    return dict(height=v[0], fill=v[1], gap=v[0] * v[2], pitch=v[0] * v[2] * v[3], cover=v[4], stagger=stagger)


def score(v, stagger, mesh=1, **c):
    d = design(v, stagger)
    penalty = max(0, 1 - d["gap"] / LIMITS["gap"]) + max(0, 1 - thickness(d) / LIMITS["thickness"])
    return slow_yield(d, n=2500, **{"grid": None if mesh == 1 else 1 / mesh, "step": .02 / mesh, "seed": 7, **c}) * 1e6 * max(0, 1 - 3 * penalty)


def vector(d):
    return [d["height"], d["fill"], d["gap"] / d["height"], d["pitch"] / d["gap"], d["cover"]]


def channel(d):
    return {k: v for k, v in d.items() if k != "fill"}


BOUNDS = [[HEIGHTS[0], HEIGHTS[-1]], [FILLS[0], FILLS[-1]], [2.4, 40.], [.3, 4.], [.5, .97]]
case = dict(
    name="staggered staircase of foils", claim=1.0, design=vector(STAIRCASE), rival=vector(RIVAL), meshes=[1, 2],
    design_score=lambda v, m: score(v, .5, m), rival_score=lambda v, m: score(v, 0., m), design_bounds=BOUNDS, rival_bounds=BOUNDS,
    # Tolerances: three times the statistical error of the second program, relative.
    published=[dict(name="escape of the staircase, second program", compute=lambda: float(escape(**channel(STAIRCASE), energies=(3.,), n=40000).mean()), value=.1624, tolerance=.065),
               dict(name="escape of the rival, second program", compute=lambda: float(escape(**channel(RIVAL), energies=(3.,), n=40000).mean()), value=.2612, tolerance=.045)],
    limits=[], build=[dict(name="gap of 20 um", margin=lambda v: v[0] * v[2] - LIMITS["gap"]), dict(name="foil of 1 um", margin=lambda v: thickness(design(v, 0.)) - LIMITS["thickness"])],
    rules=[dict(name="no reflection at the walls", design_score=lambda v, m=1: score(v, .5, m, R=0.), rival_score=lambda v, m=1: score(v, 0., m, R=0.)),
           dict(name="walls that reflect 80 %", design_score=lambda v, m=1: score(v, .5, m, R=.8), rival_score=lambda v, m=1: score(v, 0., m, R=.8)),
           dict(name="0.1 V between foils", design_score=lambda v, m=1: score(v, .5, m, offset=.1), rival_score=lambda v, m=1: score(v, 0., m, offset=.1))],
    samples=lambda k: dict(name=f"seed {k}", design_score=lambda v: score(v, .5, seed=900 + k), rival_score=lambda v: score(v, 0., seed=900 + k)), samples_budget=40)
