"""Run a reproducible batch of scoped mathematical checks from a JSON model."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

if __package__:
    from . import ufd_momentum, ufd_regularity, ufd_spectral, ufd_stability
else:
    import ufd_momentum, ufd_regularity, ufd_spectral, ufd_stability

TOOLS = {"regularity": ufd_regularity, "momentum": ufd_momentum,
         "spectral": ufd_spectral, "stability": ufd_stability}
EXAMPLE = Path(__file__).resolve().parents[1] / "templates" / "inquiry.example.json"
LABELS = {
    "inconclusive": "inconcluso",
    "conditional_obstruction": "obstrucción bajo los supuestos declarados",
    "below_target": "el canal supuesto queda por debajo del objetivo",
    "target_met": "el canal supuesto alcanza el objetivo",
    "bounds_only": "cotas calculadas sin objetivo",
    "excluded_under_assumptions": "potencia insuficiente en el régimen declarado",
    "not_equilibrium": "el gradiente descarta el equilibrio",
    "negative_curvature": "curvatura negativa",
    "strict_local_minimum": "mínimo local estricto",
    "equilibrium_unknown": "falta comprobar el equilibrio",
    "locally_asymptotically_stable": "estabilidad local en el modelo mecánico supuesto",
}


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)


def analyze(spec: dict) -> dict:
    if not isinstance(spec, dict) or set(spec) != {"cases"}:
        raise ValueError("expected one cases list")
    if not isinstance(spec["cases"], list) or not 1 <= len(spec["cases"]) <= 100:
        raise ValueError("supply 1 to 100 cases")
    reports = {}
    sources = [Path(__file__)]
    for case in spec["cases"]:
        if not isinstance(case, dict) or set(case) != {"id", "tool", "input"}:
            raise ValueError("each case requires exactly id, tool and input")
        name, tool = case["id"], case["tool"]
        if (not isinstance(name, str) or not name.strip() or len(name) > 120
                or not name.isprintable() or name in reports):
            raise ValueError("expected unique printable case identifiers")
        if not isinstance(tool, str) or tool not in TOOLS:
            raise ValueError(f"unknown tool in {name}")
        sources.append(Path(TOOLS[tool].__file__))
        try:
            reports[name] = TOOLS[tool].analyze(case["input"])
        except (TypeError, ArithmeticError, ValueError) as error:
            raise ValueError(f"{name}: {error}") from error
    return {
        "schema": "ufd.inquiry.v1",
        "spec": spec,
        "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in set(sources)},
        "results": reports,
        "scope": "Each result applies only to its stated model. No automatic proof of the parent problem.",
    }


def verify(report):
    if not isinstance(report, dict) or "spec" not in report:
        raise ValueError("missing report specification")
    if canonical(report) != canonical(analyze(report["spec"])):
        raise ValueError("source or replay mismatch")


def summary(report):
    lines = []
    for name, result in report["results"].items():
        line = f"{name} — {LABELS[result['status']]}"
        if "lower_bits_per_use" in result:
            line += f" [{result['lower_bits_per_use']}, {result['upper_bits_per_use']}] bits/uso"
        if result.get("bound_applies"):
            floor = result["photon_power_floor_w"]
            line += f" (mínimo {floor:.9g} W)" if floor is not None else " (sin empuje axial)"
        if result.get("unmet_or_unconfirmed"):
            line += " — " + ", ".join(result["unmet_or_unconfirmed"])
        lines.append(line)
    lines.append("Cada conclusión se limita a su modelo. El problema general requiere revisión.")
    return "\n".join(lines)


def load(path):
    def unique(pairs):
        values = dict(pairs)
        if len(values) != len(pairs):
            raise ValueError("duplicate JSON field")
        return values

    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path, nargs="?")
    parser.add_argument("--out", type=Path, help="create a new JSON report")
    parser.add_argument("--verify", type=Path, help="replay a saved report")
    parser.add_argument("--json", action="store_true", help="print full report")
    args = parser.parse_args()
    if args.verify and (args.spec or args.out or args.json):
        parser.error("use --verify by itself")
    try:
        if args.verify:
            verify(load(args.verify))
            print("VERIFIED")
            return 0
        report = analyze(load(args.spec or EXAMPLE))
        payload = json.dumps(report, indent=2, sort_keys=True, allow_nan=False)
        if args.out:
            with args.out.open("x", encoding="utf-8", newline="\n") as out:
                out.write(payload + "\n")
        print(payload if args.json else summary(report))
        return 0
    except (ValueError, OSError, ArithmeticError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
