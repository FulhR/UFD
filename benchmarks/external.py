"""Compare UFD with current tools on functions taken from SciPy's own benchmark suite.

python -m benchmarks.external heldout 10 out.json    # needs scipy and cma
"""
from __future__ import annotations

import hashlib
import json
import math
import platform
import random
import statistics
import sys
import time
import warnings
from multiprocessing import Pool
from pathlib import Path

from tools import ufd_hybrid, ufd_search as S, ufd_transform as T

DATA = json.loads((Path(__file__).parent/"external-problems.json").read_text(encoding="utf-8"))
PER_DIMENSION = 500
STAGES = (100, 200, 500)
TOLERANCE = 1e-6
METHODS = ("ufd", "ufd_split", "ufd_no_reformulation", "ufd_previous",
           "scipy_de", "scipy_dual_annealing", "scipy_multistart_lbfgsb", "cma_bipop")


class Spent(Exception):
    pass


def split_of(problem):
    """Fixed by the name, so both sizes of a function fall on the same side."""
    return "development" if int(hashlib.sha256(problem["name"].encode()).hexdigest(), 16) % 3 == 0 else "heldout"


def load(which):
    problems = []
    for p in DATA["problems"]:
        if split_of(p) != which:
            continue
        # Many boxes are centered on the optimum. Trim each side by up to 10%, keeping known optima.
        rng, box = random.Random("box-" + p["name"] + str(p["dimension"])), []
        for i, (lo, hi) in enumerate(p["bounds"]):
            known = [x[i] for x in p["documented_points"]]
            a, b = lo + .1*(hi-lo)*rng.random(), hi - .1*(hi-lo)*rng.random()
            box.append([min([a, *known]), max([b, *known])])
        problems.append(dict(p, bounds=box))
    return problems


def external(method, f, box, seed):
    import numpy as np
    from scipy import optimize as O
    n = len(box)
    if method == "scipy_de":
        O.differential_evolution(f, box, seed=seed)
    elif method == "scipy_dual_annealing":
        O.dual_annealing(f, box, seed=seed, maxiter=10**6)
    elif method == "scipy_multistart_lbfgsb":
        rng = np.random.default_rng(seed)
        O.minimize(f, [lo+(hi-lo)*rng.random() for lo, hi in box], bounds=box, method="L-BFGS-B")
    else:
        import cma
        rng = random.Random(seed)
        cma.fmin(lambda z: f([lo+(hi-lo)*t for (lo, hi), t in zip(box, z)]),
                 lambda: [rng.random() for _ in range(n)], .3, restarts=9, bipop=True,
                 options=dict(bounds=[0, 1], verbose=-9, seed=seed % 2**31 + 1))


def run(job):
    """Return the improvements as (evaluations, value) and the wall time."""
    index, problem, method, seed = job
    warnings.simplefilter("ignore")
    n, box, expression = problem["dimension"], problem["bounds"], problem["expression"]
    budget, history, calls = PER_DIMENSION*n, [], 0
    start = time.perf_counter()
    if method.startswith("ufd"):
        # Charged in visited nodes, converted to full evaluations. Read at 40 checkpoints.
        spec = T.normalize_spec(dict(expression=expression, dimension=n, bounds=box, budget=budget,
                                     method="differential_evolution" if method == "ufd_previous" else "hybrid"))
        plain = method in ("ufd_previous", "ufd_no_reformulation")
        arm = T.ArmRun(spec, T.build_arm(spec, not plain, method == "ufd", "none"), seed)
        for k in range(1, 41):
            spent = budget*k//40
            value = arm.advance_to(spent)
            if value < math.inf and (not history or value < history[-1][1]):
                history.append((spent, value))
        return index, method, history, time.perf_counter()-start
    function = S.compile_expression(expression, n)

    def f(x):
        nonlocal calls
        if calls >= budget:
            raise Spent
        calls += 1
        try:
            value = function([float(v) for v in x])  # plain floats: faster, and the same errors as UFD
        except (ValueError, ArithmeticError):
            return 1e300
        if not history or value < history[-1][1]:
            history.append((calls, value))
        return value
    attempt = 0
    try:
        while True:  # restart until the budget is gone, so nobody loses by stopping early
            external(method, f, box, seed + 1_000_003*attempt)
            attempt += 1
    except Spent:
        pass
    return index, method, history, time.perf_counter()-start


def sign_test(a, b):
    wins, losses = sum(x > y for x, y in zip(a, b)), sum(x < y for x, y in zip(a, b))
    n = wins+losses
    return dict(better=wins, equal=len(a)-n, worse=losses,
                p_one_sided=sum(math.comb(n, k) for k in range(wins, n+1))/2**n)


def by_function(rates, problems):
    """Average the sizes of a function, because they are not independent cases."""
    groups = {}
    for p, r in zip(problems, rates):
        groups.setdefault(p["name"], []).append(r)
    return [statistics.fmean(groups[name]) for name in sorted(groups)]


def main():
    import cma
    import scipy
    which, runs, target = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    problems = load(which)
    jobs = [(i, p, m, 10_000+s) for i, p in enumerate(problems) for m in METHODS for s in range(runs)]
    with Pool() as pool:
        results = pool.map(run, jobs, chunksize=4)
    best = [min([S.evaluate_expression(p["expression"], x) for x in p["documented_points"]]
                + [h[-1][1] for i, _, h, _ in results if i == k and h]) for k, p in enumerate(problems)]
    rates = {m: {s: [0.0]*len(problems) for s in STAGES} for m in METHODS}
    seconds = dict.fromkeys(METHODS, 0.0)
    for i, m, history, spent in results:
        goal = best[i] + TOLERANCE*max(1.0, abs(best[i]))
        hit = next((e for e, v in history if v <= goal), math.inf)
        seconds[m] += spent
        for s in STAGES:
            rates[m][s][i] += (hit <= s*problems[i]["dimension"])/runs
    summary = {m: dict(mean_success={s: statistics.fmean(rates[m][s]) for s in STAGES},
                       solved_in_most_runs=sum(r > .5 for r in rates[m][500]), seconds=seconds[m])
               for m in METHODS}

    def compare(a, b, stage):
        return sign_test(by_function(rates[a][stage], problems), by_function(rates[b][stage], problems))

    report = dict(
        split=which, problems=len(problems), functions=len({p["name"] for p in problems}), runs=runs,
        python=platform.python_version(), scipy=scipy.__version__, cma=cma.__version__,
        engines={x.__name__.split(".")[-1]: hashlib.sha256(Path(x.__file__).read_bytes()).hexdigest()
                 for x in (S, T, ufd_hybrid)},
        summary=summary,
        ufd_against={m: {s: compare("ufd", m, s) for s in STAGES} for m in METHODS[1:]},
        without_reformulation_against={m: {s: compare("ufd_no_reformulation", m, s) for s in STAGES}
                                       for m in METHODS[3:]},
        cases=[dict(name=p["name"], dimension=p["dimension"], reference=best[i],
                    success={m: round(rates[m][500][i], 6) for m in METHODS}) for i, p in enumerate(problems)])
    with open(target, "x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, indent=1, allow_nan=False)+"\n")
    for m in METHODS:
        a = report["ufd_against"].get(m, {}).get(500, "")
        print(m, {s: round(v, 3) for s, v in summary[m]["mean_success"].items()},
              summary[m]["solved_in_most_runs"], round(seconds[m], 1), a)


if __name__ == "__main__":
    main()
