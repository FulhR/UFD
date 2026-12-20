"""Bounded exact feasibility over rationals for finite systems A x <= b.

Rows carry a sparse nonnegative linear combination of the original inequalities.
Eliminating a variable pairs each lower bound with each upper bound. If a
contradiction 0 <= r < 0 results, its combination is a Farkas certificate.
Otherwise back substitution recovers a rational point in the original system.
"""
from __future__ import annotations

from fractions import Fraction
from itertools import product
from typing import NamedTuple


_MAX_ROWS = 512
_MAX_PAIRS = 8192
_MAX_BITS = 1536
_ZERO = Fraction(0)
_ONE = Fraction(1)


class _Limit(Exception):
    pass


class _Row(NamedTuple):
    a: tuple[Fraction, ...]
    rhs: Fraction
    weights: dict[int, Fraction]


def _bounded(q: Fraction) -> Fraction:
    if max(q.numerator.bit_length(), q.denominator.bit_length()) > _MAX_BITS:
        raise _Limit("rational coefficient bit limit exceeded")
    return q


def _retain(rows, row, *, detect_opposites=False):
    """Keep only the strongest inequality in each positive proportional class."""
    scale = next((abs(q) for q in row.a if q), None)
    if scale is None:
        if row.rhs < 0:
            return row.weights
        return None
    a = tuple(_bounded(q / scale) for q in row.a)
    rhs = _bounded(row.rhs / scale)
    if a not in rows or rhs < rows[a].rhs:
        weights = {i: _bounded(w / scale) for i, w in row.weights.items()}
        # Opposite normalized inequalities already give a contradiction when
        # their right sides sum to a negative number. Avoid generating the
        # rest of this projection before exposing the two-row certificate.
        if detect_opposites:
            opposite = rows.get(tuple(-x for x in a))
            if opposite is not None and rhs + opposite.rhs < 0:
                for i, w in opposite.weights.items():
                    weights[i] = _bounded(weights.get(i, _ZERO) + w)
                return weights
        rows[a] = _Row(a, rhs, weights)
        if len(rows) > _MAX_ROWS:
            raise _Limit("projected row limit exceeded")
    return None


def _combine(lower, upper, j):
    """Cancel column j using two strictly positive multipliers."""
    p, q = upper.a[j], -lower.a[j]
    a = tuple(_bounded(p*x + q*y) for x, y in zip(lower.a, upper.a))
    rhs = _bounded(p*lower.rhs + q*upper.rhs)
    weights = {i: _bounded(p*w) for i, w in lower.weights.items()}
    for i, w in upper.weights.items():
        weights[i] = _bounded(weights.get(i, _ZERO) + q*w)
    return _Row(a, rhs, weights)


def _reconstruct(history, n):
    point = [_ZERO] * n
    for j, rows in reversed(history):
        lo = hi = None
        for a, rhs in rows:
            # Earlier eliminated coordinates have zero coefficients.
            # The current variable j is still zero at this point.
            residual = rhs
            for coeff, value in zip(a, point):
                residual = _bounded(residual - coeff * value)
            bound = _bounded(residual / a[j])
            if a[j] < 0:
                lo = bound if lo is None else max(lo, bound)
            else:
                hi = bound if hi is None else min(hi, bound)
        if lo is not None and hi is not None and lo > hi:
            raise ArithmeticError("inconsistent projection during back substitution")
        if lo is not None and lo > 0:
            point[j] = lo
        elif hi is not None and hi < 0:
            point[j] = hi
    return {"status": "feasible", "witness": [str(v) for v in point]}


def _terminal_pairs(lower, upper, j, k, reduced, stats):
    """Separate violated pairs lazily when only coordinate k will remain.

    Each yielded pair adds a necessary bound on k through _retain. At the
    next iteration the projection of zero onto this interval has changed,
    or the interval is empty. Once j can be recovered at that projection,
    no other pair is needed: _reconstruct will choose the very same k.
    """
    while True:
        # _retain normalizes the sole nonzero coefficient to +1 or -1.
        lo = next((-r.rhs for r in reduced.values() if r.a[k] < 0), None)
        hi = next((r.rhs for r in reduced.values() if r.a[k] > 0), None)
        if lo is not None and hi is not None and lo > hi:
            return  # The remaining 1D elimination will certify the conflict.
        t = _ZERO
        if lo is not None and lo > t:
            t = lo
        if hi is not None and hi < t:
            t = hi

        def bound(r):
            stats["bound_checks"] += 1
            return _bounded(_bounded(r.rhs - r.a[k]*t) / r.a[j])

        left = max(lower, key=bound)
        right = min(upper, key=bound)
        if bound(left) <= bound(right):
            return
        yield left, right


def _eliminate(A, b, stats):
    def contradiction(weights):
        return {"status": "infeasible",
                "multipliers": [str(weights.get(i, _ZERO)) for i in range(len(A))]}

    rows = {}
    for i, (a, rhs) in enumerate(zip(A, b)):
        row = _Row(tuple(_bounded(x) for x in a), _bounded(rhs), {i: _ONE})
        proof = _retain(rows, row)
        if proof is not None:
            return contradiction(proof)

    n = len(A[0])
    remaining = list(range(n))
    history = []
    while remaining and rows:
        # Greedy ordering limits the cost of the next projection.
        def pair_count(j):
            return sum(a[j] < 0 for a in rows) * sum(a[j] > 0 for a in rows)

        j = min(remaining, key=pair_count)
        remaining.remove(j)
        stats["order"].append(j)
        lower = [r for r in rows.values() if r.a[j] < 0]
        upper = [r for r in rows.values() if r.a[j] > 0]
        reduced = {a: r for a, r in rows.items() if not a[j]}
        history.append((j, [(r.a, r.rhs) for r in lower + upper]))
        lazy = len(remaining) == 1 and len(lower)*len(upper) > len(lower) + len(upper)
        pairs = (_terminal_pairs(lower, upper, j, remaining[0], reduced, stats)
                 if lazy else product(lower, upper))
        for lo, hi in pairs:
            if stats["pairs"] >= _MAX_PAIRS:
                raise _Limit("elimination pair budget exhausted")
            stats["pairs"] += 1
            if lazy:
                stats["lazy_steps"] += 1
            proof = _retain(reduced, _combine(lo, hi, j), detect_opposites=True)
            if proof is not None:
                return contradiction(proof)
        rows = reduced
    return _reconstruct(history, n)


def solve(A: list[list[Fraction]], b: list[Fraction], *, stats: dict | None = None) -> dict:
    """Solve non-strict rational inequalities with unrestricted real variables.

    Accept 1..128 rows and 1..10 variables as Fraction entries. Malformed
    inputs raise ValueError. A resource limit returns inconclusive, with no
    inferred feasibility. Output vectors are rational strings in input order.
    An optional stats dict records actual pair combinations, zero-based
    elimination order, lazy combinations and separate scalar bound evaluations.
    """
    if not isinstance(A, list) or not 1 <= len(A) <= 128:
        raise ValueError("A must contain 1 to 128 rows")
    if not isinstance(A[0], list) or not 1 <= len(A[0]) <= 10:
        raise ValueError("A must contain 1 to 10 columns")
    if not isinstance(b, list) or len(b) != len(A):
        raise ValueError("b must have one entry per row")
    if any(not isinstance(a, list) or len(a) != len(A[0]) for a in A):
        raise ValueError("A must contain equal-length lists")
    if any(type(x) is not Fraction for row in [*A, b] for x in row):
        raise ValueError("all entries must be fractions.Fraction")
    if stats is None:
        stats = {}
    elif not isinstance(stats, dict):
        raise ValueError("stats must be a dictionary")
    stats.update(pairs=0, order=[], lazy_steps=0, bound_checks=0)
    try:
        return _eliminate(A, b, stats)
    except _Limit as exc:
        return {"status": "inconclusive", "reason": str(exc)}
