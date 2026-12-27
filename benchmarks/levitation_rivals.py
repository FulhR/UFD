"""The simple rivals of benchmarks/levitation.py, optimized apart from UFD with SciPy.

  python -m benchmarks.levitation_rivals PAYLOAD MAGNETS SECONDS SEED
"""
from __future__ import annotations

import json
import sys
import time

from scipy.optimize import differential_evolution, minimize

from . import levitation as lev


def best(payload, magnets, seconds, seed):
    """The best of many starts, with every polarity and every number free."""
    problem = lev.question(payload)["problem"]
    body, ring = ([b[:2] for b in problem["parts"][k].values()] for k in ("body", "up"))
    top, end, k = (0.0, None), time.time() + seconds, 0
    while time.time() < end:
        kinds = ["up"] + ["up" if (k >> i) & 1 else "down" for i in range(magnets - 1)]

        def parts(x):
            return [("body", list(x[:4]))] + [(kind, list(x[4 + 4 * i:8 + 4 * i])) for i, kind in enumerate(kinds)]

        def cost(x, mesh=6):
            try:
                return -problem["score"](parts(x), mesh)
            except ValueError:
                return 0.0
        bounds = body + ring * magnets
        found = differential_evolution(cost, bounds, seed=1000 * seed + k, popsize=10, maxiter=300 * magnets, tol=1e-10, mutation=(0.4, 0.9), recombination=0.8, polish=False)
        x = found.x
        for _ in range(4):
            x = minimize(cost, x, method="Nelder-Mead", bounds=bounds, args=(8,), options={"maxfev": 1500, "adaptive": True}).x
        value = -cost(x, 12)
        if value > top[0]:
            top = (value, parts(x))
        k += 1
    return {"payload": payload, "magnets": magnets, "starts": k, "score": top[0], "design": top[1]}


if __name__ == "__main__":
    print(json.dumps(best(float(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4]))))
