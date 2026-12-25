"""Black-box comparison on CUTEst problems, a collection UFD's development never used.

python -m benchmarks.cutest list                 # selected problems, no method is run
python -m benchmarks.cutest new.json 5           # needs optiprofiler, scipy and cma
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import random
import statistics
import sys
import time
import warnings
from multiprocessing import Pool
from pathlib import Path

from benchmarks.external import PER_DIMENSION, STAGES, TOLERANCE, Spent, external, sign_test
from tools import ufd_hybrid

METHODS = ("ufd", "scipy_de", "scipy_dual_annealing", "scipy_multistart_lbfgsb", "cma_bipop")
# More than 5 ms per call here, which would take hours without adding other kinds of problem.
# SIM2BQP has a single free variable.
SLOW = set("ARGLINB BENNETT5LS CHWIRUT1LS ENSOLS FBRAIN2LS FBRAIN3LS GAUSS1LS GAUSS2LS GAUSS3LS HAHN1LS "
           "MAXLIKA NELSONLS SIM2BQP SPECAN VESUVIALS VESUVIOLS VESUVIOULS".split())
# Also in SciPy's suite or in BBOB, which were used for development, or a variant of those.
SEEN = set("BEALE MODBEALE BIGGS3 BIGGS6 BOX2 BOX3 BOXBODLS BRANIN CAMEL6 CHNROSNB CHNRSNBM CHEBYQAD COSINE CUBE "
           "EGGCRATE EGGCRATEB ELATVIDU ELATVIDUB EXP2B EXTROSNB FLETCHCR FREUROTH GENROSE GENROSEB GULF HART6 HELIX "
           "HIMMELBB HIMMELBCLS HIMMELBF HIMMELBG HIMMELBH HS1 HS2 HS38 JENSMP JUDGE JUDGEB KOWOSB LEVYMONT LEVYMONT5 "
           "LEVYMONT6 LEVYMONT7 LEVYMONT8 LEVYMONT9 LEVYMONT10 LIARWHD MCCORMCK MEYER3 MGH09LS MGH10LS MGH10SLS "
           "POWELLSG POWER POWERSUM POWERSUMB PRICE3B PRICE4B QING QINGB QUARTC DQRTIC ROSENBR ROSENBRTU S308 "
           "SINEVAL STREG TRIDIA TRIGON1 TRIGON1B TRIGON2 TRIGON2B VENTERS WAYSEA1 WAYSEA1B WAYSEA2B ZANGWIL2 "
           "HATFLDA HATFLDB HATFLDD HATFLDE HATFLDFL HATFLDFLS".split())


def select():
    """One problem per family, those sharing five first letters, chosen by hash."""
    import optiprofiler.problem_libs.s2mpj as library
    families = {}
    with open(Path(library.__file__).parent/"probinfo_python.csv", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            name = row["problem_name"]
            if (row["ptype"] in "ub" and row["xtype"] == "r" and 2 <= int(row["dim"]) <= 20
                    and name not in SLOW | SEEN):
                families.setdefault(name[:5], []).append(name)
    return sorted(min(names, key=lambda n: hashlib.sha256(n.encode()).hexdigest()) for names in families.values())


def load(name):
    """The problem and its box. Open sides are placed near ten times the scale of the usual starting point."""
    from optiprofiler.problem_libs.s2mpj import s2mpj_load
    problem, rng, box = s2mpj_load(name), random.Random("box-" + name), []
    for start, lo, hi in zip(problem.x0, problem.xl, problem.xu):
        reach = max(1.0, abs(start))
        low = float(lo) if abs(lo) < 1e10 else float(min(start, hi) - rng.uniform(8, 12)*reach)
        high = float(hi) if abs(hi) < 1e10 else float(max(start, low) + rng.uniform(8, 12)*reach)
        box.append((low, high))
    free = [i for i, (low, high) in enumerate(box) if low < high]

    def value(x):  # variables fixed by the problem are not searched
        full = [low for low, _ in box]
        for i, t in zip(free, x):
            full[i] = float(t)
        return float(problem.fun(full))
    return value, [box[i] for i in free]


def run(job):
    name, method, seed = job
    warnings.simplefilter("ignore")
    objective, box = load(name)
    n, calls, history, start = len(box), 0, [], time.perf_counter()
    budget = PER_DIMENSION*n

    def f(x):
        nonlocal calls
        if calls >= budget:
            raise Spent
        calls += 1
        value = objective(x)
        if not math.isfinite(value):
            value = 1e300
        if not history or value < history[-1][1]:
            history.append((calls, value))
        return value
    if method == "ufd":
        ufd_hybrid.HybridState(n, seed, lambda z: f([a+(b-a)*t for (a, b), t in zip(box, z)])).advance(budget)
    else:
        attempt = 0
        try:
            while True:
                external(method, f, box, seed + 1_000_003*attempt)
                attempt += 1
        except Spent:
            pass
    return n, history, time.perf_counter()-start


def main(target, runs, names=None):
    from importlib.metadata import version
    names = names or select()
    jobs = [(p, m, 20_000+s) for p in names for m in METHODS for s in range(runs)]
    with Pool() as pool:
        results = dict(zip(jobs, pool.map(run, jobs, chunksize=2)))
    rates = {m: {s: [] for s in STAGES} for m in METHODS}
    cases = []
    for p in names:
        mine = {j[1:]: r for j, r in results.items() if j[0] == p}
        best = min(h[-1][1] for _, h, _ in mine.values())
        goal, n = best + TOLERANCE*max(1.0, abs(best)), next(iter(mine.values()))[0]
        for m in METHODS:
            hits = [next((e for e, v in mine[m, 20_000+s][1] if v <= goal), math.inf)/n for s in range(runs)]
            for s in STAGES:
                rates[m][s].append(sum(h <= s for h in hits)/runs)
        cases.append(dict(name=p, dimension=n, reference=best, success={m: rates[m][STAGES[-1]][-1] for m in METHODS}))
    report = dict(
        versions={p: version(p) for p in ("optiprofiler", "scipy", "cma")},
        engine=hashlib.sha256(Path(ufd_hybrid.__file__).read_bytes()).hexdigest(),
        problems=len(names), runs=runs, budget_per_dimension=PER_DIMENSION,
        mean_success={m: {s: statistics.fmean(rates[m][s]) for s in STAGES} for m in METHODS},
        ufd_against={m: {s: sign_test(rates["ufd"][s], rates[m][s]) for s in STAGES} for m in METHODS[1:]},
        seconds={m: sum(r[2] for j, r in results.items() if j[1] == m) for m in METHODS}, cases=cases)
    with open(target, "x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, indent=1, allow_nan=False)+"\n")
    print(json.dumps({k: report[k] for k in ("mean_success", "ufd_against", "seconds")}, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "list":
        print(*select(), sep="\n")
    else:
        main(sys.argv[1], int(sys.argv[2]))
