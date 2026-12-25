"""Generate objectives with known structure and audit the transform selector on unused seeds.

python -m benchmarks.transforms 20261 4 out.json   # seed, cases per family, new file
"""
from __future__ import annotations

import json
import math
import platform
import statistics
import sys
import time
from collections import Counter
from multiprocessing import Pool
from random import Random

from tools import ufd_transform as T

AUDIT_RUNS = 10


def v(i): return {"var": i}
def c(x): return {"const": x}
def op(name, *args): return {"op": name, "args": list(args)}
def sq(x): return op("pow", x, c(2))
def shift(i, s): return op("sub", v(i), c(s))


def ripple(x, depth):
    """Rastrigin term, zero at x = 0."""
    return op("add", sq(x), op("mul", c(depth), op("sub", c(1), op("cos", op("mul", c(2*math.pi), x)))))


def rotated(rng, n, s):
    """Dense random directions: every variable enters every term."""
    rows = [[rng.gauss(0, 1) for _ in range(n)] for _ in range(n)]
    return [op("sum", *[op("mul", c(a/math.hypot(*row)), shift(i, s[i])) for i, a in enumerate(row)])
            for row in rows]


def separable(rng):
    n = rng.randint(4, 8)
    return op("sum", *[ripple(shift(i, rng.uniform(-3, 3)), rng.uniform(3, 10)) for i in range(n)]), [[-5, 5]]*n


def partly_linear(rng):
    """Least squares for a*exp(-b*x) + d*x with exact targets."""
    a, b, d = rng.uniform(2, 40), rng.uniform(.2, 2), rng.uniform(-3, 3)
    xs = [i/2 for i in range(1, 9)]
    model = lambda x: op("add", op("mul", v(0), op("exp", op("neg", op("mul", v(1), c(x))))), op("mul", v(2), c(x)))
    return op("sum", *[sq(op("sub", model(x), c(a*math.exp(-b*x)+d*x))) for x in xs]), [[-50, 50], [.05, 5], [-10, 10]]


def wide_scale(rng):
    """Coupled rows in log coordinates, over eight decades."""
    n = rng.randint(2, 5)
    s = [rng.uniform(-3, 3)*math.log(10) for _ in range(n)]
    rows = [[rng.gauss(0, 1) for _ in range(n)] for _ in range(n)]
    terms = [op("abs", op("sum", *[op("mul", c(a), op("sub", op("log", v(i)), c(s[i]))) for i, a in enumerate(row)]))
             for row in rows]
    return op("sum", *terms), [[1e-4, 1e4]]*n


def composite(rng):
    """Independent valley blocks: split, then eliminate one variable per block."""
    k, terms = rng.randint(2, 4), []
    for j in range(k):
        s, w = rng.uniform(-1.5, 1.5), rng.uniform(5, 100)
        x, y = v(2*j), v(2*j+1)
        terms += [op("mul", c(w), sq(op("sub", y, op("mul", x, x)))), ripple(op("sub", x, c(s)), 3.0)]
    return op("sum", *terms), [[-3, 3], [-1, 9]]*k


def no_structure(rng):
    """Control. No supported form applies on a signed box."""
    n = rng.randint(3, 6)
    s = [rng.uniform(-3, 3) for _ in range(n)]
    return op("sum", *[op("sqrt", op("add", c(.01), ripple(r, 4.0))) for r in rotated(rng, n, s)]), [[-5, 5]]*n


def inert_warp(rng):
    """Control. Warps apply on a narrow positive box but have almost nothing to change."""
    n = rng.randint(3, 6)
    s = [rng.uniform(10.2, 10.8) for _ in range(n)]
    return op("sum", *[op("abs", r) for r in rotated(rng, n, s)]), [[10, 11]]*n


def harmful_warp(rng):
    """Control. The optimum sits where log and reciprocal maps sample least."""
    n = rng.randint(3, 6)
    s = [rng.uniform(850, 990) for _ in range(n)]
    return op("sum", *[op("abs", r) for r in rotated(rng, n, s)]), [[1e-3, 1000]]*n


FAMILIES = (separable, partly_linear, wide_scale, composite, no_structure, inert_warp, harmful_warp)
CONTROLS = {"no_structure", "inert_warp", "harmful_warp"}


def scipy_de(spec, seeds):
    """Optional external reference. One full evaluation per call, no polishing."""
    from scipy.optimize import differential_evolution
    from tools.ufd_search import objective_value
    out = []
    for seed in seeds:
        n, calls = spec["dimension"], 0
        best = math.inf

        def f(x):
            nonlocal calls, best
            calls += 1
            value = objective_value("custom", list(map(float, x)), spec["expression"])
            if calls <= spec["budget"]:
                best = min(best, value)
            return value
        members = 16
        rng = Random(seed)
        init = [[lo+(hi-lo)*rng.random() for lo, hi in spec["bounds"]] for _ in range(members)]
        differential_evolution(f, spec["bounds"], init=init, polish=False, tol=0, atol=0,
                               maxiter=spec["budget"]//members, seed=seed % 2**32)
        out.append(best)
    return out


def audit(family, index, seed, use_scipy):
    rng = Random(f"{seed}-{family.__name__}-{index}")
    expression, bounds = family(rng)
    raw = dict(objective_name=f"{family.__name__}-{index}", expression=expression,
               dimension=len(bounds), bounds=bounds, seed=rng.randrange(10**6))
    start = time.perf_counter()
    artifact = T.discover(raw)
    seconds = time.perf_counter()-start
    spec, forms = artifact["spec"], T.propose(artifact["spec"])
    # Labels far from both the race and the confirmation stage.
    seeds = [2**40 + 1_000_003*i + spec["seed"] for i in range(AUDIT_RUNS)]
    scores = {a["name"]: [T.ArmRun(spec, a, s).advance_to(spec["budget"]) for s in seeds] for a in forms}
    charged = spec["budget"] + math.ceil(artifact["race"]["evaluations"])
    scores["identity_charged"] = [T.ArmRun(spec, forms[0], s).advance_to(charged) for s in seeds]
    if use_scipy:
        scores["scipy_de"] = scipy_de(spec, seeds)
    medians = {k: statistics.median(x) for k, x in scores.items()}
    names = [a["name"] for a in forms]
    chosen = artifact["result"]["recommended"]
    everything = max(forms, key=lambda a: (a["complexity"], a["name"]))["name"]
    tol = spec["tolerance"]
    against = {"identity": medians["identity"], "identity_charged": medians["identity_charged"],
               "everything": medians[everything],
               "random_form": medians[Random(f"pick-{seed}-{index}").choice(names)],
               "oracle": min(medians[n] for n in names)}
    if use_scipy:
        against["scipy_de"] = medians["scipy_de"]
    return dict(case=raw["objective_name"], family=family.__name__, dimension=len(bounds), forms=names,
                status=artifact["result"]["status"], recommended=chosen,
                worth_selection_cost=artifact["result"]["worth_selection_cost"],
                abandoned={a["name"]: a["reason"] for a in artifact["race"]["abandoned"]},
                selection_evaluations=artifact["race"]["evaluations"], audit_medians=medians,
                audit_vs={k: T.compare(medians[chosen], x, tol) for k, x in against.items()},
                seconds=seconds, artifact_sha256=artifact["artifact_sha256"])


def summarize(rows):
    label = {-1: "better", 0: "tied", 1: "worse"}
    out = {}
    for name in dict.fromkeys(r["family"] for r in rows):
        group = [r for r in rows if r["family"] == name]
        out[name] = dict(
            cases=len(group), statuses=dict(Counter(r["status"] for r in group)),
            recommended=dict(Counter(r["recommended"] for r in group)),
            worth_selection_cost=sum(r["worth_selection_cost"] for r in group),
            abandoned=dict(Counter(x for r in group for x in r["abandoned"].values())),
            median_selection_evaluations=statistics.median(r["selection_evaluations"] for r in group),
            audit={k: dict(Counter(label[r["audit_vs"][k]] for r in group)) for k in group[0]["audit_vs"]})
    changed = [r for r in rows if r["recommended"] != "identity"]
    return dict(families=out, recommendations_changed=len(changed),
                changed_but_not_better_on_audit=[r["case"] for r in changed if r["audit_vs"]["identity"] != -1],
                control_changes=[r["case"] for r in changed if r["family"] in CONTROLS])


def main():
    seed, per_family, target = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    try:
        import scipy
        version = scipy.__version__
    except ImportError:
        version = None
    jobs = [(f, i, seed, version is not None) for f in FAMILIES for i in range(per_family)]
    with Pool() as pool:
        rows = pool.starmap(audit, jobs, chunksize=1)
    report = dict(seed=seed, cases_per_family=per_family, python=platform.python_version(), scipy=version,
                  engine_sha256=T.engine_sha256(), audit_runs=AUDIT_RUNS, summary=summarize(rows), cases=rows)
    with open(target, "x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, indent=1, allow_nan=False)+"\n")
    print(json.dumps(report["summary"], indent=1))


if __name__ == "__main__":
    main()
