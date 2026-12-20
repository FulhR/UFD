"""Exact local tests for finite-dimensional damped potential systems."""
from __future__ import annotations

import argparse
import json
import re
from fractions import Fraction
from pathlib import Path


def _rational(value) -> Fraction:
    # Bound both the input and any decimal exponent before Fraction expands it.
    if type(value) not in (int, float, str) or (type(value) is int and value.bit_length() > 220):
        raise ValueError("expected a bounded rational number")
    text = str(value).strip()
    if len(text) > 80 or not text.isascii():
        raise ValueError("expected a short ASCII rational number")
    if "e" in text.lower() and not re.fullmatch(r"[^eE]+[eE][+-]?\d{1,2}", text):
        raise ValueError("decimal exponent out of range")
    try:
        number = Fraction(text)
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError("invalid rational number") from exc
    if max(abs(number.numerator), number.denominator) >= 10**64:
        raise ValueError("rational components must have at most 64 digits")
    return number


def _reduce(matrix):
    """Block elimination by congruence gives inertia and determinant exactly."""
    remaining = list(range(len(matrix)))
    pos = neg = 0
    determinant = Fraction(1)
    pivots = []
    while matrix:
        indices = range(len(matrix))
        k = next((i for i in indices if matrix[i][i]), None)
        if k is not None:
            pivot = matrix[k][k]
            pos += int(pivot > 0)
            neg += int(pivot < 0)
            determinant *= pivot
            chosen = [k]

            def correction(i, j):
                return matrix[i][k] * matrix[k][j] / pivot
        else:
            # With zero diagonal, a nonzero coupling gives a nonsingular
            # block [[0, b], [b, 0]] with one positive and one negative mode.
            pair = next(((i, j) for i in indices for j in range(i) if matrix[i][j]), None)
            if pair is None:
                determinant = Fraction(0)
                break
            k, l = pair
            b = matrix[k][l]
            pos += 1
            neg += 1
            determinant *= -b*b
            chosen = [k, l]

            def correction(i, j):
                return (matrix[i][k]*matrix[l][j] + matrix[i][l]*matrix[k][j]) / b

        pivots.append({"indices": [remaining[i] for i in chosen],
                       "block": [[str(matrix[i][j]) for j in chosen] for i in chosen]})
        rest = [i for i in indices if i not in chosen]
        matrix = [[matrix[i][j] - correction(i, j) for j in rest] for i in rest]
        remaining = [remaining[i] for i in rest]
    return determinant, {"positive": pos, "negative": neg, "zero": len(remaining)}, pivots


def _classify(inertia):
    p, n, z = (inertia[key] for key in ("positive", "negative", "zero"))
    if p and n:
        return "indefinite"
    if not p and not n:
        return "zero"
    return ("positive" if p else "negative") + ("_semidefinite" if z else "_definite")


def analyze(spec: dict) -> dict:
    """Audit a Hessian at rest. Positive damping asserts a symmetric positive definite D."""
    if not isinstance(spec, dict) or set(spec) - {"hessian", "gradient", "positive_damping"}:
        raise ValueError("expected hessian, optional gradient and optional positive_damping")
    rows = spec.get("hessian")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 8:
        raise ValueError("expected 1 to 8 coordinates")
    n = len(rows)
    if any(not isinstance(row, list) or len(row) != n for row in rows):
        raise ValueError("expected a square Hessian")
    matrix = [[_rational(v) for v in row] for row in rows]
    if any(matrix[i][j] != matrix[j][i] for i in range(n) for j in range(i)):
        raise ValueError("Hessian must be symmetric")
    equilibrium = None
    if "gradient" in spec:
        grad = spec["gradient"]
        if not isinstance(grad, list) or len(grad) != n:
            raise ValueError("gradient must match the Hessian dimension")
        equilibrium = not any([_rational(v) for v in grad])
    damping = spec.get("positive_damping")
    if "positive_damping" in spec and type(damping) is not bool:
        raise ValueError("positive_damping must be a boolean")

    det, inertia, pivots = _reduce(matrix)
    minors = [_reduce([row[:k] for row in matrix[:k]])[0] for k in range(1, n)] + [det]
    classification = _classify(inertia)
    if equilibrium is None:
        status = "equilibrium_unknown"
    elif not equilibrium:
        status = "not_equilibrium"
    elif inertia["negative"]:
        status = "negative_curvature"
    elif inertia["zero"]:
        status = "inconclusive"
    elif damping:
        status = "locally_asymptotically_stable"
    else:
        status = "strict_local_minimum"

    return {
        "status": status, "classification": classification, "inertia": inertia,
        "equilibrium": equilibrium, "positive_damping": damping,
        "leading_principal_minors": [str(v) for v in minors],
        "congruence_pivots": pivots,
        "assumptions": [
            "Local coordinates at rest with M q'' + D q' + grad V(q) = 0 and V twice continuously differentiable.",
            "M is constant symmetric positive definite. Positive damping asserts the same for D.",
        ],
        "counterexample": {
            "claim": "A positive definite Hessian is necessary for asymptotic stability.",
            "model": "V(x) = x^4, x'' + d x' + 4 x^3 = 0 with d > 0.",
            "argument": "V''(0) = 0. Energy E = (x')^2/2 + x^4 is positive definite with compact "
                        "sublevel sets and E' = -d (x')^2. The only invariant subset of E' = 0 "
                        "is the origin, since x' identically zero requires 4 x^3 = 0. "
                        "The invariance principle gives asymptotic stability.",
            "extension": "Add independent positively damped quadratic coordinates for higher dimensions.",
        },
        "limitations": [
            "Exact for the supplied rational entries only. Floats use their decimal spelling.",
            "Negative curvature excludes a local potential minimum. Flat directions may require higher orders.",
            "Local conditions on the supplied model cannot certify full field dynamics or justify averaging.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(analyze(json.loads(args.spec.read_text(encoding="utf-8"))), indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
