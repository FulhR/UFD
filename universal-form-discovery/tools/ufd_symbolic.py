#!/usr/bin/env python3
"""Bounded grammar-guided symbolic equation discovery from observed data.

This is an auditable symbolic-regression candidate generator. It does not prove
that a discovered expression is causal, novel, physically valid, or universal.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import random
import re
import statistics
import sys
from pathlib import Path
from typing import Any

try:
    from .ufd_search import (
        canonical_json,
        engine_sha256 as evaluator_sha256,
        evaluate_expression,
        sha256_text,
        validate_expression,
    )
except ImportError:
    from ufd_search import (
        canonical_json,
        engine_sha256 as evaluator_sha256,
        evaluate_expression,
        sha256_text,
        validate_expression,
    )

SCHEMA_RUN = "ufd.symbolic.run.v1"
SCHEMA_COMPARE = "ufd.symbolic.compare.v1"
ALGORITHMS = ("random", "genetic_programming")
ALLOWED_OPERATORS = ("add", "sub", "mul", "div", "pow", "neg", "abs", "sin", "cos", "exp", "log", "sqrt", "min", "max")
MAX_ROWS = 5000
MAX_DIMENSION = 8
MAX_BUDGET = 10000
MAX_NODES = 127
MAX_DEPTH = 8
MAX_ARCHIVE = 128
MAX_UNIT_TYPES = 256
MAX_COMPARISON_SAMPLE_EVALUATIONS = 5_000_000
INTEGER_POWERS = (-3, -2, -1, 2, 3)


def canonical(value: Any) -> str:
    return canonical_json(value)


def sha_text(value: str) -> str:
    return sha256_text(value)


def normalize_unit(raw: Any) -> dict[str, int]:
    if not isinstance(raw, dict) or len(raw) > 8:
        raise ValueError("a unit must be an object with at most eight base dimensions")
    result: dict[str, int] = {}
    for symbol, exponent in raw.items():
        if not isinstance(symbol, str) or re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,23}", symbol) is None:
            raise ValueError("unit symbols must start with a letter and contain only letters, digits or underscores (max 24 characters)")
        if isinstance(exponent, bool) or not isinstance(exponent, int) or not -6 <= exponent <= 6:
            raise ValueError("unit exponents must be integers from -6 to 6")
        if exponent:
            result[symbol] = exponent
    return dict(sorted(result.items()))


def unit_key(unit: dict[str, int]) -> tuple[tuple[str, int], ...]:
    return tuple(sorted((name, power) for name, power in unit.items() if power))


def combine_units(left: dict[str, int], right: dict[str, int], sign: int = 1) -> dict[str, int]:
    result = dict(left)
    for symbol, power in right.items():
        combined = result.get(symbol, 0) + sign * power
        if combined:
            if not -6 <= combined <= 6:
                raise ValueError("derived unit exponent exceeds the supported range")
            result[symbol] = combined
        else:
            result.pop(symbol, None)
    return dict(sorted(result.items()))


def scale_unit(unit: dict[str, int], factor: int) -> dict[str, int]:
    result = {symbol: exponent * factor for symbol, exponent in unit.items() if exponent * factor}
    if any(not -6 <= exponent <= 6 for exponent in result.values()):
        raise ValueError("derived unit exponent exceeds the supported range")
    return dict(sorted(result.items()))


def dimensionless(unit: dict[str, int]) -> bool:
    return not unit


def plain_expression(node: dict[str, Any]) -> dict[str, Any]:
    if "var" in node:
        return {"var": node["var"]}
    if "const" in node:
        return {"const": node["const"]}
    return {"op": node["op"], "args": [plain_expression(child) for child in node["args"]]}


def infer_unit(node: dict[str, Any], variable_units: list[dict[str, int]]) -> dict[str, int]:
    if not isinstance(node, dict):
        raise ValueError("expression nodes must be objects")
    if "var" in node:
        if set(node) != {"var"}:
            raise ValueError("variable nodes may contain only var")
        index = node["var"]
        if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(variable_units):
            raise ValueError("expression variable index is out of range")
        return variable_units[index]
    if "const" in node:
        if set(node) - {"const", "unit"} or "unit" not in node:
            raise ValueError("constant nodes must contain const and unit only")
        value = node["const"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("constant values must be finite numbers")
        return normalize_unit(node["unit"])

    if set(node) != {"op", "args"}:
        raise ValueError("operator nodes must contain op and args")
    op, args = node["op"], node["args"]
    if op not in ALLOWED_OPERATORS or not isinstance(args, list):
        raise ValueError("unsupported symbolic operator or missing args")
    minimum = 2 if op in ("add", "mul", "min", "max") else 1 if op in ("neg", "abs", "sin", "cos", "exp", "log", "sqrt") else 2
    maximum = 2
    if len(args) < minimum or (maximum is not None and len(args) > maximum):
        raise ValueError("incorrect arity for symbolic operator " + str(op))
    units = [infer_unit(child, variable_units) for child in args]

    if op in ("add", "sub", "min", "max"):
        if units[0] != units[1]:
            raise ValueError(op + " requires operands with identical physical units")
        return units[0]
    if op == "mul":
        return combine_units(units[0], units[1])
    if op == "div":
        return combine_units(units[0], units[1], -1)
    if op == "pow":
        exponent_node = args[1]
        if "const" not in exponent_node or normalize_unit(exponent_node.get("unit", {})) or not float(exponent_node["const"]).is_integer():
            raise ValueError("pow requires a dimensionless integer constant exponent")
        exponent = int(exponent_node["const"])
        if exponent not in INTEGER_POWERS:
            raise ValueError("pow exponent is outside the supported integer set")
        return scale_unit(units[0], exponent)
    if op == "sqrt":
        if any(power % 2 for power in units[0].values()):
            raise ValueError("sqrt requires even unit exponents")
        return {symbol: power // 2 for symbol, power in units[0].items() if power // 2}
    if op in ("sin", "cos", "exp", "log"):
        if not dimensionless(units[0]):
            raise ValueError(op + " requires a dimensionless argument")
        return {}
    return units[0]


def normalize_spec(raw: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("spec must be a JSON object")
    allowed = {
        "problem_id", "dimension", "rows", "variable_names", "variable_units", "target_units",
        "constant_library", "operators", "algorithm", "budget", "population_size", "max_depth",
        "max_nodes", "seed", "holdout_fraction", "mutation_probability", "crossover_probability",
        "random_injection_probability", "constant_mutation_sigma",
    }
    unknown = set(raw) - allowed
    if unknown:
        raise ValueError("unknown specification fields: " + ", ".join(sorted(unknown)))

    problem_id = raw.get("problem_id")
    dimension = raw.get("dimension")
    rows = raw.get("rows")
    if not isinstance(problem_id, str) or not problem_id.strip() or len(problem_id) > 160:
        raise ValueError("problem_id must be a non-empty string of at most 160 characters")
    if isinstance(dimension, bool) or not isinstance(dimension, int) or not 1 <= dimension <= MAX_DIMENSION:
        raise ValueError("dimension must be an integer from 1 to " + str(MAX_DIMENSION))
    if not isinstance(rows, list) or not 8 <= len(rows) <= MAX_ROWS:
        raise ValueError("rows must contain 8 to " + str(MAX_ROWS) + " observations")

    variable_names = raw.get("variable_names", ["x" + str(i) for i in range(dimension)])
    if (not isinstance(variable_names, list) or len(variable_names) != dimension
        or any(not isinstance(name, str) or not name or len(name) > 32 for name in variable_names)
        or len(set(variable_names)) != dimension):
        raise ValueError("variable_names must contain one unique non-empty name per input")

    variable_units_raw = raw.get("variable_units", [{} for _ in range(dimension)])
    if not isinstance(variable_units_raw, list) or len(variable_units_raw) != dimension:
        raise ValueError("variable_units must contain one unit object per input variable")
    variable_units = [normalize_unit(unit) for unit in variable_units_raw]
    target_units = normalize_unit(raw.get("target_units", {}))

    normalized_rows = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) != {"x", "y"}:
            raise ValueError("each row must contain exactly x and y")
        vector, target = row["x"], row["y"]
        if (not isinstance(vector, list) or len(vector) != dimension
            or any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) for value in vector)):
            raise ValueError("row " + str(index) + " has an invalid input vector")
        if isinstance(target, bool) or not isinstance(target, (int, float)) or not math.isfinite(target):
            raise ValueError("row " + str(index) + " has an invalid target value")
        normalized_rows.append({"x": [float(value) for value in vector], "y": float(target)})

    constants_raw = raw.get("constant_library", [
        {"value": value, "unit": {}} for value in (-2.0, -1.0, -0.5, 0.0, 0.5, 1.0, 2.0)
    ])
    if not isinstance(constants_raw, list) or not 1 <= len(constants_raw) <= 32:
        raise ValueError("constant_library must contain 1 to 32 constants")
    constants = []
    for item in constants_raw:
        if not isinstance(item, dict) or set(item) != {"value", "unit"}:
            raise ValueError("each constant must contain exactly value and unit")
        value = item["value"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("constant-library values must be finite numbers")
        constants.append({"value": float(value), "unit": normalize_unit(item["unit"])})

    operators = raw.get("operators", ["add", "sub", "mul", "div", "pow", "sin", "cos", "exp", "log", "sqrt", "abs", "neg"])
    if (not isinstance(operators, list) or not operators
        or any(not isinstance(op, str) or op not in ALLOWED_OPERATORS for op in operators)
        or len(set(operators)) != len(operators)):
        raise ValueError("operators must be a non-empty list of unique supported operators")

    algorithm = raw.get("algorithm", "genetic_programming")
    if algorithm not in ALGORITHMS:
        raise ValueError("algorithm must be one of: " + ", ".join(ALGORITHMS))
    budget = raw.get("budget", 1000)
    population_size = raw.get("population_size", 32)
    max_depth = raw.get("max_depth", 5)
    max_nodes = raw.get("max_nodes", 63)
    seed = raw.get("seed", 0)
    holdout_fraction = raw.get("holdout_fraction", 0.2)
    mutation_probability = raw.get("mutation_probability", 0.75)
    crossover_probability = raw.get("crossover_probability", 0.35)
    random_injection_probability = raw.get("random_injection_probability", 0.10)
    constant_mutation_sigma = raw.get("constant_mutation_sigma", 0.2)

    if isinstance(budget, bool) or not isinstance(budget, int) or not 20 <= budget <= MAX_BUDGET:
        raise ValueError("budget must be an integer from 20 to " + str(MAX_BUDGET))
    if isinstance(population_size, bool) or not isinstance(population_size, int) or not 8 <= population_size <= 128 or population_size > budget:
        raise ValueError("population_size must be 8..128 and no greater than budget")
    if isinstance(max_depth, bool) or not isinstance(max_depth, int) or not 1 <= max_depth <= MAX_DEPTH:
        raise ValueError("max_depth must be an integer from 1 to " + str(MAX_DEPTH))
    if isinstance(max_nodes, bool) or not isinstance(max_nodes, int) or not 3 <= max_nodes <= MAX_NODES:
        raise ValueError("max_nodes must be an integer from 3 to " + str(MAX_NODES))
    if isinstance(seed, bool) or not isinstance(seed, int) or not -(2**63) <= seed < 2**63:
        raise ValueError("seed must be a signed 64-bit integer")
    for name, value, lower, upper, include_lower in (
        ("holdout_fraction", holdout_fraction, 0.1, 0.5, False),
        ("mutation_probability", mutation_probability, 0.0, 1.0, True),
        ("crossover_probability", crossover_probability, 0.0, 1.0, True),
        ("random_injection_probability", random_injection_probability, 0.0, 1.0, True),
        ("constant_mutation_sigma", constant_mutation_sigma, 0.0, 2.0, False),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(name + " must be finite")
        if (value < lower if include_lower else value <= lower) or value > upper:
            raise ValueError(name + " is outside its permitted range")

    symbols = set()
    for unit in variable_units + [target_units] + [item["unit"] for item in constants]:
        symbols.update(unit)
    if len(symbols) > 6:
        raise ValueError("at most six independent base-unit symbols are supported")

    normalized = {
        "problem_id": problem_id.strip(),
        "dimension": dimension,
        "rows": normalized_rows,
        "variable_names": variable_names,
        "variable_units": variable_units,
        "target_units": target_units,
        "constant_library": constants,
        "operators": operators,
        "algorithm": algorithm,
        "budget": budget,
        "population_size": population_size,
        "max_depth": max_depth,
        "max_nodes": max_nodes,
        "seed": seed,
        "holdout_fraction": float(holdout_fraction),
        "mutation_probability": float(mutation_probability),
        "crossover_probability": float(crossover_probability),
        "random_injection_probability": float(random_injection_probability),
        "constant_mutation_sigma": float(constant_mutation_sigma),
    }
    if budget * len(rows) > 10_000_000:
        raise ValueError("budget multiplied by observation count exceeds ten million sample evaluations")
    return normalized


def build_unit_pool(spec: dict[str, Any]) -> list[dict[str, int]]:
    base = [spec["target_units"], {}] + spec["variable_units"] + [item["unit"] for item in spec["constant_library"]]
    pool = {unit_key(unit): unit for unit in base}
    for left in list(pool.values()):
        for right in base:
            for sign in (1, -1):
                try:
                    combined = combine_units(left, right, sign)
                except ValueError:
                    continue
                pool[unit_key(combined)] = combined
                if len(pool) >= MAX_UNIT_TYPES:
                    break
            if len(pool) >= MAX_UNIT_TYPES:
                break
        if len(pool) >= MAX_UNIT_TYPES:
            break
    return [pool[key] for key in sorted(pool)]


def terminal_options(unit: dict[str, int], spec: dict[str, Any]) -> list[dict[str, Any]]:
    options = [
        {"var": index}
        for index, variable_unit in enumerate(spec["variable_units"])
        if variable_unit == unit
    ]
    options.extend(
        {"const": item["value"], "unit": item["unit"]}
        for item in spec["constant_library"]
        if item["unit"] == unit
    )
    return options


def _operator_options(unit: dict[str, int], depth: int, spec: dict[str, Any], pool: list[dict[str, int]],
                      memo: dict[tuple[tuple[tuple[str, int], ...], int], bool]) -> list[tuple[str, tuple[dict[str, int], ...], int | None]]:
    if depth <= 0:
        return []
    options = []
    operators = set(spec["operators"])

    def add(op: str, children: tuple[dict[str, int], ...], exponent: int | None = None) -> None:
        if op not in operators:
            return
        if all(can_generate(child, depth - 1, spec, pool, memo) for child in children):
            options.append((op, children, exponent))

    for op in ("neg", "abs"):
        add(op, (unit,))
    for op in ("add", "sub", "min", "max"):
        add(op, (unit, unit))
    for left in pool:
        try:
            right_mul = combine_units(unit, left, -1)
            if any(unit_key(candidate) == unit_key(right_mul) for candidate in pool):
                add("mul", (left, right_mul))
        except ValueError:
            pass
        try:
            right_div = combine_units(left, unit, -1)
            if any(unit_key(candidate) == unit_key(right_div) for candidate in pool):
                add("div", (left, right_div))
        except ValueError:
            pass
    for power in INTEGER_POWERS:
        try:
            if all(exponent % power == 0 for exponent in unit.values()):
                child_unit = {symbol: exponent // power for symbol, exponent in unit.items() if exponent // power}
                if any(unit_key(candidate) == unit_key(child_unit) for candidate in pool):
                    add("pow", (child_unit,), power)
        except (ArithmeticError, ValueError):
            pass
    try:
        sqrt_child = scale_unit(unit, 2)
        if any(unit_key(candidate) == unit_key(sqrt_child) for candidate in pool):
            add("sqrt", (sqrt_child,))
    except ValueError:
        pass
    if dimensionless(unit):
        for op in ("sin", "cos", "exp", "log"):
            add(op, ({},))
    return options


def can_generate(unit: dict[str, int], depth: int, spec: dict[str, Any], pool: list[dict[str, int]],
                 memo: dict[tuple[tuple[tuple[str, int], ...], int], bool]) -> bool:
    key = (unit_key(unit), depth)
    if key in memo:
        return memo[key]
    if terminal_options(unit, spec):
        memo[key] = True
        return True
    if depth <= 0:
        memo[key] = False
        return False
    memo[key] = False
    for _, children, _ in _operator_options(unit, depth, spec, pool, memo):
        if all(can_generate(child, depth - 1, spec, pool, memo) for child in children):
            memo[key] = True
            return True
    return False


def generate_expression(rng: random.Random, unit: dict[str, int], depth: int,
                        spec: dict[str, Any], pool: list[dict[str, int]]) -> dict[str, Any]:
    memo: dict[tuple[tuple[tuple[str, int], ...], int], bool] = {}
    terminals = terminal_options(unit, spec)
    options = _operator_options(unit, depth, spec, pool, memo)
    if not terminals and not options:
        raise ValueError("the grammar cannot generate an expression with target unit " + canonical(unit))
    if terminals and (depth <= 0 or not options or rng.random() < 0.40):
        return copy.deepcopy(rng.choice(terminals))
    op, child_units, exponent = rng.choice(options)
    children = [generate_expression(rng, child, depth - 1, spec, pool) for child in child_units]
    if op == "pow":
        children.append({"const": float(exponent), "unit": {}})
    return {"op": op, "args": children}


def generate_bounded_expression(rng: random.Random, spec: dict[str, Any],
                                pool: list[dict[str, int]]) -> dict[str, Any]:
    """Generate a valid tree that respects both depth and node-count bounds."""
    for depth in range(spec["max_depth"], -1, -1):
        for _ in range(24):
            try:
                candidate = canonicalize(generate_expression(rng, spec["target_units"], depth, spec, pool))
            except ValueError:
                break
            nodes, actual_depth = tree_metrics(candidate)
            if nodes <= spec["max_nodes"] and actual_depth <= spec["max_depth"]:
                return candidate
    terminals = terminal_options(spec["target_units"], spec)
    if terminals:
        return canonicalize(rng.choice(terminals))
    raise ValueError("the grammar cannot produce a target-typed expression within max_depth and max_nodes")


def canonicalize(node: dict[str, Any]) -> dict[str, Any]:
    if "var" in node:
        return {"var": node["var"]}
    if "const" in node:
        return {"const": float(node["const"]), "unit": normalize_unit(node["unit"])}
    args = [canonicalize(child) for child in node["args"]]
    if node["op"] in ("add", "mul", "min", "max"):
        args.sort(key=canonical)
    return {"op": node["op"], "args": args}


def format_unit(unit: dict[str, int]) -> str:
    if not unit:
        return ""
    return "[" + " ".join(symbol + (("^" + str(power)) if power != 1 else "") for symbol, power in sorted(unit.items())) + "]"


def expression_text(node: dict[str, Any], spec: dict[str, Any]) -> str:
    if "var" in node:
        return spec["variable_names"][node["var"]]
    if "const" in node:
        value = format(float(node["const"]), ".8g")
        return value + format_unit(node["unit"])
    args = [expression_text(child, spec) for child in node["args"]]
    op = node["op"]
    if op == "add": return "(" + args[0] + " + " + args[1] + ")"
    if op == "sub": return "(" + args[0] + " - " + args[1] + ")"
    if op == "mul": return "(" + args[0] + " * " + args[1] + ")"
    if op == "div": return "(" + args[0] + " / " + args[1] + ")"
    if op == "pow": return "(" + args[0] + " ** " + args[1] + ")"
    if op in ("min", "max"): return op + "(" + ", ".join(args) + ")"
    return op + "(" + args[0] + ")"



def structure_skeleton(node: dict[str, Any]) -> dict[str, Any]:
    """Return the tree/operator pattern without fitted numeric constant values."""
    if "var" in node:
        return {"var": node["var"]}
    if "const" in node:
        return {"constant": True, "unit": normalize_unit(node["unit"])}
    args = [structure_skeleton(child) for child in node["args"]]
    if node["op"] in ("add", "mul", "min", "max"):
        args.sort(key=canonical)
    return {"op": node["op"], "args": args}


def structure_family_id(node: dict[str, Any]) -> str:
    return sha_text(canonical(structure_skeleton(node)))


def update_family_archive(families: dict[str, dict[str, Any]], candidate: dict[str, Any]) -> None:
    """Keep the best training fit for each distinct expression-tree family."""
    family_id = candidate["structure_family_id"]
    incumbent = families.get(family_id)
    candidate_key = (candidate["train_rmse"], candidate["complexity_nodes"], candidate["expression_sha256"])
    if incumbent is None or candidate_key < (
        incumbent["train_rmse"], incumbent["complexity_nodes"], incumbent["expression_sha256"]
    ):
        families[family_id] = candidate
    if len(families) > MAX_ARCHIVE:
        worst_id = max(
            families,
            key=lambda key: (
                families[key]["train_rmse"],
                families[key]["complexity_nodes"],
                families[key]["expression_sha256"],
            ),
        )
        del families[worst_id]

def tree_metrics(node: dict[str, Any]) -> tuple[int, int]:
    if "var" in node or "const" in node:
        return 1, 0
    children = [tree_metrics(child) for child in node["args"]]
    return 1 + sum(item[0] for item in children), 1 + max(item[1] for item in children)


def node_paths(node: dict[str, Any], variable_units: list[dict[str, int]],
               path: tuple[int, ...] = ()) -> list[tuple[tuple[int, ...], dict[str, int]]]:
    result = [(path, infer_unit(node, variable_units))]
    if "op" in node:
        for index, child in enumerate(node["args"]):
            # A pow exponent is an operator parameter, not a freely swappable subtree.
            if node["op"] == "pow" and index == 1:
                continue
            result.extend(node_paths(child, variable_units, path + (index,)))
    return result


def subtree_at(node: dict[str, Any], path: tuple[int, ...]) -> dict[str, Any]:
    current = node
    for index in path:
        current = current["args"][index]
    return current


def replace_subtree(node: dict[str, Any], path: tuple[int, ...], replacement: dict[str, Any]) -> dict[str, Any]:
    if not path:
        return copy.deepcopy(replacement)
    result = copy.deepcopy(node)
    current = result
    for index in path[:-1]:
        current = current["args"][index]
    current["args"][path[-1]] = copy.deepcopy(replacement)
    return result


def mutate_expression(rng: random.Random, node: dict[str, Any], spec: dict[str, Any],
                      pool: list[dict[str, int]]) -> dict[str, Any]:
    paths = node_paths(node, spec["variable_units"])
    path, target_unit = rng.choice(paths)
    if rng.random() < 0.25 and "const" in subtree_at(node, path):
        mutated = copy.deepcopy(node)
        target = subtree_at(mutated, path)
        target["const"] = max(-1_000_000.0, min(1_000_000.0,
            target["const"] + rng.gauss(0.0, spec["constant_mutation_sigma"])))
        return canonicalize(mutated)
    replacement_depth = max(0, spec["max_depth"] - len(path))
    replacement = generate_expression(rng, target_unit, replacement_depth, spec, pool)
    candidate = canonicalize(replace_subtree(node, path, replacement))
    nodes, depth = tree_metrics(candidate)
    if nodes > spec["max_nodes"] or depth > spec["max_depth"]:
        return copy.deepcopy(node)
    return candidate


def crossover_expressions(rng: random.Random, left: dict[str, Any], right: dict[str, Any],
                          spec: dict[str, Any]) -> dict[str, Any]:
    left_paths = node_paths(left, spec["variable_units"])
    right_paths = node_paths(right, spec["variable_units"])
    compatible: list[tuple[tuple[int, ...], tuple[int, ...]]] = []
    for left_path, left_unit in left_paths:
        for right_path, right_unit in right_paths:
            if left_unit == right_unit:
                compatible.append((left_path, right_path))
    if not compatible:
        return copy.deepcopy(left)
    left_path, right_path = rng.choice(compatible)
    candidate = canonicalize(replace_subtree(left, left_path, subtree_at(right, right_path)))
    nodes, depth = tree_metrics(candidate)
    if nodes > spec["max_nodes"] or depth > spec["max_depth"]:
        return copy.deepcopy(left)
    return candidate


def split_rows(spec: dict[str, Any]) -> tuple[list[int], list[int]]:
    indices = list(range(len(spec["rows"])))
    rng = random.Random(spec["seed"] ^ 0x5EED5EED)
    rng.shuffle(indices)
    holdout_count = max(2, min(len(indices) - 2, int(round(len(indices) * spec["holdout_fraction"]))))
    return sorted(indices[holdout_count:]), sorted(indices[:holdout_count])


def rmse(node: dict[str, Any], rows: list[dict[str, Any]], indices: list[int]) -> float:
    expression = plain_expression(node)
    squared = []
    for index in indices:
        row = rows[index]
        prediction = evaluate_expression(expression, row["x"])
        residual = prediction - row["y"]
        if not math.isfinite(residual):
            raise ValueError("prediction residual is not finite")
        squared_error = residual * residual
        if not math.isfinite(squared_error):
            raise ValueError("squared prediction error overflowed")
        squared.append(squared_error)
    result = math.sqrt(statistics.fmean(squared)) if squared else math.inf
    if not math.isfinite(result):
        raise ValueError("RMSE is not finite")
    return result


def evaluate_candidate(node: dict[str, Any], spec: dict[str, Any], train_indices: list[int],
                       target_scale: float) -> dict[str, Any]:
    node = canonicalize(node)
    if infer_unit(node, spec["variable_units"]) != spec["target_units"]:
        raise ValueError("candidate expression output unit differs from target_units")
    plain = plain_expression(node)
    validate_expression(plain, spec["dimension"])
    node_count, depth = tree_metrics(node)
    if node_count > spec["max_nodes"] or depth > spec["max_depth"]:
        raise ValueError("candidate exceeds the configured expression size limits")
    train_error = rmse(node, spec["rows"], train_indices)
    if not math.isfinite(train_error):
        raise ValueError("candidate training error is not finite")
    digest = sha_text(canonical(node))
    return {
        "expression": node,
        "expression_text": expression_text(node, spec),
        "expression_sha256": digest,
        "structure_family_id": structure_family_id(node),
        "structure_skeleton": structure_skeleton(node),
        "complexity_nodes": node_count,
        "depth": depth,
        "train_rmse": train_error,
        "train_normalized_rmse": train_error / target_scale,
    }


def dominates(left: dict[str, Any], right: dict[str, Any]) -> bool:
    a = (left["train_rmse"], left["complexity_nodes"])
    b = (right["train_rmse"], right["complexity_nodes"])
    return a[0] <= b[0] and a[1] <= b[1] and (a[0] < b[0] or a[1] < b[1])


def non_dominated_front(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        candidate for candidate in records
        if not any(other is not candidate and dominates(other, candidate) for other in records)
    ]


def crowding_distances(front: list[dict[str, Any]]) -> dict[str, float]:
    distances = {item["expression_sha256"]: 0.0 for item in front}
    if len(front) <= 2:
        return {key: math.inf for key in distances}
    for metric in ("train_rmse", "complexity_nodes"):
        ordered = sorted(front, key=lambda item: (item[metric], item["expression_sha256"]))
        distances[ordered[0]["expression_sha256"]] = math.inf
        distances[ordered[-1]["expression_sha256"]] = math.inf
        low, high = ordered[0][metric], ordered[-1][metric]
        if high == low:
            continue
        for index in range(1, len(ordered) - 1):
            key = ordered[index]["expression_sha256"]
            if math.isfinite(distances[key]):
                distances[key] += (ordered[index + 1][metric] - ordered[index - 1][metric]) / (high - low)
    return distances


def pareto_fronts(records: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    remaining = list(records)
    fronts = []
    while remaining:
        front = non_dominated_front(remaining)
        if not front:
            break
        fronts.append(front)
        front_ids = {item["expression_sha256"] for item in front}
        remaining = [item for item in remaining if item["expression_sha256"] not in front_ids]
    return fronts


def select_population(records: list[dict[str, Any]], size: int) -> list[dict[str, Any]]:
    unique = {item["expression_sha256"]: item for item in records}
    selected = []
    for front in pareto_fronts(list(unique.values())):
        remaining = size - len(selected)
        if remaining <= 0:
            break
        if len(front) <= remaining:
            selected.extend(front)
        else:
            distances = crowding_distances(front)
            front.sort(key=lambda item: (-distances[item["expression_sha256"]], item["train_rmse"],
                                         item["complexity_nodes"], item["expression_sha256"]))
            selected.extend(front[:remaining])
            break
    return selected


def update_archive(archive: dict[str, dict[str, Any]], candidate: dict[str, Any]) -> None:
    digest = candidate["expression_sha256"]
    if digest in archive:
        return
    if any(dominates(existing, candidate) for existing in archive.values()):
        return
    dominated = [key for key, existing in archive.items() if dominates(candidate, existing)]
    for key in dominated:
        del archive[key]
    archive[digest] = candidate
    if len(archive) > MAX_ARCHIVE:
        front = list(archive.values())
        distances = crowding_distances(front)
        worst = min(front, key=lambda item: (
            distances[item["expression_sha256"]], -item["train_rmse"], -item["complexity_nodes"],
            item["expression_sha256"]
        ))
        del archive[worst["expression_sha256"]]


def tournament(rng: random.Random, population: list[dict[str, Any]]) -> dict[str, Any]:
    ranked = []
    for front_rank, front in enumerate(pareto_fronts(population)):
        distances = crowding_distances(front)
        for item in front:
            ranked.append((front_rank, -distances[item["expression_sha256"]], item["train_rmse"],
                           item["complexity_nodes"], item["expression_sha256"], item))
    competitors = rng.sample(ranked, min(3, len(ranked)))
    return min(competitors, key=lambda item: item[:-1])[-1]


def run_search(raw_spec: dict[str, Any]) -> dict[str, Any]:
    spec = normalize_spec(raw_spec)
    rng = random.Random(spec["seed"])
    train_indices, holdout_indices = split_rows(spec)
    train_targets = [spec["rows"][index]["y"] for index in train_indices]
    target_scale = max(statistics.pstdev(train_targets), 1e-12)
    pool = build_unit_pool(spec)
    memo: dict[tuple[tuple[tuple[str, int], ...], int], bool] = {}
    if not can_generate(spec["target_units"], spec["max_depth"], spec, pool, memo):
        raise ValueError("the configured grammar cannot produce the requested target unit")

    population: list[dict[str, Any]] = []
    archive: dict[str, dict[str, Any]] = {}
    family_archive: dict[str, dict[str, Any]] = {}
    family_ids_seen: set[str] = set()
    seen: set[str] = set()
    invalid = duplicates = random_injections = 0
    for evaluation_index in range(spec["budget"]):
        inject_random = (
            spec["algorithm"] == "genetic_programming"
            and len(population) >= spec["population_size"]
            and rng.random() < spec["random_injection_probability"]
        )
        if spec["algorithm"] == "random" or len(population) < spec["population_size"] or inject_random:
            expression = generate_bounded_expression(rng, spec, pool)
            if inject_random:
                random_injections += 1
        else:
            first = tournament(rng, population)
            second = tournament(rng, population)
            if rng.random() < spec["crossover_probability"]:
                expression = crossover_expressions(rng, first["expression"], second["expression"], spec)
            else:
                expression = copy.deepcopy(first["expression"])
            if rng.random() < spec["mutation_probability"]:
                expression = mutate_expression(rng, expression, spec, pool)
            expression = canonicalize(expression)

        nodes, depth = tree_metrics(expression)
        if nodes > spec["max_nodes"] or depth > spec["max_depth"]:
            expression = generate_bounded_expression(rng, spec, pool)
        digest = sha_text(canonical(expression))
        if digest in seen:
            duplicates += 1
        seen.add(digest)
        family_ids_seen.add(structure_family_id(expression))
        try:
            candidate = evaluate_candidate(expression, spec, train_indices, target_scale)
        except (ArithmeticError, OverflowError, ValueError):
            invalid += 1
            continue
        update_archive(archive, candidate)
        update_family_archive(family_archive, candidate)
        if spec["algorithm"] == "genetic_programming":
            population = select_population(population + [candidate], spec["population_size"])

    if not archive:
        raise ValueError("no valid symbolic candidates were found; inspect units, grammar and input data")
    final_records: dict[str, dict[str, Any]] = {}
    candidates_for_holdout = list(archive.values()) + list(family_archive.values())
    for candidate in candidates_for_holdout:
        item = dict(candidate)
        try:
            item["holdout_rmse"] = rmse(item["expression"], spec["rows"], holdout_indices)
        except (ArithmeticError, OverflowError, ValueError):
            item["holdout_rmse"] = None
        final_records[item["expression_sha256"]] = item
    final_archive = [final_records[key] for key in archive]
    final_families = [final_records[item["expression_sha256"]] for item in family_archive.values()]
    sort_key = lambda item: (item["train_normalized_rmse"], item["complexity_nodes"], item["expression_sha256"])
    final_archive.sort(key=sort_key)
    final_families.sort(key=sort_key)
    return {
        "algorithm": spec["algorithm"],
        "evaluations": spec["budget"],
        "invalid_candidates": invalid,
        "duplicate_candidates": duplicates,
        "random_injected_candidates": random_injections,
        "unique_candidates": len(seen),
        "unique_structural_families_seen": len(family_ids_seen),
        "archive_size": len(final_archive),
        "structural_family_count": len(final_families),
        "structural_families": final_families,
        "train_row_count": len(train_indices),
        "holdout_row_count": len(holdout_indices),
        "train_indices": train_indices,
        "holdout_indices": holdout_indices,
        "selection_rule": "Pareto non-dominance on training RMSE and expression node count; holdout data is not used for selection.",
        "archive": final_archive,
    }


def seal_artifact(body: dict[str, Any]) -> dict[str, Any]:
    artifact = dict(body)
    artifact["artifact_sha256"] = sha_text(canonical(artifact))
    return artifact


def make_run_artifact(raw_spec: dict[str, Any]) -> dict[str, Any]:
    spec = normalize_spec(raw_spec)
    return seal_artifact({
        "schema_version": SCHEMA_RUN,
        "engine": "ufd_symbolic.py",
        "engine_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "evaluator_sha256": evaluator_sha256(),
        "spec_sha256": sha_text(canonical(spec)),
        "data_sha256": sha_text(canonical(spec["rows"])),
        "spec": spec,
        "result": run_search(spec),
    })


def bootstrap_median_ci(values: list[float], resamples: int = 2000) -> list[float] | None:
    if not values:
        return None
    if len(values) == 1:
        return [float(values[0]), float(values[0])]
    rng = random.Random(0x51A80C)
    sampled = sorted(float(statistics.median(rng.choices(values, k=len(values)))) for _ in range(resamples))
    return [sampled[int(0.025 * (resamples - 1))], sampled[int(0.975 * (resamples - 1))]]


def selected_candidate(result: dict[str, Any]) -> dict[str, Any]:
    # Archive order is training-only; holdout error is reported, never used to choose the candidate.
    return result["archive"][0]


def compare_summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    by_seed: dict[tuple[int, str], dict[str, Any]] = {}
    run_by_seed: dict[tuple[int, str], dict[str, Any]] = {}
    grouped: dict[str, list[float]] = {algorithm: [] for algorithm in ALGORITHMS}
    grouped_holdout: dict[str, list[float]] = {algorithm: [] for algorithm in ALGORITHMS}
    holdout_unavailable: dict[str, int] = {algorithm: 0 for algorithm in ALGORITHMS}
    diversity_fields = (
        "unique_candidates",
        "unique_structural_families_seen",
        "structural_family_count",
    )
    grouped_diversity: dict[str, dict[str, list[float]]] = {
        algorithm: {field: [] for field in diversity_fields} for algorithm in ALGORITHMS
    }
    grouped_injections: dict[str, list[float]] = {algorithm: [] for algorithm in ALGORITHMS}

    for record in records:
        algorithm = record["spec"]["algorithm"]
        result = record["result"]
        selected = selected_candidate(result)
        grouped[algorithm].append(selected["train_rmse"])
        if selected["holdout_rmse"] is None:
            holdout_unavailable[algorithm] += 1
        else:
            grouped_holdout[algorithm].append(selected["holdout_rmse"])
        for field in diversity_fields:
            grouped_diversity[algorithm][field].append(result[field])
        grouped_injections[algorithm].append(result["random_injected_candidates"])
        seed_key = (record["spec"]["seed"], algorithm)
        by_seed[seed_key] = selected
        run_by_seed[seed_key] = result

    summary = {}
    for algorithm in ALGORITHMS:
        values = grouped_holdout[algorithm]
        summary[algorithm] = {
            "runs": len(grouped[algorithm]),
            "median_selected_train_rmse": float(statistics.median(grouped[algorithm])),
            "median_selected_complexity_nodes": float(statistics.median(
                selected["complexity_nodes"]
                for selected in (
                    selected_candidate(record["result"]) for record in records
                    if record["spec"]["algorithm"] == algorithm
                )
            )),
            "holdout_evaluable_runs": len(values),
            "holdout_undefined_runs": holdout_unavailable[algorithm],
            "median_selected_holdout_rmse": float(statistics.median(values)) if values else None,
            "median_unique_formulas": float(statistics.median(grouped_diversity[algorithm]["unique_candidates"])),
            "median_unique_structural_families_seen": float(statistics.median(grouped_diversity[algorithm]["unique_structural_families_seen"])),
            "median_preserved_structural_families": float(statistics.median(grouped_diversity[algorithm]["structural_family_count"])),
            "median_random_injected_candidates": float(statistics.median(grouped_injections[algorithm])),
        }

    paired = {}
    seeds = sorted({seed for seed, _ in by_seed})
    for metric, key in (("train_rmse", "train_rmse"), ("holdout_rmse", "holdout_rmse")):
        deltas = []
        missing_seeds = []
        for seed in seeds:
            gp_value = by_seed[(seed, "genetic_programming")][key]
            random_value = by_seed[(seed, "random")][key]
            if gp_value is None or random_value is None:
                missing_seeds.append(seed)
            else:
                deltas.append(gp_value - random_value)
        paired[metric] = {
            "paired_runs": len(deltas),
            "missing_or_undefined_seeds": missing_seeds,
            "wins": sum(delta < 0 for delta in deltas),
            "ties": sum(delta == 0 for delta in deltas),
            "losses": sum(delta > 0 for delta in deltas),
            "delta_definition": "genetic_programming minus random; negative favors genetic programming",
            "median_delta": float(statistics.median(deltas)) if deltas else None,
            "mean_delta": float(statistics.fmean(deltas)) if deltas else None,
            "stdev_delta": float(statistics.stdev(deltas)) if len(deltas) > 1 else 0.0,
            "bootstrap_95_ci_median_delta": bootstrap_median_ci(deltas),
            "bootstrap_resamples": 2000,
        }

    diversity_comparison = {}
    for metric, key in (
        ("unique_formulas", "unique_candidates"),
        ("unique_structural_families_seen", "unique_structural_families_seen"),
        ("preserved_structural_families", "structural_family_count"),
    ):
        deltas = [
            run_by_seed[(seed, "genetic_programming")][key]
            - run_by_seed[(seed, "random")][key]
            for seed in seeds
        ]
        diversity_comparison[metric] = {
            "paired_runs": len(deltas),
            "wins": sum(delta > 0 for delta in deltas),
            "ties": sum(delta == 0 for delta in deltas),
            "losses": sum(delta < 0 for delta in deltas),
            "delta_definition": "genetic_programming minus random; positive means more search diversity or coverage",
            "median_delta": float(statistics.median(deltas)),
            "mean_delta": float(statistics.fmean(deltas)),
            "stdev_delta": float(statistics.stdev(deltas)) if len(deltas) > 1 else 0.0,
            "bootstrap_95_ci_median_delta": bootstrap_median_ci(deltas),
            "bootstrap_resamples": 2000,
        }

    return {
        "by_algorithm": summary,
        "paired_genetic_programming_minus_random": paired,
        "paired_search_diversity": diversity_comparison,
    }


def make_compare_artifact(raw_spec: dict[str, Any], seeds: list[int]) -> dict[str, Any]:
    if not isinstance(raw_spec, dict):
        raise ValueError("comparison specification must be a JSON object")
    if not isinstance(seeds, list) or not 2 <= len(seeds) <= 100:
        raise ValueError("comparison requires 2 to 100 unique paired seeds")
    if any(isinstance(seed, bool) or not isinstance(seed, int) or not -(2**63) <= seed < 2**63 for seed in seeds):
        raise ValueError("comparison seeds must be signed 64-bit integers")
    if len(set(seeds)) != len(seeds):
        raise ValueError("comparison seeds must be unique")
    base = dict(raw_spec)
    base.pop("seed", None)
    base.pop("algorithm", None)
    probe = normalize_spec(dict(base, seed=seeds[0], algorithm="genetic_programming"))
    train_count = len(split_rows(probe)[0])
    total_samples = probe["budget"] * train_count * len(seeds) * len(ALGORITHMS)
    if total_samples > MAX_COMPARISON_SAMPLE_EVALUATIONS:
        raise ValueError("comparison exceeds five million candidate-sample evaluations")
    benchmark_spec = {key: value for key, value in probe.items() if key not in ("seed", "algorithm")}
    records = []
    for seed in seeds:
        for algorithm in ALGORITHMS:
            spec = normalize_spec(dict(benchmark_spec, seed=seed, algorithm=algorithm))
            records.append({"spec": spec, "result": run_search(spec)})
    return seal_artifact({
        "schema_version": SCHEMA_COMPARE,
        "engine": "ufd_symbolic.py",
        "engine_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "evaluator_sha256": evaluator_sha256(),
        "benchmark_spec": benchmark_spec,
        "benchmark_spec_sha256": sha_text(canonical(benchmark_spec)),
        "seeds": seeds,
        "algorithms": list(ALGORITHMS),
        "paired_split_note": "Both algorithms use the same deterministic train/holdout split for a given seed. Their search random streams are not coupled.",
        "runs": records,
        "summary": compare_summary(records),
    })


def verify_artifact(artifact: dict[str, Any]) -> list[str]:
    if not isinstance(artifact, dict):
        return ["artifact must be a JSON object"]
    errors = []
    expected_engine = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if artifact.get("engine") != "ufd_symbolic.py":
        errors.append("unexpected symbolic engine identifier")
    if artifact.get("engine_sha256") != expected_engine:
        errors.append("symbolic engine SHA-256 differs; replay with the exact engine revision")
    if artifact.get("evaluator_sha256") != evaluator_sha256():
        errors.append("expression evaluator SHA-256 differs; replay with the exact evaluator revision")
    try:
        body = dict(artifact)
        claimed = body.pop("artifact_sha256", None)
        if claimed != sha_text(canonical(body)):
            errors.append("complete artifact SHA-256 mismatch")
        schema = artifact.get("schema_version")
        if schema == SCHEMA_RUN:
            spec = normalize_spec(artifact.get("spec"))
            if artifact.get("spec_sha256") != sha_text(canonical(spec)):
                errors.append("spec SHA-256 mismatch")
            if artifact.get("data_sha256") != sha_text(canonical(spec["rows"])):
                errors.append("data SHA-256 mismatch")
            if run_search(spec) != artifact.get("result"):
                errors.append("symbolic search differs on deterministic replay")
        elif schema == SCHEMA_COMPARE:
            benchmark = artifact.get("benchmark_spec")
            if not isinstance(benchmark, dict):
                raise ValueError("benchmark_spec must be an object")
            if artifact.get("benchmark_spec_sha256") != sha_text(canonical(benchmark)):
                errors.append("benchmark specification SHA-256 mismatch")
            expected = make_compare_artifact(benchmark, artifact["seeds"])
            for field in ("algorithms", "runs", "summary", "paired_split_note"):
                if expected.get(field) != artifact.get(field):
                    errors.append("comparison " + field + " differs on deterministic replay")
        else:
            errors.append("unsupported symbolic artifact schema")
    except (ArithmeticError, OverflowError, TypeError, ValueError, KeyError, IndexError) as exc:
        errors.append("invalid symbolic artifact: " + str(exc))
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
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run one grammar-guided symbolic search")
    run.add_argument("spec")
    run.add_argument("--out")
    compare = sub.add_parser("compare", help="paired genetic-programming versus random symbolic search")
    compare.add_argument("spec")
    compare.add_argument("--seeds", nargs="+", type=int, default=list(range(10)))
    compare.add_argument("--out")
    verify = sub.add_parser("verify", help="verify and replay a symbolic search artifact")
    verify.add_argument("artifact")
    args = parser.parse_args()
    try:
        if args.command == "run":
            result = make_run_artifact(load_json(args.spec))
        elif args.command == "compare":
            result = make_compare_artifact(load_json(args.spec), args.seeds)
        else:
            errors = verify_artifact(load_json(args.artifact))
            print("VERIFIED" if not errors else "NOT VERIFIED")
            for error in errors:
                print("- " + error)
            return 0 if not errors else 1
        payload = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        if args.out:
            write_exclusive(args.out, payload)
            print(args.out)
        else:
            print(payload, end="")
        return 0
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
