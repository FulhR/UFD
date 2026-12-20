"""Solve or check a rational feasibility batch. Verification never runs elimination."""
from __future__ import annotations

import argparse
import json
from fractions import Fraction
from pathlib import Path

if __package__:
    from . import ufd_certificate, ufd_models, ufd_reformulate, ufd_reduce
else:
    import ufd_certificate, ufd_models, ufd_reformulate, ufd_reduce

EXAMPLE = Path(__file__).resolve().parents[1]/"templates"/"certify.example.json"
SCHEMA = "ufd.feasibility.v1"
SCOPES = {
    "auto": "A single decision vector must satisfy every constraint throughout the declared parameter box.",
    "shared_control": "One bounded control for the listed linear scenarios only.",
    "gain_interval": "One linear selector for all signed targets and gains in the declared static intervals.",
    "beam_balance": "Planar outgoing ideal beams only. No torque, stability, source or gravity model.",
}


def _gain_problem(spec):
    """Reduce a continuum to endpoint tests at the largest positive target."""
    keys = ("gain_min", "gain_max", "target_radius", "control_limit", "tolerance")
    if not isinstance(spec, dict) or set(spec) != set(keys):
        raise ValueError("gain_interval requires " + ", ".join(keys))
    a, b, t, u, eps = (ufd_models._number(spec[k]) for k in keys)
    if not (0 < a <= b and t > 0 and u >= 0 and eps >= 0):
        raise ValueError("require 0 < a <= b, T > 0 and nonnegative limit and tolerance")
    slope = min(u/t, 2/(a+b))
    optimum = max(t-a*u, t*(b-a)/(a+b))
    if max(abs(k*slope-1)*t for k in (a, b)) != optimum or slope*t > u:
        raise ArithmeticError("analytic slope failed the independent endpoint check")
    # Preserve original lexical forms, so tiny decimal inputs are never rounded.
    reduced = {
        "bounds": [[-u, u]],
        "tolerance": spec["tolerance"],
        "scenarios": [{"matrix": [[spec[k]]], "target": [spec["target_radius"]]}
                      for k in ("gain_min", "gain_max")],
    }
    return reduced, {"optimal_slope": str(slope), "minimum_error": str(optimum),
                     "tolerance_sufficient": eps >= optimum}


def _evaluate(case, proof=None, *, checking=False, reduction=None):
    tool, spec = case["tool"], case["input"]
    if not isinstance(tool, str) or tool not in SCOPES:
        raise ValueError("unsupported tool")
    model, analytic = tool, None
    if tool == "gain_interval":
        spec, analytic = _gain_problem(spec)
        model = "shared_control"
    if model == "auto":
        A, b, names, labels = ufd_reformulate.build(spec)
    else:
        A, b, names, labels = ufd_models.build(model, spec)
    kept = list(range(len(A)))
    if model == "auto":
        if checking:
            ufd_reduce.verify_reduction(A, b, reduction)
        else:
            reduction = ufd_reduce.reduce_rows(A, b)
        kept = reduction["kept"]
    if not checking:
        if __package__:
            from .ufd_linear import solve
        else:
            from ufd_linear import solve
        proof = solve([A[i] for i in kept], [b[i] for i in kept])
        if proof["status"] == "infeasible" and len(kept) != len(A):
            # Lift the contradiction into the full, original row order.
            weights = ["0"] * len(A)
            for index, value in zip(kept, proof["multipliers"]):
                weights[index] = value
            proof["multipliers"] = weights
    audit = ufd_certificate.check(A, b, proof)
    result = {
        "scope": SCOPES[tool], "variables": names, "row_labels": labels,
        "certificate": proof, "audit": audit,
    }
    if model == "auto":
        result["reduction"] = reduction
        result["linear_form"] = {"A": [list(map(str, row)) for row in A],
                                 "b": list(map(str, b)), "relation": "<="}
    if analytic is not None:
        if audit["checked"] and (proof["status"] == "feasible") != analytic["tolerance_sufficient"]:
            raise ValueError("analytic and algebraic decisions differ")
        if proof["status"] == "feasible":
            # Any point at target T extends by homogeneity to every |t| <= T.
            analytic["witness_slope"] = str(Fraction(proof["witness"][0]) /
                                             ufd_models._number(case["input"]["target_radius"]))
        result["interval"] = analytic
    return result


def _batch(spec, previous=None):
    if not isinstance(spec, dict) or set(spec) != {"cases"}:
        raise ValueError("expected a cases list")
    if not isinstance(spec["cases"], list) or not 1 <= len(spec["cases"]) <= 100:
        raise ValueError("expected 1 to 100 cases")
    results = {}
    for case in spec["cases"]:
        if not isinstance(case, dict) or set(case) != {"id", "tool", "input"}:
            raise ValueError("each case needs id, tool and input")
        name = case["id"]
        if (not isinstance(name, str) or not name.strip() or len(name) > 120
                or not name.isprintable() or name in results):
            raise ValueError("supply unique printable case identifiers")
        try:
            proof = None if previous is None else previous["results"][name]["certificate"]
            reduction = (previous["results"][name]["reduction"]
                         if previous is not None and case["tool"] == "auto" else None)
            results[name] = _evaluate(case, proof, checking=previous is not None, reduction=reduction)
        except (KeyError, TypeError, ValueError, ArithmeticError) as exc:
            raise ValueError(f"{name}: {exc}") from exc
    return {"schema": SCHEMA, "spec": spec, "results": results}


def analyze(spec):
    return _batch(spec)


def verify(spec, report):
    """Require an external problem, then rebuild rows and check without the solver."""
    if not isinstance(report, dict):
        raise ValueError("expected a JSON report")
    expected = _batch(spec, previous=report)
    if json.dumps(report, sort_keys=True, allow_nan=False) != json.dumps(expected, sort_keys=True, allow_nan=False):
        raise ValueError("report metadata or original problem differs")
    return all(row["audit"]["checked"] for row in expected["results"].values())


def load(path):
    class DecimalToken(str):
        pass

    def unique(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("duplicate field")
        if isinstance(fields.get("id"), DecimalToken):
            raise ValueError("numeric identifier")
        return fields

    def reject(value):
        raise ValueError(f"nonfinite literal {value}")

    def normalize(item):
        if isinstance(item, dict):
            return {k: normalize(v) for k, v in item.items()}
        if isinstance(item, list):
            return [normalize(v) for v in item]
        return str(item) if isinstance(item, DecimalToken) else item

    return normalize(json.loads(path.read_text(encoding="utf-8-sig"), parse_float=DecimalToken,
                                parse_constant=reject, object_pairs_hook=unique))


def summary(report):
    for name, row in report["results"].items():
        proof, audit = row["certificate"], row["audit"]
        if proof["status"] == "feasible":
            detail = "factible | " + ", ".join(f"{k}={v}" for k, v in zip(row["variables"], proof["witness"]))
        elif proof["status"] == "infeasible":
            detail = "incompatible | contradicción 0 <= " + audit["combined_right"]
        else:
            detail = "inconcluso | " + proof["reason"]
        if "reduction" in row:
            detail += f" | filas {len(row['row_labels'])} -> {len(row['reduction']['kept'])}"
        if "interval" in row:
            detail += " | error mínimo " + row["interval"]["minimum_error"]
        print(name, "-", detail)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path, nargs="?", default=EXAMPLE)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--verify", type=Path, help="verify against the supplied spec or default template")
    group.add_argument("--out", type=Path, help="create a new report")
    args = parser.parse_args()
    try:
        spec = load(args.spec)
        if args.verify:
            complete = verify(spec, load(args.verify))
            print("VERIFIED" if complete else "INCOMPLETE")
        else:
            report = analyze(spec)
            complete = verify(spec, report)
            if args.out:
                content = json.dumps(report, indent=2, allow_nan=False)
                with args.out.open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(content + "\n")
            summary(report)
        return 0 if complete else 1
    except (OSError, ValueError, ArithmeticError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
