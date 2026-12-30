"""Many trap solutions: the multimodal functions of COCO's BBOB with ten times the budget of benchmarks/bbob.py.

python -m benchmarks.traps new.json 501 510 5,10                                # the functions with traps
python -m benchmarks.traps new.json 501 510 5,10 experimental,original rest     # the others: is anything lost?
Needs coco-experiment, scipy and cma
"""
import json
import math
import sys
import time
import warnings
from multiprocessing import Pool

import benchmarks.external as external
from benchmarks.bbob import best_value
from tools import ufd_hybrid, ufd_traps

TRAPS = (3, 4, *range(15, 25))  # every function that COCO files as multimodal, and the two separable Rastrigin
REST = tuple(f for f in range(1, 25) if f not in TRAPS)
METHODS = ("experimental", "original", "cma_bipop", "scipy_dual_annealing")
PER_DIMENSION = 5000
STAGES = (500, 1000, 2000, 5000)


def run(job):
    import cocoex
    function, dimension, instance, method = job
    warnings.simplefilter("ignore")
    suite = cocoex.Suite("bbob", f"instances: {instance}", f"dimensions: {dimension} function_indices: {function}")
    name = suite.ids()[0]
    goal = best_value(suite, name)
    goal += external.TOLERANCE * max(1.0, abs(goal))
    problem, budget = suite.get_problem(name), PER_DIMENSION * dimension
    box = list(zip(map(float, problem.lower_bounds), map(float, problem.upper_bounds)))
    calls, hit, start = 0, math.inf, time.perf_counter()

    def f(x):
        nonlocal calls, hit
        if calls >= budget or hit < math.inf:
            raise external.Spent
        calls += 1
        value = float(problem(x))
        if value <= goal:
            hit = calls
        return value
    seed = 10_000 + instance
    try:
        if method in ("experimental", "original"):
            state = (ufd_traps.TrapState if method == "experimental" else ufd_hybrid.HybridState)(dimension, seed, lambda z: f([a + (b - a) * t for (a, b), t in zip(box, z)]))
            state.advance(budget)
        else:
            attempt = 0
            while True:
                external.external(method, f, box, seed + 1_000_003 * attempt)
                attempt += 1
    except external.Spent:
        pass
    problem.free()
    return hit / dimension, time.perf_counter() - start


def main(target, instances, dimensions, methods=METHODS, functions=TRAPS):
    cases = [(f, n, i) for f in functions for n in dimensions for i in instances]
    jobs = [(*c, m) for c in cases for m in methods]
    with Pool() as pool:
        found = dict(zip(jobs, pool.map(run, jobs, chunksize=1)))
    solved = {m: {s: sum(found[(*c, m)][0] <= s for c in cases) for s in STAGES} for m in methods}
    table = {f"{f} in {n}D": {m: sum(found[f, n, i, m][0] < math.inf for i in instances) for m in methods} for f in functions for n in dimensions}
    against = {m: {"better": sum(found[(*c, methods[0])][0] < math.inf and found[(*c, m)][0] == math.inf for c in cases),
                   "worse": sum(found[(*c, methods[0])][0] == math.inf and found[(*c, m)][0] < math.inf for c in cases)} for m in methods[1:]}
    for row in against.values():
        n = row["better"] + row["worse"]
        row["p_one_sided"] = sum(math.comb(n, k) for k in range(row["better"], n + 1)) / 2 ** n
    joint = [k for k in table if k.split()[0] not in ("3", "4")]
    report = {"without_3_and_4": {m: sum(table[k][m] for k in joint) for m in methods}, "cells_better_worse": {m: [sum(r[methods[0]] > r[m] for r in table.values()), sum(r[methods[0]] < r[m] for r in table.values())] for m in methods[1:]},
              "cases": len(cases), "instances": [instances[0], instances[-1]], "dimensions": dimensions, "solved": solved, "against": against, "by_function": table,
              "seconds": {m: round(sum(found[(*c, m)][1] for c in cases)) for m in methods}}
    if target != "-":
        with open(target, "x", encoding="utf-8") as out:
            json.dump(report, out, indent=1)
            out.write("\n")
    print(json.dumps({k: report[k] for k in ("cases", "without_3_and_4", "cells_better_worse", "solved", "against", "seconds")}, indent=1))
    print("\n".join(f"{k}: {v}" for k, v in table.items()))


if __name__ == "__main__":
    main(sys.argv[1], range(int(sys.argv[2]), int(sys.argv[3]) + 1), [int(n) for n in sys.argv[4].split(",")], tuple(sys.argv[5].split(",")) if len(sys.argv) > 5 else METHODS, REST if "rest" in sys.argv else TRAPS)
