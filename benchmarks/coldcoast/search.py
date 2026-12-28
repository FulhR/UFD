"""Best design of every kind, for several fields and holes.

python -m benchmarks.coldcoast.search OUT.json nominal|pessimistic HOLE_MM FIELD_T
"""
import json
import sys
from multiprocessing import Pool

from scipy.optimize import differential_evolution

from . import model

KINDS = [("visit", "GTLT"), ("visit", "GT"), ("coast", "GTLT"), ("coast", "GT"), ("cycle", "GTLT"), ("cycle", "GT"), ("cycle", "MT"),
         ("steady", "MT"), ("steady", "GT"), ("steady", "GTLT"), ("leads", "GT"), ("leads", "GTLT")]

LINKS = {"visit": "leaves", "parked": "parked", "fluids": "fluids"}


def calculate(x, field, hole, data, kind, cooler):
    if kind in LINKS:
        return model.visit(x, field, hole, data, cooler, LINKS[kind])
    return model.evaluate(x, field, hole, data, kind, cooler)


def optimize(hole, field, kind, cooler, data, seeds=3):
    bounds = model.VISIT_BOUNDS if kind in LINKS else model.BOUNDS
    best = None
    for seed in range(seeds):
        found = differential_evolution(lambda x: calculate(x, field, hole, data, kind, cooler)[0],
                                       bounds, seed=seed, popsize=15, maxiter=200, tol=1e-6, polish=False)
        if best is None or found.fun < best.fun:
            best = found
    return best.fun, best.x


def one(job):
    hole, field, kind, cooler, name = job
    data = {"nominal": model.NOMINAL, "pessimistic": model.PESSIMISTIC}[name]
    _, x = optimize(hole, field, kind, cooler, data)
    power, detail = calculate(x, field, hole, data, kind, cooler)
    return {"hole": hole, "field": field, "kind": kind, "cooler": cooler, "data": name,
            "x": [float(v) for v in x], "power": power, "detail": detail}


def main(out, name, hole, field):
    with Pool() as pool:
        rows = pool.map(one, [(float(hole) / 1e3, float(field), k, c, name) for k, c in KINDS], chunksize=1)
    with open(out, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(rows, handle, indent=1, default=float)
        handle.write("\n")
    for r in rows:
        d = r["detail"]
        print(f"{r['hole']*1e3:3.0f} mm {r['field']:3} T {r['kind']:6} {r['cooler']:4}", "-" if d is None else
              f"{r['power']:7.2f} W  leak {d['leak']*1e3:5.0f} mW  T {d['t1']:.0f}-{d['t2']:.0f}  ice {d['ice']:.1f}"
              f"  coil {d['mass']:.1f} kg  tape {d['tape_m']:.0f} m  a2 {d['a2']*1e3:.0f} b {d['b']*1e3:.0f} "
              + (f"  shield {d['ts1']:.0f}-{d['ts2']:.0f} K {d['shield_leak']*1e3:.0f} mW" if r["kind"] in LINKS else ""))


if __name__ == "__main__":
    main(*sys.argv[1:])
