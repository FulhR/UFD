#!/usr/bin/env python3
"""Fill a vehicle with boxes, and explain the plan.

Evolution works at two levels, both on the core of ufd_evolve.py:
  * RuleProblem breeds the formula that decides which block of equal boxes goes next. It learns on some
    loads and is judged on others.
  * PlanProblem starts from the plan of a rule and breeds exceptions to it ("at step 7 take the 2nd choice").
    The final plan is the rule plus a short list of exceptions, each with a measured benefit.

A plan is checked by `check_plan`, which shares no code with the loader: exact integers, no overlap, inside
the vehicle, allowed orientations, quantities, payload and, unless disabled, every base completely supported.
Free spaces follow the maximal-space representation of Parreno, Alvarez-Valdes, Tamarit and Oliveira (2008).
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
    from .ufd_evolve import evolve, explain
except ImportError:
    from ufd_evolve import evolve, explain

SCHEMA = "ufd.loading.v1"
FEATURES = {
    "fill": "block volume / free-space volume",
    "size": "block volume / vehicle volume",
    "reach": "volume that remaining boxes could still complete along the three axes / free-space volume",
    "unit": "volume of one box / largest box",
    "share": "boxes used / boxes of that type still waiting",
    "tight": "largest fraction of a free-space side that the block covers",
    "base": "block base / free-space base",
}
OPERATORS = {"add": "({} + {})", "sub": "({} - {})", "mul": "{}*{}", "max": "max({}, {})", "min": "min({}, {})"}
CONSTANTS = (0.1, 0.25, 0.5, 2.0, 4.0, 8.0)
HAND_RULE = ("mul", "reach", ("mul", "size", "reach"))
# Bred by `python -m benchmarks.loading breed` on generated loads; none of them saw a public benchmark load.
BRED_RULES = (
    ("sub", ("mul", ("mul", "fill", ("mul", "tight", ("mul", "unit", "reach"))), "reach"), ("mul", "base", "size")),
    ("mul", ("mul", ("max", ("min", ("sub", "tight", ("mul", "base", "share")), "unit"), 0.1), "size"),
     ("mul", "reach", "tight")),
    ("mul", "tight", ("mul", ("mul", ("add", "fill", "unit"), 8.0), "reach")),
)
NODE_COST = 2e-4  # fill that one more symbol in a rule must earn


# ---------------------------------------------------------------- rules

def rule_text(node: Any) -> str:
    if isinstance(node, tuple):
        return OPERATORS[node[0]].format(rule_text(node[1]), rule_text(node[2]))
    return node if isinstance(node, str) else format(node, "g")


def rule_size(node: Any) -> int:
    return 1 + rule_size(node[1]) + rule_size(node[2]) if isinstance(node, tuple) else 1


def parse_rule(value: Any, depth: int = 0) -> Any:
    """Validate a rule read from JSON. Only the names above can appear, so compiling it is safe."""
    if depth > 12:
        raise ValueError("the rule is too deep")
    if isinstance(value, (list, tuple)):
        if len(value) != 3 or value[0] not in OPERATORS:
            raise ValueError("unknown operator in the rule")
        return (value[0], parse_rule(value[1], depth + 1), parse_rule(value[2], depth + 1))
    if isinstance(value, str):
        if value not in FEATURES:
            raise ValueError("unknown feature in the rule")
        return value
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("a rule holds operators, features and finite numbers")
    return float(value)


def compile_rule(node: Any) -> Any:
    return eval(f"lambda {', '.join(FEATURES)}: {rule_text(parse_rule(node))}",  # noqa: S307 - names validated above
                {"__builtins__": {}, "max": max, "min": min})


# ---------------------------------------------------------------- loader

class Load:
    """One vehicle and its boxes. boxes: (length, width, height, quantity, allowed vertical sides, weight)."""

    def __init__(self, vehicle: tuple[int, int, int], boxes: list[tuple], support: bool = True,
                 payload: float | None = None, name: str = "load"):
        whole = lambda v: isinstance(v, int) and not isinstance(v, bool) and v > 0
        if len(vehicle) != 3 or not all(map(whole, vehicle)) or max(vehicle) > 100_000 or not boxes or len(boxes) > 500:
            raise ValueError("the vehicle needs three whole positive sides and at least one box type")
        if payload is not None and (isinstance(payload, bool) or not isinstance(payload, (int, float)) or not payload >= 0):
            raise ValueError("payload must be a number that is not negative")
        self.vehicle, self.support, self.payload, self.name = tuple(vehicle), support, payload, name
        self.boxes = []
        for box in boxes:
            l, w, h, count, upright = box[:5]
            weight = float(box[5]) if len(box) > 5 else 0.0
            if not all(map(whole, (l, w, h, count))) or len(upright) != 3 or not any(upright) or not 0 <= weight < math.inf:
                raise ValueError("boxes need whole positive sides and quantity, an allowed upright side and a finite weight")
            self.boxes.append((l, w, h, count, tuple(map(bool, upright)), weight))
        self.volume = math.prod(self.vehicle)
        self.orientations = [self._turns(b) for b in self.boxes]
        self.largest = max(b[0] * b[1] * b[2] for b in self.boxes)
        total = sum(b[0] * b[1] * b[2] * b[3] for b in self.boxes)
        self.bound = min(1.0, total / self.volume)
        self._reach: dict[Any, tuple[list[int], list[int], list[int]]] = {}

    @staticmethod
    def _turns(box: tuple) -> list[tuple[int, int, int]]:
        sides, turns = box[:3], set()
        for up in range(3):
            if box[4][up]:
                a, b = [sides[i] for i in range(3) if i != up]
                turns |= {(a, b, sides[up]), (b, a, sides[up])}
        return sorted(turns)

    def _reachable(self, left: list[int]) -> tuple[list[int], list[int], list[int]]:
        """For every distance, the longest row of waiting boxes that fits in it, per axis."""
        key = tuple(n > 0 for n in left)
        if key not in self._reach:
            tables = []
            for axis in range(3):
                limit = self.vehicle[axis]
                mask, bits = (1 << (limit + 1)) - 1, 1
                for side in {t[axis] for turns, alive in zip(self.orientations, key) if alive for t in turns}:
                    step = side
                    while step <= limit:
                        bits |= (bits << step) & mask
                        step *= 2
                table, last = [], 0
                for d in range(limit + 1):
                    if bits >> d & 1:
                        last = d
                    table.append(last)
                tables.append(table)
            if len(self._reach) > 4096:
                self._reach.clear()
            self._reach[key] = tuple(tables)
        return self._reach[key]

    def options(self, space: tuple, left: list[int], weight_left: float, rule: Any) -> list[tuple]:
        """Every maximal block of one box type in one orientation, scored by the rule."""
        sx, sy, sz = space[3] - space[0], space[4] - space[1], space[5] - space[2]
        rx, ry, rz = self._reachable(left)
        room, out = sx * sy * sz, []
        for t, count in enumerate(left):
            box = self.boxes[t]
            if box[5] > 0 and weight_left < math.inf:
                count = min(count, int(weight_left / box[5] + 1e-9))
            if count <= 0:
                continue
            unit = box[0] * box[1] * box[2]
            for l, w, h in self.orientations[t]:
                if l > sx or w > sy or h > sz:
                    continue
                for nx in range(1, min(count, sx // l) + 1):
                    bx = nx * l
                    px = (bx + rx[sx - bx]) / sx
                    for ny in range(1, min(count // nx, sy // w) + 1):
                        nz = min(count // (nx * ny), sz // h)
                        by, bz = ny * w, nz * h
                        block = bx * by * bz
                        reach = px * (by + ry[sy - by]) * (bz + rz[sz - bz]) / (sy * sz)
                        value = rule(block / room, block / self.volume, reach, unit / self.largest, nx * ny * nz / left[t],
                                     max(bx / sx, by / sy, bz / sz), bx * by / (sx * sy))
                        out.append((value, block, -t, (l, w, h), (nx, ny, nz)))
        return out

    def place(self, rule: Any, exceptions: dict[int, int] | None = None) -> dict[str, Any]:
        """Load block by block. At step k the choice of rank exceptions[k] replaces the favourite."""
        exceptions = exceptions or {}
        L, W, H = self.vehicle
        spaces = [(0, 0, 0, L, W, H)]
        left = [b[3] for b in self.boxes]
        weight_left = math.inf if self.payload is None else self.payload
        steps, used = [], 0
        while spaces:
            # The free space with a corner nearest to a corner of the vehicle, along the floor plan and upwards.
            space = min(spaces, key=lambda s: (s[2], min(s[0], L - s[3]) + min(s[1], W - s[4]), s) if self.support
                        else (sorted((min(s[0], L - s[3]), min(s[1], W - s[4]), min(s[2], H - s[5]))), s))
            options = self.options(space, left, weight_left, rule)
            if not options:
                spaces.remove(space)
                continue
            rank = exceptions.get(len(steps), 0)
            if rank:
                options.sort(reverse=True)
                choice = options[min(rank, len(options) - 1)]
            else:
                choice = max(options)
            _, volume, t, (l, w, h), (nx, ny, nz) = choice
            t, bx, by, bz = -t, nx * l, ny * w, nz * h
            x = space[0] if space[0] <= L - space[3] else space[3] - bx
            y = space[1] if space[1] <= W - space[4] else space[4] - by
            z = space[2] if self.support or space[2] <= H - space[5] else space[5] - bz
            left[t] -= nx * ny * nz
            weight_left -= nx * ny * nz * self.boxes[t][5]
            used += volume
            steps.append({"type": t, "at": (x, y, z), "box": (l, w, h), "count": (nx, ny, nz), "options": len(options)})
            spaces = self._cut(spaces, (x, y, z, x + bx, y + by, z + bz), left)
        return {"steps": steps, "fill": used / self.volume, "left": left}

    def _cut(self, spaces: list[tuple], block: tuple, left: list[int]) -> list[tuple]:
        a, b, c, d, e, f = block
        fresh, kept = [], []
        for s in spaces:
            x, y, z, X, Y, Z = s
            if a >= X or d <= x or b >= Y or e <= y or c >= Z or f <= z:
                kept.append(s)
                continue
            if a > x:
                fresh.append((x, y, z, a, Y, Z))
            if d < X:
                fresh.append((d, y, z, X, Y, Z))
            if b > y:
                fresh.append((x, y, z, X, b, Z))
            if e < Y:
                fresh.append((x, e, z, X, Y, Z))
            if c > z:
                fresh.append((x, y, z, X, Y, c))
            if f < Z:
                fresh.append((max(x, a), max(y, b), f, min(X, d), min(Y, e), Z) if self.support else (x, y, f, X, Y, Z))
        turns = [t for ts, n in zip(self.orientations, left) if n for t in ts]
        if not turns:
            return []
        shortest = [min(t[k] for t in turns) for k in range(3)]
        fresh = sorted({s for s in fresh if s[3] - s[0] >= shortest[0] and s[4] - s[1] >= shortest[1]
                        and s[5] - s[2] >= shortest[2]})
        # With support a space keeps its own floor height: a lower space does not make a higher one redundant,
        # because boxes in the lower one would have to start from its own floor.
        inside = lambda s, o: (o[0] <= s[0] and o[1] <= s[1] and o[2] <= s[2] and o[3] >= s[3] and o[4] >= s[4]
                               and o[5] >= s[5] and (o[2] == s[2] or not self.support))
        everything = kept + fresh
        return kept + [s for s in fresh if not any(o != s and inside(s, o) for o in everything)]


def check_plan(load: Load, steps: list[dict[str, Any]]) -> list[str]:
    """Independent check on single boxes, in whole numbers. Returns the list of violations."""
    issues, placed, counts = [], [], [0] * len(load.boxes)
    for number, step in enumerate(steps):
        t = step["type"]
        l, w, h = step["box"]
        if not 0 <= t < len(load.boxes) or not all(type(v) is int for v in (*step["at"], *step["box"], *step["count"])):
            return [f"step {number}: malformed"]
        box = load.boxes[t]
        if sorted((l, w, h)) != sorted(box[:3]) or not any(box[k] == h and box[4][k] for k in range(3)):
            issues.append(f"step {number}: orientation not allowed")
        for i in range(step["count"][0]):
            for j in range(step["count"][1]):
                for k in range(step["count"][2]):
                    x, y, z = step["at"][0] + i * l, step["at"][1] + j * w, step["at"][2] + k * h
                    placed.append((x, y, z, x + l, y + w, z + h))
                    counts[t] += 1
    for t, count in enumerate(counts):
        if count > load.boxes[t][3]:
            issues.append(f"type {t}: more boxes than available")
    if load.payload is not None and sum(c * b[5] for c, b in zip(counts, load.boxes)) > load.payload * (1 + 1e-9):
        issues.append("payload exceeded")
    overlap = lambda a0, a1, b0, b1: max(0, min(a1, b1) - max(a0, b0))
    for i, p in enumerate(placed):
        if min(p[:3]) < 0 or any(p[3 + k] > load.vehicle[k] for k in range(3)):
            issues.append(f"box {i}: outside the vehicle")
        resting = (p[3] - p[0]) * (p[4] - p[1]) if p[2] == 0 else 0
        for j, q in enumerate(placed):
            if i == j:
                continue
            area = overlap(p[0], p[3], q[0], q[3]) * overlap(p[1], p[4], q[1], q[4])
            if area and j > i and overlap(p[2], p[5], q[2], q[5]):
                issues.append(f"boxes {i} and {j} overlap")
            if q[5] == p[2]:
                resting += area
        if load.support and resting != (p[3] - p[0]) * (p[4] - p[1]):
            issues.append(f"box {i}: base not completely supported")
    return issues


# ---------------------------------------------------------------- what evolves

class RuleProblem:
    """Genome: a formula over FEATURES. Score: minus the mean fill of the training loads, plus a price per symbol."""

    def __init__(self, loads: list[Load], max_size: int = 15):
        self.loads, self.max_size = loads, max_size

    def score(self, genome: Any) -> float:
        rule = compile_rule(genome)
        return NODE_COST * rule_size(genome) - sum(load.place(rule)["fill"] for load in self.loads) / len(self.loads)

    def founders(self) -> list[tuple[Any, str]]:
        return [(name, f"founder: prefer the largest {name}") for name in FEATURES] + [
            (HAND_RULE, "founder: large blocks that leave completable gaps")]

    def founder(self, rng: random.Random, depth: int = 0) -> Any:
        if depth >= 3 or (depth and rng.random() < 0.4):
            return rng.choice(CONSTANTS) if rng.random() < 0.15 else rng.choice(tuple(FEATURES))
        return (rng.choice(("mul", "mul", "mul", "add", "sub", "max", "min")), self.founder(rng, depth + 1),
                self.founder(rng, depth + 1))

    def _paths(self, node: Any, path: tuple = ()) -> list[tuple]:
        if not isinstance(node, tuple):
            return [path]
        return [path] + self._paths(node[1], path + (1,)) + self._paths(node[2], path + (2,))

    def _get(self, node: Any, path: tuple) -> Any:
        for k in path:
            node = node[k]
        return node

    def _set(self, node: Any, path: tuple, value: Any) -> Any:
        if not path:
            return value
        parts = list(node)
        parts[path[0]] = self._set(node[path[0]], path[1:], value)
        return tuple(parts)

    def _within(self, new: Any, old: Any) -> Any:
        return new if rule_size(new) <= self.max_size else old

    def mutate(self, rng: random.Random, genome: Any) -> tuple[Any, str]:
        path = rng.choice(self._paths(genome))
        old, move = self._get(genome, path), rng.random()
        if move < 0.35:
            other = self.founder(rng, 3)
            new = (rng.choice(("mul", "mul", "add", "sub", "max", "min")), old, other)
        elif move < 0.55 and isinstance(old, tuple):
            new = old[rng.choice((1, 2))]
        else:
            new = self.founder(rng, 2)
        return self._within(self._set(genome, path, new), genome), f"change {rule_text(old)} into {rule_text(new)}"

    def crossover(self, rng: random.Random, a: Any, b: Any) -> tuple[Any, str]:
        old, new = rng.choice(self._paths(a)), self._get(b, rng.choice(self._paths(b)))
        return self._within(self._set(a, old, new), a), f"take {rule_text(new)} from the other parent"

    def ablate(self, genome: Any) -> list[tuple[str, Any]]:
        out = []
        for path in self._paths(genome):
            node = self._get(genome, path)
            if isinstance(node, tuple):
                out += [(rule_text(node[3 - k]), self._set(genome, path, node[k])) for k in (1, 2)]
        return out

    describe = staticmethod(rule_text)
    encode = staticmethod(lambda genome: json.loads(json.dumps(genome)))


class PlanProblem:
    """Genome: exceptions to a rule, ((step, rank), ...). Score: minus the fill, with a tiny price per exception."""

    branches = 6  # choices tried at every step of the beam search

    def __init__(self, load: Load, rules: list[Any], max_rank: int = 12, systematic: float = 0.6,
                 sweep: int = 0):
        self.load, self.rules, self.max_rank = load, [parse_rule(r) for r in rules], max_rank
        self.systematic, self.sweep = systematic, sweep
        self._scores: dict[Any, float] = {}
        self._compiled = [compile_rule(r) for r in self.rules]
        self._length: dict[Any, int] = {}
        self._visited: dict[Any, int] = {}

    def score(self, genome: Any) -> float:
        rule, exceptions = genome
        plan = self.load.place(self._compiled[rule], dict(exceptions))
        self._length[genome] = len(plan["steps"])
        self._scores[genome] = 1e-6 * len(exceptions) - plan["fill"]
        return self._scores[genome]

    def founders(self) -> Any:
        """The rules, then a beam search: complete every branch with its rule and keep the best few at each step."""
        starts = [(i, ()) for i in range(len(self.rules))]
        for start in starts:
            yield start, f"founder: follow the rule {rule_text(self.rules[start[0]])}"
        width = 1
        while len(self._scores) < self.sweep:
            before, beam, step = len(self._scores), starts, 0
            while beam:
                children = {}
                for parent in beam:
                    if step >= self._length[parent]:
                        continue
                    for rank in range(self.branches):
                        child = self._make(parent[0], dict(parent[1]) | {step: rank})
                        if child not in self._scores:
                            if len(self._scores) >= self.sweep:
                                return
                            yield child, f"at step {step + 1} take choice {rank + 1} of the rule", parent
                        children[child] = self._scores[child]
                beam = sorted(children, key=lambda g: (children[g], g))[:width]
                step += 1
            if len(self._scores) == before and width > 4096:
                return
            width *= 2

    def founder(self, rng: random.Random) -> Any:
        rule = rng.randrange(len(self.rules))
        return (rule, ((rng.randrange(4), rng.randint(1, self.max_rank)),))

    @staticmethod
    def _make(rule: int, exceptions: dict[int, int]) -> Any:
        return (rule, tuple(sorted((k, v) for k, v in exceptions.items() if v)))

    def mutate(self, rng: random.Random, genome: Any) -> tuple[Any, str]:
        rule, exceptions = genome[0], dict(genome[1])
        if exceptions and rng.random() < 0.25:
            step = rng.choice(sorted(exceptions))
            del exceptions[step]
            return self._make(rule, exceptions), f"follow the rule again at step {step + 1}"
        length = max(1, self._length.get(genome, 8))
        turn = self._visited.get(genome, 0)
        if turn < 3 * length and rng.random() < self.systematic:
            # Second to fourth choices at every step, in order: a complete look at the nearest neighbours.
            self._visited[genome] = turn + 1
            step, rank = turn // 3, turn % 3 + 1
            exceptions[step] = rank
            return self._make(rule, exceptions), f"at step {step + 1} take choice {rank + 1} of the rule"
        step = rng.randrange(length)
        rank = min(self.max_rank, 1 + int(rng.expovariate(0.4)))
        exceptions[step] = rank
        return self._make(rule, exceptions), f"at step {step + 1} take choice {rank + 1} of the rule"

    def crossover(self, rng: random.Random, a: Any, b: Any) -> tuple[Any, str]:
        cut = rng.randrange(1, max(2, self._length.get(a, 8)))
        exceptions = {k: v for k, v in a[1] if k < cut} | {k: v for k, v in b[1] if k >= cut}
        return self._make(a[0], exceptions), f"first {cut} steps from one parent, the rest from the other"

    def ablate(self, genome: Any) -> list[tuple[str, Any]]:
        return [(f"choice {rank + 1} at step {step + 1}", self._make(genome[0], {k: v for k, v in genome[1] if k != step}))
                for step, rank in genome[1]]

    def describe(self, genome: Any) -> str:
        notes = ", ".join(f"step {k + 1}: choice {v + 1}" for k, v in genome[1])
        return rule_text(self.rules[genome[0]]) + (f" except {notes}" if notes else "")

    @staticmethod
    def encode(genome: Any) -> Any:
        return {"rule": genome[0], "exceptions": [list(e) for e in genome[1]]}


# ---------------------------------------------------------------- command line

def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def load_of(spec: dict[str, Any]) -> Load:
    boxes = [(*b["size"], b["quantity"], b.get("upright", [True] * 3), b.get("weight", 0.0)) for b in spec["boxes"]]
    return Load(tuple(spec["vehicle"]), boxes, spec.get("support", True), spec.get("payload"), spec.get("name", "load"))


def run_loading(spec: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(spec, dict) or not isinstance(spec.get("boxes"), list) or not all(isinstance(b, dict) for b in spec["boxes"]):
        raise ValueError("the specification needs a vehicle and a list of boxes")
    unknown = set(spec) - {"name", "vehicle", "boxes", "support", "payload", "rules", "budget", "seed"}
    if unknown:
        raise ValueError("unknown fields: " + ", ".join(sorted(unknown)))
    budget, seed = spec.get("budget", 300), spec.get("seed", 0)
    if any(isinstance(v, bool) or not isinstance(v, int) for v in (budget, seed)) or not 1 <= budget <= 100_000:
        raise ValueError("budget must be a whole number from 1 to 100000 and seed a whole number")
    load = load_of(spec)
    problem = PlanProblem(load, spec.get("rules", BRED_RULES), sweep=2 * budget // 3)
    run = evolve(problem, budget, seed, 16, injection=0.05, crossover=0.25, target=1e-6 - load.bound)
    rule, exceptions = run["records"][run["best"]]["genome"]
    plan = load.place(problem._compiled[rule], dict(exceptions))
    issues = check_plan(load, plan["steps"])
    if issues:
        raise RuntimeError("the loader produced an invalid plan: " + issues[0])
    steps = json.loads(json.dumps(plan["steps"]))
    artifact = {"schema": SCHEMA, "spec": spec, "fill": plan["fill"], "fill_bound": load.bound, "left": plan["left"],
                "proved_optimal": sum(plan["left"]) == 0 or plan["fill"] == 1.0, "plan": steps,
                "evaluations": run["evaluations"], "explanation": explain(problem, run),
                "limits": "The bound is total volume only. Axle loads, crushing strength and unloading order are not modelled."}
    artifact["sha256"] = _digest(artifact)
    return artifact


def verify_loading(artifact: dict[str, Any], replay: bool = True) -> list[str]:
    try:
        body = {k: v for k, v in artifact.items() if k != "sha256"}
        issues = [] if _digest(body) == artifact["sha256"] else ["the content does not match its digest"]
        load = load_of(artifact["spec"])
        issues += check_plan(load, artifact["plan"])
        used = sum(math.prod(s["box"]) * math.prod(s["count"]) for s in artifact["plan"])
        if used / load.volume != artifact["fill"]:
            issues.append("the reported fill is not the fill of the plan")
        if replay and not issues and run_loading(artifact["spec"])["sha256"] != artifact["sha256"]:
            issues.append("repeating the search gives a different result")
        return issues
    except (KeyError, TypeError, ValueError, IndexError) as error:
        return [f"malformed artifact: {error}"]


def story(artifact: dict[str, Any]) -> str:
    names = [b.get("name", f"box {i + 1}") for i, b in enumerate(artifact["spec"]["boxes"])]
    lines = [f"Fill: {100 * artifact['fill']:.2f}% of the vehicle (volume bound {100 * artifact['fill_bound']:.2f}%)",
             "Proved optimal." if artifact["proved_optimal"] else "Not proved optimal.", "", "Loading order:"]
    for k, s in enumerate(artifact["plan"], 1):
        lines.append(f"  {k}. {names[s['type']]}: {'x'.join(map(str, s['count']))} boxes of {'x'.join(map(str, s['box']))}"
                     f" at {tuple(s['at'])}")
    lines += ["", "How the plan was reached:"]
    for step in artifact["explanation"]["genealogy"]:
        gain = "" if step["gain"] is None else f"  [{100 * step['gain']:+.2f} points]"
        lines.append(f"  #{step['id']} {step['edit']}{gain}")
    lines += ["", "What each exception to the rule is worth:"]
    lines += [f"  {a['without']}: {100 * a['loss']:.2f} points" for a in artifact["explanation"]["anatomy"]] or ["  no exceptions"]
    return "\n".join(lines + ["", artifact["limits"]])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("spec")
    run.add_argument("--out")
    for name in ("verify", "explain"):
        commands.add_parser(name).add_argument("artifact")
    args = parser.parse_args(argv)
    try:
        value = json.loads(Path(args.spec if args.command == "run" else args.artifact).read_text(encoding="utf-8"))
        if args.command == "run":
            value = run_loading(value)
            if args.out:
                with open(args.out, "x", encoding="utf-8") as handle:
                    json.dump(value, handle, indent=1, allow_nan=False)
                    handle.write("\n")
        if args.command != "verify":
            print(story(value))
            return 0
        issues = verify_loading(value)
        print("\n".join(issues) if issues else "VERIFIED: plan checked box by box and search repeated")
        return 1 if issues else 0
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
