#!/usr/bin/env python3
"""Deterministic tournament of bijective coordinate representations for bounded search.

This is a representation-search instrument, not a universal representation learner,
simulator, theorem prover, or certificate of global optimality.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from pathlib import Path
from typing import Any

try:
    from .ufd_search import objective_value, validate_expression
except ImportError:
    from ufd_search import objective_value, validate_expression

SCHEMA = "ufd.representation-tournament.v1"
MAX_DIMENSION = 50
MAX_BUDGET = 100_000
MAX_TOTAL_EVALUATIONS = 1_000_000
TRANSFORMS = ("affine", "quadratic_lower", "quadratic_upper",
              "asymmetric_lower", "asymmetric_upper", "cosine",
              "logarithmic", "reciprocal")


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def engine_digest() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def normalize_spec(raw: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("spec must be a JSON object")
    objective = raw.get("objective")
    if objective not in ("sphere", "rastrigin", "rosenbrock", "ackley", "custom"):
        raise ValueError("unsupported objective")
    dimension = raw.get("dimension")
    if isinstance(dimension, bool) or not isinstance(dimension, int) or not 1 <= dimension <= MAX_DIMENSION:
        raise ValueError("dimension must be an integer from 1 to " + str(MAX_DIMENSION))
    budget = raw.get("budget_per_representation", 256)
    if isinstance(budget, bool) or not isinstance(budget, int) or not 1 <= budget <= MAX_BUDGET:
        raise ValueError("budget_per_representation must be from 1 to " + str(MAX_BUDGET))
    seed = raw.get("seed", 0)
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 2**32 - 1:
        raise ValueError("seed must be an integer from 0 to 2^32-1")
    direction = raw.get("direction", "minimize")
    if direction not in ("minimize", "maximize"):
        raise ValueError("direction must be minimize or maximize")
    bounds_raw = raw.get("bounds", [-5.12, 5.12])
    if (isinstance(bounds_raw, list) and len(bounds_raw) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in bounds_raw)):
        bounds_raw = [bounds_raw[:] for _ in range(dimension)]
    if not isinstance(bounds_raw, list) or len(bounds_raw) != dimension:
        raise ValueError("bounds must be one [lower, upper] pair per dimension")
    bounds = []
    for pair in bounds_raw:
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError("each bound must be a [lower, upper] pair")
        lo, hi = pair
        if (isinstance(lo, bool) or isinstance(hi, bool)
                or not isinstance(lo, (int, float)) or not isinstance(hi, (int, float))
                or not math.isfinite(lo) or not math.isfinite(hi) or lo >= hi):
            raise ValueError("bounds must be finite numbers with lower < upper")
        bounds.append([float(lo), float(hi)])
    expression = raw.get("expression")
    if objective == "custom":
        validate_expression(expression, dimension)
    elif expression is not None:
        raise ValueError("expression is only accepted for a custom objective")
    requested = raw.get("representations", list(TRANSFORMS))
    if not isinstance(requested, list) or not requested or len(requested) > len(TRANSFORMS):
        raise ValueError("representations must be a non-empty list of known transforms")
    if len(set(requested)) != len(requested) or any(x not in TRANSFORMS for x in requested):
        raise ValueError("representations contains duplicates or unknown transforms")
    return {
        "objective": objective,
        "objective_name": str(raw.get("objective_name", objective)),
        "expression": expression,
        "dimension": dimension,
        "bounds": bounds,
        "direction": direction,
        "budget_per_representation": budget,
        "seed": seed,
        "representations": requested,
    }


def available_representations(spec: dict[str, Any]) -> list[str]:
    positive = all(lo > 0.0 for lo, _ in spec["bounds"])
    return [name for name in spec["representations"]
            if name not in ("logarithmic", "reciprocal") or positive]


def warp(name: str, z: float) -> float:
    """Map the unit interval monotonically onto itself."""
    if not 0.0 <= z <= 1.0:
        raise ValueError("normalized coordinate must be in [0, 1]")
    if name == "affine":
        value = z
    elif name == "quadratic_lower":
        value = z * z
    elif name == "quadratic_upper":
        value = 1.0 - (1.0 - z) ** 2
    elif name == "asymmetric_lower":
        value = z * z / (z * z + (1.0 - z))
    elif name == "asymmetric_upper":
        value = z / (z + (1.0 - z) ** 2)
    elif name == "cosine":
        value = 0.5 * (1.0 - math.cos(math.pi * z))
    else:
        raise ValueError("transform requires bounds: " + name)
    return min(1.0, max(0.0, value))


def map_point(name: str, unit_point: list[float],
              bounds: list[list[float]]) -> list[float]:
    result = []
    for z, (lo, hi) in zip(unit_point, bounds):
        if name == "logarithmic":
            if lo <= 0:
                raise ValueError("logarithmic representation requires strictly positive bounds")
            x = math.exp(math.log(lo) + z * (math.log(hi) - math.log(lo)))
        elif name == "reciprocal":
            if lo <= 0:
                raise ValueError("reciprocal representation requires strictly positive bounds")
            x = 1.0 / ((1.0 - z) / lo + z / hi)
        else:
            x = lo + (hi - lo) * warp(name, z)
        result.append(float(x))
    return result


def evaluate(spec: dict[str, Any], vector: list[float]) -> float:
    return objective_value(spec["objective"], vector, spec.get("expression"))


def run_tournament(raw_spec: dict[str, Any]) -> dict[str, Any]:
    spec = normalize_spec(raw_spec)
    names = available_representations(spec)
    if not names:
        raise ValueError("no requested representation is valid for these bounds")
    total = len(names) * spec["budget_per_representation"]
    if total > MAX_TOTAL_EVALUATIONS:
        raise ValueError("tournament exceeds total evaluation cap")
    rng = random.Random(spec["seed"])
    # Common random numbers: every representation receives the same unit-cube samples.
    samples = [[rng.random() for _ in range(spec["dimension"])]
               for _ in range(spec["budget_per_representation"])]
    results = []
    for name in names:
        best_value = None
        best_vector = None
        valid = 0
        invalid = 0
        for unit_point in samples:
            vector = map_point(name, unit_point, spec["bounds"])
            try:
                value = evaluate(spec, vector)
                valid += 1
                score = value if spec["direction"] == "minimize" else -value
                if best_value is None:
                    best_value, best_vector, best_score = value, vector, score
                elif score < best_score:
                    best_value, best_vector, best_score = value, vector, score
            except (ArithmeticError, OverflowError, ValueError):
                invalid += 1
        results.append({
            "representation": name,
            "preserves_domain": True,
            "mapping": "monotone bijection from each unit interval onto its declared bound",
            "objective_value": best_value,
            "oriented_score": (None if best_value is None else
                               best_value if spec["direction"] == "minimize" else -best_value),
            "best_vector": best_vector,
            "evaluations": spec["budget_per_representation"],
            "valid_evaluations": valid,
            "invalid_evaluations": invalid,
        })
    ranked = sorted(results, key=lambda item: (
        item["oriented_score"] is None,
        math.inf if item["oriented_score"] is None else item["oriented_score"],
        item["representation"]))
    payload = {
        "schema": SCHEMA,
        "spec": spec,
        "engine_sha256": engine_digest(),
        "sampling": "shared deterministic unit-cube samples across representations",
        "selection_rule": "best observed objective value; no global-optimum claim",
        "results": results,
        "ranking": [item["representation"] for item in ranked],
        "summary": {
            "representations_evaluated": len(results),
            "total_evaluations": total,
            "winner": ranked[0]["representation"] if ranked and ranked[0]["oriented_score"] is not None else None,
            "winner_objective_value": ranked[0]["objective_value"] if ranked and ranked[0]["oriented_score"] is not None else None,
        },
    }
    payload["artifact_sha256"] = digest(payload)
    return payload


def verify_artifact(artifact: dict[str, Any]) -> list[str]:
    errors = []
    if not isinstance(artifact, dict) or artifact.get("schema") != SCHEMA:
        return ["unsupported artifact schema"]
    claimed = artifact.get("artifact_sha256")
    payload = {key: value for key, value in artifact.items() if key != "artifact_sha256"}
    if claimed != digest(payload):
        errors.append("artifact hash mismatch")
    if artifact.get("engine_sha256") != engine_digest():
        errors.append("engine hash mismatch")
    try:
        replay = run_tournament(artifact["spec"])
        if canonical_json(replay) != canonical_json(artifact):
            errors.append("deterministic replay mismatch")
    except (KeyError, TypeError, ValueError) as exc:
        errors.append("replay failed: " + str(exc))
    return errors


def load_json(path: str) -> dict[str, Any]:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key: " + key)
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run or verify a bounded representation tournament.")
    sub = parser.add_subparsers(dest="command", required=True)
    run_parser = sub.add_parser("run")
    run_parser.add_argument("spec")
    run_parser.add_argument("--out", required=True)
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("artifact")
    args = parser.parse_args()
    try:
        if args.command == "run":
            artifact = run_tournament(load_json(args.spec))
            with Path(args.out).open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(artifact, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
            print(json.dumps(artifact["summary"], ensure_ascii=False, sort_keys=True))
            return 0
        errors = verify_artifact(load_json(args.artifact))
        if errors:
            for error in errors:
                print("ERROR: " + error, file=sys.stderr)
            return 1
        print("Representation tournament artifact: PASS")
        return 0
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
