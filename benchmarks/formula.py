"""Compare UFD with free tools that also read the formula, at equal time per problem.

python -m benchmarks.formula translate problems.json.gz heldout     # needs optiprofiler
python -m benchmarks.formula run problems.json.gz new.json 5 3      # seconds, seeds; needs casadi, pyscipopt, maingopy, scipy
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
import random
import signal
import statistics
import sys
import time
import warnings
from multiprocessing import Pool
from pathlib import Path

from benchmarks import cutest
from benchmarks.external import TOLERANCE, sign_test
from tools import ufd_hybrid, ufd_search as S, ufd_transform as T

RANDOM = ("ufd", "ufd_values", "ipopt", "lbfgsb")   # restarted from random points, one run per seed
FIXED = ("scip", "maingo")            # global solvers without a seed, one run
METHODS = RANDOM + FIXED
FUNCTIONS = ("sin", "cos", "tan", "exp", "log", "sqrt")


def build(node, x, table):
    """Rebuild an expression with the operators of another library. Repeated subtrees are built once."""
    known = {}

    def visit(n):
        if "var" in n:
            return x[n["var"]]
        if "const" in n:
            return float(n["const"])
        key = json.dumps(n) if len(n["args"]) < 4 else id(n)
        if key in known:
            return known[key]
        op, a = n["op"], [visit(c) for c in n["args"]]
        if op in ("add", "sum"):
            value = table["sum"](a)
        elif op == "sub": value = a[0]-a[1]
        elif op == "neg": value = -a[0]
        elif op == "div": value = a[0]/a[1]
        elif op == "mul":
            value = a[0]
            for b in a[1:]:
                value = value*b
        elif op == "pow":
            value = table["pow"](a[0], a[1])
        elif op in ("min", "max") and len(a) == 1:
            value = a[0]
        elif op in ("min", "max"):
            value = a[0]
            for b in a[1:]:
                value = table[op](value, b)
        else:
            value = table[op](a[0])
        known[key] = value
        return value
    return visit(node)


def total(items):
    value = items[0]
    for b in items[1:]:
        value = value+b
    return value


def run_ufd(problem, seconds, seed, report, method="exact"):
    start, n = time.perf_counter(), problem["dimension"]
    spec = T.normalize_spec(dict(expression=problem["expression"], dimension=n, bounds=problem["bounds"], method=method))
    run, spent, chunk = T.ArmRun(spec, T.build_arm(spec, True, True, "none"), seed), 0, 64
    while time.perf_counter()-start < seconds:
        before = time.perf_counter()
        spent += chunk
        run.advance_to(spent)
        if run.vector is not None:
            report(run.vector)
        if time.perf_counter()-before < .02*seconds:
            chunk *= 2
        elif time.perf_counter()-before > .05*seconds:
            chunk = max(1, chunk//2)


def run_ufd_values(problem, seconds, seed, report):
    run_ufd(problem, seconds, seed, report, "hybrid")  # the method before this change: reads the formula, no derivatives


def casadi_model(problem):
    import casadi as C
    x = C.SX.sym("x", problem["dimension"])
    table = {k: getattr(C, k) for k in FUNCTIONS}
    table.update(abs=C.fabs, min=C.fmin, max=C.fmax, sum=total, pow=lambda a, b: a**b)
    return C, x, build(problem["expression"], [x[i] for i in range(problem["dimension"])], table)


def run_ipopt(problem, seconds, seed, report):
    end = time.perf_counter()+seconds
    C, x, f = casadi_model(problem)
    options = {"print_time": False, "show_eval_warnings": False, "ipopt": {"print_level": 0, "sb": "yes", "max_wall_time": seconds}}
    solver, rng = C.nlpsol("s", "ipopt", {"x": x, "f": f}, options), random.Random(seed)
    lo, hi = zip(*problem["bounds"])
    while time.perf_counter() < end:
        result = solver(x0=[rng.uniform(a, b) for a, b in problem["bounds"]], lbx=list(lo), ubx=list(hi))
        report([float(v) for v in result["x"].full().ravel()])


def run_lbfgsb(problem, seconds, seed, report):
    import numpy as np
    from scipy.optimize import minimize
    end = time.perf_counter()+seconds
    C, x, f = casadi_model(problem)
    both, rng = C.Function("g", [x], [f, C.gradient(f, x)]), random.Random(seed)

    def value(z):
        v, g = both(z)
        v, g = float(v), g.full().ravel()
        return (v, g) if math.isfinite(v) and np.isfinite(g).all() else (1e300, np.zeros(len(z)))
    while time.perf_counter() < end:
        start = [rng.uniform(a, b) for a, b in problem["bounds"]]
        report(minimize(value, start, jac=True, bounds=problem["bounds"], method="L-BFGS-B").x.tolist())


def run_scip(problem, seconds, seed, report):
    import pyscipopt as P
    begin, m = time.perf_counter(), P.Model()
    m.hideOutput()
    x = [m.addVar(lb=a, ub=b) for a, b in problem["bounds"]]
    table = {k: getattr(P, k) for k in ("sin", "cos", "exp", "log", "sqrt")}

    def least(a, b):  # min and max through the absolute value, which SCIP accepts
        return (a+b-abs(a-b))*.5
    table.update(abs=abs, sum=P.quicksum, tan=lambda a: P.sin(a)/P.cos(a), min=least,
                 max=lambda a, b: (a+b+abs(a-b))*.5,
                 pow=lambda a, b: a**b if isinstance(b, float) else P.exp(b*P.log(a)))
    goal = m.addVar(lb=None, ub=None)
    m.addCons(goal >= build(problem["expression"], x, table))
    m.setObjective(goal)
    m.setParam("limits/time", max(.1, seconds-(time.perf_counter()-begin)))
    m.setParam("limits/gap", 0.0)
    m.setParam("parallel/maxnthreads", 1)
    m.optimize()
    for solution in m.getSols():
        report([m.getSolVal(solution, v) for v in x])


def run_maingo(problem, seconds, seed, report):
    import maingopy as M
    begin = time.perf_counter()
    table = {k: getattr(M, k) for k in FUNCTIONS}
    table.update(abs=M.fabs, sum=total, min=M.min, max=M.max, pow=M.pow)

    class Model(M.MAiNGOmodel):
        def get_variables(self):
            return [M.OptimizationVariable(M.Bounds(a, b), M.VT_CONTINUOUS, "x%d" % i)
                    for i, (a, b) in enumerate(problem["bounds"])]

        def evaluate(self, v):
            result = M.EvaluationContainer()
            result.objective = build(problem["expression"], v, table)
            return result
    model = Model()  # kept alive: the solver holds only a pointer
    solver = M.MAiNGO(model)
    solver.set_option("loggingDestination", 0)
    solver.set_option("writeResultFile", 0)
    solver.set_option("maxTime", max(1, math.ceil(seconds-(time.perf_counter()-begin))))
    solver.solve()
    report(solver.get_solution_point())


class Late(Exception):
    pass


def run(job):
    """Best value of the original expression at the points a tool reports, inside the box."""
    problem, method, seconds, seed = job
    warnings.simplefilter("ignore")
    f, best, error = S.compile_expression(problem["expression"], problem["dimension"], T.NODES), math.inf, None
    start = time.perf_counter()

    def report(x):
        nonlocal best
        x = [min(hi, max(lo, float(v))) for v, (lo, hi) in zip(x, problem["bounds"])]
        if time.perf_counter()-start <= 1.5*seconds+1:
            try:
                best = min(best, f(x))
            except (ValueError, ArithmeticError):
                pass

    def stop(*_):
        raise Late
    signal.signal(signal.SIGALRM, stop)
    signal.alarm(math.ceil(3*seconds+10))
    try:
        globals()["run_"+method](problem, seconds, seed, report)
    except Late:
        error = "stopped late"
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"[:120]
    signal.alarm(0)
    return best, time.perf_counter()-start, error


def translate(target, which):
    """CUTEst problems whose formula can be read: the ones already seen, or the ones never run."""
    names = cutest.select() if which == "development" else unseen()
    with Pool() as pool:
        rows = pool.map(translate_one, names, chunksize=1)
    kept = [r for r in rows if "expression" in r]
    with gzip.open(target, "xt", encoding="utf-8") as stream:
        json.dump(dict(split=which, problems=kept, excluded={r["name"]: r["reason"] for r in rows if "reason" in r}),
                  stream, separators=(",", ":"))
    print(len(kept), "translated", {r["name"]: r["reason"] for r in rows if "reason" in r})


def unseen():
    import optiprofiler.problem_libs.s2mpj as library
    with open(Path(library.__file__).parent/"probinfo_python.csv", encoding="utf-8") as stream:
        rows = [r for r in csv.DictReader(stream) if r["ptype"] in "ub" and r["xtype"] == "r"]
    return sorted(r["problem_name"] for r in rows if 2 <= int(r["dim"]) <= 100
                  and r["problem_name"] not in cutest.SEEN | set(cutest.select()))


def translate_one(name):
    from benchmarks.cutest_import import translate as convert
    from optiprofiler.problem_libs.s2mpj.s2mpj_tools import _import_native_problem

    def stop(*_):
        raise TimeoutError("too slow to check")
    signal.signal(signal.SIGALRM, stop)
    signal.alarm(60)
    try:
        objective, box = cutest.load(name)
        node, dimension, bounds = convert(name, getattr(_import_native_problem(name), name)(), objective, box)
        return dict(name=name, dimension=dimension, bounds=bounds, expression=node)
    except Exception as exc:
        return dict(name=name, reason=f"{type(exc).__name__}: {exc}"[:120])
    finally:
        signal.alarm(0)


def main(source, target, seconds, seeds, methods=METHODS):
    from importlib.metadata import version
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        data = json.load(stream)
    problems = data["problems"]
    jobs = [(p, m, seconds, 30_000+s) for p in problems for m in methods for s in range(seeds if m in RANDOM else 1)]
    order = list(range(len(jobs)))
    random.Random(0).shuffle(order)  # so that a slow moment of the machine does not fall on one method
    with Pool(maxtasksperchild=20) as pool:
        results = dict(zip(order, pool.map(run, [jobs[i] for i in order], chunksize=1)))
    rates, cases = {m: [] for m in methods}, []
    for p in problems:
        mine = {m: [results[i] for i, j in enumerate(jobs) if j[0] is p and j[1] == m] for m in methods}
        best = min(r[0] for rows in mine.values() for r in rows)
        goal = best+TOLERANCE*max(1.0, abs(best))
        for m in methods:
            rates[m].append(sum(r[0] <= goal for r in mine[m])/len(mine[m]) if best < math.inf else 0.0)
        cases.append(dict(name=p["name"], dimension=p["dimension"], reference=best if best < math.inf else None,
                          success={m: rates[m][-1] for m in methods},
                          errors={m: rows[0][2] for m, rows in mine.items() if rows[0][2]}))
    families = {}
    for i, p in enumerate(problems):
        families.setdefault(p["name"][:5], []).append(i)
    grouped = {m: [statistics.fmean(rates[m][i] for i in members) for members in families.values()] for m in methods}
    report = dict(
        versions={p: version(p) for p in ("optiprofiler", "casadi", "pyscipopt", "maingopy", "scipy")},
        engines={x.__name__.split(".")[-1]: hashlib.sha256(Path(x.__file__).read_bytes()).hexdigest()
                 for x in (S, T, ufd_hybrid)},
        split=data["split"], problems=len(problems), families=len(families), seconds=seconds, seeds=seeds,
        mean_success={m: statistics.fmean(rates[m]) for m in methods},
        mean_success_large={m: statistics.fmean(r for r, p in zip(rates[m], problems) if p["dimension"] > 20)
                            for m in methods} if any(p["dimension"] > 20 for p in problems) else None,
        ufd_against={m: sign_test(grouped["ufd"], grouped[m]) for m in methods[1:]},
        mean_time={m: statistics.fmean(results[i][1] for i, j in enumerate(jobs) if j[1] == m) for m in methods},
        cases=cases)
    with open(target, "x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, indent=1, allow_nan=False)+"\n")
    print(json.dumps({k: report[k] for k in ("mean_success", "mean_success_large", "ufd_against", "mean_time")}, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "translate":
        translate(sys.argv[2], sys.argv[3])
    else:
        main(sys.argv[2], sys.argv[3], float(sys.argv[4]), int(sys.argv[5]))
