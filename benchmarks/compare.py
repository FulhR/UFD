"""Run from repository root with python -m benchmarks.compare OUTPUT_DIR."""
import argparse
import csv
import hashlib
import json
import math
import platform
import random
from collections import defaultdict
from pathlib import Path
from statistics import median

import numpy as np
import scipy
from scipy.optimize import differential_evolution, least_squares

from tools import ufd_orchestrator as orch, ufd_search as search, ufd_profile

BUDGET = 640
POP = 16
FAMILIES = (*search.DEFAULT_BOUNDS, "ellipsoid", "cigar", "griewank",
            "schwefel12", "zakharov", "alpine")
CANDIDATES = ("random", "continuous", "de", "de05")
METHODS = (*CANDIDATES, "restart", "scipy_de")
# Pressure, volume. https://www.itl.nist.gov/div898/strd/nls/data/LINKS/DATA/Misra1a.dat
DATA = Path(__file__).resolve().parents[1] / "templates" / "misra1a.example.json"
SPEC = json.loads(DATA.read_text(encoding="utf-8"))
OBS = SPEC["rows"]
CERTIFIED = 0.12455138894


def landscape(name, x):
    if name in search.DEFAULT_BOUNDS:
        return search.objective_value(name, x)
    if name == "ellipsoid":
        return sum(10 ** (6*i/(len(x)-1)) * v*v for i, v in enumerate(x))
    if name == "cigar":
        return x[0]**2 + 1e6 * sum(v*v for v in x[1:])
    if name == "griewank":
        return 1 + sum(v*v for v in x)/4000 - math.prod(
            math.cos(v/math.sqrt(i)) for i, v in enumerate(x, 1))
    if name == "schwefel12":
        return sum(sum(x[:i])**2 for i in range(1, len(x)+1))
    if name == "zakharov":
        z = sum(i*v/2 for i, v in enumerate(x, 1))
        return sum(v*v for v in x) + z*z + z**4
    if name == "alpine":
        return sum(abs(v * math.sin(v) + 0.1*v) for v in x)
    raise ValueError(name)


def instances(split):
    if split not in ("train", "test"):
        raise ValueError(split)
    for name in FAMILIES:
        for dim in (2, 3, 5, 8, 10):
            rng = random.Random(f"ufd-1/{name}/{dim}/{split}")
            shift = [rng.uniform(-2, 2) for _ in range(dim)]
            yield name, dim, shift


def solve(method, fn, dim, bounds, seed):
    """Internal benchmark callbacks never enter JSON/CLI objective specs."""
    calls = 0

    def counted(x):
        nonlocal calls
        calls += 1
        if calls > BUDGET:
            raise RuntimeError("evaluation budget exceeded")
        return fn(x)

    config = dict(objective="sphere", dimension=dim, bounds=bounds, seed=seed,
                  population_size=POP)
    if method in ("continuous", "restart"):
        spec = orch.normalize_portfolio(dict(config, mode=method, total_budget=BUDGET,
                                             pilot_budget=64, allocation_chunk=64))
        best = orch._schedule(spec, evaluator=counted)["best_result"]
        value, point = best["best_value"], best["best_vector"]
    elif method in ("random", "de", "de05"):
        config.update(algorithm="random" if method == "random" else "differential_evolution",
                      mutation=0.5 if method == "de05" else 0.8, budget=BUDGET)
        best = search.SearchState(config, evaluator=counted).advance(BUDGET)
        value, point = best["best_value"], best["best_vector"]
    elif method == "scipy_de":
        rng = np.random.default_rng(seed)
        initial = rng.uniform(*bounds, size=(POP, dim))
        result = differential_evolution(
            lambda x: counted(x.tolist()), [tuple(bounds)] * dim, init=initial,
            rng=rng, maxiter=BUDGET // POP - 1, polish=False, tol=0, atol=0)
        value, point = float(result.fun), result.x.tolist()
    else:
        raise ValueError(method)
    if not math.isfinite(value) or calls != BUDGET:
        raise RuntimeError((method, calls, value))
    return value, calls, point


def choose(training):
    """Rank the candidate methods using only training data."""
    ranks = defaultdict(lambda: dict.fromkeys(CANDIDATES, 0))
    for row in training:
        if row["split"] != "train":
            raise ValueError("selection requires training rows only")
        totals = ranks[row["family"]]
        for method in CANDIDATES:
            totals[method] += sum(row[other] < row[method] for other in CANDIDATES)
    return {family: min(scores, key=scores.get) for family, scores in ranks.items()}


def synthetic(split, policy=None):
    seeds = range(5) if split == "train" else range(100, 105)
    for family, dim, shift in instances(split):
        def fn(x):
            return landscape(family, [v-b for v, b in zip(x, shift)])

        for seed in seeds:
            row = dict(split=split, family=family, dim=dim, seed=seed)
            for method in METHODS:
                row[method] = solve(method, fn, dim, [-5, 5], seed)[0]
            if policy is not None:
                row["policy"] = row[policy[family]]
            yield row


def regression():
    for name, bounds in search.DEFAULT_BOUNDS.items():
        for seed in range(50):
            row = dict(family=name, seed=seed)
            for method in ("random", "restart", "continuous", "de"):
                row[method] = solve(method, lambda x: landscape(name, x), 5, list(bounds), seed)[0]
            yield row


def residuals(point):
    a, b = 500*point[0], 0.002*point[1]
    return [-a * math.expm1(-b*x) - y for x, y in OBS]


def rss(point):
    return sum(v*v for v in residuals(point))


def profiled_fit():
    result = ufd_profile.fit(SPEC)
    return result["rss"], result["evaluations"], [result["a"]/500, result["b"]/.002]


def local_fit():
    calls = 0

    def counted(x):
        nonlocal calls
        calls += 1
        if calls > BUDGET:
            raise RuntimeError("least squares exceeded cap")
        return residuals(x.tolist())

    result = least_squares(counted, [1., .05], bounds=(0., 1.))
    if not result.success:
        raise RuntimeError(result.message)
    return float(2*result.cost), calls, result.x.tolist()


def measured():
    def record(method, seed, result):
        value, calls, point = result
        return dict(method=method, seed=seed, rss=value, calls=calls, a=500*point[0],
                    b=.002*point[1], target=int(abs(value-CERTIFIED) <= 1e-8))

    for seed in range(200, 230):
        for method in METHODS:
            yield record(method, seed, solve(method, rss, 2, [0, 1], seed))
    yield record("profile", "", profiled_fit())
    yield record("scipy_ls", "", local_fit())


def tally(rows, a, b):
    wins = sum(r[a] < r[b] for r in rows)
    ties = sum(r[a] == r[b] for r in rows)
    return [wins, ties, len(rows)-wins-ties]


def summarize(test, panel, real):
    groups = defaultdict(list)
    for row in test:
        groups[row["family"], row["dim"]].append(row)
    scores = [{m: median(r[m] for r in rows) for m in (*METHODS, "policy")}
              for rows in groups.values()]
    return {
        "win_tie_loss_regression": {m: tally(panel, "continuous", m) for m in ("restart", "de")},
        "win_tie_loss_test": {f"{a}_vs_{b}": tally(scores, a, b)
                              for a in ("continuous", "policy")
                              for b in ("restart", "random", "de", "de05", "scipy_de")},
        "misra1a": {m: dict(median_rss=median(r["rss"] for r in real if r["method"] == m),
                            hits=sum(r["target"] for r in real if r["method"] == m),
                            runs=sum(r["method"] == m for r in real),
                            calls_per_run=next(r["calls"] for r in real if r["method"] == m))
                    for m in (*METHODS, "profile", "scipy_ls")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    dest = parser.parse_args().output
    dest.mkdir(parents=True, exist_ok=False)

    def save(name, rows):
        rows = list(rows)
        with (dest / name).open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        return rows

    def dump(name, data):
        with (dest/name).open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")

    panel = save("regression.csv", regression())
    training = save("train.csv", synthetic("train"))
    policy = choose(training)
    dump("policy.json", policy)
    test = save("test.csv", synthetic("test", policy))
    real = save("misra1a.csv", measured())
    report = summarize(test, panel, real)
    report["versions"] = dict(python=platform.python_version(), scipy=scipy.__version__, numpy=np.__version__)
    files = [DATA, Path(ufd_profile.__file__), Path(__file__), Path(search.__file__), Path(orch.__file__), Path(__file__).with_name("PROTOCOL.md")]
    report["sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in files + list(dest.iterdir()) if p.is_file()}
    dump("summary.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
