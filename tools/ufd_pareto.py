#!/usr/bin/env python3
"""Reproducible two-objective Pareto search (NSGA-II vs random baseline).

This searches explicit bounded JSON expressions. It is not a scientific simulator,
a physical experiment, a proof engine, or evidence that a mechanism exists.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import statistics
import sys
from pathlib import Path
from typing import Any

try:
    from .ufd_search import evaluate_expression, validate_expression
except ImportError:
    from ufd_search import evaluate_expression, validate_expression

SCHEMA_RUN = "ufd.pareto.run.v1"
SCHEMA_COMPARE = "ufd.pareto.compare.v1"
ALGORITHMS = ("random", "nsga2")
MAX_TOTAL_EVALUATIONS = 2_000_000
MAX_NSGA2_SORT_WORK = 20_000_000


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def engine_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def normalize_spec(raw: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("spec must be a JSON object")
    dimension = raw.get("dimension")
    budget = raw.get("budget")
    population = raw.get("population_size", 40)
    seed = raw.get("seed", 0)
    algorithm = raw.get("algorithm", "nsga2")
    bounds = raw.get("bounds")
    objectives = raw.get("objectives")
    reference = raw.get("reference_point")
    crossover = raw.get("crossover_probability", 0.9)
    mutation = raw.get("mutation_probability")
    eta_c = raw.get("eta_c", 15.0)
    eta_m = raw.get("eta_m", 20.0)

    if isinstance(dimension, bool) or not isinstance(dimension, int) or not 1 <= dimension <= 100:
        raise ValueError("dimension must be an integer from 1 to 100")
    if isinstance(budget, bool) or not isinstance(budget, int) or not 1 <= budget <= 1_000_000:
        raise ValueError("budget must be an integer from 1 to 1,000,000")
    if algorithm not in ALGORITHMS:
        raise ValueError("algorithm must be random or nsga2")
    if isinstance(population, bool) or not isinstance(population, int) or not 4 <= population <= 500:
        raise ValueError("population_size must be an integer from 4 to 500")
    if algorithm == "nsga2" and budget < population:
        raise ValueError("budget must be at least population_size for nsga2")
    if algorithm == "nsga2" and budget * population > MAX_NSGA2_SORT_WORK:
        raise ValueError("budget × population_size exceeds the NSGA-II non-dominated-sort work cap")
    if isinstance(seed, bool) or not isinstance(seed, int) or not -(2**63) <= seed < 2**63:
        raise ValueError("seed must be a signed 64-bit integer")
    if not isinstance(bounds, list) or len(bounds) != 2 or any(
        isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in bounds
    ):
        raise ValueError("bounds must be [lower, upper] with finite numeric values")
    lower, upper = float(bounds[0]), float(bounds[1])
    if not lower < upper:
        raise ValueError("bounds lower value must be smaller than upper value")
    if not isinstance(objectives, list) or len(objectives) != 2:
        raise ValueError("exactly two objectives are required for the current hypervolume implementation")
    normalized_objectives = []
    names = set()
    for i, objective in enumerate(objectives):
        if not isinstance(objective, dict):
            raise ValueError("objectives[" + str(i) + "] must be an object")
        name = objective.get("name")
        direction = objective.get("direction")
        expression = objective.get("expression")
        if not isinstance(name, str) or not name.strip() or len(name) > 100:
            raise ValueError("each objective needs a non-empty name of at most 100 characters")
        if name in names:
            raise ValueError("objective names must be unique")
        names.add(name)
        if direction not in ("minimize", "maximize"):
            raise ValueError("objective direction must be minimize or maximize")
        validate_expression(expression, dimension)
        normalized_objectives.append({"name": name, "direction": direction, "expression": expression})
    if not isinstance(reference, list) or len(reference) != 2 or any(
        isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in reference
    ):
        raise ValueError("reference_point must contain two finite values in minimization-oriented objective space")
    if not isinstance(crossover, (int, float)) or isinstance(crossover, bool) or not math.isfinite(crossover) or not 0 <= crossover <= 1:
        raise ValueError("crossover_probability must be finite and in [0, 1]")
    if mutation is None:
        mutation = 1.0 / dimension
    if not isinstance(mutation, (int, float)) or isinstance(mutation, bool) or not math.isfinite(mutation) or not 0 <= mutation <= 1:
        raise ValueError("mutation_probability must be finite and in [0, 1]")
    for name, value in (("eta_c", eta_c), ("eta_m", eta_m)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 1 <= value <= 100:
            raise ValueError(name + " must be finite and in [1, 100]")
    return {
        "dimension": dimension, "bounds": [lower, upper], "budget": budget,
        "population_size": population, "seed": seed, "algorithm": algorithm,
        "objectives": normalized_objectives, "reference_point": [float(x) for x in reference],
        "crossover_probability": float(crossover), "mutation_probability": float(mutation),
        "eta_c": float(eta_c), "eta_m": float(eta_m),
    }


def evaluate_candidate(vector: list[float], spec: dict[str, Any]) -> dict[str, Any]:
    raw_values, scores = [], []
    for objective in spec["objectives"]:
        value = evaluate_expression(objective["expression"], vector)
        raw_values.append(value)
        scores.append(value if objective["direction"] == "minimize" else -value)
    return {"vector": vector[:], "values": raw_values, "scores": scores}


def dominates(a: list[float], b: list[float]) -> bool:
    return all(x <= y for x, y in zip(a, b)) and any(x < y for x, y in zip(a, b))


def nondominated_sort(population: list[dict[str, Any]]) -> list[list[int]]:
    count = len(population)
    dominated_sets = [[] for _ in range(count)]
    domination_counts = [0] * count
    first = []
    for p in range(count):
        for q in range(p + 1, count):
            ps, qs = population[p]["scores"], population[q]["scores"]
            if dominates(ps, qs):
                dominated_sets[p].append(q)
                domination_counts[q] += 1
            elif dominates(qs, ps):
                dominated_sets[q].append(p)
                domination_counts[p] += 1
        if domination_counts[p] == 0:
            first.append(p)
    fronts = []
    current = first
    while current:
        fronts.append(current)
        next_front = []
        for p in current:
            for q in dominated_sets[p]:
                domination_counts[q] -= 1
                if domination_counts[q] == 0:
                    next_front.append(q)
        current = next_front
    return fronts


def crowding_distances(front: list[int], population: list[dict[str, Any]]) -> dict[int, float]:
    distances = {i: 0.0 for i in front}
    if len(front) <= 2:
        return {i: math.inf for i in front}
    for objective_index in range(2):
        ordered = sorted(front, key=lambda i: population[i]["scores"][objective_index])
        distances[ordered[0]] = math.inf
        distances[ordered[-1]] = math.inf
        low = population[ordered[0]]["scores"][objective_index]
        high = population[ordered[-1]]["scores"][objective_index]
        if high == low:
            continue
        for pos in range(1, len(ordered) - 1):
            index = ordered[pos]
            if math.isfinite(distances[index]):
                before = population[ordered[pos - 1]]["scores"][objective_index]
                after = population[ordered[pos + 1]]["scores"][objective_index]
                distances[index] += (after - before) / (high - low)
    return distances


def rank_and_crowding(population: list[dict[str, Any]]) -> tuple[dict[int, int], dict[int, float], list[list[int]]]:
    fronts = nondominated_sort(population)
    ranks, distances = {}, {}
    for rank, front in enumerate(fronts):
        distances.update(crowding_distances(front, population))
        for index in front:
            ranks[index] = rank
    return ranks, distances, fronts


def hypervolume_2d(points: list[list[float]], reference: list[float]) -> float:
    rx, ry = reference
    filtered = {(float(p[0]), float(p[1])) for p in points if p[0] < rx and p[1] < ry}
    if not filtered:
        return 0.0
    ordered = sorted(filtered)
    area = 0.0
    previous_y = ry
    for x, y in ordered:
        if y < previous_y:
            area += (rx - x) * (previous_y - y)
            previous_y = y
    return float(area)


def polynomial_mutation(vector: list[float], rng: random.Random, spec: dict[str, Any]) -> list[float]:
    low, high = spec["bounds"]
    span = high - low
    probability = spec["mutation_probability"]
    eta = spec["eta_m"]
    out = vector[:]
    for i, original in enumerate(out):
        if rng.random() > probability:
            continue
        y = min(high, max(low, original))
        delta1 = (y - low) / span
        delta2 = (high - y) / span
        rnd = rng.random()
        power = 1.0 / (eta + 1.0)
        if rnd <= 0.5:
            xy = 1.0 - delta1
            value = 2.0 * rnd + (1.0 - 2.0 * rnd) * (xy ** (eta + 1.0))
            deltaq = (value ** power) - 1.0
        else:
            xy = 1.0 - delta2
            value = 2.0 * (1.0 - rnd) + 2.0 * (rnd - 0.5) * (xy ** (eta + 1.0))
            deltaq = 1.0 - (value ** power)
        out[i] = min(high, max(low, y + deltaq * span))
    return out


def sbx_crossover(a: list[float], b: list[float], rng: random.Random, spec: dict[str, Any]) -> tuple[list[float], list[float]]:
    low, high = spec["bounds"]
    eta = spec["eta_c"]
    p1, p2 = a[:], b[:]
    c1, c2 = a[:], b[:]
    if rng.random() > spec["crossover_probability"]:
        return p1, p2
    for i in range(len(a)):
        if rng.random() > 0.5 or abs(a[i] - b[i]) < 1e-14:
            continue
        x1, x2 = sorted((a[i], b[i]))
        rand = rng.random()
        beta = 1.0 + (2.0 * (x1 - low) / (x2 - x1))
        alpha = 2.0 - beta ** (-(eta + 1.0))
        if rand <= 1.0 / alpha:
            betaq = (rand * alpha) ** (1.0 / (eta + 1.0))
        else:
            betaq = (1.0 / (2.0 - rand * alpha)) ** (1.0 / (eta + 1.0))
        child1 = 0.5 * ((x1 + x2) - betaq * (x2 - x1))
        beta = 1.0 + (2.0 * (high - x2) / (x2 - x1))
        alpha = 2.0 - beta ** (-(eta + 1.0))
        if rand <= 1.0 / alpha:
            betaq = (rand * alpha) ** (1.0 / (eta + 1.0))
        else:
            betaq = (1.0 / (2.0 - rand * alpha)) ** (1.0 / (eta + 1.0))
        child2 = 0.5 * ((x1 + x2) + betaq * (x2 - x1))
        c1[i] = min(high, max(low, child1))
        c2[i] = min(high, max(low, child2))
        if rng.random() < 0.5:
            c1[i], c2[i] = c2[i], c1[i]
    return c1, c2


def hypervolume_front(population: list[dict[str, Any]], reference: list[float]) -> tuple[list[dict[str, Any]], float]:
    valid = [p for p in population if all(math.isfinite(v) for v in p["scores"])]
    if not valid:
        raise ValueError("all candidate evaluations were invalid")
    fronts = nondominated_sort(valid)
    first = fronts[0] if fronts else []
    unique = {}
    for i in first:
        item = valid[i]
        key = tuple(item["scores"])
        unique[key] = item
    front = sorted(unique.values(), key=lambda p: (p["scores"][0], p["scores"][1], p["vector"]))
    hv = hypervolume_2d([p["scores"] for p in front], reference)
    return front, hv


def optimize(raw_spec: dict[str, Any]) -> dict[str, Any]:
    spec = normalize_spec(raw_spec)
    rng = random.Random(spec["seed"])
    low, high = spec["bounds"]
    population_size = spec["population_size"]
    budget = spec["budget"]
    evaluations = 0
    invalid = 0

    def evaluate(vector: list[float]) -> dict[str, Any]:
        nonlocal evaluations, invalid
        evaluations += 1
        try:
            return evaluate_candidate(vector, spec)
        except (ValueError, ArithmeticError, OverflowError):
            invalid += 1
            return {"vector": vector[:], "values": [None, None], "scores": [math.inf, math.inf]}

    if spec["algorithm"] == "random":
        population = [
            evaluate([rng.uniform(low, high) for _ in range(spec["dimension"])])
            for _ in range(budget)
        ]
    else:
        population = [
            evaluate([rng.uniform(low, high) for _ in range(spec["dimension"])])
            for _ in range(population_size)
        ]
        while evaluations < budget:
            ranks, distances, _ = rank_and_crowding(population)

            def tournament() -> list[float]:
                a, b = rng.sample(range(len(population)), 2)
                if ranks[a] < ranks[b]:
                    chosen = a
                elif ranks[b] < ranks[a]:
                    chosen = b
                elif distances[a] > distances[b]:
                    chosen = a
                elif distances[b] > distances[a]:
                    chosen = b
                else:
                    chosen = a if rng.random() < 0.5 else b
                return population[chosen]["vector"]

            offspring = []
            remaining = min(population_size, budget - evaluations)
            while len(offspring) < remaining:
                parent_a, parent_b = tournament(), tournament()
                child_a, child_b = sbx_crossover(parent_a, parent_b, rng, spec)
                for child in (child_a, child_b):
                    if len(offspring) >= remaining:
                        break
                    child = polynomial_mutation(child, rng, spec)
                    offspring.append(evaluate(child))
            combined = population + offspring
            _, _, fronts = rank_and_crowding(combined)
            selected = []
            for front in fronts:
                if len(selected) + len(front) <= population_size:
                    selected.extend(combined[i] for i in front)
                else:
                    distances_front = crowding_distances(front, combined)
                    order = sorted(front, key=lambda i: distances_front[i], reverse=True)
                    selected.extend(combined[i] for i in order[:population_size - len(selected)])
                    break
            population = selected

    front, hv = hypervolume_front(population, spec["reference_point"])
    return {
        "algorithm": spec["algorithm"], "seed": spec["seed"], "budget": budget,
        "evaluations": evaluations, "invalid_evaluations": invalid,
        "reference_point_minimization_space": spec["reference_point"],
        "hypervolume_2d": hv,
        "front_size": len(front),
        "pareto_front": [
            {"vector": p["vector"], "objectives": {
                spec["objectives"][i]["name"]: p["values"][i] for i in range(2)
            }, "minimization_scores": p["scores"]}
            for p in front
        ],
    }


def seal_artifact(artifact: dict[str, Any]) -> dict[str, Any]:
    """Add a digest over the complete artifact except the digest field itself."""
    sealed = dict(artifact)
    sealed.pop("artifact_sha256", None)
    sealed["artifact_sha256"] = sha_text(canonical(sealed))
    return sealed


def make_run_artifact(raw_spec: dict[str, Any]) -> dict[str, Any]:
    spec = normalize_spec(raw_spec)
    return seal_artifact({
        "schema_version": SCHEMA_RUN, "engine": "ufd_pareto.py",
        "engine_sha256": engine_sha256(), "spec_sha256": sha_text(canonical(spec)),
        "spec": spec, "result": optimize(spec)
    })


def bootstrap_median_ci(values: list[float], resamples: int = 2000) -> list[float] | None:
    """Deterministic percentile bootstrap interval for a paired median difference.

    With small seed counts this is descriptive only, not strong inferential evidence.
    """
    if not values:
        return None
    if isinstance(resamples, bool) or not isinstance(resamples, int) or resamples < 100:
        raise ValueError("resamples must be an integer of at least 100")
    if len(values) == 1:
        return [float(values[0]), float(values[0])]
    rng = random.Random(0x5EED)
    sampled = sorted(
        float(statistics.median(rng.choices(values, k=len(values))))
        for _ in range(resamples)
    )
    lower = sampled[int(0.025 * (resamples - 1))]
    upper = sampled[int(0.975 * (resamples - 1))]
    return [lower, upper]


def compare_summary(records: list[dict[str, Any]], algorithms: list[str], baseline: str) -> dict[str, Any]:
    grouped = {name: [r["result"]["hypervolume_2d"] for r in records if r["spec"]["algorithm"] == name] for name in algorithms}
    by_algorithm = {}
    for name, values in grouped.items():
        by_algorithm[name] = {
            "runs": len(values), "median_hypervolume_2d": float(statistics.median(values)),
            "mean_hypervolume_2d": float(statistics.fmean(values)),
            "min_hypervolume_2d": min(values), "max_hypervolume_2d": max(values),
            "stdev_hypervolume_2d": float(statistics.stdev(values)) if len(values) > 1 else 0.0,
        }
    paired = {}
    seeds = sorted({r["spec"]["seed"] for r in records})
    for name in algorithms:
        if name == baseline:
            continue
        map_values = {(r["spec"]["seed"], r["spec"]["algorithm"]): r["result"]["hypervolume_2d"] for r in records}
        deltas = [map_values[(seed, name)] - map_values[(seed, baseline)] for seed in seeds]
        paired[name] = {
            "baseline": baseline, "paired_runs": len(deltas),
            "wins": sum(d > 0 for d in deltas), "ties": sum(d == 0 for d in deltas),
            "losses": sum(d < 0 for d in deltas),
            "delta_definition": "candidate hypervolume minus baseline hypervolume; positive favors candidate",
            "median_delta_hypervolume_2d": float(statistics.median(deltas)),
            "mean_delta_hypervolume_2d": float(statistics.fmean(deltas)),
            "min_delta_hypervolume_2d": min(deltas),
            "max_delta_hypervolume_2d": max(deltas),
            "stdev_delta_hypervolume_2d": float(statistics.stdev(deltas)) if len(deltas) > 1 else 0.0,
            "bootstrap_95_ci_median_delta": bootstrap_median_ci(deltas),
            "bootstrap_resamples": 2000,
        }
    return {"by_algorithm": by_algorithm, "paired_vs_baseline": paired}


def make_compare_artifact(raw_spec: dict[str, Any], seeds: list[int], algorithms: list[str], baseline: str) -> dict[str, Any]:
    if not isinstance(raw_spec, dict):
        raise ValueError("benchmark spec must be an object")
    if not isinstance(seeds, list) or not 1 <= len(seeds) <= 100:
        raise ValueError("seeds must contain 1 to 100 integers")
    if any(isinstance(x, bool) or not isinstance(x, int) or not -(2**63) <= x < 2**63 for x in seeds):
        raise ValueError("seeds must be signed 64-bit integers")
    if len(set(seeds)) != len(seeds):
        raise ValueError("seeds must be unique")
    if (not isinstance(algorithms, list) or len(algorithms) != 2
        or any(not isinstance(a, str) or a not in ALGORITHMS for a in algorithms)
        or len(set(algorithms)) != 2):
        raise ValueError("compare exactly two distinct algorithms: random and nsga2")
    if not isinstance(baseline, str) or baseline not in algorithms:
        raise ValueError("baseline must be one of the compared algorithms")
    base = dict(raw_spec)
    base.pop("algorithm", None)
    base.pop("seed", None)
    probe = normalize_spec(dict(base, algorithm=algorithms[0], seed=seeds[0]))
    total = probe["budget"] * len(seeds) * len(algorithms)
    if total > 1_000_000:
        raise ValueError("comparison exceeds one million total objective evaluations")
    records = []
    for seed in seeds:
        for algorithm in algorithms:
            spec = normalize_spec(dict(base, algorithm=algorithm, seed=seed))
            records.append({"spec": spec, "result": optimize(spec)})
    return seal_artifact({
        "schema_version": SCHEMA_COMPARE, "engine": "ufd_pareto.py",
        "engine_sha256": engine_sha256(),
        "benchmark_spec": {k: v for k, v in base.items()},
        "seeds": seeds, "algorithms": algorithms, "baseline": baseline,
        "runs": records, "summary": compare_summary(records, algorithms, baseline),
    })


def verify_artifact(artifact: dict[str, Any]) -> list[str]:
    errors = []
    if not isinstance(artifact, dict):
        return ["artifact must be an object"]
    if artifact.get("engine") != "ufd_pareto.py":
        errors.append("unexpected engine identifier")
    if artifact.get("engine_sha256") != engine_sha256():
        errors.append("engine SHA-256 differs; replay with the exact engine revision")
    try:
        body = dict(artifact)
        claimed_digest = body.pop("artifact_sha256", None)
        if claimed_digest != sha_text(canonical(body)):
            errors.append("complete artifact SHA-256 mismatch")
        if artifact.get("schema_version") == SCHEMA_RUN:
            spec = normalize_spec(artifact.get("spec"))
            if artifact.get("spec_sha256") != sha_text(canonical(spec)):
                errors.append("spec SHA-256 mismatch")
            expected = optimize(spec)
            if expected != artifact.get("result"):
                errors.append("run result differs on deterministic replay")
        elif artifact.get("schema_version") == SCHEMA_COMPARE:
            expected = make_compare_artifact(
                artifact["benchmark_spec"], artifact["seeds"], artifact["algorithms"], artifact["baseline"]
            )
            if expected.get("runs") != artifact.get("runs"):
                errors.append("comparison runs differ on deterministic replay")
            if expected.get("summary") != artifact.get("summary"):
                errors.append("comparison aggregates differ from recorded runs")
        else:
            errors.append("unsupported artifact schema")
    except (TypeError, ValueError, KeyError, ArithmeticError) as exc:
        errors.append("invalid artifact: " + str(exc))
    return errors


def load_json(path: str) -> dict[str, Any]:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("input JSON must be an object")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run")
    run.add_argument("spec"); run.add_argument("--out")
    compare = sub.add_parser("compare")
    compare.add_argument("spec"); compare.add_argument("--seeds", nargs="+", type=int, default=list(range(10)))
    compare.add_argument("--algorithms", nargs="+", choices=ALGORITHMS, default=list(ALGORITHMS))
    compare.add_argument("--baseline", choices=ALGORITHMS, default="random"); compare.add_argument("--out")
    verify = sub.add_parser("verify")
    verify.add_argument("artifact")
    args = parser.parse_args()
    try:
        if args.cmd == "run":
            result = make_run_artifact(load_json(args.spec))
        elif args.cmd == "compare":
            result = make_compare_artifact(load_json(args.spec), args.seeds, args.algorithms, args.baseline)
        else:
            errors = verify_artifact(load_json(args.artifact))
            print("VERIFIED" if not errors else "NOT VERIFIED")
            for error in errors: print("- " + error)
            return 0 if not errors else 1
        payload = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        if args.out:
            Path(args.out).write_text(payload, encoding="utf-8"); print(args.out)
        else:
            print(payload, end="")
        return 0
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
