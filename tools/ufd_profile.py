"""Bounded variable projection for y = a * (1 - exp(-b*x)), x >= 0."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def fit(spec: dict) -> dict:
    """Minimize squared residuals, eliminating a analytically at each b."""
    if not isinstance(spec, dict):
        raise ValueError("expected an object")

    def pair(row):
        return (isinstance(row, (list, tuple)) and len(row) == 2
                and all(type(v) in (float, int) and math.isfinite(v) for v in row))

    rows = spec.get("rows")
    a_box, b_box = spec.get("a_bounds"), spec.get("b_bounds")
    if not all(pair(box) and 0 <= box[0] < box[1] for box in (a_box, b_box)):
        raise ValueError("supply finite, increasing nonnegative a_bounds and b_bounds")
    if (not isinstance(rows, (list, tuple)) or len(rows) < 2
            or any(not pair(r) or r[0] < 0 for r in rows)
            or len({x for x, _ in rows if x > 0}) < 2):
        raise ValueError("expected [x,y] rows with x >= 0 and two distinct positive x values")

    def evaluate(t):
        b = b_box[0] + (b_box[1] - b_box[0])*t
        basis = [-math.expm1(-b*x) for x, _ in rows]
        norm = sum(u*u for u in basis)
        a = sum(u*y for u, (_, y) in zip(basis, rows))/norm if norm else a_box[0]
        a = min(a_box[1], max(a_box[0], a))
        rss = sum((a*u-y)**2 for u, (_, y) in zip(basis, rows))
        if not math.isfinite(rss):
            raise ValueError("non-finite residual sum of squares")
        return rss, t, a, b

    lo, hi = 0., 1.
    ratio = (math.sqrt(5)-1)/2
    left, right = evaluate(1-ratio), evaluate(ratio)
    best = min(left, right, evaluate(lo), evaluate(hi))
    calls = 4
    while hi-lo > 1e-12:
        if left[0] < right[0]:
            hi, right = right[1], left
            left = evaluate(hi-ratio*(hi-lo))
        else:
            lo, left = left[1], right
            right = evaluate(lo+ratio*(hi-lo))
        calls += 1
        best = min(best, left, right)
    rss, _, a, b = best
    return {"a": a, "b": b, "rss": rss, "evaluations": calls,
            "model": "a*(1-exp(-b*x))", "observations": len(rows),
            "scope": "bounded fit assuming a unimodal profile; no global guarantee"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    args = parser.parse_args()
    try:
        result = fit(json.loads(args.spec.read_text(encoding="utf-8")))
        print(json.dumps(result, indent=2, allow_nan=False))
    except (ValueError, OSError, ArithmeticError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
