#!/usr/bin/env python3
"""Validate and initialize evidence-first UFD research plans. Standard library only."""
import argparse
import json
import sys
from pathlib import Path

try:
    from .ufd_evidence import empty_graph, load_graph, validate_graph
except ImportError:
    from ufd_evidence import empty_graph, load_graph, validate_graph

STATUSES = {"proposed", "written", "executed", "observed", "verified", "failed"}
REQUIRED = {
    "title": str, "question": str, "objective": str, "domains": list,
    "constraints": list, "baseline": str, "success_criteria": list,
    "failure_criteria": list, "hypotheses": list
}


def validate(plan):
    if not isinstance(plan, dict):
        return ["plan root must be an object"]
    errors = []
    for key, expected_type in REQUIRED.items():
        if key not in plan:
            errors.append("missing: " + key)
        elif not isinstance(plan[key], expected_type):
            errors.append("wrong type: " + key)
    for key in ("title", "question", "objective", "baseline"):
        if isinstance(plan.get(key), str) and not plan[key].strip():
            errors.append("empty: " + key)
    hypotheses = plan.get("hypotheses", [])
    if isinstance(hypotheses, list):
        if len(hypotheses) < 2:
            errors.append("at least two rival hypotheses (including a null/baseline explanation) are required")
        seen = set()
        for index, hypothesis in enumerate(hypotheses):
            if not isinstance(hypothesis, dict):
                errors.append("hypotheses[" + str(index) + "] must be an object")
                continue
            for key in ("id", "mechanism", "prediction", "discriminating_test", "status"):
                if not hypothesis.get(key):
                    errors.append("hypotheses[" + str(index) + "] missing " + key)
            status = hypothesis.get("status")
            if status and (not isinstance(status, str) or status not in STATUSES):
                errors.append("invalid status for hypothesis " + str(index))
            identifier = hypothesis.get("id")
            if not isinstance(identifier, (str, int)) or isinstance(identifier, bool):
                errors.append("hypotheses[" + str(index) + "] id must be a string or integer")
            else:
                if identifier in seen:
                    errors.append("duplicate hypothesis id: " + str(identifier))
                seen.add(identifier)
    for key in ("domains", "success_criteria", "failure_criteria"):
        value = plan.get(key)
        if not isinstance(value, list) or not value:
            errors.append(key + " must be a non-empty list")
        elif any(not isinstance(item, str) or not item.strip() for item in value):
            errors.append(key + " entries must be non-empty strings")
    if isinstance(plan.get("constraints"), list) and any(not isinstance(x, str) or not x.strip() for x in plan["constraints"]):
        errors.append("constraints entries must be non-empty strings")
    return errors


def init(plan_path, out):
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    errors = validate(plan)
    if errors:
        raise ValueError("\n".join(errors))
    root = Path(out)
    root.mkdir(parents=True, exist_ok=False)
    (root / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "claims.json").write_text(json.dumps(empty_graph(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "decisions.md").write_text(
        "# Decision log\n\nAppend dated decisions, including rejected paths and reasons.\n",
        encoding="utf-8",
    )
    (root / "README.md").write_text(
        "# " + plan["title"] + "\n\nCreated by UFD engine. Initial state: PROPOSED. No hypothesis has been validated.\n",
        encoding="utf-8",
    )
    return root


def report(path):
    root = Path(path)
    plan = json.loads((root / "plan.json").read_text(encoding="utf-8"))
    plan_errors = validate(plan)
    graph = load_graph(root / "claims.json")
    graph_errors = validate_graph(graph)
    print("# " + plan["title"])
    print("\nQuestion: " + plan["question"])
    print("\nDomains: " + ", ".join(plan["domains"]))
    print("\nPlan validation: " + ("PASS" if not plan_errors else "FAIL"))
    for error in plan_errors:
        print("- " + error)
    print("\nHypotheses: " + str(len(plan["hypotheses"])))
    for hypothesis in plan["hypotheses"]:
        print("- " + str(hypothesis.get("id", "?")) + " [" + str(hypothesis.get("status", "untyped")) + "] " + str(hypothesis.get("mechanism", "")))
    print("\nEvidence graph validation: " + ("PASS" if not graph_errors else "FAIL"))
    print("Claims: " + str(len(graph.get("claims", []))))
    print("Evidence records: " + str(len(graph.get("evidence", []))))
    print("Relations: " + str(len(graph.get("relations", []))))
    for error in graph_errors:
        print("- " + error)
    print("\nImportant: valid plans and well-formed evidence links do not prove any scientific claim.")
    return 0 if not plan_errors and not graph_errors else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    validate_parser = sub.add_parser("validate")
    validate_parser.add_argument("plan")
    init_parser = sub.add_parser("init")
    init_parser.add_argument("plan")
    init_parser.add_argument("workspace")
    report_parser = sub.add_parser("report")
    report_parser.add_argument("workspace")
    args = parser.parse_args()
    try:
        if args.cmd == "validate":
            plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
            errors = validate(plan)
            print("VALID" if not errors else "INVALID")
            for error in errors:
                print("- " + error)
            return 0 if not errors else 1
        if args.cmd == "init":
            print(init(args.plan, args.workspace))
            return 0
        return report(args.workspace)
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
