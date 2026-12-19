#!/usr/bin/env python3
"""Quality-diversity search using MAP-Elites on bounded mathematical expressions.

This is a candidate generator and archive, not a scientific simulator, theorem
prover, or proof of scientific novelty.
"""
from __future__ import annotations
import argparse, hashlib, json, math, random, statistics, sys
from pathlib import Path
from typing import Any

try:
    from .ufd_search import canonical_json, evaluate_expression, engine_sha256 as evaluator_sha256, sha256_text, validate_expression
except ImportError:
    from ufd_search import canonical_json, evaluate_expression, engine_sha256 as evaluator_sha256, sha256_text, validate_expression

SCHEMA_RUN = "ufd.qd.run.v1"
SCHEMA_COMPARE = "ufd.qd.compare.v1"
ALGORITHMS = ("random", "map_elites")
MAX_BUDGET = 500_000
MAX_GRID_CELLS = 100_000
MAX_DESCRIPTOR_DIMENSIONS = 3
MAX_COMPARISON_EVALUATIONS = 1_000_000


def finite_number(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def engine_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def normalize_spec(raw: dict[str, Any]) -> dict[str, Any]:
    """Strictly validate one problem-specific MAP-Elites specification."""
    if not isinstance(raw, dict):
        raise ValueError("spec must be a JSON object")
    allowed = {
        "problem_id", "dimension", "bounds", "budget", "seed", "algorithm",
        "objective_name", "objective_direction", "objective_expression",
        "descriptors", "mutation_sigma", "random_injection_probability",
        "initial_random_fraction",
    }
    optional = {"seed", "algorithm", "objective_name", "mutation_sigma", "random_injection_probability", "initial_random_fraction"}
    unknown = set(raw) - allowed
    missing = allowed - set(raw) - optional
    if unknown:
        raise ValueError("unknown specification fields: " + ", ".join(sorted(unknown)))
    if missing:
        raise ValueError("missing required specification fields: " + ", ".join(sorted(missing)))

    problem_id, dimension, bounds, budget = raw["problem_id"], raw["dimension"], raw["bounds"], raw["budget"]
    seed, algorithm = raw.get("seed", 0), raw.get("algorithm", "map_elites")
    objective_name = raw.get("objective_name", "custom quality")
    direction, objective_expression, descriptors = raw["objective_direction"], raw["objective_expression"], raw["descriptors"]
    mutation_sigma = raw.get("mutation_sigma", 0.08)
    random_injection = raw.get("random_injection_probability", 0.10)
    initial_random = raw.get("initial_random_fraction", 0.20)

    if not isinstance(problem_id, str) or not problem_id.strip() or len(problem_id) > 160:
        raise ValueError("problem_id must be a non-empty string of at most 160 characters")
    if isinstance(dimension, bool) or not isinstance(dimension, int) or not 1 <= dimension <= 100:
        raise ValueError("dimension must be an integer from 1 to 100")
    if not isinstance(bounds, list) or len(bounds) != 2 or not all(finite_number(x) for x in bounds):
        raise ValueError("bounds must be [lower, upper] with finite numbers")
    lower, upper = float(bounds[0]), float(bounds[1])
    if not lower < upper:
        raise ValueError("bounds lower value must be smaller than upper value")
    if isinstance(budget, bool) or not isinstance(budget, int) or not 1 <= budget <= MAX_BUDGET:
        raise ValueError("budget must be an integer from 1 to " + str(MAX_BUDGET))
    if isinstance(seed, bool) or not isinstance(seed, int) or not -(2**63) <= seed < 2**63:
        raise ValueError("seed must be a signed 64-bit integer")
    if algorithm not in ALGORITHMS:
        raise ValueError("algorithm must be one of: " + ", ".join(ALGORITHMS))
    if not isinstance(objective_name, str) or not objective_name.strip() or len(objective_name) > 100:
        raise ValueError("objective_name must be a non-empty string of at most 100 characters")
    if direction not in ("minimize", "maximize"):
        raise ValueError("objective_direction must be minimize or maximize")
    validate_expression(objective_expression, dimension)

    if not isinstance(descriptors, list) or not 1 <= len(descriptors) <= MAX_DESCRIPTOR_DIMENSIONS:
        raise ValueError("descriptors must contain 1 to " + str(MAX_DESCRIPTOR_DIMENSIONS) + " entries")
    normalized_descriptors, names, grid_cells = [], set(), 1
    for descriptor in descriptors:
        if not isinstance(descriptor, dict) or set(descriptor) != {"name", "expression", "minimum", "maximum", "bins"}:
            raise ValueError("each descriptor must contain exactly name, expression, minimum, maximum and bins")
        name, minimum, maximum, bins = descriptor["name"], descriptor["minimum"], descriptor["maximum"], descriptor["bins"]
        if not isinstance(name, str) or not name.strip() or len(name) > 80:
            raise ValueError("descriptor names must be non-empty strings of at most 80 characters")
        if name in names:
            raise ValueError("descriptor names must be unique")
        names.add(name)
        if not finite_number(minimum) or not finite_number(maximum) or not float(minimum) < float(maximum):
            raise ValueError("descriptor minimum and maximum must be finite and increasing")
        if isinstance(bins, bool) or not isinstance(bins, int) or not 2 <= bins <= 1000:
            raise ValueError("descriptor bins must be an integer from 2 to 1000")
        validate_expression(descriptor["expression"], dimension)
        grid_cells *= bins
        if grid_cells > MAX_GRID_CELLS:
            raise ValueError("descriptor grid exceeds the " + str(MAX_GRID_CELLS) + " cell limit")
        normalized_descriptors.append({"name": name, "expression": descriptor["expression"], "minimum": float(minimum), "maximum": float(maximum), "bins": bins})

    if not finite_number(mutation_sigma) or not 0.0 < mutation_sigma <= 1.0:
        raise ValueError("mutation_sigma must be finite and in (0, 1]")
    if not finite_number(random_injection) or not 0.0 <= random_injection <= 1.0:
        raise ValueError("random_injection_probability must be finite and in [0, 1]")
    if not finite_number(initial_random) or not 0.0 < initial_random <= 1.0:
        raise ValueError("initial_random_fraction must be finite and in (0, 1]")
    return {
        "problem_id": problem_id.strip(), "dimension": dimension, "bounds": [lower, upper],
        "budget": budget, "seed": seed, "algorithm": algorithm, "objective_name": objective_name.strip(),
        "objective_direction": direction, "objective_expression": objective_expression,
        "descriptors": normalized_descriptors, "mutation_sigma": float(mutation_sigma),
        "random_injection_probability": float(random_injection), "initial_random_fraction": float(initial_random),
    }


def descriptor_cell(values: list[float], descriptors: list[dict[str, Any]]) -> tuple[int, ...] | None:
    """Map descriptor values to a grid cell; max endpoints belong to the last bin."""
    if len(values) != len(descriptors):
        raise ValueError("descriptor value count does not match descriptor specification")
    cell = []
    for value, descriptor in zip(values, descriptors):
        if not math.isfinite(value) or value < descriptor["minimum"] or value > descriptor["maximum"]:
            return None
        ratio = (value - descriptor["minimum"]) / (descriptor["maximum"] - descriptor["minimum"])
        cell.append(min(descriptor["bins"] - 1, int(math.floor(ratio * descriptor["bins"]))))
    return tuple(cell)


def random_vector(rng: random.Random, dimension: int, lower: float, upper: float) -> list[float]:
    return [rng.uniform(lower, upper) for _ in range(dimension)]


def mutate_vector(rng: random.Random, parent: list[float], lower: float, upper: float, sigma_fraction: float) -> list[float]:
    """Gaussian mutation with expected one changed coordinate and hard box clipping."""
    dimension, child, changed = len(parent), parent[:], False
    for index in range(dimension):
        if rng.random() < 1.0 / dimension:
            child[index] += rng.gauss(0.0, sigma_fraction * (upper - lower))
            changed = True
    if not changed:
        index = rng.randrange(dimension)
        child[index] += rng.gauss(0.0, sigma_fraction * (upper - lower))
    return [min(upper, max(lower, value)) for value in child]


def evaluate(vector: list[float], spec: dict[str, Any]) -> tuple[float, list[float]]:
    quality = evaluate_expression(spec["objective_expression"], vector)
    descriptors = [evaluate_expression(item["expression"], vector) for item in spec["descriptors"]]
    if not math.isfinite(quality) or not all(math.isfinite(x) for x in descriptors):
        raise ValueError("candidate produced a non-finite quality or descriptor")
    return float(quality), [float(x) for x in descriptors]


def run_search(raw_spec: dict[str, Any]) -> dict[str, Any]:
    spec = normalize_spec(raw_spec)
    rng, (lower, upper) = random.Random(spec["seed"]), spec["bounds"]
    archive: dict[tuple[int, ...], dict[str, Any]] = {}
    archive_cells: list[tuple[int, ...]] = []
    evaluations = invalid_evaluations = out_of_map_domain = 0
    initial_random_count = max(1, min(spec["budget"], int(math.ceil(spec["budget"] * spec["initial_random_fraction"]))))

    def oriented_score(value: float) -> float:
        return value if spec["objective_direction"] == "minimize" else -value

    for evaluation_index in range(spec["budget"]):
        use_random = (
            spec["algorithm"] == "random" or evaluation_index < initial_random_count
            or not archive or rng.random() < spec["random_injection_probability"]
        )
        if use_random:
            candidate = random_vector(rng, spec["dimension"], lower, upper)
        else:
            parent_cell = rng.choice(archive_cells)
            parent = archive[parent_cell]
            candidate = mutate_vector(rng, parent["vector"], lower, upper, spec["mutation_sigma"])
        evaluations += 1
        try:
            quality, descriptor_values = evaluate(candidate, spec)
        except (ArithmeticError, OverflowError, ValueError):
            invalid_evaluations += 1
            continue
        cell = descriptor_cell(descriptor_values, spec["descriptors"])
        if cell is None:
            out_of_map_domain += 1
            continue
        record = {
            "cell": list(cell), "vector": candidate, "objective_value": quality,
            "descriptor_values": descriptor_values, "evaluation_index": evaluation_index,
        }
        incumbent = archive.get(cell)
        if incumbent is None:
            archive[cell] = record
            archive_cells.append(cell)
        elif oriented_score(quality) < oriented_score(incumbent["objective_value"]):
            archive[cell] = record

    grid_cells = math.prod(item["bins"] for item in spec["descriptors"])
    elites = [archive[cell] for cell in sorted(archive)]
    if elites:
        best = min(elites, key=lambda item: oriented_score(item["objective_value"]))
        best_value, best_vector, best_cell = best["objective_value"], best["vector"], best["cell"]
    else:
        best_value, best_vector, best_cell = None, None, None
    qd_score = sum(
        item["objective_value"] if spec["objective_direction"] == "maximize" else -item["objective_value"]
        for item in elites
    )
    return {
        "algorithm": spec["algorithm"], "evaluations": evaluations,
        "invalid_evaluations": invalid_evaluations, "out_of_map_domain": out_of_map_domain,
        "valid_in_domain_evaluations": evaluations - invalid_evaluations - out_of_map_domain,
        "archive_size": len(elites), "grid_cells": grid_cells, "coverage": len(elites) / grid_cells,
        "best_value": best_value, "best_vector": best_vector, "best_cell": best_cell, "qd_score": qd_score, "elites": elites,
    }



def bootstrap_median_ci(values: list[float], resamples: int = 2000) -> list[float] | None:
    """Deterministic percentile-bootstrap interval for paired median deltas.

    This is descriptive, especially with fewer than ten seed pairs.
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


def compare_summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    algorithms = ["random", "map_elites"]
    metrics = ("coverage", "qd_score")
    by_algorithm: dict[str, Any] = {}
    for algorithm in algorithms:
        values = [record["result"] for record in records if record["spec"]["algorithm"] == algorithm]
        by_algorithm[algorithm] = {
            "runs": len(values),
            "coverage_mean": float(statistics.fmean(item["coverage"] for item in values)),
            "coverage_median": float(statistics.median(item["coverage"] for item in values)),
            "qd_score_mean": float(statistics.fmean(item["qd_score"] for item in values)),
            "qd_score_median": float(statistics.median(item["qd_score"] for item in values)),
        }

    by_seed = {
        (record["spec"]["seed"], record["spec"]["algorithm"]): record["result"]
        for record in records
    }
    seeds = sorted({record["spec"]["seed"] for record in records})
    paired: dict[str, Any] = {}
    for metric in metrics:
        deltas = [by_seed[(seed, "map_elites")][metric] - by_seed[(seed, "random")][metric] for seed in seeds]
        paired[metric] = {
            "paired_runs": len(deltas),
            "wins": sum(delta > 0 for delta in deltas),
            "ties": sum(delta == 0 for delta in deltas),
            "losses": sum(delta < 0 for delta in deltas),
            "delta_definition": "MAP-Elites minus random; positive favors MAP-Elites",
            "median_delta": float(statistics.median(deltas)),
            "mean_delta": float(statistics.fmean(deltas)),
            "stdev_delta": float(statistics.stdev(deltas)) if len(deltas) > 1 else 0.0,
            "min_delta": min(deltas),
            "max_delta": max(deltas),
            "bootstrap_95_ci_median_delta": bootstrap_median_ci(deltas),
            "bootstrap_resamples": 2000,
        }
    return {"by_algorithm": by_algorithm, "paired_map_elites_minus_random": paired}


def make_compare_artifact(raw_spec: dict[str, Any], seeds: list[int]) -> dict[str, Any]:
    """Compare MAP-Elites with random search using identical budgets and paired seed labels."""
    if not isinstance(raw_spec, dict):
        raise ValueError("comparison spec must be a JSON object")
    if not isinstance(seeds, list) or not 2 <= len(seeds) <= 100:
        raise ValueError("seeds must contain 2 to 100 unique integers")
    if any(isinstance(seed, bool) or not isinstance(seed, int) or not -(2**63) <= seed < 2**63 for seed in seeds):
        raise ValueError("each seed must be a signed 64-bit integer")
    if len(set(seeds)) != len(seeds):
        raise ValueError("seeds must be unique")

    raw_base = dict(raw_spec)
    raw_base.pop("algorithm", None)
    raw_base.pop("seed", None)
    probe = normalize_spec(dict(raw_base, algorithm="map_elites", seed=seeds[0]))
    total_evaluations = probe["budget"] * len(seeds) * len(ALGORITHMS)
    if total_evaluations > MAX_COMPARISON_EVALUATIONS:
        raise ValueError("comparison exceeds the total evaluation cap of " + str(MAX_COMPARISON_EVALUATIONS))
    benchmark_spec = {key: value for key, value in probe.items() if key not in ("algorithm", "seed")}

    records = []
    for seed in seeds:
        for algorithm in ("random", "map_elites"):
            normalized = normalize_spec(dict(benchmark_spec, algorithm=algorithm, seed=seed))
            records.append({"spec": normalized, "result": run_search(normalized)})

    return seal_artifact({
        "schema_version": SCHEMA_COMPARE,
        "engine": "ufd_qd.py",
        "engine_sha256": engine_sha256(),
        "evaluator_sha256": evaluator_sha256(),
        "benchmark_spec": benchmark_spec,
        "benchmark_spec_sha256": sha256_text(canonical_json(benchmark_spec)),
        "seeds": seeds,
        "algorithms": ["random", "map_elites"],
        "baseline": "random",
        "pairing_note": "Runs share predeclared seed labels; they do not use common random numbers because algorithms consume random streams differently.",
        "runs": records,
        "summary": compare_summary(records),
    })


def seal_artifact(body: dict[str, Any]) -> dict[str, Any]:
    artifact = dict(body)
    artifact["artifact_sha256"] = sha256_text(canonical_json(body))
    return artifact


def make_run_artifact(raw_spec: dict[str, Any]) -> dict[str, Any]:
    spec = normalize_spec(raw_spec)
    return seal_artifact({
        "schema_version": SCHEMA_RUN, "engine": "ufd_qd.py",
        "engine_sha256": engine_sha256(), "evaluator_sha256": evaluator_sha256(),
        "spec_sha256": sha256_text(canonical_json(spec)), "spec": spec, "result": run_search(spec),
    })


def verify_artifact(artifact: dict[str, Any]) -> list[str]:
    errors = []
    if not isinstance(artifact, dict):
        return ["artifact must be a JSON object"]
    if artifact.get("engine") != "ufd_qd.py":
        errors.append("unexpected engine identifier")
    if artifact.get("engine_sha256") != engine_sha256():
        errors.append("search engine SHA-256 differs; replay with the exact engine revision")
    if artifact.get("evaluator_sha256") != evaluator_sha256():
        errors.append("expression evaluator SHA-256 differs; replay with the exact evaluator revision")
    try:
        body = dict(artifact)
        claimed_digest = body.pop("artifact_sha256", None)
        if claimed_digest != sha256_text(canonical_json(body)):
            errors.append("complete artifact SHA-256 mismatch")

        schema = artifact.get("schema_version")
        if schema == SCHEMA_RUN:
            spec = normalize_spec(artifact.get("spec"))
            if artifact.get("spec_sha256") != sha256_text(canonical_json(spec)):
                errors.append("spec SHA-256 mismatch")
            if run_search(spec) != artifact.get("result"):
                errors.append("result differs on deterministic replay")
        elif schema == SCHEMA_COMPARE:
            benchmark_spec = artifact.get("benchmark_spec")
            if not isinstance(benchmark_spec, dict):
                raise ValueError("benchmark_spec must be an object")
            probe = normalize_spec(dict(benchmark_spec, algorithm="map_elites", seed=artifact["seeds"][0]))
            normalized_base = {key: value for key, value in probe.items() if key not in ("algorithm", "seed")}
            if normalized_base != benchmark_spec:
                errors.append("benchmark specification is not normalized")
            if artifact.get("benchmark_spec_sha256") != sha256_text(canonical_json(benchmark_spec)):
                errors.append("benchmark specification SHA-256 mismatch")
            expected = make_compare_artifact(benchmark_spec, artifact["seeds"])
            for field in ("algorithms", "baseline", "runs", "summary", "pairing_note"):
                if expected.get(field) != artifact.get(field):
                    errors.append("comparison " + field + " differs on deterministic replay")
        else:
            errors.append("unsupported artifact schema")
    except (ArithmeticError, TypeError, ValueError, KeyError, IndexError) as exc:
        errors.append("invalid artifact: " + str(exc))
    return errors

def load_json(path: str) -> dict[str, Any]:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("input JSON must be an object")
    return value


def write_exclusive(path: str, payload: str) -> None:
    with Path(path).open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(payload)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="run MAP-Elites or a random archive baseline")
    run.add_argument("spec")
    run.add_argument("--out")
    compare = sub.add_parser("compare", help="paired MAP-Elites versus random comparison across seeds")
    compare.add_argument("spec")
    compare.add_argument("--seeds", nargs="+", type=int, default=list(range(10)))
    compare.add_argument("--out")
    verify = sub.add_parser("verify", help="verify and deterministically replay an archive or comparison artifact")
    verify.add_argument("artifact")
    args = parser.parse_args()
    try:
        if args.cmd == "run":
            result = make_run_artifact(load_json(args.spec))
            payload = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
            if args.out:
                write_exclusive(args.out, payload)
                print(args.out)
            else:
                print(payload, end="")
            return 0
        if args.cmd == "compare":
            result = make_compare_artifact(load_json(args.spec), args.seeds)
            payload = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
            if args.out:
                write_exclusive(args.out, payload)
                print(args.out)
            else:
                print(payload, end="")
            return 0
        errors = verify_artifact(load_json(args.artifact))
        print("VERIFIED" if not errors else "NOT VERIFIED")
        for error in errors:
            print("- " + error)
        return 0 if not errors else 1
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
