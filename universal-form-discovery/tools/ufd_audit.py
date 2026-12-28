#!/usr/bin/env python3
"""Check a decision of ufd_solve with separately written code.

This file imports nothing from UFD. It has its own expression parser, exact
interval arithmetic and certificate rules, so a mistake in the solver is not
repeated here by construction. It confirms claims and never searches for a point.

  ufd_audit.py ARTIFACT                 check the artifact against its own problem
  ufd_audit.py ARTIFACT --spec PROBLEM  also check that it answers that problem

Exit codes: 0 verified, 2 rejected or unreadable.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

MEANING = {"feasible": "supported", "optimal": "supported",
           "infeasible": "refuted", "undecided": "inconclusive"}
EXTRA_BOXES = 256  # Boxes this checker may add below one leaf when its bounds are looser.
TOKEN = re.compile(r"\s*(?:(?P<number>(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d{1,2})?)(?![\w.])"
                   r"|(?P<name>[A-Za-z_]\w{0,63})|(?P<mark>\*\*|<=|>=|==|[-+*/()<>]))", re.ASCII)
NUMBER = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d{1,2})?|[+-]?\d+/\d+", re.ASCII)


class Rejected(ValueError):
    """The artifact does not prove what it claims."""


def need(condition, message):
    if not condition:
        raise Rejected(message)


def rational(value) -> Fraction:
    need(type(value) in (int, float, str), "expected a number")
    text = str(value)
    need(len(text) <= 2000 and NUMBER.fullmatch(text), "invalid number: " + text[:40])
    return Fraction(text)


# --- Expressions: numbers are Fraction, variables are int, the rest are tuples ---

class Reader:
    """Recursive descent over tokens. Powers bind tighter than a leading minus."""

    def __init__(self, text, names):
        need(isinstance(text, str) and len(text) <= 5000, "expected expression text")
        self.names, self.tokens, self.at = names, [], 0
        position, text = 0, text.rstrip()
        while position < len(text):
            match = TOKEN.match(text, position)
            need(match, "unreadable expression: " + text[:60])
            self.tokens.append((match.lastgroup, match[match.lastgroup]))
            position = match.end()

    def peek(self):
        return self.tokens[self.at][1] if self.at < len(self.tokens) else None

    def take(self, *marks):
        if self.peek() in marks:
            self.at += 1
            return self.tokens[self.at - 1][1]
        return None

    def total(self, depth=0):
        need(depth < 60, "expression is nested too deeply")
        left = self.term(depth)
        while mark := self.take("+", "-"):
            left = (mark, left, self.term(depth))
        return left

    def term(self, depth):
        left = self.signed(depth)
        while mark := self.take("*", "/"):
            right = self.signed(depth)
            # x*x is never negative. Compare the text: the constant 1 equals the variable number 1.
            square = mark == "*" and mentions(left) and repr(left) == repr(right)
            left = ("**", left, 2) if square else (mark, left, right)
        return left

    def signed(self, depth):
        need(depth < 60, "expression is nested too deeply")
        if self.take("+"):
            return self.signed(depth + 1)
        if self.take("-"):
            return ("-", Fraction(0), self.signed(depth + 1))
        base = self.atom(depth)
        if not self.take("**"):
            return base
        wrapped = self.take("(")
        kind, power = self.tokens[self.at] if self.at < len(self.tokens) else (None, "")
        need(kind == "number" and power.isdigit() and int(power) <= 16, "invalid exponent")
        self.at += 1
        need(not wrapped or self.take(")"), "missing parenthesis")
        need(self.peek() != "**", "chained powers are not accepted")
        return ("**", base, int(power))

    def atom(self, depth):
        need(self.at < len(self.tokens), "incomplete expression")
        kind, token = self.tokens[self.at]
        self.at += 1
        if kind == "number":
            return Fraction(token)
        if kind == "name" and token != "abs":
            need(token in self.names, "unknown variable: " + token)
            return self.names.index(token)
        need(token == "(" or (token == "abs" and self.take("(")), "unexpected token: " + token)
        inside = self.total(depth + 1)
        need(self.take(")"), "missing parenthesis")
        return ("abs", inside) if token == "abs" else inside

    def whole(self):
        result = self.total()
        need(self.peek() is None, "unexpected token: " + str(self.peek()))
        return result

    def comparison(self):
        """Return (left, relation, right) with the relation <=, < or ==."""
        left = self.total()
        mark = self.take("<=", "<", "==", ">=", ">")
        need(mark, "a constraint needs a comparison")
        right = self.whole()
        return (right, mark.replace(">", "<"), left) if ">" in mark else (left, mark, right)


def at(node, point) -> Fraction:
    """Exact value. ZeroDivisionError means undefined."""
    if type(node) is Fraction:
        return node
    if type(node) is int:
        return point[node]
    if node[0] == "abs":
        return abs(at(node[1], point))
    if node[0] == "**":
        return at(node[1], point) ** node[2]
    a, b = at(node[1], point), at(node[2], point)
    return {"+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b, "/": lambda: a / b}[node[0]]()


def mul(p, q):
    products = (p[0]*q[0], p[0]*q[1], p[1]*q[0], p[1]*q[1])
    return min(products), max(products)


def add(p, q):
    return p[0] + q[0], p[1] + q[1]


def raised(p, power):
    low, high = p[0]**power, p[1]**power
    if power == 0:
        return Fraction(1), Fraction(1)
    if power % 2 == 0:
        return (Fraction(0) if p[0] <= 0 <= p[1] else min(low, high)), max(low, high)
    return low, high


def spread(node, box):
    """Return (range, ranges of all slopes) over the box, or None if maybe undefined."""
    zero = (Fraction(0), Fraction(0))
    if type(node) is Fraction:
        return (node, node), [zero] * len(box)
    if type(node) is int:
        return box[node], [(Fraction(1),) * 2 if i == node else zero for i in range(len(box))]
    first = spread(node[1], box)
    if first is None:
        return None
    a, da = first
    if node[0] == "abs":
        sign = (Fraction(-1 if a[0] < 0 else 1), Fraction(1 if a[1] > 0 else -1))
        size = (max(Fraction(0), a[0], -a[1]), max(-a[0], a[1]))
        return size, [mul(sign, d) for d in da]
    if node[0] == "**":
        n = node[2]
        factor = zero if n == 0 else tuple(n * v for v in raised(a, n - 1))
        return raised(a, n), [mul(factor, d) for d in da]
    second = spread(node[2], box)
    if second is None:
        return None
    b, db = second
    if node[0] in "+-":
        if node[0] == "-":
            b, db = (-b[1], -b[0]), [(-d[1], -d[0]) for d in db]
        return add(a, b), [add(p, q) for p, q in zip(da, db)]
    if node[0] == "*":
        return mul(a, b), [add(mul(b, p), mul(a, q)) for p, q in zip(da, db)]
    if b[0] <= 0 <= b[1]:
        return None
    inverse = (1 / b[1], 1 / b[0])
    size = mul(a, inverse)
    minus = (-size[1], -size[0])
    return size, [mul(inverse, add(p, mul(minus, q))) for p, q in zip(da, db)]


def limits(node, box):
    """Best of the plain range and the value at the center plus the largest possible change."""
    found = spread(node, box)
    if found is None:
        return None
    (low, high), partial = found
    center = at(node, [(p + q) / 2 for p, q in box])
    change = sum((max(-d[0], d[1]) * (q - p) / 2 for d, (p, q) in zip(partial, box)), Fraction(0))
    return max(low, center - change), min(high, center + change)


def linear(node, width):
    """Coefficients plus constant if the expression is written as an affine form, else None."""
    if type(node) is Fraction:
        return [Fraction(0)] * width + [node]
    if type(node) is int:
        return [Fraction(int(i == node)) for i in range(width + 1)]
    if node[0] in ("abs", "**"):
        return None
    a, b = linear(node[1], width), linear(node[2], width)
    if a is None or b is None:
        return None
    if node[0] in "+-":
        return [p + q if node[0] == "+" else p - q for p, q in zip(a, b)]
    if node[0] == "/":
        return None if mentions(node[2]) or not b[-1] else [p / b[-1] for p in a]
    if mentions(node[1]) and mentions(node[2]):
        return None
    return [p * b[-1] for p in a] if mentions(node[1]) else [p * a[-1] for p in b]


def mentions(node):
    return type(node) is int or (type(node) is tuple and any(
        mentions(part) for part in (node[1:2] if node[0] == "**" else node[1:])))


# --- The problem and its certificate ---

class Claim:
    """The question exactly as written, rebuilt without the solver."""

    def __init__(self, spec):
        need(isinstance(spec, dict) and isinstance(spec.get("variables"), dict) and spec["variables"],
             "invalid problem")
        self.names = sorted(spec["variables"])
        self.box = []
        for name in self.names:
            pair = spec["variables"][name]
            need(isinstance(pair, list) and len(pair) == 2, "invalid bounds")
            low, high = map(rational, pair)
            need(low <= high, "reversed bounds")
            self.box.append((low, high))
        self.texts = spec.get("constraints", [])
        need(isinstance(self.texts, list), "invalid constraints")
        self.rules = [Reader(text, self.names).comparison() for text in self.texts]
        need(not ("minimize" in spec and "maximize" in spec), "two objectives")
        self.sign = -1 if "maximize" in spec else 1
        self.goal_text = spec.get("maximize", spec.get("minimize"))
        self.goal = self.tolerance = None
        if self.goal_text is not None:
            goal = Reader(self.goal_text, self.names).whole()
            # Everything below minimizes, so a maximum is the negative of a minimum.
            self.goal = goal if self.sign == 1 else ("-", Fraction(0), goal)
            self.tolerance = rational(spec.get("tolerance"))
            need(self.tolerance > 0, "invalid tolerance")
        need(self.rules or self.goal is not None, "the problem asks nothing")

    def identity(self):
        return digest({"variables": [[n, str(p), str(q)] for n, (p, q) in zip(self.names, self.box)],
                       "constraints": self.texts, "objective": self.goal_text, "sign": self.sign,
                       "tolerance": None if self.tolerance is None else str(self.tolerance)})

    def point(self, raw):
        need(isinstance(raw, list) and len(raw) == len(self.names), "invalid point")
        return [rational(v) for v in raw]

    def accepts(self, point):
        if not all(p <= v <= q for v, (p, q) in zip(point, self.box)):
            return False
        try:
            for left, relation, right in self.rules:
                a, b = at(left, point), at(right, point)
                if not (a == b if relation == "==" else a < b if relation == "<" else a <= b):
                    return False
            if self.goal is not None:
                at(self.goal, point)
        except ZeroDivisionError:
            return False
        return True

    def on_segment(self, start, end):
        """Return the largest objective near a sign change of the only equality."""
        need(sum(relation == "==" for _, relation, _ in self.rules) == 1, "a segment needs one equality")
        hull = [(min(a, b), max(a, b)) for a, b in zip(start, end)]
        need(all(p <= a and b <= q for (a, b), (p, q) in zip(hull, self.box)), "segment leaves the box")
        for left, relation, right in self.rules:
            gap = ("-", left, right)
            found = limits(gap, hull)
            need(found, "a constraint may be undefined on the segment")
            if relation == "==":
                need(at(gap, start) * at(gap, end) <= 0, "the equality does not change sign")
            else:
                need(found[1] < 0 or (relation == "<=" and found[1] == 0), "a constraint may fail on the segment")
        if self.goal is None:
            return None
        found = limits(self.goal, hull)
        need(found, "the objective may be undefined on the segment")
        return found[1]

    def weighted(self, raw):
        """Return the sum of constraint residuals, each one at most zero at a solution."""
        need(isinstance(raw, dict) and raw, "invalid weights")
        total = Fraction(0)
        for place, token in raw.items():
            need(place in map(str, range(len(self.rules))), "unknown constraint in weights")
            left, relation, right = self.rules[int(place)]
            weight = rational(token)
            need(weight >= 0 or relation == "==", "negative weight of an inequality")
            total = ("+", total, ("*", weight, ("-", left, right)))
        return total

    def settled(self, box, floor, penalty=None):
        """No point of the box is a solution, or every one costs at least floor."""
        if penalty is not None:
            found = limits(penalty, box)
            if found and found[0] > 0:
                return True
            found = None if floor is None else limits(("+", self.goal, penalty), box)
            if found and found[0] >= floor:
                return True
        if all(p == q for p, q in box):
            point = [p for p, _ in box]
            return not self.accepts(point) or (floor is not None and at(self.goal, point) >= floor)
        for left, relation, right in self.rules:
            found = limits(("-", left, right), box)
            if found and (found[0] > 0 or (found[0] == 0 and relation == "<")
                          or (found[1] < 0 and relation == "==")):
                return True
        if floor is None:
            return False
        found = limits(self.goal, box)
        return found is not None and found[0] >= floor

    def rows(self):
        """Affine consequences of the problem as (coefficients, limit), in certificate order."""
        width, rows = len(self.names), []
        for i, (low, high) in enumerate(self.box):
            unit = [Fraction(int(i == j)) for j in range(width)]
            rows += [(unit, high), ([-v for v in unit], -low)]
        for text, (left, relation, right) in zip(self.texts, self.rules):
            pairs = [(left, right)]
            if relation == "==":
                pairs.append((right, left))
            elif type(left) is tuple and left[0] == "abs" and ">" not in text:
                pairs = [(left[1], right), (("-", Fraction(0), left[1]), right)]
            forms = [linear(("-", a, b), width) for a, b in pairs]
            if None not in forms and len(rows) + len(forms) <= 128:
                rows += [(form[:-1], -form[-1]) for form in forms]
        return rows


def digest(value):
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def contradiction(claim, proof):
    """Check multipliers. Return the objective bound that they prove, or None if no point exists."""
    need(isinstance(proof, dict) and set(proof) == {"bound", "multipliers"}, "invalid affine proof")
    rows, bound = claim.rows(), None
    if proof["bound"] is not None:
        need(claim.goal is not None, "bound without an objective")
        bound = rational(proof["bound"])
        goal = linear(claim.goal, len(claim.names))
        need(goal, "the objective is not affine")
        rows.append((goal[:-1], bound - goal[-1]))
    weights = proof["multipliers"]
    need(isinstance(weights, list) and len(weights) == len(rows), "wrong number of multipliers")
    weights = [rational(w) for w in weights]
    need(min(weights) >= 0, "negative multiplier")
    for i in range(len(claim.names)):
        need(sum(w * row[i] for w, (row, _) in zip(weights, rows)) == 0, "the multipliers leave a variable")
    need(sum(w * limit for w, (_, limit) in zip(weights, rows)) < 0, "the multipliers give no contradiction")
    return bound


def halves(box, axis):
    low, high = box[axis]
    for part in ((low, (low + high) / 2), ((low + high) / 2, high)):
        yield box[:axis] + [part] + box[axis+1:]


def cover(claim, tree, floor, weights):
    """Check that every leaf is settled. Return (leaves, leaves that needed smaller boxes)."""
    need(isinstance(tree, list) and tree and isinstance(weights, dict), "invalid tree")
    pending, leaves, refined = [list(claim.box)], 0, 0
    for axis in tree:
        need(pending and type(axis) is int and -1 <= axis < len(claim.box), "invalid tree")
        box = pending.pop()
        if axis >= 0:
            pending += reversed(list(halves(box, axis)))
            continue
        penalty = claim.weighted(weights[str(leaves)]) if str(leaves) in weights else None
        leaves += 1
        parts, extra = [box], 0
        while parts:
            part = parts.pop()
            if claim.settled(part, floor, penalty):
                continue
            extra += 1
            need(extra <= EXTRA_BOXES, "a leaf of the tree is not settled")
            widest = max(range(len(part)), key=lambda i: part[i][1] - part[i][0])
            need(part[widest][0] < part[widest][1], "a leaf contains a solution")
            parts += halves(part, widest)
        refined += extra > 0
    need(not pending, "the tree does not cover the box")
    return leaves, refined


def audit(artifact, spec=None):
    """Raise Rejected unless the certificate proves the reported status and bounds."""
    need(isinstance(artifact, dict) and artifact.get("schema") == "ufd.solve.v1", "not a ufd.solve.v1 artifact")
    body = {k: v for k, v in artifact.items() if k != "artifact_sha256"}
    need(artifact.get("artifact_sha256") == digest(body), "the artifact was changed after it was written")
    claim, status = Claim(artifact.get("spec")), artifact.get("status")
    need(artifact.get("problem_sha256") == claim.identity(), "wrong problem identity")
    need(spec is None or Claim(spec).identity() == claim.identity(), "the artifact answers another problem")
    need(status in MEANING and artifact.get("outcome") == MEANING[status], "invalid status")
    need(artifact.get("variables") == claim.names, "invalid variable order")
    proof = artifact.get("certificate")
    need(isinstance(proof, dict) and set(proof) - {"weights"} == {"witness", "segment", "tree", "affine"},
         "invalid certificate")

    ceilings, solved = [], False
    if proof["witness"] is not None:
        point = claim.point(proof["witness"])
        need(claim.accepts(point), "the point is not a solution")
        solved = True
        if claim.goal is not None:
            ceilings.append(at(claim.goal, point))
    if proof["segment"] is not None:
        need(isinstance(proof["segment"], list) and len(proof["segment"]) == 2, "invalid segment")
        ceilings.append(claim.on_segment(*map(claim.point, proof["segment"])))
        solved = True

    impossible, affine_floor = False, None
    if proof["affine"] is not None:
        affine_floor = contradiction(claim, proof["affine"])
        impossible = affine_floor is None

    low = high = None
    bounds = artifact.get("objective_bounds")
    if claim.goal is None:
        need(bounds is None, "bounds without an objective")
    else:
        need(isinstance(bounds, list) and len(bounds) == 2, "missing objective bounds")
        low, high = (None if v is None else rational(v) for v in bounds)
        if claim.sign == -1:
            low, high = None if high is None else -high, None if low is None else -low
    need(high is None or (ceilings and min(ceilings) <= high), "unproved bound from a solution")

    leaves = refined = 0
    if status == "infeasible" and not impossible:
        leaves, refined = cover(claim, proof["tree"], None, proof.get("weights", {}))
        impossible = True
    elif low is not None and not impossible and (affine_floor is None or affine_floor < low):
        leaves, refined = cover(claim, proof["tree"], low, proof.get("weights", {}))
    need(not (impossible and solved), "a solution and an impossibility proof cannot both hold")
    if status == "feasible":
        need(claim.goal is None and solved, "no solution was proved")
    elif status == "optimal":
        need(claim.goal is not None and solved and low is not None and high is not None
             and high - low <= claim.tolerance, "the bounds do not meet the tolerance")
    return {"status": status, "leaves": leaves, "leaves_refined": refined}


def load(path):
    def unique(pairs):
        need(len(dict(pairs)) == len(pairs), "duplicate JSON field")
        return dict(pairs)

    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("--spec", type=Path, help="the problem that you asked")
    args = parser.parse_args(argv)
    try:
        report = audit(load(args.artifact), None if args.spec is None else load(args.spec))
    except (OSError, ValueError, TypeError, KeyError, ArithmeticError, RecursionError) as exc:
        print("REJECTED: " + str(exc), file=sys.stderr)
        return 2
    print("VERIFIED " + json.dumps(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
