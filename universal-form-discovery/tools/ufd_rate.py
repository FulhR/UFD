"""Find the least rate of change of a control that depends on one reading, exactly.

A policy f(x) must keep every affine band |a.f(x) - t| <= tolerance on closed
reading intervals. Its rate is measured in the max norm. The endpoints of the
intervals are enough: between them the bands are constant and convex, so linear
interpolation of the endpoint values stays valid.
"""
from fractions import Fraction

if __package__:
    from . import ufd_certificate, ufd_linear, ufd_models as models
else:
    import ufd_certificate, ufd_linear, ufd_models as models


_MAX_CALLS = 32


def build(spec):
    """Use one vector per distinct endpoint, ordered by reading then action.

    Every active closed interval contributes rows at *all* nodes it covers.
    Box and scenario constraints are convex between consecutive nodes.
    The last block bounds adjacent differences in both directions.
    """
    keys = ("bounds", "scenarios", "tolerance")
    if not isinstance(spec, dict) or set(spec) != {*keys, "reading_intervals", "lipschitz"}:
        raise ValueError("expected bounds, scenarios, tolerance, reading_intervals and lipschitz")
    # Check the unexpanded model before allocating the endpoint system.
    models.build("shared_control", {key: spec[key] for key in keys})
    cap = models._number(spec["lipschitz"])
    eps = models._number(spec["tolerance"])
    raw = spec["reading_intervals"]
    scenarios = spec["scenarios"]
    if cap < 0 or not isinstance(raw, list) or len(raw) != len(scenarios):
        raise ValueError("require nonnegative lipschitz and one interval per scenario")
    supports = [models._vector(pair, 2) for pair in raw]
    if any(lo > hi for lo, hi in supports):
        raise ValueError("reversed reading interval")
    nodes = sorted({x for pair in supports for x in pair})
    n = len(spec["bounds"])
    width = n * len(nodes)
    if width > models._MAX_VARIABLES:
        raise ValueError("expanded system exceeds 10 variables")
    active = [[i for i, (lo, hi) in enumerate(supports) if lo <= x <= hi]
              for x in nodes]
    outputs = sum(len(scenarios[i]["matrix"]) for group in active for i in group)
    if 2 * (width + outputs + n * (len(nodes) - 1)) > models._MAX_ROWS:
        raise ValueError("expanded system exceeds 128 inequalities")

    names = [f"u[{k}][{j}]" for k in range(len(nodes)) for j in range(n)]
    rows = []
    for k, group in enumerate(active):
        start = k * n
        for j, pair in enumerate(spec["bounds"]):
            lo, hi = models._vector(pair, 2)
            models._interval(rows, models._axis(width, start+j), lo, hi, names[start+j])
        for i in group:
            scenario = scenarios[i]
            equations = zip(scenario["matrix"], scenario["target"], strict=True)
            for r, (coefficients, target) in enumerate(equations):
                row = [Fraction(0)] * width
                row[start:start+n] = models._vector(coefficients, n)
                t = models._number(target)
                models._interval(rows, row, t-eps, t+eps,
                                 f"node[{k}].scenario[{i}].output[{r}]")
    for k, (x, y) in enumerate(zip(nodes, nodes[1:])):
        delta = cap * (y-x)
        for j in range(n):
            row = models._axis(width, (k+1)*n+j)
            row[k*n+j] = Fraction(-1)
            models._interval(rows, row, -delta, delta, f"step[{k}][{j}]")
    A, b, labels = zip(*rows)
    return list(A), list(b), names, list(labels)


def least(A, b0, d):
    """Smallest r >= 0 for which A x <= b0 + r d has a solution, with d >= 0.

    Each contradiction at r gives weights y >= 0 with y.A = 0, so every feasible
    r satisfies 0 <= y.b0 + r y.d. That bound is the next r to try.
    """
    if min(d) < 0:
        raise ArithmeticError("the right side must not decrease")
    rate, lower = Fraction(0), []
    for _ in range(_MAX_CALLS):
        rhs = [v + rate*s for v, s in zip(b0, d, strict=True)]
        proof = ufd_linear.solve(A, rhs)
        if proof["status"] == "inconclusive":
            return proof
        ufd_certificate.check(A, rhs, proof)
        if proof["status"] == "feasible":
            return dict(status="optimal", minimum=str(rate), witness=proof["witness"], multipliers=lower)
        lower = proof["multipliers"]
        y = list(map(Fraction, lower))
        slope = sum(w*s for w, s in zip(y, d))
        if not slope:
            return proof  # Impossible for every r.
        candidate = -sum(w*v for w, v in zip(y, b0)) / slope
        if candidate <= rate:
            raise ArithmeticError("non-increasing lower bound")
        # Test bit lengths before converting potentially large integers to text.
        if (max(candidate.numerator.bit_length(), candidate.denominator.bit_length()) > 3090
                or len(str(candidate)) > 930):
            return dict(status="inconclusive", reason="rate certificate size limit exceeded")
        rate = candidate
    return dict(status="inconclusive", reason="search call budget exhausted")


def solve(spec):
    """Return a matching witness and lower bound, a contradiction or no decision."""
    if not isinstance(spec, dict) or "lipschitz" in spec:
        raise ValueError("minimum_rate computes the bound, omit lipschitz")
    A, b0, _, labels = build(dict(spec, lipschitz=0))
    other, b1, _, labels1 = build(dict(spec, lipschitz=1))
    if A != other or labels != labels1:
        raise ArithmeticError("inconsistent cap-dependent system")
    return least(A, b0, [v-u for u, v in zip(b0, b1, strict=True)])
