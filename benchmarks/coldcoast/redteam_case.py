"""For tools/ufd_redteam.py: 5 T in a 20 mm hole, one visiting cooler against the best bolted one."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2]))
from benchmarks.coldcoast import model  # noqa: E402
from benchmarks.coldcoast.second import field, follow  # noqa: E402

DATA, RIVAL_DATA = model.NOMINAL, {**model.NOMINAL, "contact": 10.0}
ROWS = json.load(open(HERE.parent / "results" / "nominal-20mm-5T.json", encoding="utf-8"))
OURS = next(r for r in ROWS if r["kind"] == "visit" and r["cooler"] == "GTLT")
RIVAL = next(r for r in ROWS if r["kind"] == "cycle" and r["cooler"] == "GTLT")


def ours(x, mesh=1, data=DATA):
    return 1000 / model.visit(x, 5.0, 0.020, data, "GTLT")[0]


def rival(x, mesh=1, data=RIVAL_DATA, kind="cycle", cooler="GTLT"):
    return 1000 / model.evaluate(x, 5.0, 0.020, data, kind, cooler)[0]


def rule(name, **change):
    return {"name": name, "design_score": lambda x, m=1: ours(x, m, {**DATA, **change}),
            "rival_score": lambda x, m=1: rival(x, m, {**RIVAL_DATA, **change})}


case = {
    "name": "visiting cooler, 5 T", "claim": 21.047 / OURS["power"] - 1,
    "design": OURS["x"], "design_score": ours, "design_bounds": [list(map(float, b)) for b in model.VISIT_BOUNDS],
    "rival": RIVAL["x"], "rival_score": rival, "rival_bounds": [list(map(float, b)) for b in model.BOUNDS],
    "meshes": [1],
    "published": [
        {"name": "tape at 30 K and 7 T, A", "compute": lambda: model.critical_current(30, 7), "value": 357, "tolerance": 0.07},
        {"name": "tape at 50 K and 3 T, A", "compute": lambda: model.critical_current(50, 3), "value": 242, "tolerance": 0.07},
        {"name": "LHC insulation, W/m2", "compute": lambda: model.blanket(30, 300, 50, model.NOMINAL), "value": 1.0, "tolerance": 0.1},
        {"name": "centre field, second program", "compute": lambda: float(field(OURS["detail"], 0.0, 0.0)[2]), "value": 5.0, "tolerance": 0.01},
        {"name": "mean power, second program", "compute": lambda: follow(OURS["detail"])["power"], "value": OURS["power"], "tolerance": 0.12}],
    "build": [{"name": "coil below 50 K", "margin": lambda x: 50.0001 - x[6] - x[7]},
              {"name": "at least 3 mm of winding", "margin": lambda x: x[0] - 0.003}],
    "rules": [rule("cooler that leaks half as much when off", idle=0.001), rule("three times more radiation", mli=3.0)],
}
