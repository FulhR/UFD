#!/usr/bin/env python3
"""Reproducible bounded black-box search for explicit benchmark objectives.

This is a candidate-search instrument, not a scientific simulator or proof engine.
Only built-in objective functions are executable; user-provided Python is never loaded.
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
from typing import Any, Callable

SCHEMA_RUN = "ufd.search.run.v1"
SCHEMA_COMPARE = "ufd.search.compare.v1"
ALGORITHMS = ("random", "differential_evolution")
MAX_COMPARISON_EVALUATIONS = 2_000_000
COMPILE_FROM = 200  # evaluations that repay compiling an expression
DEFAULT_BOUNDS = {
    "sphere": (-5.12, 5.12),
    "rastrigin": (-5.12, 5.12),
    "rosenbrock": (-2.048, 2.048),
    "ackley": (-32.768, 32.768),
}
EXPRESSION_ARITY = {
    "add": (2, None), "sub": (2, 2), "mul": (2, None), "div": (2, 2), "pow": (2, 2),
    "neg": (1, 1), "abs": (1, 1), "sin": (1, 1), "cos": (1, 1), "tan": (1, 1),
    "exp": (1, 1), "log": (1, 1), "sqrt": (1, 1), "sum": (1, None),
    "min": (1, None), "max": (1, None),
}


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def engine_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def validate_expression(node: Any, dimension: int, depth: int = 0, count: list[int] | None = None,
                        limit: int = 512) -> None:
    """Validate a small arithmetic AST; never evaluate user-supplied source code."""
    if count is None:
        count = [0]
    count[0] += 1
    if depth > 32 or count[0] > limit:
        raise ValueError("expression exceeds the depth or node limit")
    if not isinstance(node, dict):
        raise ValueError("each expression node must be an object")
    if "var" in node:
        if set(node) != {"var"}:
            raise ValueError("variable nodes may contain only the var key")
        index = node["var"]
        if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < dimension:
            raise ValueError("expression variable index is outside the candidate vector")
        return
    if "const" in node:
        if set(node) != {"const"}:
            raise ValueError("constant nodes may contain only the const key")
        value = node["const"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("expression constants must be finite numbers")
        return
    if "op" not in node:
        raise ValueError("expression node must contain var, const or op")
    if set(node) != {"op", "args"}:
        raise ValueError("operator nodes must contain exactly op and args")
    op = node["op"]
    args = node.get("args")
    if not isinstance(op, str) or op not in EXPRESSION_ARITY or not isinstance(args, list):
        raise ValueError("unsupported expression operator or missing args")
    minimum, maximum = EXPRESSION_ARITY[op]
    if len(args) < minimum or (maximum is not None and len(args) > maximum):
        raise ValueError("wrong argument count for expression operator " + op)
    for child in args:
        validate_expression(child, dimension, depth + 1, count, limit)


def evaluate_expression(node: dict[str, Any], x: list[float]) -> float:
    if "var" in node:
        return float(x[node["var"]])
    if "const" in node:
        return float(node["const"])
    op = node["op"]
    values = [evaluate_expression(child, x) for child in node["args"]]
    if op == "add": result = sum(values)
    elif op == "sub": result = values[0] - values[1]
    elif op == "mul":
        result = 1.0
        for value in values: result *= value
    elif op == "div": result = values[0] / values[1]
    elif op == "pow": result = math.pow(values[0], values[1])
    elif op == "neg": result = -values[0]
    elif op == "abs": result = abs(values[0])
    elif op == "sin": result = math.sin(values[0])
    elif op == "cos": result = math.cos(values[0])
    elif op == "tan": result = math.tan(values[0])
    elif op == "exp": result = math.exp(values[0])
    elif op == "log": result = math.log(values[0])
    elif op == "sqrt": result = math.sqrt(values[0])
    elif op == "sum": result = sum(values)
    elif op == "min": result = min(values)
    elif op == "max": result = max(values)
    else: raise ValueError("unsupported expression operator: " + str(op))
    if not math.isfinite(result):
        raise ValueError("expression returned a non-finite value")
    return float(result)


def compile_expression(node: dict[str, Any], dimension: int, limit: int = 512) -> Callable[[list[float]], float]:
    """Return a function with the same results as evaluate_expression, bit for bit.

    The source is generated only from a validated tree: whitelisted operator names, integer
    indices and float literals. Repeated subtrees are computed once. A non-finite intermediate
    is checked where a later operator could hide it; elsewhere it reaches the final check.
    Points must contain finite numbers. Failures raise ValueError or ArithmeticError for the
    same points, though the message may differ.
    """
    validate_expression(node, dimension, limit=limit)
    counts: dict[str, int] = {}
    keys: dict[int, str] = {}

    def scan(n):
        key = ("v%d" % n["var"] if "var" in n else "c" + repr(float(n["const"])) if "const" in n
               else n["op"] + "(" + ",".join(scan(a) for a in n["args"]) + ")")
        keys[id(n)] = key
        counts[key] = counts.get(key, 0) + 1
        return key

    scan(node)
    lines, names, used = [], {}, set()

    def emit(n):
        if "var" in n:
            used.add(n["var"])
            return "x%d" % n["var"]
        if "const" in n:
            return "(" + repr(float(n["const"])) + ")"
        key = keys[id(n)]
        if key in names:
            return names[key]
        op, args = n["op"], [emit(a) for a in n["args"]]
        if op in ("div", "pow", "exp", "min", "max"):
            args = [a if "op" not in child else "finite(" + a + ")" for a, child in zip(args, n["args"])]
        if op in ("add", "sum"):
            code = "sum((" + ",".join(args) + ",))"
        elif op == "mul":
            code = "(" + "*".join(args) + ")"
        elif op in ("sub", "div"):
            code = "(" + ("-" if op == "sub" else "/").join(args) + ")"
        elif op == "neg":
            code = "(-" + args[0] + ")"
        elif op in ("min", "max"):
            code = op + "((" + ",".join(args) + ",))"
        else:
            code = op + "(" + ",".join(args) + ")"
        if counts[key] > 1:
            names[key] = "t%d" % len(names)
            lines.append(names[key] + "=" + code)
            return names[key]
        return code

    def finite(value):
        if not math.isfinite(value):
            raise ValueError("expression returned a non-finite value")
        return value

    result = emit(node)
    lines = ["x%d=float(x[%d])" % (i, i) for i in sorted(used)] + lines
    if "op" in node:
        result = "finite(" + result + ")"
    source = "def f(x):\n" + "".join(" " + line + "\n" for line in lines) + " return " + result + "\n"
    scope = {"__builtins__": {}, "finite": finite, "float": float, "sum": sum, "min": min, "max": max,
             "abs": abs, **{k: getattr(math, k) for k in ("pow", "sin", "cos", "tan", "exp", "log", "sqrt")}}
    exec(compile(source, "<ufd expression>", "exec"), scope)
    return scope["f"]


def compile_gradient(node: dict[str, Any], dimension: int, limit: int = 512):
    """Return a function giving the value and the exact partial derivatives, and its relative cost.

    Reverse accumulation over the tree, with repeated subtrees computed once. The cost is the number of operations
    in the generated code over the nodes of the tree. At a corner of abs, min or max it returns the slope of one
    side. Points where a derivative is undefined raise ValueError or ArithmeticError.
    """
    validate_expression(node, dimension, limit=limit)
    lines, back, names = [], [], {}
    operations = 0

    def visit(n):
        """Name the subtree, emitting its value after those of its arguments."""
        nonlocal operations
        if "var" in n:
            return "x%d" % n["var"]
        if "const" in n:
            return "(" + repr(float(n["const"])) + ")"
        op, args = n["op"], [visit(a) for a in n["args"]]
        key = (op, *args)
        if key in names:
            return names[key]
        name = names[key] = "t%d" % len(names)
        operations += 1 + len(args)
        joined = ",".join(args)
        code = {"add": "sum((" + joined + ",))", "sum": "sum((" + joined + ",))", "mul": "*".join(args),
                "sub": "-".join(args), "div": "/".join(args), "neg": "-" + args[0],
                "min": "min((" + joined + ",))", "max": "max((" + joined + ",))"}.get(op, op + "(" + joined + ")")
        lines.append(name + "=" + code)
        d, parts = "d" + name, []
        for i, a in enumerate(args):
            if a[0] == "(":  # a constant
                continue
            if op in ("add", "sum"): slope = d
            elif op == "sub": slope = d if i == 0 else "-" + d
            elif op == "neg": slope = "-" + d
            elif op == "mul": slope = "*".join([d] + args[:i] + args[i + 1:])
            elif op == "div": slope = d + "/" + args[1] if i == 0 else "-" + d + "*" + name + "/" + args[1]
            elif op == "pow" and i == 0:
                fixed = args[1][0] == "(" and float(args[1][1:-1])
                slope = ("0.0" if fixed == 0 and args[1][0] == "(" else d + "*2.0*" + a if fixed == 2 else
                         d + "*" + args[1] + "*pow(" + a + "," + args[1] + "-1.0)")
            elif op == "pow": slope = d + "*(" + name + "*log(" + args[0] + ") if " + name + " else 0.0)"
            elif op == "sin": slope = d + "*cos(" + a + ")"
            elif op == "cos": slope = "-" + d + "*sin(" + a + ")"
            elif op == "tan": slope = d + "*(1.0+" + name + "*" + name + ")"
            elif op == "exp": slope = d + "*" + name
            elif op == "log": slope = d + "/" + a
            elif op == "sqrt": slope = d + "*0.5/" + name
            elif op == "abs": slope = d + " if " + a + ">0 else -" + d + " if " + a + "<0 else 0.0"
            else:  # min and max follow the first argument that attains the value
                earlier = " and ".join([a + "==" + name] + [b + "!=" + name for b in args[:i]])
                slope = d + " if " + earlier + " else 0.0"
            parts.append("d" + a + "+=" + slope)
            operations += slope.count("*") + slope.count("/") + slope.count("(") + 1
        back.append(parts)
        return name

    result = visit(node)
    source = ["x%d=float(x[%d])" % (i, i) for i in range(dimension)] + lines
    slots = ["dx%d" % i for i in range(dimension)] + ["d" + t for t in names.values()]
    source += [s + "=0.0" for s in slots]
    if result[0] != "(":
        source.append("d" + result + "=1.0")
    for parts in reversed(back):
        source += parts
    source.append("return " + result + ",[" + ",".join("dx%d" % i for i in range(dimension)) + "]")
    scope = {"__builtins__": {}, "float": float, "sum": sum, "min": min, "max": max, "abs": abs,
             **{k: getattr(math, k) for k in ("pow", "sin", "cos", "tan", "exp", "log", "sqrt")}}
    exec(compile("def f(x):\n" + "".join(" " + line + "\n" for line in source), "<ufd gradient>", "exec"), scope)

    def nodes(n):
        return 1 + sum(map(nodes, n.get("args", ())))
    inner = scope["f"]

    def gradient(x):
        value, slopes = inner(x)
        if not math.isfinite(value) or not all(map(math.isfinite, slopes)):
            raise ValueError("expression returned a non-finite value")
        return value, slopes
    return gradient, max(1.0, operations / nodes(node))


def objective_value(name: str, x: list[float], expression: dict[str, Any] | None = None) -> float:
    n = len(x)
    if n < 1:
        raise ValueError("candidate vector must not be empty")
    try:
        if name == "custom":
            if expression is None:
                raise ValueError("custom objective requires an expression")
            value = evaluate_expression(expression, x)
        elif name == "sphere":
            value = sum(v * v for v in x)
        elif name == "rastrigin":
            value = 10.0 * n + sum(v * v - 10.0 * math.cos(2.0 * math.pi * v) for v in x)
        elif name == "rosenbrock":
            value = sum(100.0 * (x[i + 1] - x[i] * x[i]) ** 2 + (1.0 - x[i]) ** 2 for i in range(n - 1))
            if n == 1:
                value = (1.0 - x[0]) ** 2
        elif name == "ackley":
            sum_sq = sum(v * v for v in x) / n
            sum_cos = sum(math.cos(2.0 * math.pi * v) for v in x) / n
            value = -20.0 * math.exp(-0.2 * math.sqrt(sum_sq)) - math.exp(sum_cos) + 20.0 + math.e
        else:
            raise ValueError("unsupported objective: " + str(name))
    except (ArithmeticError, OverflowError) as exc:
        raise ValueError("objective is undefined at this candidate: " + str(exc)) from exc
    if not math.isfinite(value):
        raise ValueError("objective returned a non-finite value")
    return float(value)


def normalize_spec(raw: dict[str, Any], *, max_budget: int = 1_000_000) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("spec must be a JSON object")
    objective = raw.get("objective")
    if not isinstance(objective, str) or objective not in (*DEFAULT_BOUNDS.keys(), "custom"):
        raise ValueError("objective must be one of: " + ", ".join((*DEFAULT_BOUNDS.keys(), "custom")))
    dimension = raw.get("dimension")
    budget = raw.get("budget")
    algorithm = raw.get("algorithm", "differential_evolution")
    seed = raw.get("seed", 0)
    population_size = raw.get("population_size", 24)
    mutation = raw.get("mutation", 0.8)
    crossover = raw.get("crossover_probability", 0.9)
    direction = raw.get("direction", "minimize")
    expression = raw.get("expression")
    objective_name = raw.get("objective_name", "custom expression" if objective == "custom" else objective)

    if isinstance(dimension, bool) or not isinstance(dimension, int) or not 1 <= dimension <= 100:
        raise ValueError("dimension must be an integer from 1 to 100")
    if isinstance(budget, bool) or not isinstance(budget, int) or not 1 <= budget <= max_budget:
        raise ValueError(f"budget must be an integer from 1 to {max_budget:,}")
    if algorithm not in ALGORITHMS:
        raise ValueError("algorithm must be one of: " + ", ".join(ALGORITHMS))
    if direction not in ("minimize", "maximize"):
        raise ValueError("direction must be 'minimize' or 'maximize'")
    if not isinstance(objective_name, str) or not objective_name.strip() or len(objective_name) > 100:
        raise ValueError("objective_name must be a non-empty string of at most 100 characters")
    if objective == "custom":
        validate_expression(expression, dimension)
    elif expression is not None:
        raise ValueError("expression is only valid when objective is 'custom'")
    if isinstance(seed, bool) or not isinstance(seed, int) or not -(2**63) <= seed < 2**63:
        raise ValueError("seed must be a signed 64-bit integer")
    if isinstance(population_size, bool) or not isinstance(population_size, int) or not 4 <= population_size <= 500:
        raise ValueError("population_size must be an integer from 4 to 500")
    if not isinstance(mutation, (int, float)) or isinstance(mutation, bool) or not math.isfinite(mutation) or not 0.0 < mutation <= 2.0:
        raise ValueError("mutation must be a finite number in (0, 2]")
    if not isinstance(crossover, (int, float)) or isinstance(crossover, bool) or not math.isfinite(crossover) or not 0.0 <= crossover <= 1.0:
        raise ValueError("crossover_probability must be a finite number in [0, 1]")

    if objective == "custom" and "bounds" not in raw:
        raise ValueError("custom objectives require explicit bounds")
    bounds = raw.get("bounds", list(DEFAULT_BOUNDS.get(objective, (0.0, 1.0))))
    if (not isinstance(bounds, list) or len(bounds) != 2
        or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in bounds)):
        raise ValueError("bounds must be [lower, upper] with finite numeric values")
    lower, upper = float(bounds[0]), float(bounds[1])
    if not lower < upper:
        raise ValueError("bounds lower value must be smaller than upper value")
    if algorithm == "differential_evolution" and budget < population_size:
        raise ValueError("budget must be at least population_size for differential_evolution")

    return {
        "objective": objective,
        "objective_name": objective_name,
        "expression": expression,
        "direction": direction,
        "dimension": dimension,
        "bounds": [lower, upper],
        "budget": budget,
        "algorithm": algorithm,
        "seed": seed,
        "population_size": population_size,
        "mutation": float(mutation),
        "crossover_probability": float(crossover),
    }


def random_vector(rng: random.Random, dimension: int, lower: float, upper: float) -> list[float]:
    return [rng.uniform(lower, upper) for _ in range(dimension)]


class SearchState:
    """One trajectory. Snapshots are cumulative, advance() charges only new calls."""

    def __init__(self, spec: dict[str, Any], *,
                 evaluator: Callable[[list[float]], float] | None = None):
        self.spec = normalize_spec(spec, max_budget=2_000_000)
        self.rng = random.Random(self.spec["seed"])
        self.population: list[list[float]] = []
        self.scores: list[float] = []
        self.evaluations = self.invalid = 0
        self.best_score = math.inf
        self.best_vector: list[float] | None = None
        if evaluator is None and self.spec["objective"] == "custom" and self.spec["budget"] >= COMPILE_FROM:
            evaluator = compile_expression(self.spec["expression"], self.spec["dimension"])
        self._evaluator = evaluator

    def _candidate(self) -> tuple[list[float], int | None]:
        spec, rng = self.spec, self.rng
        lo, hi = spec["bounds"]
        n, size = spec["dimension"], spec["population_size"]
        if spec["algorithm"] == "random" or self.evaluations < size:
            return random_vector(rng, n, lo, hi), None

        # The cursor survives pauses in the middle of a generation.
        i = self.evaluations % size
        indices = rng.sample([j for j in range(size) if j != i], 3)
        a, b, c = (self.population[j] for j in indices)
        mutant = [min(hi, max(lo, a[k] + spec["mutation"] * (b[k] - c[k])))
                  for k in range(n)]
        forced = rng.randrange(n)
        trial = [mutant[k] if k == forced or rng.random() < spec["crossover_probability"]
                 else self.population[i][k] for k in range(n)]
        return trial, i

    def advance(self, count: int) -> dict[str, Any]:
        spec = self.spec
        if type(count) is not int or not 0 < count <= spec["budget"] - self.evaluations:
            raise ValueError("advance requires a positive count within the remaining budget")
        for _ in range(count):
            point, index = self._candidate()
            self.evaluations += 1
            try:
                if self._evaluator is None:
                    value = objective_value(spec["objective"], point, spec["expression"])
                else:
                    value = float(self._evaluator(point))
                if not math.isfinite(value):
                    raise ValueError("non-finite objective")
                score = value if spec["direction"] == "minimize" else -value
            except (ArithmeticError, ValueError):
                self.invalid += 1
                score = math.inf
            if score < self.best_score:
                self.best_score, self.best_value, self.best_vector = score, value, point[:]
            if spec["algorithm"] == "differential_evolution":
                if index is None:
                    self.population.append(point)
                    self.scores.append(score)
                elif score <= self.scores[index]:
                    self.population[index], self.scores[index] = point, score

        if self.best_vector is None:
            raise ValueError("all objective evaluations were invalid; inspect the expression and search bounds")
        keys = ("algorithm", "objective", "objective_name", "direction", "dimension", "seed")
        return {
            **{key: spec[key] for key in keys},
            "budget": self.evaluations,
            "evaluations": self.evaluations,
            "invalid_evaluations": self.invalid,
            "best_value": self.best_value,
            "best_score": self.best_score,
            "best_vector": self.best_vector[:],
        }


def optimize(spec: dict[str, Any]) -> dict[str, Any]:
    normalized = normalize_spec(spec)
    return SearchState(normalized).advance(normalized["budget"])


def make_run_artifact(raw_spec: dict[str, Any]) -> dict[str, Any]:
    spec = normalize_spec(raw_spec)
    return {
        "schema_version": SCHEMA_RUN,
        "engine": "ufd_search.py",
        "engine_sha256": engine_sha256(),
        "spec_sha256": sha256_text(canonical_json(spec)),
        "spec": spec,
        "result": optimize(spec),
    }


def median_or_none(values: list[float]) -> float | None:
    return float(statistics.median(values)) if values else None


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


def summarize_runs(records: list[dict[str, Any]], algorithms: list[str], baseline: str) -> dict[str, Any]:
    grouped = {name: [r["result"]["best_value"] for r in records if r["result"]["algorithm"] == name] for name in algorithms}
    grouped_scores = {name: [r["result"]["best_score"] for r in records if r["result"]["algorithm"] == name] for name in algorithms}
    summary: dict[str, Any] = {}
    for name, values in grouped.items():
        summary[name] = {
            "runs": len(values),
            "median_best_value": median_or_none(values),
            "median_best_score": median_or_none(grouped_scores[name]),
            "mean_best_value": float(statistics.fmean(values)) if values else None,
            "min_best_value": min(values) if values else None,
            "max_best_value": max(values) if values else None,
            "stdev_best_value": float(statistics.stdev(values)) if len(values) > 1 else 0.0,
            "invalid_evaluations_total": sum(r["result"]["invalid_evaluations"] for r in records if r["result"]["algorithm"] == name),
        }
    by_seed = {(r["spec"]["seed"], r["result"]["algorithm"]): r["result"]["best_score"] for r in records}
    paired: dict[str, Any] = {}
    for name in algorithms:
        if name == baseline:
            continue
        deltas = [by_seed[(seed, name)] - by_seed[(seed, baseline)] for seed in sorted({k[0] for k in by_seed})]
        paired[name] = {
            "baseline": baseline,
            "paired_runs": len(deltas),
            "wins": sum(1 for d in deltas if d < 0),
            "ties": sum(1 for d in deltas if d == 0),
            "losses": sum(1 for d in deltas if d > 0),
            "delta_definition": "candidate best_score minus baseline best_score; negative favors candidate",
            "median_delta_candidate_minus_baseline": median_or_none(deltas),
            "mean_delta_candidate_minus_baseline": float(statistics.fmean(deltas)) if deltas else None,
            "min_delta_candidate_minus_baseline": min(deltas) if deltas else None,
            "max_delta_candidate_minus_baseline": max(deltas) if deltas else None,
            "stdev_delta_candidate_minus_baseline": float(statistics.stdev(deltas)) if len(deltas) > 1 else 0.0,
            "bootstrap_95_ci_median_delta": bootstrap_median_ci(deltas),
            "bootstrap_resamples": 2000,
        }
    return {"by_algorithm": summary, "paired_vs_baseline": paired}


def make_compare_artifact(raw_spec: dict[str, Any], seeds: list[int], algorithms: list[str], baseline: str) -> dict[str, Any]:
    if not isinstance(seeds, list) or not 1 <= len(seeds) <= 100:
        raise ValueError("seeds must contain 1 to 100 unique integers")
    if any(isinstance(seed, bool) or not isinstance(seed, int) or not -(2**63) <= seed < 2**63 for seed in seeds):
        raise ValueError("each seed must be a signed 64-bit integer")
    if len(set(seeds)) != len(seeds):
        raise ValueError("seeds must be unique")
    if not isinstance(algorithms, list) or len(algorithms) < 2 or len(set(algorithms)) != len(algorithms) or any(a not in ALGORITHMS for a in algorithms):
        raise ValueError("algorithms must contain at least two distinct supported algorithms")
    if not isinstance(baseline, str) or baseline not in algorithms:
        raise ValueError("baseline must be one of the compared algorithms")
    if not isinstance(raw_spec, dict):
        raise ValueError("benchmark spec must be a JSON object")
    base = dict(raw_spec)
    base.pop("algorithm", None)
    base.pop("seed", None)
    probe = normalize_spec(dict(base, algorithm=algorithms[0], seed=seeds[0]))
    total_evaluations = probe["budget"] * len(seeds) * len(algorithms)
    if total_evaluations > MAX_COMPARISON_EVALUATIONS:
        raise ValueError("comparison exceeds the total evaluation cap of " + str(MAX_COMPARISON_EVALUATIONS))
    records = []
    for seed in seeds:
        for algorithm in algorithms:
            candidate_spec = dict(base, algorithm=algorithm, seed=seed)
            normalized = normalize_spec(candidate_spec)
            records.append({"spec": normalized, "result": optimize(normalized)})
    return {
        "schema_version": SCHEMA_COMPARE,
        "engine": "ufd_search.py",
        "engine_sha256": engine_sha256(),
        "benchmark_spec": {
            "objective": base.get("objective"),
            "objective_name": base.get("objective_name", base.get("objective")),
            "expression": base.get("expression"),
            "direction": base.get("direction", "minimize"),
            "dimension": base.get("dimension"),
            "bounds": base.get("bounds", list(DEFAULT_BOUNDS.get(base.get("objective"), (0.0, 1.0)))),
            "budget": base.get("budget"),
            "population_size": base.get("population_size", 24),
            "mutation": base.get("mutation", 0.8),
            "crossover_probability": base.get("crossover_probability", 0.9),
            "seeds": seeds,
            "algorithms": algorithms,
            "baseline": baseline,
        },
        "runs": records,
        "summary": summarize_runs(records, algorithms, baseline),
    }


def verify_artifact(artifact: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(artifact, dict):
        return ["artifact must be a JSON object"]
    if artifact.get("engine") != "ufd_search.py":
        errors.append("unexpected engine identifier")
    if artifact.get("engine_sha256") != engine_sha256():
        errors.append("engine SHA-256 differs; replay with the exact engine revision that created the artifact")
    schema = artifact.get("schema_version")
    if schema == SCHEMA_RUN:
        try:
            spec = normalize_spec(artifact.get("spec"))
            if sha256_text(canonical_json(spec)) != artifact.get("spec_sha256"):
                errors.append("spec SHA-256 mismatch")
            replay = optimize(spec)
            if replay != artifact.get("result"):
                errors.append("deterministic replay differs from recorded result")
            recorded = artifact.get("result")
            if not isinstance(recorded, dict):
                raise ValueError("result must be an object")
            vector = recorded.get("best_vector")
            if (not isinstance(vector, list) or len(vector) != spec["dimension"]
                or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in vector)):
                raise ValueError("best_vector must contain one finite number per dimension")
            recomputed = objective_value(spec["objective"], vector, spec.get("expression"))
            if not math.isclose(recomputed, recorded.get("best_value", math.inf), rel_tol=1e-12, abs_tol=1e-12):
                errors.append("recorded best value does not match the objective at best_vector")
            expected_score = recomputed if spec["direction"] == "minimize" else -recomputed
            if not math.isclose(expected_score, recorded.get("best_score", math.inf), rel_tol=1e-12, abs_tol=1e-12):
                errors.append("recorded optimization score does not match direction and objective")
        except (TypeError, ValueError, KeyError, ArithmeticError) as exc:
            errors.append("invalid run artifact: " + str(exc))
    elif schema == SCHEMA_COMPARE:
        try:
            cfg = artifact["benchmark_spec"]
            seeds = cfg["seeds"]
            algorithms = cfg["algorithms"]
            baseline = cfg["baseline"]
            raw = {k: v for k, v in cfg.items() if k not in ("seeds", "algorithms", "baseline")}
            expected = make_compare_artifact(raw, seeds, algorithms, baseline)
            if expected["runs"] != artifact.get("runs"):
                errors.append("one or more comparison runs differ on deterministic replay")
            if expected["summary"] != artifact.get("summary"):
                errors.append("comparison aggregates do not match the recorded runs")
        except (TypeError, ValueError, KeyError, ArithmeticError) as exc:
            errors.append("invalid comparison artifact: " + str(exc))
    else:
        errors.append("unsupported artifact schema: " + str(schema))
    return errors


def load_json(path: str) -> dict[str, Any]:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("input JSON must contain an object")
    return value


def write_artifact(value: dict[str, Any], out: str | None) -> None:
    payload = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if out:
        Path(out).write_text(payload, encoding="utf-8")
        print(out)
    else:
        print(payload, end="")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run one seeded optimization")
    run.add_argument("spec")
    run.add_argument("--out")
    compare = sub.add_parser("compare", help="paired comparison across seeds")
    compare.add_argument("spec")
    compare.add_argument("--seeds", nargs="+", type=int, default=list(range(10)))
    compare.add_argument("--algorithms", nargs="+", choices=ALGORITHMS, default=list(ALGORITHMS))
    compare.add_argument("--baseline", choices=ALGORITHMS, default="random")
    compare.add_argument("--out")
    verify = sub.add_parser("verify", help="replay and verify a recorded artifact")
    verify.add_argument("artifact")
    args = parser.parse_args()
    try:
        if args.command == "run":
            write_artifact(make_run_artifact(load_json(args.spec)), args.out)
            return 0
        if args.command == "compare":
            write_artifact(make_compare_artifact(load_json(args.spec), args.seeds, args.algorithms, args.baseline), args.out)
            return 0
        errors = verify_artifact(load_json(args.artifact))
        print("VERIFIED" if not errors else "NOT VERIFIED")
        for error in errors:
            print("- " + error)
        return 0 if not errors else 1
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
