"""Optional exact row reduction for small, rational systems A x <= b.

A dropped row must have its normal reproduced by a nonnegative combination
of retained rows with an equal or smaller combined right side. This is a
sufficient implication test, not a claim of a globally minimal description.
"""
from __future__ import annotations

from fractions import Fraction as Q
from itertools import combinations
import math
import re

_MAX_ROWS = 20
_MAX_COLUMNS = 6
_MAX_BASES = 2048
_MAX_BITS = 512


def _validate(A, b):
    if (not isinstance(A, list) or not 1 <= len(A) <= 128
            or not isinstance(b, list) or len(b) != len(A)
            or not isinstance(A[0], list) or not 1 <= len(A[0]) <= 10
            or any(not isinstance(row, list) or len(row) != len(A[0]) for row in A)
            or any(type(x) is not Q for row in [*A, b] for x in row)):
        raise ValueError("expected rectangular Fraction system with 1..128 rows and 1..10 columns")


def _bounded(x):
    if max(x.numerator.bit_length(), x.denominator.bit_length()) > _MAX_BITS:
        raise OverflowError("row reduction bit limit exceeded")
    return x


def _dot(left, right):
    return sum((a*b for a, b in zip(left, right)), Q(0))


def _basis(A, indices):
    """Reduce k independent normals to identity in k pivot columns."""
    k, n = len(indices), len(A[0])
    rows = [A[i] + [Q(j == h) for h in range(k)] for j, i in enumerate(indices)]
    pivots = []
    for c in range(n):
        r = len(pivots)
        j = next((i for i in range(r, k) if rows[i][c]), None)
        if j is None:
            continue
        rows[r], rows[j] = rows[j], rows[r]
        rows[r] = [_bounded(v / rows[r][c]) for v in rows[r]]
        for i in range(k):
            if i != r and rows[i][c]:
                rows[i] = [_bounded(x - rows[i][c]*y) for x, y in zip(rows[i], rows[r])]
        pivots.append(c)
        if len(pivots) == k:
            return pivots, list(zip(*(row[n:] for row in rows)))
    return None


def _reduce(A, b):
    kept = set(range(len(A)))
    dropped = {}
    for j, row in enumerate(A):
        if len(kept) > 1 and not any(row) and b[j] >= 0:
            dropped[j] = {}
            kept.remove(j)

    for k in range(1, min(len(A[0]), len(A)-1) + 1):
        if len(kept) <= k:
            break
        for indices in combinations(sorted(kept), k):
            if not kept.issuperset(indices):
                continue
            basis = _basis(A, indices)
            if basis is None:
                continue
            pivots, inverse_columns = basis
            for j in sorted(kept.difference(indices)):
                target = [A[j][i] for i in pivots]
                weights = [_bounded(_dot(target, col)) for col in inverse_columns]
                if min(weights) < 0 or _dot(weights, (b[i] for i in indices)) > b[j]:
                    continue
                # For a rectangular basis the non-pivot columns must agree too.
                if any(_dot(weights, (A[i][c] for i in indices)) != v
                       for c, v in enumerate(A[j]) if c not in pivots):
                    continue
                dropped[j] = dict(zip(indices, weights))
                kept.remove(j)

    # Every edge points to a later removal or a final retained row.
    # Substitution in reverse order leaves no dependency on a deleted row.
    order = sorted(kept)
    certs = {i: [Q(i == j) for j in order] for i in order}
    for j, terms in reversed(dropped.items()):
        certs[j] = [_bounded(sum((w*certs[i][c] for i, w in terms.items()), Q(0)))
                    for c in range(len(order))]
    return {"kept": order, "implied": {str(j): list(map(str, certs[j])) for j in sorted(dropped)}}


def reduce_rows(A, b):
    """Return a certified subset or the original rows if the search exceeds limits."""
    _validate(A, b)
    m, n = len(A), len(A[0])
    identity = {"kept": list(range(m)), "implied": {}}
    if (m > _MAX_ROWS or n > _MAX_COLUMNS or
            sum(math.comb(m, k) for k in range(1, min(m-1, n)+1)) > _MAX_BASES):
        return identity
    try:
        for row in [*A, b]:
            for x in row:
                _bounded(x)
        result = _reduce(A, b)
    except OverflowError:
        return identity
    verify_reduction(A, b, result)
    return result


def verify_reduction(A, b, reduction):
    """Verify only the original inequalities and the direct, retained-row certificates."""
    _validate(A, b)
    if not isinstance(reduction, dict) or set(reduction) != {"kept", "implied"}:
        raise ValueError("expected kept and implied")
    kept, dropped = reduction["kept"], reduction["implied"]
    if (not isinstance(kept, list) or not kept or len(kept) > len(A)
            or any(type(j) is not int or not 0 <= j < len(A) for j in kept)
            or kept != sorted(set(kept)) or not isinstance(dropped, dict)
            or set(dropped) != {str(j) for j in range(len(A)) if j not in kept}):
        raise ValueError("invalid row partition")
    for key, tokens in dropped.items():
        if not isinstance(tokens, list) or len(tokens) != len(kept):
            raise ValueError("incorrect multiplier count")
        weights = []
        for token in tokens:
            if (not isinstance(token, str) or len(token) > 312
                    or not re.fullmatch(r"[0-9]+(?:/[1-9][0-9]*)?", token)):
                raise ValueError("invalid nonnegative multiplier")
            weights.append(Q(token))
        j = int(key)
        if (any(_dot(weights, (A[i][c] for i in kept)) != v for c, v in enumerate(A[j]))
                or _dot(weights, (b[i] for i in kept)) > b[j]):
            raise ValueError("row implication failed")
    return True
