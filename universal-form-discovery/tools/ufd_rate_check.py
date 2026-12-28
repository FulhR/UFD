"""Check optimality on the original bands, without a solver or endpoint compiler."""
from fractions import Fraction as Q

if __package__:
    from . import ufd_certificate as cert, ufd_models as models
else:
    import ufd_certificate as cert, ufd_models as models


def _domain(spec):
    keys = ("bounds", "scenarios", "tolerance")
    if not isinstance(spec, dict) or set(spec) != {*keys, "reading_intervals", "lipschitz"}:
        raise ValueError("invalid minimum_rate problem")
    models.build("shared_control", {k: spec[k] for k in keys})
    raw = spec["reading_intervals"]
    if not isinstance(raw, list) or len(raw) != len(spec["scenarios"]):
        raise ValueError("one support per scenario required")
    supports = [models._vector(pair, 2) for pair in raw]
    nodes = sorted({x for pair in supports for x in pair})
    cap = models._number(spec["lipschitz"])
    if cap < 0 or any(a > b for a, b in supports):
        raise ValueError("invalid support or cap")
    if len(nodes)*len(spec["bounds"]) > 10:
        raise ValueError("too many coefficients")
    return supports, nodes, cap


def _bands(spec, supports, nodes, cap):
    """Sparse terms keyed by (reading value, coordinate), in certificate order."""
    eps = models._number(spec["tolerance"])
    for x in nodes:
        for j, bounds in enumerate(spec["bounds"]):
            yield {(x, j): Q(1)}, *models._vector(bounds, 2)
        for (lo, hi), s in zip(supports, spec["scenarios"]):
            if lo <= x <= hi:
                for row, val in zip(s["matrix"], s["target"]):
                    target = models._number(val)
                    yield {(x, j): models._number(a) for j, a in enumerate(row)}, target-eps, target+eps
    for left, right in zip(nodes, nodes[1:]):
        step = cap*(right-left)
        for j in range(len(spec["bounds"])):
            yield {(right, j): Q(1), (left, j): Q(-1)}, -step, step


def check(spec, proof):
    if not isinstance(spec, dict) or "lipschitz" in spec:
        raise ValueError("supply a control problem without lipschitz")
    base = dict(spec, lipschitz=0)
    supports, xs, _ = _domain(base)
    bands = list(_bands(base, supports, xs, Q(0)))
    if len(bands) > 64 or not isinstance(proof, dict):
        raise ValueError("too many bands or missing certificate")
    status = proof.get("status")
    if status == "inconclusive" and set(proof) == {"status", "reason"}:
        if isinstance(proof["reason"], str) and proof["reason"].strip():
            return dict(checked=False)
        raise ValueError("missing reason")
    optimal = status == "optimal"
    fields = {"status", "multipliers"}
    if optimal:
        fields.update(("minimum", "witness"))
    if (not optimal and status != "infeasible") or set(proof) != fields:
        raise ValueError("invalid rate certificate")
    keys = [(x, j) for x in xs for j in range(len(spec["bounds"]))]
    audit = dict(checked=True, readings=list(map(str, xs)), norm="max")
    if optimal:
        rate, = cert._vector([proof["minimum"]], 1)
        if rate < 0:
            raise ValueError("negative rate")
        values = dict(zip(keys, cert._vector(proof["witness"], len(keys))))
        for terms, lo, hi in _bands(base, supports, xs, rate):
            if not lo <= sum(a*values[k] for k, a in terms.items()) <= hi:
                raise ValueError("original band violated")
        audit.update(minimum=str(rate), c1="constant" if not rate else "undetermined",
                     knots=[[str(values[x, j]) for j in range(len(spec["bounds"]))] for x in xs])
        if not rate:
            if proof["multipliers"] != []:
                raise ValueError("zero is already a lower bound")
            return dict(audit, lower_bound="0")

    # A cross-reading band is exactly an adjacent difference. Its two
    # inequality right sides both increase by the distance per unit of L.
    weights = cert._vector(proof["multipliers"], 2*len(bands))
    residual = dict.fromkeys(keys, Q(0))
    intercept = slope = Q(0)
    for (terms, lo, hi), plus, minus in zip(bands, weights[::2], weights[1::2]):
        times = [x for x, j in terms]
        slope += (plus+minus)*(max(times)-min(times))
        intercept += plus*hi-minus*lo
        for k, a in terms.items():
            residual[k] += (plus-minus)*a
    if min(weights) < 0 or any(residual.values()) or intercept >= 0:
        raise ValueError("invalid combination of original bands")
    audit.update(intercept=str(intercept), slope=str(slope),
                 rows_used=[i for i, w in enumerate(weights) if w])
    if not optimal:
        if slope:
            raise ValueError("this contradiction depends on the rate")
        return dict(audit, minimum=None, c1="impossible")
    if not slope or intercept + slope*rate:
        raise ValueError("lower and upper bounds do not meet")
    return dict(audit, lower_bound=str(-intercept/slope))


def evaluate(spec, proof, reading):
    """Evaluate the verified Lipschitz minimizer, linear between successive knots."""
    audit = check(spec, proof)
    if "knots" not in audit:
        raise ValueError("no certified optimum")
    x = models._number(reading)
    nodes = list(map(Q, audit["readings"]))
    values = [tuple(map(Q, row)) for row in audit["knots"]]
    if x <= nodes[0]:
        return values[0]
    for i, (left, right) in enumerate(zip(nodes, nodes[1:])):
        if x <= right:
            t = (x-left)/(right-left)
            return tuple(a+t*(b-a) for a, b in zip(values[i], values[i+1]))
    return values[-1]
