"""Black-box comparison on COCO's BBOB functions, which UFD's development never used.

python -m benchmarks.bbob new.json 301 310 5,10,20     # needs coco-experiment, scipy, cma and the git history
"""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
import tempfile
import time
import types
import warnings
from multiprocessing import Pool
from pathlib import Path

from benchmarks.external import PER_DIMENSION, STAGES, TOLERANCE, Spent, external, sign_test
from tools import ufd_hybrid

# Last commit and path with the previous hybrid search. Results up to instance 210 used 088015d:tools/ufd_hybrid.py.
BEFORE = "1ac92a7:universal-form-discovery/tools/ufd_hybrid.py"
VALLEYS = (8, 9)    # Rosenbrock, original and rotated
UNEVEN = (6, 7)     # attractive sector and step ellipsoid
METHODS = ("ufd", "ufd_before", "scipy_de", "scipy_dual_annealing", "scipy_multistart_lbfgsb", "cma_bipop")


def previous():
    source = subprocess.run(["git", "show", BEFORE], capture_output=True,
                            text=True, check=True, cwd=Path(__file__).resolve().parent.parent).stdout
    module = types.ModuleType("ufd_hybrid_before")
    exec(compile(source, BEFORE, "exec"), module.__dict__)
    return module


def best_value(suite, name):
    """The optimum COCO built into the instance, read on a separate copy of the problem."""
    import os
    problem = suite.get_problem(name)
    here = os.getcwd()
    with tempfile.TemporaryDirectory() as folder:
        os.chdir(folder)  # the library writes the optimum to a file
        try:
            problem._best_parameter("print")
            x = [float(t) for t in Path("._bbob_problem_best_parameter.txt").read_text().split()]
        finally:
            os.chdir(here)
    value = problem(x)
    problem.free()
    return value


def run(job):
    import cocoex
    function, dimension, instance, method = job
    warnings.simplefilter("ignore")
    suite = cocoex.Suite("bbob", f"instances: {instance}",
                         f"dimensions: {dimension} function_indices: {function}")
    name = suite.ids()[0]
    goal = best_value(suite, name)
    goal += TOLERANCE*max(1.0, abs(goal))
    problem, budget = suite.get_problem(name), PER_DIMENSION*dimension
    box = list(zip(map(float, problem.lower_bounds), map(float, problem.upper_bounds)))
    calls, hit, start = 0, math.inf, time.perf_counter()

    def f(x):
        nonlocal calls, hit
        if calls >= budget:
            raise Spent
        calls += 1
        value = float(problem(x))
        if value <= goal:
            hit = min(hit, calls)
        return value
    seed = 10_000+instance
    if method.startswith("ufd"):
        engine = ufd_hybrid if method == "ufd" else previous()
        state = engine.HybridState(dimension, seed, lambda z: f([a+(b-a)*t for (a, b), t in zip(box, z)]))
        state.advance(budget)
    else:
        attempt = 0
        try:
            while True:
                external(method, f, box, seed + 1_000_003*attempt)
                attempt += 1
        except Spent:
            pass
    problem.free()
    return hit/dimension, time.perf_counter()-start


def compare(solved, a, b, functions):
    """Sign tests per function and per paired run."""
    rate = {m: [sum(solved[m][k] for k in solved[m] if k[0] == f) for f in functions] for m in (a, b)}
    keys = [k for k in solved[a] if k[0] in functions]
    return dict(by_function=sign_test(rate[a], rate[b]),
                by_run=sign_test([solved[a][k] for k in keys], [solved[b][k] for k in keys]))


def main(target, instances, dimensions, functions=range(1, 25)):
    from importlib.metadata import version
    cases = [(f, n, i) for f in functions for n in dimensions for i in instances]
    jobs = [(*c, m) for c in cases for m in METHODS]
    with Pool() as pool:
        results = dict(zip(jobs, pool.map(run, jobs, chunksize=4)))
    at = {s: {m: {c: results[(*c, m)][0] <= s for c in cases} for m in METHODS} for s in STAGES}
    groups = {"all": list(functions), "curved_valleys": [f for f in functions if f in VALLEYS],
              "uneven_slopes": [f for f in functions if f in UNEVEN]}
    report = dict(
        versions={p: version(p) for p in ("coco-experiment", "scipy", "cma")}, before=BEFORE,
        engine=hashlib.sha256(Path(ufd_hybrid.__file__).read_bytes()).hexdigest(),
        instances=[instances[0], instances[-1]], dimensions=list(dimensions), budget_per_dimension=PER_DIMENSION,
        success={g: {m: {s: sum(at[s][m][c] for c in cases if c[0] in fs)/max(1, sum(c[0] in fs for c in cases))
                         for s in STAGES} for m in METHODS} for g, fs in groups.items()},
        ufd_against={g: {m: {s: compare(at[s], "ufd", m, fs) for s in STAGES} for m in METHODS[1:]}
                     for g, fs in groups.items()},
        seconds={m: sum(results[(*c, m)][1] for c in cases) for m in METHODS},
        solved=[dict(function=f, dimension=n, **{m: sum(at[STAGES[-1]][m][f, n, i] for i in instances)
                                                 for m in METHODS}) for f in functions for n in dimensions])
    with open(target, "x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, indent=1, allow_nan=False)+"\n")
    print(json.dumps({k: report[k] for k in ("success", "ufd_against", "seconds")}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], range(int(sys.argv[2]), int(sys.argv[3])+1), [int(n) for n in sys.argv[4].split(",")])
