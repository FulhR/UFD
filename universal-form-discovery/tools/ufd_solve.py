#!/usr/bin/env python3
"""Decide bounded problems with exact proofs, a search and remembered results.

Give variables with finite boxes, rational constraints and an optional objective.
The engine recalls earlier work, checks the affine part for a contradiction and
divides one budget between looking for a point and proving where none can exist.

Every decision rests on a certificate that verify() checks without searching:
an exact rational point, a short segment on which an equality must change sign,
multipliers of an impossible affine subsystem, or a tree of boxes that covers
the domain. Anything else is reported as undecided.
"""
from __future__ import annotations

import argparse
import ast
import heapq
import json
import math
import os
import re
import sys
from fractions import Fraction as Q
from pathlib import Path
from typing import Any

try:
    from . import ufd_certificate, ufd_linear, ufd_memory, ufd_reformulate, ufd_search
    from .ufd_models import _number
    from .ufd_orchestrator import canonical, sha256
except ImportError:
    import ufd_certificate, ufd_linear, ufd_memory, ufd_reformulate, ufd_search
    from ufd_models import _number
    from ufd_orchestrator import canonical, sha256

SCHEMA = "ufd.solve.v1"
OUTCOME = {"feasible": "supported", "optimal": "supported",
           "infeasible": "refuted", "undecided": "inconclusive"}
MAX_BUDGET = 1_000_000
_CHUNK = 64
_BITS = 192
_OPS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}
_DECIMAL = re.compile(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,2})?")
_NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9]{0,63}")


# Expressions: ("const", Q), ("var", i), ("neg"|"abs", a), ("pow", a, n), (op, a, b)

def parse(text: str, names: list[str]) -> tuple:
    """Parse + - * / ** and abs. Decimals keep their exact written value."""
    if not isinstance(text, str) or not 1 <= len(text) <= 4096 or not text.isascii():
        raise ValueError("expected an ASCII expression of at most 4096 characters")
    source = " ".join(text.split())
    try:
        tree = ast.parse(source, mode="eval").body
    except (SyntaxError, RecursionError, MemoryError) as exc:
        raise ValueError("cannot parse expression: " + text[:80]) from exc
    count = 0

    def visit(node, depth):
        nonlocal count
        count += 1
        if count > 512 or depth > 40:
            raise ValueError("expression exceeds 512 nodes or depth 40")
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            token = ast.get_source_segment(source, node)
            if not _DECIMAL.fullmatch(token) or len(token) > 60:
                raise ValueError("write constants as short decimals")
            return ("const", Q(token))
        if isinstance(node, ast.Name) and node.id in names:
            return ("var", names.index(node.id))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            inner = visit(node.operand, depth + 1)
            return ("neg", inner) if isinstance(node.op, ast.USub) else inner
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            if not isinstance(node.right, ast.Constant) or type(node.right.value) is not int \
                    or not 0 <= node.right.value <= 16:
                raise ValueError("exponents must be integers from 0 to 16")
            return ("pow", visit(node.left, depth + 1), node.right.value)
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return (_OPS[type(node.op)], visit(node.left, depth + 1), visit(node.right, depth + 1))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "abs" \
                and len(node.args) == 1 and not node.keywords:
            return ("abs", visit(node.args[0], depth + 1))
        raise ValueError("unsupported syntax or unknown variable in: " + text[:80])

    return visit(tree, 0)


def value(node: tuple, x: list):
    """Evaluate with the arithmetic of x: Fraction is exact, float only guides the search."""
    op = node[0]
    if op == "const":
        return node[1] if not x or type(x[0]) is Q else float(node[1])
    if op == "var":
        return x[node[1]]
    a = value(node[1], x)
    if op == "neg":
        return -a
    if op == "abs":
        return abs(a)
    if op == "pow":
        return a ** node[2]
    b = value(node[2], x)
    return a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a / b


def _outward(lo: Q, hi: Q) -> tuple[Q, Q]:
    """Shorten long endpoints. Rounding outward keeps the enclosure valid."""
    def cut(q, up):
        if q.denominator.bit_length() <= _BITS:
            return q
        shifted = q.numerator << _BITS
        return Q(-(-shifted // q.denominator) if up else shifted // q.denominator, 1 << _BITS)
    return cut(lo, False), cut(hi, True)


def enclose(node: tuple, box: list[tuple[Q, Q]]) -> tuple[Q, Q] | None:
    """Return exact bounds that contain every value on the box, or None if undefined."""
    op = node[0]
    if op == "const":
        return node[1], node[1]
    if op == "var":
        return box[node[1]]
    a = enclose(node[1], box)
    if a is None:
        return None
    lo, hi = a
    if op == "neg":
        return -hi, -lo
    if op == "abs" or (op == "pow" and node[2] and node[2] % 2 == 0):
        lo, hi = (lo, hi) if lo >= 0 else (-hi, -lo) if hi <= 0 else (Q(0), max(-lo, hi))
        return (lo, hi) if op == "abs" else _outward(lo ** node[2], hi ** node[2])
    if op == "pow":
        return _outward(lo ** node[2], hi ** node[2])
    b = enclose(node[2], box)
    if b is None:
        return None
    if op == "+":
        return _outward(lo + b[0], hi + b[1])
    if op == "-":
        return _outward(lo - b[1], hi - b[0])
    if op == "/":
        if b[0] <= 0 <= b[1]:
            return None
        b = (1 / b[1], 1 / b[0])
    if op == "*" and node[1] == node[2]:
        return enclose(("pow", node[1], 2), box)
    corners = [p * q for p in (lo, hi) for q in b]
    return _outward(min(corners), max(corners))


def slopes(node: tuple, box: list[tuple[Q, Q]]) -> list[tuple[Q, Q]] | None:
    """Enclose each partial derivative on the box, None if the expression is undefined."""
    op, n = node[0], len(box)
    if op in ("const", "var"):
        return [(Q(int(op == "var" and i == node[1])),) * 2 for i in range(n)]
    da = slopes(node[1], box)
    if da is None:
        return None

    def times(p, q):
        corners = [a * b for a in p for b in q]
        return _outward(min(corners), max(corners))

    if op == "neg":
        return [(-hi, -lo) for lo, hi in da]
    a = enclose(node[1], box)
    if op == "abs":
        # A Lipschitz bound is enough where abs has no derivative.
        factor = (Q(1), Q(1)) if a[0] >= 0 else (Q(-1), Q(-1)) if a[1] <= 0 else (Q(-1), Q(1))
        return [times(factor, d) for d in da]
    if op == "pow":
        k = node[2]
        factor = (Q(0), Q(0)) if k == 0 else times((Q(k), Q(k)), enclose(("pow", ("var", 0), k - 1), [a]))
        return [times(factor, d) for d in da]
    db = slopes(node[2], box)
    if db is None:
        return None
    if op == "+":
        return [_outward(p[0] + q[0], p[1] + q[1]) for p, q in zip(da, db)]
    if op == "-":
        return [_outward(p[0] - q[1], p[1] - q[0]) for p, q in zip(da, db)]
    b = enclose(node[2], box)
    if op == "*":
        pairs = [(times(b, p), times(a, q)) for p, q in zip(da, db)]
        return [_outward(p[0] + q[0], p[1] + q[1]) for p, q in pairs]
    if b[0] <= 0 <= b[1]:
        return None
    inverse = (1 / b[1], 1 / b[0])
    quotient = times(a, inverse)
    pairs = [(p, times(quotient, q)) for p, q in zip(da, db)]
    return [times(inverse, (p[0] - q[1], p[1] - q[0])) for p, q in pairs]


def expand(node: tuple, box: list[tuple[Q, Q]]) -> tuple[Q, list[tuple[Q, Q]]] | None:
    """Return the value at the center and enclosures of the slopes, None if undefined."""
    partial = slopes(node, box)
    if partial is None or enclose(node, box) is None:
        return None
    return value(node, [(lo + hi) / 2 for lo, hi in box]), partial


def _spread(partial, box) -> Q:
    """Largest change between the center and any point of the box."""
    return sum((max(abs(d[0]), abs(d[1])) * (hi - lo) / 2 for d, (lo, hi) in zip(partial, box)), Q(0))


def tight(node: tuple, box: list[tuple[Q, Q]]) -> tuple[Q, Q] | None:
    """Intersect the direct enclosure with the mean value form around the center."""
    direct, form = enclose(node, box), expand(node, box)
    if direct is None or form is None:
        return direct
    spread = _spread(form[1], box)
    low, high = _outward(form[0] - spread, form[0] + spread)
    return max(direct[0], low), min(direct[1], high)


def _combine(forms: list, weights: list[Q], box) -> Q:
    """Lower bound of a weighted sum of expansions. Slopes are added before taking sizes."""
    center = sum((w * form[0] for w, form in zip(weights, forms)), Q(0))
    partial = []
    for j in range(len(box)):
        ends = [sorted((w * form[1][j][0], w * form[1][j][1])) for w, form in zip(weights, forms)]
        partial.append((sum((e[0] for e in ends), Q(0)), sum((e[1] for e in ends), Q(0))))
    return _outward(center - _spread(partial, box), center)[0]


def _ascend(forms: list, free: list[bool], start: list[float], fixed: int, box) -> list[float]:
    """Raise the combined lower bound one weight at a time. Floats only suggest weights.

    In each weight the bound is concave and piecewise linear, so its best value
    is at a breakpoint: zero, or where one combined slope vanishes.
    """
    half = [float(hi - lo) / 2 for lo, hi in box]
    middle = [[float(d[0] + d[1]) / 2 * h for d, h in zip(form[1], half)] for form in forms]
    loss = [sum(float(d[1] - d[0]) / 2 * h for d, h in zip(form[1], half)) for form in forms]
    center, weights = [float(form[0]) for form in forms], list(start)
    total = [sum(w * row[j] for w, row in zip(weights, middle)) for j in range(len(box))]
    for _ in range(6):
        moved = False
        for k, row in enumerate(middle):
            if k == fixed:
                continue
            rest = [t - weights[k] * m for t, m in zip(total, row)]

            def gain(w):
                return w * center[k] - abs(w) * loss[k] - sum(abs(r + w * m) for r, m in zip(rest, row))

            points = [0.0] + [-r / m for r, m in zip(rest, row) if m and abs(r / m) < 1e9]
            best = max((w for w in points if w >= 0 or free[k]), key=gain)
            if gain(best) > gain(weights[k]) + 1e-12 * (1 + abs(gain(best))):
                weights[k], moved = best, True
                total = [r + best * m for r, m in zip(rest, row)]
        if not moved:
            break
    return weights


class Problem:
    """A validated specification compiled to residuals g(x) <= 0, < 0 or == 0."""

    def __init__(self, raw: Any):
        allowed = {"question", "domain", "variables", "constraints", "minimize", "maximize",
                   "tolerance", "budget", "seed"}
        if not isinstance(raw, dict) or raw.keys() - allowed:
            raise ValueError("problem must be an object with only: " + ", ".join(sorted(allowed)))
        for name, limit in (("question", 2000), ("domain", 120)):
            if not isinstance(raw.get(name), str) or not raw[name].strip() or len(raw[name]) > limit:
                raise ValueError(f"{name} must be text of at most {limit} characters")
        variables = raw.get("variables")
        if not isinstance(variables, dict) or not 1 <= len(variables) <= 10:
            raise ValueError("variables must map 1 to 10 names to [lower, upper]")
        # JSON objects have no order, so certificates follow the sorted names.
        self.names, self.box = sorted(variables), []
        for name in self.names:
            pair = variables[name]
            if not _NAME.fullmatch(name) or name == "abs" or not isinstance(pair, list) or len(pair) != 2:
                raise ValueError("invalid variable: " + name[:80])
            lo, hi = map(_number, pair)
            if lo > hi:
                raise ValueError("reversed bounds: " + name)
            self.box.append((lo, hi))
        constraints = raw.get("constraints", [])
        if not isinstance(constraints, list) or len(constraints) > 64:
            raise ValueError("constraints must be a list of at most 64 comparisons")
        self.constraints, self.residuals = constraints, []
        for text in constraints:
            parts = re.split(r"(<=|>=|==|<|>)", text) if isinstance(text, str) else []
            if len(parts) != 3:
                raise ValueError("each constraint needs exactly one of <=, >=, ==, < or >")
            left, right = parse(parts[0], self.names), parse(parts[2], self.names)
            if parts[1][0] == ">":
                left, right = right, left
            self.residuals.append((("-", left, right), {"<=": "<=", ">=": "<=", "==": "=="}.get(parts[1], "<")))
        if "minimize" in raw and "maximize" in raw:
            raise ValueError("choose minimize or maximize")
        self.sign = -1 if "maximize" in raw else 1
        self.goal_text = raw.get("maximize", raw.get("minimize"))
        self.objective = self.tolerance = None
        if self.goal_text is not None:
            goal = parse(self.goal_text, self.names)
            self.objective = goal if self.sign == 1 else ("neg", goal)
            self.tolerance = _number(raw.get("tolerance"))
            if self.tolerance <= 0:
                raise ValueError("an objective needs a positive tolerance")
        elif "tolerance" in raw or not constraints:
            raise ValueError("supply constraints, or an objective with a tolerance")
        self.budget, self.seed = raw.get("budget", 4096), raw.get("seed", 0)
        if type(self.budget) is not int or not 1 <= self.budget <= MAX_BUDGET:
            raise ValueError(f"budget must be an integer from 1 to {MAX_BUDGET}")
        if type(self.seed) is not int or not -(2**63) <= self.seed < 2**63:
            raise ValueError("seed must be a signed 64-bit integer")
        self.spec = {**raw, "budget": self.budget, "seed": self.seed}
        # The identity excludes wording and effort: neither changes what is true.
        self.identity = sha256({
            "variables": [[n, str(lo), str(hi)] for n, (lo, hi) in zip(self.names, self.box)],
            "constraints": constraints, "objective": self.goal_text, "sign": self.sign,
            "tolerance": None if self.tolerance is None else str(self.tolerance)})

    def holds(self, x: list[Q]) -> bool:
        """Exact membership. A point where an expression is undefined is not feasible."""
        if any(not lo <= v <= hi for v, (lo, hi) in zip(x, self.box)):
            return False
        try:
            for node, relation in self.residuals:
                g = value(node, x)
                if not (g == 0 if relation == "==" else g < 0 if relation == "<" else g <= 0):
                    return False
            if self.objective is not None:
                value(self.objective, x)
        except ZeroDivisionError:
            return False
        return True

    def crosses(self, p: list[Q], q: list[Q]) -> Q | None:
        """Prove that the segment p-q contains a solution of the only equality.

        Its residual changes sign and is continuous, because it is defined on the
        whole hull. Every other constraint holds on that hull. Return an upper
        bound of the objective there (0 without objective), or None if unproven.
        """
        if sum(relation == "==" for _, relation in self.residuals) != 1:
            return None
        hull = [(min(a, b), max(a, b)) for a, b in zip(p, q)]
        if any(lo < l or hi > h for (lo, hi), (l, h) in zip(hull, self.box)):
            return None
        for node, relation in self.residuals:
            g = tight(node, hull)
            if g is None:
                return None
            if relation == "==":
                if value(node, p) * value(node, q) > 0:
                    return None
            elif g[1] > 0 or (relation == "<" and g[1] == 0):
                return None
        if self.objective is None:
            return Q(0)
        bounds = tight(self.objective, hull)
        return None if bounds is None else bounds[1]

    def bridge(self, x: list[Q]) -> tuple[Q, list[list[Q]]] | None:
        """Look for a short crossing segment along one coordinate from x."""
        for exponent in (40, 20, 10):
            for i, (lo, hi) in enumerate(self.box):
                for step in ((hi - lo) / 2**exponent, (lo - hi) / 2**exponent):
                    y = x[:i] + [min(max(x[i] + step, lo), hi)] + x[i+1:]
                    upper = self.crosses(x, y)
                    if upper is not None:
                        return upper, [x, y]
        return None

    def exclude(self, box) -> bool:
        """True only if one constraint fails at every point of the box."""
        for node, relation in self.residuals:
            for bounds in (enclose, tight):
                g = bounds(node, box)
                if g is None:
                    break
                if g[0] > 0 or (relation == "<" and g[0] >= 0) or (relation == "==" and g[1] < 0):
                    return True
        # An undefined expression has no enclosure. A single point can be decided exactly.
        return all(lo == hi for lo, hi in box) and not self.holds([lo for lo, _ in box])

    def _forms(self, box):
        """Expansions of the constraints that are defined on the box, with their positions."""
        found = [(i, expand(node, box)) for i, (node, _) in enumerate(self.residuals)]
        return [(i, form) for i, form in found if form is not None]

    def weigh(self, box) -> tuple[bool, Q | None, dict[str, str] | None]:
        """Look for weights whose combination excludes the box or raises its bound.

        At a solution every weighted constraint is at most zero, so a positive
        combination excludes the box, and adding one to the objective keeps a lower bound.
        """
        plain = None if self.objective is None else self.lower(box)
        found = self._forms(box)
        if not found:
            return False, plain, None
        places, forms = [i for i, _ in found], [form for _, form in found]
        free = [self.residuals[i][1] == "==" for i in places]

        def exact(weights):
            return [Q(f"{w:.4g}") for w in weights]

        def named(weights):
            return {str(i): str(w) for i, w in zip(places, weights) if w}

        # Start from the constraints that are closest to failing on the whole box.
        margin = [abs(form[0]) - _spread(form[1], box) if eq else form[0] - _spread(form[1], box)
                  for form, eq in zip(forms, free)]
        for k in sorted(range(len(forms)), key=lambda i: -margin[i])[:3] if len(forms) > 1 else []:
            start = [0.0] * len(forms)
            start[k] = -1.0 if free[k] and forms[k][0] < 0 else 1.0
            weights = exact(_ascend(forms, free, start, k, box))
            if _combine(forms, weights, box) > 0:
                return True, None, named(weights)
        if self.objective is None or plain is None:
            return False, plain, None
        goal = expand(self.objective, box)
        if goal is None:
            return False, plain, None
        weights = exact(_ascend([goal] + forms, [False] + free, [1.0] + [0.0] * len(forms), 0, box))
        low = _combine([goal] + forms, weights, box)
        return (False, low, named(weights[1:])) if low > plain else (False, plain, None)

    def weighted(self, box, raw: Any) -> tuple[bool, Q | None]:
        """Recompute what the stored weights prove: exclusion, or an objective bound."""
        if not isinstance(raw, dict) or not raw:
            raise ValueError("weights must map constraint positions to numbers")
        weights, forms = [], []
        for place, token in raw.items():
            if not (isinstance(place, str) and place.isascii() and place.isdigit()
                    and int(place) < len(self.residuals) and str(int(place)) == place):
                raise ValueError("unknown constraint position")
            weight, (node, relation) = ufd_certificate._vector([token], 1)[0], self.residuals[int(place)]
            if weight < 0 and relation != "==":
                raise ValueError("an inequality needs a nonnegative weight")
            form = expand(node, box)
            if form is None:
                raise ValueError("weighted constraint may be undefined")
            weights.append(weight)
            forms.append(form)
        if _combine(forms, weights, box) > 0:
            return True, None
        goal = None if self.objective is None else expand(self.objective, box)
        return False, None if goal is None else _combine([goal] + forms, [Q(1)] + weights, box)

    def lower(self, box) -> Q | None:
        """Lower bound of the minimized objective on a box, None if unknown."""
        bounds = tight(self.objective, box)
        return None if bounds is None else bounds[0]

    def affine(self) -> tuple[list, list, list[str]]:
        """Return the affine constraints as rows. Dropping the others is a relaxation."""
        A, b, used = [], [], []
        for i, (lo, hi) in enumerate(self.box):
            axis = [Q(int(i == j)) for j in range(len(self.box))]
            A += [axis, [-v for v in axis]]
            b += [hi, -lo]
        for text in self.constraints:
            # A strict inequality implies its closed form, which is all a refutation needs.
            closed = re.sub(r"([<>])(?!=)", r"\1=", text)
            try:
                rows, right, _, _ = ufd_reformulate.build({"variables": self.names, "constraints": [closed]})
            except ValueError:
                continue
            if len(A) + len(rows) <= 128:
                A, b = A + rows, b + right
                used.append(text)
        return A, b, used


def _split(box, i):
    lo, hi = box[i]
    mid = (lo + hi) / 2
    return box[:i] + [(lo, mid)] + box[i+1:], box[:i] + [(mid, hi)] + box[i+1:]


def _leaves(problem: Problem, tree: list[int]):
    """Rebuild the boxes of a preorder tree. An entry is a split axis, or -1 for a leaf."""
    if not isinstance(tree, list) or not 1 <= len(tree) <= 4 * MAX_BUDGET + 1:
        raise ValueError("invalid proof tree size")
    stack = [list(problem.box)]
    for axis in tree:
        if type(axis) is not int or not -1 <= axis < len(problem.box) or not stack:
            raise ValueError("invalid proof tree")
        box = stack.pop()
        if axis == -1:
            yield box
        else:
            left, right = _split(box, axis)
            stack += [right, left]
    if stack:
        raise ValueError("proof tree does not cover the domain")


class _Proof:
    """Best-first subdivision whose leaves always cover the whole domain."""

    def __init__(self, problem: Problem, tree: list[int]):
        self.p, self.heap, self.children, self.boxes, self.weights = problem, [], {}, [], {}
        self.unknown, self.stuck = 0, False
        stack = [self._node(list(problem.box))]
        for axis in tree:
            node = stack.pop()
            if axis == -1:
                self._open(node)
            else:
                left, right = self._divide(node, axis)
                stack += [right, left]

    def _node(self, box):
        self.boxes.append(box)
        return len(self.boxes) - 1

    def _divide(self, node, axis):
        left, right = (self._node(b) for b in _split(self.boxes[node], axis))
        self.children[node] = (axis, left, right)
        self.boxes[node] = None
        return left, right

    def _open(self, node):
        box = self.boxes[node]
        if self.p.exclude(box):
            return
        excluded, low, weights = self.p.weigh(box)
        if weights:
            self.weights[node] = weights
        if excluded:
            return
        if self.p.objective is None:
            # Visit first the box where the worst constraint can come closest to holding.
            worst = Q(0)
            for g, relation in self.p.residuals:
                e = enclose(g, box)
                if e is not None:
                    middle = (e[0] + e[1]) / 2
                    worst = max(worst, abs(middle) if relation == "==" else middle)
            key = (1, float(min(worst, Q(10)**300)))
        else:
            self.unknown += low is None
            key = (0, 0) if low is None else (1, low)
        heapq.heappush(self.heap, (key, node))

    def bound(self) -> Q | None:
        """Smallest objective bound over the open boxes, None if some bound is unknown."""
        return None if self.unknown or not self.heap else self.heap[0][0][1]

    def step(self) -> list[Q]:
        """Split one box and return its center, a cheap candidate point."""
        key, node = heapq.heappop(self.heap)
        box = self.boxes[node]
        widths = [(hi - lo) / (h - l) if h > l else Q(0)
                  for (lo, hi), (l, h) in zip(box, self.p.box)]
        axis = max(range(len(box)), key=lambda i: widths[i])
        self.unknown -= key == (0, 0)
        if not widths[axis]:
            # Only feasible points survive exclude(), so this one is a witness.
            self.unknown += key == (0, 0)
            heapq.heappush(self.heap, (key, node))
            self.stuck = True
            return [lo for lo, _ in box]
        for child in self._divide(node, axis):
            self._open(child)
        return [(lo + hi) / 2 for lo, hi in box]

    def tree(self) -> tuple[list[int], dict[str, dict[str, str]]]:
        """Return the tree in preorder and the weights of its leaves by leaf number."""
        out, stack, weights, leaves = [], [0], {}, 0
        while stack:
            node = stack.pop()
            if node in self.children:
                axis, left, right = self.children[node]
                out.append(axis)
                stack += [right, left]
            else:
                out.append(-1)
                if node in self.weights:
                    weights[str(leaves)] = self.weights[node]
                leaves += 1
        return out, weights


class _Search:
    """Differential evolution on the unit cube, minimizing violation before the objective."""

    def __init__(self, problem: Problem, budget: int):
        self.p = problem
        self.offset = 1e12
        if problem.objective is not None:
            top = enclose(problem.objective, problem.box)
            if top is not None and abs(top[1]) < Q(10)**12:
                self.offset = float(top[1])
        population = min(24, max(4, budget))
        self.best = None
        self.state = ufd_search.SearchState(
            {"objective": "custom", "expression": {"var": 0}, "bounds": [0.0, 1.0],
             "dimension": len(problem.box), "budget": max(budget, population), "seed": problem.seed,
             "population_size": population, "mutation": 0.5,
             "algorithm": "differential_evolution"}, evaluator=self._score)

    def _place(self, unit):
        return [float(lo) + u * float(hi - lo) for u, (lo, hi) in zip(unit, self.p.box)]

    def _score(self, unit):
        x, violation = self._place(unit), 0.0
        for node, relation in self.p.residuals:
            g = value(node, x)
            violation += abs(g) if relation == "==" else max(g, 0.0)
        if violation:
            return self.offset + violation
        return value(self.p.objective, x) if self.p.objective is not None else 0.0

    def step(self, count: int) -> list[list[Q]]:
        """Advance and return exact candidates near a newly improved float point."""
        try:
            result = self.state.advance(count)
        except ValueError:
            return []  # Every evaluation so far was undefined.
        if result["best_vector"] == self.best:
            return []
        self.best = result["best_vector"]
        x = [min(max(Q(v), lo), hi) for v, (lo, hi) in zip(self._place(self.best), self.p.box)]
        return [x] + [[min(max(v.limit_denominator(d), lo), hi) for v, (lo, hi) in zip(x, self.p.box)]
                      for d in (1, 2, 12, 1000)]


def _linear(problem: Problem, bound: Q | None = None) -> tuple[dict, list[str]] | None:
    """Solve the affine part, optionally requiring objective <= bound."""
    A, b, used = problem.affine()
    if bound is not None:
        try:
            goal, offset = ufd_reformulate.affine.parse(problem.goal_text, problem.names)
        except ValueError:
            goal = None
        if goal is None or len(A) >= 128:
            return None
        A, b = A + [[problem.sign * v for v in goal]], b + [bound - problem.sign * offset]
    proof = ufd_linear.solve(A, b)
    return (proof, used) if proof["status"] != "inconclusive" else None


def _check_certificate(problem: Problem, certificate: Any) -> tuple[str, str | None, str | None]:
    """Derive status and objective bounds from the certificate alone."""
    if not isinstance(certificate, dict) or set(certificate) - {"weights"} != {"witness", "segment", "tree", "affine"}:
        raise ValueError("expected witness, segment, tree and affine")
    weights = certificate.get("weights", {})  # Absent in earlier artifacts.
    if not isinstance(weights, dict) or (weights and certificate["tree"] is None):
        raise ValueError("weights belong to the leaves of a tree")
    witness, upper = certificate["witness"], None
    if witness is not None:
        point = ufd_certificate._vector(witness, len(problem.names))
        if not problem.holds(point):
            raise ValueError("witness violates the problem")
        if problem.objective is not None:
            upper = value(problem.objective, point)
    if certificate["segment"] is not None:
        if not isinstance(certificate["segment"], list) or len(certificate["segment"]) != 2:
            raise ValueError("a segment needs two points")
        crossing = problem.crosses(*(ufd_certificate._vector(p, len(problem.names))
                                     for p in certificate["segment"]))
        if crossing is None:
            raise ValueError("segment does not prove a solution")
        if problem.objective is not None:
            upper = crossing if upper is None else min(upper, crossing)
    solved = witness is not None or certificate["segment"] is not None
    lower, impossible = None, False
    proof = certificate["affine"]
    if proof is not None:
        if not isinstance(proof, dict) or set(proof) != {"bound", "multipliers"}:
            raise ValueError("invalid affine certificate")
        A, b, _ = problem.affine()
        if proof["bound"] is not None:
            if problem.objective is None:
                raise ValueError("objective bound without an objective")
            lower = ufd_certificate._vector([proof["bound"]], 1)[0]
            goal, offset = ufd_reformulate.affine.parse(problem.goal_text, problem.names)
            A, b = A + [[problem.sign * v for v in goal]], b + [lower - problem.sign * offset]
        ufd_certificate.check(A, b, {"status": "infeasible", "multipliers": proof["multipliers"]})
        impossible = proof["bound"] is None
    if certificate["tree"] is not None:
        bounds, used = [], 0
        for number, box in enumerate(_leaves(problem, certificate["tree"])):
            excluded, low = False, None
            if str(number) in weights:
                used += 1
                excluded, low = problem.weighted(box, weights[str(number)])
            if excluded or problem.exclude(box):
                continue
            plain = None if problem.objective is None else problem.lower(box)
            bounds.append(plain if low is None else low if plain is None else max(low, plain))
        if used != len(weights):
            raise ValueError("weights for a leaf that does not exist")
        if not bounds:
            impossible = True
        elif problem.objective is not None:
            if None not in bounds:
                lower = min(bounds) if lower is None else max(lower, min(bounds))
    if impossible and solved:
        raise ArithmeticError("solution and impossibility proof cannot both hold")
    if impossible:
        status = "infeasible"
    elif problem.objective is None:
        status = "feasible" if solved else "undecided"
    else:
        closed = upper is not None and lower is not None and upper - lower <= problem.tolerance
        status = "optimal" if closed else "undecided"
    low, high = (lower, upper) if problem.sign == 1 else (
        None if upper is None else -upper, None if lower is None else -lower)
    return status, None if low is None else str(low), None if high is None else str(high)


def solve(raw: Any, *, start: dict | None = None, policy: str = "adaptive") -> dict:
    """Return an artifact. start resumes the certificate of an earlier artifact."""
    if policy not in ("adaptive", "even", "search", "proof"):
        raise ValueError("policy must be adaptive, even, search or proof")
    problem = Problem(raw)
    # A solution is one exact point, or two points with a solution between them.
    best, best_value, tree, affine = None, None, [-1], None
    used = {"search": 0, "proof": 0, "linear": 0}
    if start is not None:
        _check_certificate(problem, start)
        tree, affine = start["tree"] or tree, start["affine"]

    def keep(points, score):
        nonlocal best, best_value
        if best is None or (problem.objective is not None and score < best_value):
            best, best_value = points, score

    def offer(point, near=False):
        if problem.holds(point):
            keep([point], None if problem.objective is None else value(problem.objective, point))
        elif near:
            found = problem.bridge(point)
            if found:
                keep(found[1], found[0])

    if start is not None:
        if start["witness"] is not None:
            offer([Q(v) for v in start["witness"]])
        if start["segment"] is not None:
            ends = [[Q(v) for v in p] for p in start["segment"]]
            keep(ends, problem.crosses(*ends))

    def closed(low):
        return best is not None and (problem.objective is None or (
            low is not None and best_value - low <= problem.tolerance))

    # 1. An impossible affine subsystem refutes the problem before any search.
    linear_low = Q(affine["bound"]) if affine and affine["bound"] is not None else None
    if affine is None:
        used["linear"] += 1
        answer = _linear(problem)
        if answer and answer[0]["status"] == "infeasible":
            affine = {"bound": None, "multipliers": answer[0]["multipliers"]}
        elif answer:
            offer([Q(v) for v in answer[0]["witness"]])
    impossible = affine is not None and affine["bound"] is None

    # 2. With an affine objective, bisect on exact linear feasibility.
    if not impossible and problem.objective is not None:
        floor = problem.lower(problem.box)
        while best is not None and floor is not None and used["linear"] < 200 and not closed(linear_low):
            low = floor if linear_low is None else linear_low
            target = min((low + best_value) / 2, best_value - problem.tolerance)
            used["linear"] += 1
            answer = _linear(problem, target)
            if answer is None:
                break
            if answer[0]["status"] == "infeasible":
                linear_low = target
                affine = {"bound": str(target), "multipliers": answer[0]["multipliers"]}
                continue
            before = best_value
            offer([Q(v) for v in answer[0]["witness"]])
            if best_value == before:
                break  # The relaxation ignores a nonlinear constraint that matters here.

    # 3. Divide the budget between finding a better point and ruling out boxes.
    proof = None
    if not impossible and not closed(linear_low):
        proof, search = _Proof(problem, tree), _Search(problem, problem.budget)
        improved = False

        def low_bound():
            lows = [v for v in (proof.bound(), linear_low) if v is not None]
            return max(lows) if lows else None

        while proof.heap and not proof.stuck and used["search"] + used["proof"] < problem.budget:
            if closed(None if problem.objective is None else low_bound()):
                break
            if policy in ("search", "proof"):
                arm = policy
            elif policy == "even" or problem.objective is None:
                arm = min(("proof", "search"), key=lambda a: used[a])
            else:
                # Search keeps its turn while it improves the point. Otherwise it
                # gets one evaluation for every four boxes, since only boxes can
                # rule solutions out.
                arm = "search" if improved or 4 * used["search"] < used["proof"] else "proof"
            count = min(_CHUNK, problem.budget - used["search"] - used["proof"])
            if arm == "search":
                used["search"] += count
                before = best_value
                for i, point in enumerate(search.step(count)):
                    offer(point, near=i == 0)
                improved = best_value is not None and (
                    before is None or before - best_value > problem.tolerance / 10)
            else:
                for _ in range(count):
                    if not proof.heap or proof.stuck or closed(proof.bound()):
                        break
                    used["proof"] += 1
                    offer(proof.step())
    weights = {}
    if proof is not None:
        tree, weights = proof.tree()
    elif start is not None:
        weights = start.get("weights", {})
    points = [[str(v) for v in p] for p in best or []]
    certificate = {"witness": points[0] if len(points) == 1 else None,
                   "segment": points if len(points) == 2 else None,
                   "tree": tree if proof is not None or tree != [-1] else None,
                   "weights": weights, "affine": affine}
    # The status comes from the checker, never from the solver's own bookkeeping.
    status, low, high = _check_certificate(problem, certificate)
    body = {"schema": SCHEMA, "spec": problem.spec, "problem_sha256": problem.identity,
            "status": status, "outcome": OUTCOME[status], "variables": problem.names,
            "objective_bounds": None if problem.objective is None else [low, high],
            "certificate": certificate, "evaluations": used,
            "resumed": start is not None,
            "scope": "Applies to the equations and boxes supplied, not to the system they describe."}
    return dict(body, artifact_sha256=sha256(body))


def verify(artifact: Any) -> None:
    """Check the certificate against the embedded problem. Raise ValueError on mismatch."""
    if not isinstance(artifact, dict) or artifact.get("schema") != SCHEMA:
        raise ValueError("unsupported artifact")
    body = {k: v for k, v in artifact.items() if k != "artifact_sha256"}
    if artifact.get("artifact_sha256") != sha256(body):
        raise ValueError("artifact SHA-256 mismatch")
    problem = Problem(artifact["spec"])
    status, low, high = _check_certificate(problem, artifact["certificate"])
    bounds = None if problem.objective is None else [low, high]
    if (artifact["problem_sha256"], artifact["status"], artifact["outcome"], artifact["variables"],
            artifact["objective_bounds"]) != (problem.identity, status, OUTCOME[status], problem.names, bounds):
        raise ValueError("reported result differs from its certificate")


def _recall(folder: Path, problem: Problem) -> dict | None:
    """Return the most advanced stored artifact of this exact problem, after checking it."""
    found = None
    for record in ufd_memory.load_records(folder):
        if (record.get("conditions") or {}).get("problem_sha256") != problem.identity:
            continue
        path = folder / "artifacts" / (record["source_artifact_sha256"] + ".json")
        if not path.is_file():
            continue
        artifact = ufd_memory._load_json(path)
        verify(artifact)
        if ufd_memory.file_sha256(path) != record["source_artifact_sha256"] \
                or artifact["problem_sha256"] != problem.identity:
            raise ValueError("stored artifact differs from its record: " + path.name)
        rank = (artifact["status"] != "undecided", len(artifact["certificate"]["tree"] or []),
                artifact["artifact_sha256"])
        if found is None or rank > found[0]:
            found = (rank, artifact)
    return found[1] if found else None


def run(raw: Any, memory: str | Path | None = None) -> dict:
    """Solve with memory: reuse a decision, resume unfinished work and store the result."""
    problem = Problem(raw)
    if memory is None:
        return {"source": "computed", "artifact": solve(raw), "conflicts": []}
    folder = Path(memory)
    earlier = _recall(folder, problem)
    if earlier is not None and earlier["status"] != "undecided":
        return {"source": "memory", "artifact": earlier, "conflicts": []}
    artifact = solve(raw, start=None if earlier is None else earlier["certificate"])
    payload = (json.dumps(artifact, sort_keys=True, allow_nan=False) + "\n").encode("ascii")
    (folder / "artifacts").mkdir(parents=True, exist_ok=True)
    partial = folder / "artifacts" / f".{os.getpid()}.tmp"
    partial.write_bytes(payload)
    digest = ufd_memory.file_sha256(partial)
    os.replace(partial, folder / "artifacts" / (digest + ".json"))
    stored = ufd_memory.add_record(folder, {
        "record_type": "solve", "domain": problem.spec["domain"], "question": problem.spec["question"],
        "conditions": {"problem_sha256": problem.identity}, "outcome": artifact["outcome"],
        "source_artifact_sha256": digest, "notes": "status: " + artifact["status"]})
    return {"source": "computed" if earlier is None else "resumed", "artifact": artifact,
            "conflicts": stored["conflicts"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    go = sub.add_parser("run", help="exit 0 if decided, 1 if undecided")
    go.add_argument("problem", type=Path)
    go.add_argument("--memory", type=Path, help="reuse and store results in this directory")
    go.add_argument("--out", type=Path, help="write the artifact to a new file")
    check = sub.add_parser("verify", help="check a saved artifact without searching")
    check.add_argument("artifact", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "verify":
            verify(ufd_memory._load_json(args.artifact))
            print("VERIFIED")
            return 0
        report = run(ufd_memory._load_json(args.problem), args.memory)
        artifact = report["artifact"]
        if args.out:
            with args.out.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(artifact, indent=2, allow_nan=False) + "\n")
        shown = {k: artifact[k] for k in ("status", "outcome", "variables", "objective_bounds", "evaluations")}
        shown.update(witness=artifact["certificate"]["witness"],
                     segment=artifact["certificate"]["segment"], source=report["source"],
                     conflicts=report["conflicts"], artifact_sha256=artifact["artifact_sha256"])
        print(json.dumps(shown, indent=2, allow_nan=False))
        return int(artifact["status"] == "undecided")
    except (OSError, ValueError, TypeError, KeyError, ArithmeticError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
