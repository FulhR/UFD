"""Does reformulating before searching help Ipopt itself? Same solver, same time, original against reformulated.

python -m benchmarks.reformulated run problems.json.gz new.json 1 3     # seconds, seeds; needs casadi
"""
from __future__ import annotations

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

from benchmarks.external import TOLERANCE, sign_test
from benchmarks.formula import FUNCTIONS, Late, build, run_ufd, total
from tools import ufd_hybrid, ufd_search as S, ufd_transform as T

METHODS = ("original", "reformulated", "split", "project", "ufd")


class Block:
    """Ipopt on one independent part, optionally with its solved variables eliminated by a symbolic linear system.

    The reduced problem ignores the bounds of the solved variables, so every run ends with Ipopt on the full part.
    """

    def __init__(self, node, used, solved, bounds, seconds):
        import casadi as C
        self.used, self.solved, self.bounds = used, solved, bounds
        self.search = [v for v in used if v not in solved]
        self.value, self.best, self.point = S.compile_expression(node, len(bounds), T.NODES), math.inf, {}
        x = {v: C.SX.sym(f"x{v}") for v in used}
        table = {k: getattr(C, k) for k in FUNCTIONS}
        table.update(abs=C.fabs, min=C.fmin, max=C.fmax, sum=total, pow=lambda a, b: a**b)
        f = build(node, x, table)
        options = {"print_time": False, "show_eval_warnings": False,
                   "ipopt": {"print_level": 0, "sb": "yes", "max_wall_time": seconds}}
        self.full = C.nlpsol("full", "ipopt", {"x": C.vertcat(*x.values()), "f": f}, options)
        self.inner = self.reduced = None
        if solved:
            y, z = C.vertcat(*[x[v] for v in self.search]), C.vertcat(*[x[v] for v in solved])
            zero = C.DM.zeros(len(solved))
            curve, slope = C.hessian(f, z)[0], C.substitute(C.gradient(f, z), z, zero)
            inner = C.solve(curve, -slope)  # f is quadratic in z, so this is its stationary point
            self.inner = C.Function("inner", [y], [inner])
            if self.search:
                self.reduced = C.nlpsol("reduced", "ipopt", {"x": y, "f": C.substitute(f, z, inner)}, options)

    def restart(self, rng):
        x = {v: rng.uniform(*self.bounds[v]) for v in self.used}
        if self.inner is not None:
            y = [x[v] for v in self.search]
            if self.reduced is not None:
                lo, hi = zip(*[self.bounds[v] for v in self.search])
                y = [float(v) for v in self.reduced(x0=y, lbx=list(lo), ubx=list(hi))["x"].full().ravel()]
            z = [float(v) for v in self.inner(y).full().ravel()]
            if all(map(math.isfinite, y+z)):
                x.update(zip(self.search, y))
                x.update((v, min(self.bounds[v][1], max(self.bounds[v][0], t))) for v, t in zip(self.solved, z))
                self.keep(x)
        lo, hi = zip(*[self.bounds[v] for v in self.used])
        end = self.full(x0=[x[v] for v in self.used], lbx=list(lo), ubx=list(hi))["x"].full().ravel()
        return self.keep(dict(zip(self.used, map(float, end))))

    def keep(self, x):
        x = {v: min(self.bounds[v][1], max(self.bounds[v][0], t)) for v, t in x.items()}
        try:
            value = self.value([x.get(v, 0.0) for v in range(len(self.bounds))])
        except (ValueError, ArithmeticError):
            return
        if value < self.best:
            self.best, self.point = value, x


def run_ipopt(problem, seconds, seed, report, split=False, project=False):
    end, rng = time.process_time()+seconds, random.Random(seed)
    spec = T.normalize_spec(dict(expression=problem["expression"], dimension=problem["dimension"], bounds=problem["bounds"]))
    arm = T.build_arm(spec, split, project, "none")
    blocks = [Block(b["expression"], sorted(b["search"]+b["solved"]), b["solved"], problem["bounds"], seconds)
              for b in arm["blocks"]]
    while time.process_time() < end:
        for block in blocks:
            before = block.best
            block.restart(rng)
            if block.best < before and all(b.point for b in blocks):
                x = [(lo+hi)/2 for lo, hi in problem["bounds"]]
                for b in blocks:
                    for v, t in b.point.items():
                        x[v] = t
                report(x)
            if time.process_time() >= end:
                break


ARMS = dict(original={}, reformulated=dict(split=True, project=True), split=dict(split=True),
            project=dict(project=True))


def warm():
    """Load CasADi and Ipopt beforehand, so that no run pays for it."""
    import casadi as C
    x = C.SX.sym("x")
    C.nlpsol("s", "ipopt", {"x": x, "f": x*x}, {"print_time": False, "ipopt": {"print_level": 0, "sb": "yes"}})(x0=1)


def run(job):
    """Successive best values of the original expression, each with the time when it was reported."""
    problem, method, seconds, seed = job
    warnings.simplefilter("ignore")
    f, history, error = S.compile_expression(problem["expression"], problem["dimension"], T.NODES), [], None
    start = time.process_time()  # processor time, so that other programs do not count

    def report(x):
        now = time.process_time()-start
        try:
            value = f([min(hi, max(lo, float(v))) for v, (lo, hi) in zip(x, problem["bounds"])])
        except (ValueError, ArithmeticError):
            return
        if now <= 1.1*seconds and (not history or value < history[-1][1]):
            history.append((now, value))

    def stop(*_):
        raise Late
    signal.signal(signal.SIGALRM, stop)
    signal.alarm(math.ceil(3*seconds+10))
    try:
        if method == "ufd":
            run_ufd(problem, seconds, seed, report)
        else:
            run_ipopt(problem, seconds, seed, report, **ARMS[method])
    except Late:
        error = "stopped late"
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"[:120]
    signal.alarm(0)
    return history, error


def expected_time(rows, goal, seconds):
    """Time spent over successes: what a solution costs on average when failed runs are repeated."""
    hits = [next((t for t, v in history if v <= goal), None) for history, _ in rows]
    found = sum(t is not None for t in hits)
    return found/len(rows), sum(seconds if t is None else t for t in hits)/found if found else math.inf


def main(source, target, seconds, seeds, methods=METHODS):
    from importlib.metadata import version
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        problems = json.load(stream)["problems"]
    jobs = [(p, m, seconds, 40_000+s) for p in problems for m in methods for s in range(seeds)]
    order = list(range(len(jobs)))
    random.Random(0).shuffle(order)
    with Pool(initializer=warm, maxtasksperchild=20) as pool:
        results = dict(zip(order, pool.map(run, [jobs[i] for i in order], chunksize=1)))
    cases = []
    for k, p in enumerate(problems):
        mine = {m: [results[(k*len(methods)+j)*seeds+s] for s in range(seeds)] for j, m in enumerate(methods)}
        best = min((h[-1][1] for rows in mine.values() for h, _ in rows if h), default=math.inf)
        goal = best+TOLERANCE*max(p.get("scale", 1.0), abs(best))
        both = {m: expected_time(rows, goal, seconds) for m, rows in mine.items()}
        cases.append(dict(name=p["name"], group=p.get("group", p["name"][:5]), kind=p.get("kind"), dimension=p["dimension"],
                          reference=best if best < math.inf else None,
                          success={m: v[0] for m, v in both.items()},
                          expected_time={m: v[1] if v[1] < math.inf else None for m, v in both.items()},
                          errors={m: rows[0][1] for m, rows in mine.items() if rows[0][1]}))
    report = dict(
        versions=dict(casadi=version("casadi")), seconds=seconds, seeds=seeds, problems=len(problems),
        engines={x.__name__.split(".")[-1]: hashlib.sha256(Path(x.__file__).read_bytes()).hexdigest()
                 for x in (S, T, ufd_hybrid)},
        summary={kind or "all": summary([c for c in cases if kind in (None, c["kind"])], methods)
                 for kind in [None, *sorted({c["kind"] for c in cases if c["kind"]})]},
        cases=cases)
    with open(target, "x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, indent=1, allow_nan=False)+"\n")
    print(json.dumps(report["summary"], indent=1))


def speedups(cases, method, base="original"):
    """Mean logarithm of the ratio of expected times per group. Ratios are kept within ten to one and
    a side that never succeeds counts as ten times worse. Both failing counts as equal."""
    groups = {}
    for c in cases:
        a, b = c["expected_time"][base], c["expected_time"][method]
        ratio = 0.0 if a == b else math.log(10) if a is None else -math.log(10) if b is None else math.log(a/b)
        groups.setdefault(c["group"], []).append(max(-math.log(10), min(math.log(10), ratio)))
    return [statistics.fmean(g) for g in groups.values()]


def summary(cases, methods):
    result = dict(problems=len(cases), success={m: statistics.fmean(c["success"][m] for c in cases) for m in methods},
                  against_original={})
    for m in methods[1:]:
        logs = speedups(cases, m)
        result["against_original"][m] = dict(sign_test(logs, [0.0]*len(logs)), median_speedup=math.exp(statistics.median(logs)),
                                             mean_speedup=math.exp(statistics.fmean(logs)))
    return result


if __name__ == "__main__":
    main(sys.argv[2], sys.argv[3], float(sys.argv[4]), int(sys.argv[5]))
