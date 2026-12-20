"""Independent exact checks of witnesses and separating multipliers for A x <= b.

The verifier uses substitution or a weighted sum of rows, never elimination.
"""
from fractions import Fraction
import re


def _vector(items, length):
    if not isinstance(items, list) or len(items) != length:
        raise ValueError("incorrect certificate length")
    result = []
    for token in items:
        if (not isinstance(token, str) or len(token) > 930
                or not re.fullmatch(r"-?[0-9]+(?:/[1-9][0-9]*)?", token)):
            raise ValueError("invalid rational in certificate")
        result.append(Fraction(token))
    return result


def check(A, b, proof):
    """Return an independently computed audit or raise ValueError on mismatch."""
    if (not isinstance(A, list) or not A or not isinstance(b, list) or len(A) != len(b)
            or not isinstance(A[0], list) or not A[0]
            or any(not isinstance(row, list) or len(row) != len(A[0]) for row in A)
            or any(type(x) is not Fraction for row in [*A, b] for x in row)):
        raise ValueError("expected nonempty rectangular Fraction system")
    if not isinstance(proof, dict):
        raise ValueError("missing certificate")
    status = proof.get("status")
    if status == "feasible" and set(proof) == {"status", "witness"}:
        point = _vector(proof["witness"], len(A[0]))
        slacks = [rhs - sum(a*x for a, x in zip(row, point)) for row, rhs in zip(A, b)]
        if min(slacks) < 0:
            raise ValueError("witness violates a constraint")
        return {"checked": True, "slacks": list(map(str, slacks))}
    if status == "infeasible" and set(proof) == {"status", "multipliers"}:
        y = _vector(proof["multipliers"], len(A))
        if min(y) < 0 or any(sum(w*a for w, a in zip(y, col)) for col in zip(*A)):
            raise ValueError("invalid multipliers or nonzero combined left side")
        rhs = sum(w*r for w, r in zip(y, b))
        if rhs >= 0:
            raise ValueError("weighted sum is not a contradiction")
        return {"checked": True, "combined_left": "0", "combined_right": str(rhs),
                "rows_used": [i for i, w in enumerate(y) if w]}
    if (status == "inconclusive" and set(proof) == {"status", "reason"}
            and isinstance(proof["reason"], str) and proof["reason"].strip()):
        return {"checked": False}
    raise ValueError("invalid certificate fields")
