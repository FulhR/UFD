"""Exact least worst error without a sensor, with it and with full information.

For a group of scenarios that share one action u, the least error is the smallest
r with |B_i u - t_i| <= r for all of them and u inside its bounds. The error of a
sensor is the largest among its readings, because each reading picks its own action.
"""
if __package__:
    from . import ufd_ambiguity, ufd_certificate as cert, ufd_models as models, ufd_rate
else:
    import ufd_ambiguity, ufd_certificate as cert, ufd_models as models, ufd_rate


def _rows(subset):
    A, b0, _, labels = models.build("shared_control", dict(subset, tolerance=0))
    _, b1, _, _ = models.build("shared_control", dict(subset, tolerance=1))
    return A, b0, [v-u for u, v in zip(b0, b1, strict=True)], labels


def _groups(spec):
    if not isinstance(spec, dict) or "tolerance" in spec:
        raise ValueError("sensor_value computes the error, omit tolerance")
    return ufd_ambiguity.groups(dict(spec, tolerance=0))


def solve(spec):
    """One certificate per distinct set of scenarios, stored under its first group."""
    proofs, seen = {}, set()
    for key, indices, subset, _ in _groups(spec):
        if tuple(indices) not in seen:
            seen.add(tuple(indices))
            A, b0, d, _ = _rows(subset)
            proofs[key] = ufd_rate.least(A, b0, d)
    return proofs


def _check(A, b0, d, proof):
    """Return the least error proved by substitution, or None if undecided."""
    if not isinstance(proof, dict):
        raise ValueError("missing certificate")
    if proof.get("status") == "inconclusive" and set(proof) == {"status", "reason"}:
        if isinstance(proof["reason"], str) and proof["reason"].strip():
            return None
        raise ValueError("missing reason")
    # Bounds are intervals, so some action always exists and has a finite error.
    if proof.get("status") != "optimal" or set(proof) != {"status", "minimum", "witness", "multipliers"}:
        raise ValueError("invalid least error certificate")
    least, = cert._vector([proof["minimum"]], 1)
    x = cert._vector(proof["witness"], len(A[0]))
    if least < 0 or any(sum(a*v for a, v in zip(row, x)) > b + least*s for row, b, s in zip(A, b0, d)):
        raise ValueError("the action does not reach the stated error")
    if not least:
        if proof["multipliers"] != []:
            raise ValueError("zero is already a lower bound")
        return least
    y = cert._vector(proof["multipliers"], len(A))
    slope = sum(w*s for w, s in zip(y, d))
    if (min(y) < 0 or slope <= 0 or any(sum(w*row[j] for w, row in zip(y, A)) for j in range(len(A[0])))
            or sum(w*b for w, b in zip(y, b0)) + least*slope):
        raise ValueError("the multipliers do not prove the lower bound")
    return least


def check(spec, proofs):
    """Rebuild the groups from the input and check each certificate without a solver."""
    if not isinstance(proofs, dict):
        raise ValueError("expected a certificate per distinct group")
    source, value, groups = {}, {}, {}
    errors = {"common": [], "observed": [], "individual": []}
    for key, indices, subset, reading in _groups(spec):
        first = source.setdefault(tuple(indices), key)
        if first == key:
            A, b0, d, _ = _rows(subset)
            if key not in proofs:
                raise ValueError("missing certificate for " + key)
            value[key] = _check(A, b0, d, proofs[key])
        groups[key] = {"indices": indices, "source": first,
                       "least_error": None if value[first] is None else str(value[first])}
        if reading is not None:
            groups[key]["reading"] = reading
        errors[key.split("[")[0]].append(value[first])
    if set(proofs) != set(value):
        raise ValueError("unexpected certificate")
    least = {k: None if None in v else str(max(v)) for k, v in errors.items()}
    return {"checked": None not in least.values(), "least_error": least, "groups": groups}

