#!/usr/bin/env python3
"""Propose exact reformulations of a bounded objective, race them and drop the losers.

The structural claims (separability, box-quadratic variables) follow from the
expression tree. Whether they help a finite search is measured, never assumed.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

try:
    from . import ufd_hybrid, ufd_search
except ImportError:
    import ufd_hybrid
    import ufd_search

SCHEMA = "ufd.transform-discovery.v1"
METHODS = ("differential_evolution", "hybrid", "exact")
WARPS = ("none", "log", "reciprocal")
RUNGS = (8, 4, 2, 1)          # each rung ends at budget // divisor
ALPHA = 0.05
MAX_WORK = 5_000_000          # full-objective evaluations, all stages
MAX_SUPPORT = 512
NODES = 20_000  # larger than the search limit, because regressions repeat a formula per observation
MAX_GROUP = 4                 # faces grow as 3^k
MID = 0.5


def digest(value: Any) -> str:
    return hashlib.sha256(ufd_search.canonical_json(value).encode("utf-8")).hexdigest()


def engine_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


# --- Structure -------------------------------------------------------------

def variables(node: dict[str, Any]) -> set[int]:
    if "var" in node:
        return {node["var"]}
    return set().union(*(variables(a) for a in node.get("args", [])))


def size(node: dict[str, Any]) -> int:
    """Work unit: visited nodes, so subexpressions are charged by their share."""
    return 1 + sum(size(a) for a in node.get("args", []))


def additive_terms(node: dict[str, Any], factor: float = 1.0) -> list[tuple[float, dict]]:
    """Write node as a sum of factor * term, distributing constant factors only."""
    op, args = node.get("op"), node.get("args", [])
    if op in ("add", "sum"):
        return [t for a in args for t in additive_terms(a, factor)]
    if op == "sub":
        return additive_terms(args[0], factor) + additive_terms(args[1], -factor)
    if op == "neg":
        return additive_terms(args[0], -factor)
    if op == "div" and not variables(args[1]):
        try:
            scale = factor / ufd_search.evaluate_expression(args[1], [])
        except (ArithmeticError, ValueError):
            return [(factor, node)]
        if math.isfinite(scale) and (scale or not factor):
            return additive_terms(args[0], scale)
    if op == "mul":
        live = [a for a in args if variables(a)]
        if len(live) == 1:
            try:
                for a in args:
                    if a is not live[0]:
                        factor *= ufd_search.evaluate_expression(a, [])
            except (ArithmeticError, ValueError):
                return [(factor, node)]
            if math.isfinite(factor):
                return additive_terms(live[0], factor)
    return [(factor, node)]


def separable_blocks(expression: dict[str, Any]) -> list[tuple[list[int], dict]]:
    """Group additive terms that share variables. Minimizing each group minimizes the sum."""
    groups: list[tuple[set[int], list]] = []
    for factor, term in additive_terms(expression):
        used, terms = variables(term), [(factor, term)]
        if not used or factor == 0:
            continue
        rest = []
        for group in groups:
            if group[0] & used:
                used, terms = used | group[0], group[1] + terms
            else:
                rest.append(group)
        groups = rest + [(used, terms)]
    blocks = []
    for used, terms in sorted(groups, key=lambda g: min(g[0])):
        parts = [t if c == 1 else {"op": "mul", "args": [{"const": c}, t]} for c, t in terms]
        blocks.append((sorted(used), parts[0] if len(parts) == 1 else {"op": "sum", "args": parts}))
    return blocks


def _support(node: dict[str, Any], chosen: set[int]) -> set[tuple[int, ...]] | None:
    """Over-approximate monomials in the chosen variables. None means not provably degree <= 2."""
    if "const" in node:
        return {()}
    if "var" in node:
        return {(node["var"],)} if node["var"] in chosen else {()}
    op, args = node["op"], node["args"]
    parts = [_support(a, chosen) for a in args]
    if any(p is None for p in parts):
        return None
    constant = {()}
    if all(p == constant for p in parts):
        return constant
    if op in ("add", "sum", "sub", "neg"):
        result = set().union(*parts)
    elif op == "mul" or (op == "pow" and args[1] == {"const": 2}):
        factors = parts if op == "mul" else [parts[0], parts[0]]
        result = constant
        for part in factors:
            result = {tuple(sorted(a + b)) for a in result for b in part}
            if len(result) > MAX_SUPPORT or any(len(m) > 2 for m in result):
                return None
    elif op == "div" and parts[1] == constant:
        result = parts[0]
    else:
        return None
    return result if len(result) <= MAX_SUPPORT else None


def quadratic_groups(expression: dict[str, Any], candidates: list[int]) -> list[list[int]]:
    """Greedy set of variables of joint degree <= 2, grouped by the products between them."""
    groups: list[list[int]] = []
    for v in candidates:
        chosen = {x for g in groups for x in g} | {v}
        support = _support(expression, chosen)
        if support is None:
            continue
        merged = [[x] for x in sorted(chosen)]
        for pair in {m for m in support if len(set(m)) == 2}:
            linked = [g for g in merged if set(g) & set(pair)]
            merged = [g for g in merged if g not in linked] + [sorted(x for g in linked for x in g)]
        if all(len(g) <= MAX_GROUP for g in merged):
            groups = sorted(merged)
    return groups


def box_quadratic(curve: list[list[float]], slope: list[float]) -> list[float]:
    """Minimize t'curve t + slope t on [-1, 1]^k.

    A minimum is stationary in the relative interior of some face, so all 3^k faces are
    tried. Indefinite cases are covered because corners are faces too.
    """
    k, best, chosen = len(slope), math.inf, [0.0] * len(slope)
    for face in itertools.product((-1.0, 1.0, None), repeat=k):
        free = [i for i in range(k) if face[i] is None]
        t = [0.0 if side is None else side for side in face]
        rows = [[2 * curve[i][j] if i == j else curve[i][j] for j in free]
                + [-slope[i] - sum(curve[i][j] * t[j] for j in range(k) if j not in free)] for i in free]
        for col in range(len(free)):
            pivot = max(range(col, len(free)), key=lambda r: abs(rows[r][col]))
            rows[col], rows[pivot] = rows[pivot], rows[col]
            if rows[col][col] == 0:
                break  # a singular face has an equally good point on its boundary
            for r in range(len(free)):
                if r != col:
                    ratio = rows[r][col] / rows[col][col]
                    rows[r] = [x - ratio * y for x, y in zip(rows[r], rows[col])]
        else:
            for r, i in enumerate(free):
                t[i] = rows[r][-1] / rows[r][r]
            if all(-1.0 <= x <= 1.0 for x in t):
                value = sum(slope[i] * t[i] + curve[i][i] * t[i] ** 2
                            + sum(curve[i][j] * t[i] * t[j] for j in range(i)) for i in range(k))
                if value < best:
                    best, chosen = value, t
    return chosen


# --- Candidate reformulations ----------------------------------------------

def build_arm(spec: dict[str, Any], split: bool, project: bool, warp: str) -> dict[str, Any]:
    n, expression = spec["dimension"], spec["expression"]
    raw = separable_blocks(expression) if split else [(list(range(n)), expression)]
    blocks = []
    for used, node in raw:
        groups = quadratic_groups(node, used) if project else []
        solved = [v for g in groups for v in g]
        blocks.append({"search": [v for v in used if v not in solved],
                       "solved": solved, "groups": groups, "expression": node})
    searched = [v for b in blocks for v in b["search"]]
    warped = [v for v in searched if warp != "none" and spec["bounds"][v][0] > 0]
    used = {v for b in blocks for v in b["search"] + b["solved"]}
    names = [label for label, on in (
        ("split", len(blocks) != 1 or len(used) < n),
        ("project", any(b["solved"] for b in blocks)), (warp, warped)) if on]
    return {"name": "+".join(names) or "identity", "warp": warp if warped else "none",
            "blocks": blocks, "warped": warped, "fixed": sorted(set(range(n)) - used),
            "complexity": len(names)}


def propose(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """All distinct applicable combinations, identity first."""
    arms, seen = [], set()
    for warp in WARPS:
        for split in (False, True):
            for project in (False, True):
                arm = build_arm(spec, split, project, warp)
                if arm["name"] not in seen:
                    seen.add(arm["name"])
                    arms.append(arm)
    return arms


def from_unit(z: float, box: list[float], warp: str) -> float:
    lo, hi = box
    if warp == "log":
        value = math.exp(math.log(lo) + z * (math.log(hi) - math.log(lo)))
    elif warp == "reciprocal":
        value = 1.0 / ((1.0 - z) / lo + z / hi)
    else:
        value = lo + (hi - lo) * z
    return min(hi, max(lo, value))


class ArmRun:
    """One seeded trajectory of one reformulation. Reported values use the original objective."""

    def __init__(self, spec: dict[str, Any], arm: dict[str, Any], seed: int):
        self.spec, self.arm = spec, arm
        self.sign = 1.0 if spec["direction"] == "minimize" else -1.0
        self.unit = size(spec["expression"])
        self.work = 0
        self.value = math.inf
        self.vector: list[float] | None = None
        self.parts = []
        for i, block in enumerate(arm["blocks"]):
            pairs = sum(math.comb(len(g), 2) for g in block["groups"])
            calls = 2 + 2 * len(block["solved"]) + pairs if block["solved"] else 1
            per_call = size(block["expression"]) * calls
            part = {"block": block, "cost": per_call, "best": math.inf, "point": {}, "state": None}
            part["f"] = ufd_search.compile_expression(block["expression"], spec["dimension"], NODES)
            if block["search"] and spec["method"] == "exact":
                part["slopes"], ratio = ufd_search.compile_gradient(block["expression"], spec["dimension"], NODES)
                extra = per_call if block["solved"] else 0
                part["state"] = ufd_hybrid.HybridState(
                    len(block["search"]), seed + 7919 * i, lambda z, p=part: self._evaluate(p, z),
                    lambda z, p=part: self._gradient(p, z),
                    math.ceil((ratio * size(block["expression"]) + extra) / per_call))
            elif block["search"] and spec["method"] == "hybrid":
                part["state"] = ufd_hybrid.HybridState(
                    len(block["search"]), seed + 7919 * i, lambda z, p=part: self._evaluate(p, z))
            elif block["search"]:
                # One rule for every form, so small blocks do not waste a large population.
                dims = len(block["search"])
                population = min(spec["population_size"], max(6, 8 * dims))
                # The evaluator replaces the named objective, whose value is never used.
                part["state"] = ufd_search.SearchState({
                    "objective": "sphere", "dimension": dims, "bounds": [0.0, 1.0],
                    "budget": 2_000_000, "algorithm": "differential_evolution",
                    "seed": seed + 7919 * i, "population_size": population,
                    "mutation": spec["mutation"],
                    "crossover_probability": spec["crossover_probability"],
                }, evaluator=lambda z, p=part: self._evaluate(p, z))
            self.parts.append(part)

    def _gradient(self, part: dict[str, Any], z: list[float]) -> list[float]:
        """Derivatives in unit coordinates. The solved variables are at their optimum, so they add nothing."""
        x = self._complete(part, z)
        _, slopes = part["slopes"](x)
        result = []
        for v in part["block"]["search"]:
            lo, hi = self.spec["bounds"][v]
            warp = self.arm["warp"] if v in self.arm["warped"] else "none"
            stretch = (x[v] * math.log(hi / lo) if warp == "log" else
                       x[v] * x[v] * (1 / lo - 1 / hi) if warp == "reciprocal" else hi - lo)
            result.append(self.sign * slopes[v] * stretch)
        return result

    def _complete(self, part: dict[str, Any], z: list[float]) -> list[float]:
        """The full point for a searched one, with the solved variables at their optimum."""
        block, bounds = part["block"], self.spec["bounds"]
        x = [from_unit(MID, box, "none") for box in bounds]
        for v, u in zip(block["search"], z):
            x[v] = from_unit(u, bounds[v], self.arm["warp"] if v in self.arm["warped"] else "none")

        def f(point):
            return self.sign * part["f"](point)

        if block["solved"]:
            def at(*ends):
                y = x[:]
                for v, side in ends:
                    y[v] = bounds[v][side]
                return f(y)

            # In t = (x - middle) / half-width the block is exactly a quadratic, so
            # these values determine it up to rounding.
            center, best = f(x), {}
            for group in block["groups"]:
                k = len(group)
                low, high = [at((v, 0)) for v in group], [at((v, 1)) for v in group]
                slope = [(b - a) / 2 for a, b in zip(low, high)]
                curve = [[0.0] * k for _ in group]
                for i in range(k):
                    curve[i][i] = (low[i] + high[i]) / 2 - center
                    for j in range(i):
                        curve[i][j] = curve[j][i] = (
                            at((group[i], 1), (group[j], 1)) - high[i] - high[j] + center)
                for v, t in zip(group, box_quadratic(curve, slope)):
                    lo, hi = bounds[v]
                    best[v] = min(hi, max(lo, (lo + hi) / 2 + t * (hi - lo) / 2))
            for v, value in best.items():
                x[v] = value
        return x

    def _evaluate(self, part: dict[str, Any], z: list[float]) -> float:
        block, x = part["block"], self._complete(part, z)
        value = self.sign * part["f"](x)
        if value < part["best"]:
            part["best"] = value
            part["point"] = {v: x[v] for v in block["search"] + block["solved"]}
        return value

    def advance_to(self, evaluations: int) -> float:
        """Spend up to this many full-objective equivalents in total, including the final check."""
        target = (evaluations - 1) * self.unit
        weight = sum(len(p["block"]["search"]) for p in self.parts)
        for part in self.parts:
            state = part["state"]
            if state is None:
                if not part["point"] and self.work + part["cost"] <= target:
                    self.work += part["cost"]
                    try:
                        self._evaluate(part, [])
                    except (ArithmeticError, ValueError):
                        pass
                continue
            closed = sum(p["cost"] for p in self.parts if p["state"] is None)
            share = (target - closed) * len(part["block"]["search"]) // weight
            calls = share // part["cost"] - state.evaluations
            if calls > 0:
                self.work += calls * part["cost"]
                try:
                    state.advance(calls)
                except ValueError:  # every point so far was outside the domain
                    pass
        x = [from_unit(MID, box, "none") for box in self.spec["bounds"]]
        for part in self.parts:
            for v, value in part["point"].items():
                x[v] = value
        try:
            value = self.sign * ufd_search.objective_value("custom", x, self.spec["expression"])
        except ValueError:
            value = math.inf
        if value < self.value:
            self.value, self.vector = value, x
        return self.value

    @property
    def evaluations(self) -> float:
        return self.work / self.unit + 1


# --- Decisions -------------------------------------------------------------

def compare(a: float, b: float, tolerance: float) -> int:
    """-1 when a is better, 0 within tolerance, 1 when worse."""
    if a == b or (math.isfinite(a) and math.isfinite(b)
                  and abs(a - b) <= tolerance * max(1.0, abs(a), abs(b))):
        return 0
    return -1 if a < b else 1


def sign_test(candidate: list[float], baseline: list[float], tolerance: float) -> dict[str, Any]:
    outcomes = [compare(a, b, tolerance) for a, b in zip(candidate, baseline)]
    wins, losses = outcomes.count(-1), outcomes.count(1)
    n = wins + losses
    p = sum(math.comb(n, k) for k in range(wins, n + 1)) / 2 ** n
    return {"wins": wins, "ties": outcomes.count(0), "losses": losses,
            "p_one_sided": p, "better": p <= ALPHA}


def finite(value: float) -> float | None:
    return value if math.isfinite(value) else None


def race(spec: dict[str, Any], arms: list[dict[str, Any]]) -> dict[str, Any]:
    tolerance, identity = spec["tolerance"], arms[0]["name"]
    runs = {a["name"]: [ArmRun(spec, a, s) for s in spec["race_seeds"]] for a in arms}
    complexity = {a["name"]: a["complexity"] for a in arms}
    alive, abandoned, rungs = [a["name"] for a in arms], [], []
    previous: dict[str, list[float]] = {}
    leader = identity
    for divisor in RUNGS:
        budget = max(spec["population_size"] + 1, spec["budget"] // divisor)
        scores = {name: [run.advance_to(budget) for run in runs[name]] for name in alive}
        leader = min(alive, key=lambda n: (statistics.median(scores[n]), complexity[n], n))
        # A simpler form that ties on every seed explains the result with fewer changes.
        for name in sorted(alive, key=lambda n: (complexity[n], n)):
            if all(compare(a, b, tolerance) == 0 for a, b in zip(scores[name], scores[leader])):
                leader = name
                break
        rungs.append({"budget": budget, "leader": leader,
                      "medians": {n: finite(statistics.median(v)) for n, v in scores.items()}})
        for name in list(alive):
            if name in (identity, leader):
                continue
            versus = [compare(a, b, tolerance) for a, b in zip(scores[name], scores[leader])]
            stalled = name in previous and all(
                compare(a, b, tolerance) == 0 for a, b in zip(scores[name], previous[name]))
            reason = None
            if all(v == 0 for v in versus):
                reason = "redundant"
            elif all(v == 1 for v in versus):
                reason = "dominated"
            elif stalled and versus.count(1) > len(versus) / 2:
                reason = "stalled"
            if reason:
                alive.remove(name)
                abandoned.append({"name": name, "reason": reason, "budget": budget,
                                  "leader": leader, "losses": versus.count(1), "ties": versus.count(0)})
        previous = scores
        if len(alive) <= 2 and leader != identity:
            break
        if alive == [identity]:
            break
    return {"rungs": rungs, "abandoned": abandoned, "survivors": alive, "selected": leader,
            "evaluations": sum(r.evaluations for rs in runs.values() for r in rs)}


def confirm(spec: dict[str, Any], arms: list[dict[str, Any]], selected: str,
            spent: float) -> dict[str, Any]:
    """Fresh seeds. The charged control gives the original form the whole selection cost too."""
    by_name = {a["name"]: a for a in arms}
    charged = spec["budget"] + math.ceil(spent)
    rows, total = {}, 0.0
    best: ArmRun | None = None
    for label, name, budget in (("selected", selected, spec["budget"]),
                                ("identity", "identity", spec["budget"]),
                                ("identity_charged", "identity", charged)):
        runs = [ArmRun(spec, by_name[name], s) for s in spec["confirm_seeds"]]
        rows[label] = [r.advance_to(budget) for r in runs]
        total += sum(r.evaluations for r in runs)
        for r in runs:
            if best is None or r.value < best.value:
                best = r
    test = {k: sign_test(rows["selected"], rows[k], spec["tolerance"])
            for k in ("identity", "identity_charged")}
    return {"values": {k: [finite(v) for v in vs] for k, vs in rows.items()},
            "charged_budget": charged, "same_budget": test["identity"],
            "including_selection_cost": test["identity_charged"],
            "evaluations": total, "best": best}


def normalize_spec(raw: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("spec must be a JSON object")
    known = {"objective_name", "expression", "dimension", "bounds", "direction", "budget",
             "population_size", "mutation", "crossover_probability", "seed",
             "race_runs", "confirm_runs", "tolerance", "method"}
    if set(raw) - known:
        raise ValueError("unknown fields: " + ", ".join(sorted(set(raw) - known)))

    def integer(name, default, lo, hi):
        value = raw.get(name, default)
        if type(value) is not int or not lo <= value <= hi:
            raise ValueError(f"{name} must be an integer from {lo} to {hi}")
        return value

    def number(name, default, lo, hi):
        value = raw.get(name, default)
        if type(value) not in (int, float) or not math.isfinite(value) or not lo <= value <= hi:
            raise ValueError(f"{name} must be a number from {lo} to {hi}")
        return float(value)

    n = integer("dimension", None, 1, 100)
    ufd_search.validate_expression(raw.get("expression"), n, limit=NODES)
    bounds = raw.get("bounds")
    if (not isinstance(bounds, list) or len(bounds) != n or any(
            not isinstance(b, list) or len(b) != 2
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in b)
            or not b[0] < b[1] or not math.isfinite(float(b[1]) - float(b[0])) for b in bounds)):
        raise ValueError("bounds must be one finite [lower, upper] pair per dimension")
    if raw.get("direction", "minimize") not in ("minimize", "maximize"):
        raise ValueError("direction must be minimize or maximize")
    if raw.get("method", METHODS[0]) not in METHODS:
        raise ValueError("method must be one of: " + ", ".join(METHODS))
    name = raw.get("objective_name", "custom expression")
    if not isinstance(name, str) or not 0 < len(name) <= 100:
        raise ValueError("objective_name must have 1 to 100 characters")
    seed = integer("seed", 0, 0, 2**31 - 1)
    race_runs = integer("race_runs", 5, 5, 50)
    confirm_runs = integer("confirm_runs", 10, 5, 50)
    population = integer("population_size", 16, 4, 500)
    budget = integer("budget", 512, 8 * population, 100_000)
    if number("mutation", 0.5, 0.0, 2.0) == 0:
        raise ValueError("mutation must be positive")
    # Spaced so that per-block offsets cannot collide between runs.
    seeds = [seed + 1_000_003 * i for i in range(race_runs + confirm_runs)]
    return {"objective_name": name, "expression": raw["expression"], "dimension": n,
            "bounds": [[float(a), float(b)] for a, b in bounds],
            "direction": raw.get("direction", "minimize"), "budget": budget,
            "population_size": population, "mutation": number("mutation", 0.5, 0.0, 2.0),
            "crossover_probability": number("crossover_probability", 0.9, 0.0, 1.0),
            "method": raw.get("method", METHODS[0]),
            "tolerance": number("tolerance", 1e-9, 0.0, 1e-2), "seed": seed,
            "race_seeds": seeds[:race_runs], "confirm_seeds": seeds[race_runs:],
            "race_runs": race_runs, "confirm_runs": confirm_runs}


def discover(raw: dict[str, Any]) -> dict[str, Any]:
    spec = normalize_spec(raw)
    arms = propose(spec)
    race_cap = len(arms) * spec["race_runs"] * spec["budget"]
    if race_cap + spec["confirm_runs"] * (3 * spec["budget"] + race_cap) > MAX_WORK:
        raise ValueError("budget, runs and applicable forms could exceed the work cap")
    raced = race(spec, arms) if len(arms) > 1 else {
        "rungs": [], "abandoned": [], "survivors": ["identity"], "selected": "identity", "evaluations": 0}
    selected = raced["selected"]
    result: dict[str, Any] = {"status": "keep_original", "recommended": "identity",
                              "worth_selection_cost": False}
    confirmation = None
    if selected != "identity":
        confirmation = confirm(spec, arms, selected, raced["evaluations"])
        best = confirmation.pop("best")
        result.update(status="advantage_not_confirmed")
        if confirmation["same_budget"]["better"]:
            result.update(status="advantage_confirmed", recommended=selected,
                          worth_selection_cost=confirmation["including_selection_cost"]["better"])
    else:
        best = min((ArmRun(spec, arms[0], s) for s in spec["confirm_seeds"][:1]),
                   key=lambda r: r.advance_to(spec["budget"]))
    sign = 1.0 if spec["direction"] == "minimize" else -1.0
    result.update(best_value=None if best.vector is None else sign * best.value,
                  best_vector=best.vector,
                  selection_evaluations=raced["evaluations"])
    artifact = {
        "schema": SCHEMA, "engine_sha256": engine_sha256(),
        "search_sha256": ufd_search.engine_sha256(),
        "hybrid_sha256": hashlib.sha256(Path(ufd_hybrid.__file__).read_bytes()).hexdigest(), "spec": spec,
        "forms": [{k: a[k] for k in ("name", "warp", "warped", "fixed", "complexity")}
                  | {"blocks": [{"search": b["search"], "solved": b["groups"]} for b in a["blocks"]]}
                  for a in arms],
        "race": raced, "confirmation": confirmation, "result": result,
        "scope": ("Structure is derived from the expression. The advantage is a finite measurement for this "
                  "objective, box, budget and search method, not a proof of global optimality."),
    }
    artifact["artifact_sha256"] = digest(artifact)
    return artifact


def solve(raw: dict[str, Any]) -> dict[str, Any]:
    """Apply split and project directly, without a race, and search the rest with exact derivatives."""
    if not isinstance(raw, dict) or {"race_runs", "confirm_runs"} & set(raw):
        raise ValueError("solve does not race, so race_runs and confirm_runs do not apply")
    spec = normalize_spec(dict({"method": "exact"}, **raw))
    arm = build_arm(spec, True, True, "none")
    run = ArmRun(spec, arm, spec["seed"])
    run.advance_to(spec["budget"])
    sign = 1.0 if spec["direction"] == "minimize" else -1.0
    return {"form": arm["name"], "blocks": [{"search": b["search"], "solved": b["groups"]} for b in arm["blocks"]],
            "best_value": None if run.vector is None else sign * run.value, "best_vector": run.vector,
            "evaluations": run.evaluations, "method": spec["method"], "seed": spec["seed"],
            "scope": "best point found by a finite search; no global-optimum claim"}


def verify(artifact: dict[str, Any]) -> list[str]:
    if not isinstance(artifact, dict) or artifact.get("schema") != SCHEMA:
        return ["unsupported artifact schema"]
    errors = []
    if artifact.get("artifact_sha256") != digest({k: v for k, v in artifact.items() if k != "artifact_sha256"}):
        errors.append("artifact hash mismatch")
    if artifact.get("engine_sha256") != engine_sha256() or artifact.get("search_sha256") != ufd_search.engine_sha256():
        errors.append("engine differs; replay with the revision that created the artifact")
    try:
        derived = ("race_seeds", "confirm_seeds")
        replay = discover({k: v for k, v in artifact["spec"].items() if k not in derived})
        if ufd_search.canonical_json(replay) != ufd_search.canonical_json(artifact):
            errors.append("deterministic replay differs")
    except (KeyError, TypeError, ValueError, ArithmeticError, AttributeError) as exc:
        errors.append("replay failed: " + str(exc))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("spec")
    run.add_argument("--out", required=True)
    direct = sub.add_parser("solve", help="apply the exact reformulations and search once")
    direct.add_argument("spec")
    direct.add_argument("--out")
    sub.add_parser("verify").add_argument("artifact")
    args = parser.parse_args()
    try:
        if args.command == "solve":
            text = json.dumps(solve(ufd_search.load_json(args.spec)), indent=2, allow_nan=False) + "\n"
            if args.out:
                with Path(args.out).open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(text)
            else:
                print(text, end="")
            return 0
        if args.command == "run":
            artifact = discover(ufd_search.load_json(args.spec))
            with Path(args.out).open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(artifact, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
            print(json.dumps(artifact["result"], ensure_ascii=False, sort_keys=True))
            return 0
        errors = verify(ufd_search.load_json(args.artifact))
        print("VERIFIED" if not errors else "NOT VERIFIED")
        for error in errors:
            print("- " + error)
        return 1 if errors else 0
    except (OSError, ValueError, TypeError, ArithmeticError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
