#!/usr/bin/env python3
"""Validate and initialize evidence-first Arje research plans. Standard library only."""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from .ufd_evidence import empty_graph, load_graph, validate_graph, report as evidence_report
    from .ufd_workspace import events as load_events, verify as verify_ledger
except ImportError:
    from ufd_evidence import empty_graph, load_graph, validate_graph, report as evidence_report
    from ufd_workspace import events as load_events, verify as verify_ledger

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
        "# " + plan["title"] + "\n\nCreated by Arje engine. Initial state: PROPOSED. No hypothesis has been validated.\n",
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




def _workspace_file(root, name):
    """Resolve a workspace file and reject symlink escapes."""
    base = Path(root).resolve()
    candidate = base / name
    resolved = candidate.resolve()
    try:
        resolved.relative_to(base)
    except ValueError as exc:
        raise ValueError("workspace file resolves outside project root: " + name) from exc
    return resolved


def build_dossier(path):
    """Build a Markdown snapshot from the project plan and recorded research artifacts."""
    root = Path(path).resolve()
    plan_path = _workspace_file(root, "plan.json")
    claims_path = _workspace_file(root, "claims.json")
    if not plan_path.is_file():
        raise FileNotFoundError("research plan does not exist: " + str(plan_path.name))
    if not claims_path.is_file():
        raise FileNotFoundError("evidence graph does not exist: " + str(claims_path.name))

    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if not isinstance(plan, dict):
        raise ValueError("research plan root must be a JSON object")
    plan_errors = validate(plan)
    graph = load_graph(claims_path)
    graph_errors = validate_graph(graph)

    ledger_path = _workspace_file(root, "events.jsonl")
    ledger_events = []
    if ledger_path.is_file():
        try:
            ledger_events = load_events(root)
            ledger_ok, bad_event = verify_ledger(root)
            ledger_status = "PASS" if ledger_ok else "FAIL at event " + str(bad_event)
        except (OSError, ValueError, TypeError, AttributeError, KeyError, json.JSONDecodeError) as exc:
            ledger_status = "FAIL to parse ledger: " + str(exc)
    else:
        ledger_status = "NOT PRESENT"

    try:
        graph_report = evidence_report(graph)
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        graph_report = "# Evidence graph report unavailable\n\nReport error: " + str(exc)

    stamp = datetime.now(timezone.utc).isoformat()
    overall = not plan_errors and not graph_errors and ledger_status in {"PASS", "NOT PRESENT"}
    lines = [
        "# Research dossier — " + str(plan.get("title", "Untitled research")),
        "",
        "- Generated (UTC): " + stamp,
        "- Workspace: project root (paths are relative to this dossier)",
        "- Dossier checks: " + ("PASS" if overall else "FAIL"),
        "",
        "## Research question",
        "",
        str(plan.get("question", "")),
        "",
        "## Objective and baseline",
        "",
        "**Objective:** " + str(plan.get("objective", "")),
        "",
        "**Baseline:** " + str(plan.get("baseline", "")),
        "",
        "## Domains",
        "",
    ]
    domains = plan.get("domains", [])
    if isinstance(domains, list):
        lines.extend("- " + str(item) for item in domains)
    else:
        lines.append("- Invalid domains field type: " + type(domains).__name__)
    lines.extend(["", "## Constraints", ""])
    constraints = plan.get("constraints", [])
    if isinstance(constraints, list):
        lines.extend("- " + str(item) for item in constraints)
    lines.extend(["", "## Predeclared success criteria", ""])
    success = plan.get("success_criteria", [])
    if isinstance(success, list):
        lines.extend("- " + str(item) for item in success)
    lines.extend(["", "## Predeclared failure criteria", ""])
    failure = plan.get("failure_criteria", [])
    if isinstance(failure, list):
        lines.extend("- " + str(item) for item in failure)
    lines.extend(["", "## Rival hypotheses", ""])
    hypotheses = plan.get("hypotheses", [])
    if isinstance(hypotheses, list):
        for hypothesis in hypotheses:
            if not isinstance(hypothesis, dict):
                lines.extend(["### Invalid hypothesis entry", "", str(hypothesis), ""])
                continue
            lines.extend([
                "### " + str(hypothesis.get("id", "?")) + " — " + str(hypothesis.get("status", "unknown")),
                "",
                "**Mechanism:** " + str(hypothesis.get("mechanism", "")),
                "",
                "**Prediction:** " + str(hypothesis.get("prediction", "")),
                "",
                "**Discriminating test:** " + str(hypothesis.get("discriminating_test", "")),
                "",
            ])
    lines.extend(["## Plan validation", "", "Status: " + ("PASS" if not plan_errors else "FAIL")])
    lines.extend("- " + error for error in plan_errors)
    lines.extend(["", "## Evidence graph", "", graph_report, ""])
    lines.extend(["## Decision log", ""])
    decision_path = _workspace_file(root, "decisions.md")
    if decision_path.is_file():
        decision_text = decision_path.read_text(encoding="utf-8").strip()
        lines.append(decision_text if decision_text else "(empty)")
    else:
        lines.append("(not present)")
    lines.extend(["", "## Core file inventory", ""])
    for filename in ("plan.json", "claims.json", "decisions.md", "events.jsonl"):
        file_path = _workspace_file(root, filename)
        if file_path.is_file():
            raw = file_path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            lines.append("- " + filename + " | bytes=" + str(len(raw)) + " | sha256=" + digest)
        else:
            lines.append("- " + filename + " | not present")
    lines.extend(["", "## Event ledger", "", "Integrity: " + ledger_status,
                  "", "Recorded events: " + str(len(ledger_events))])
    for event in ledger_events:
        lines.append(
            "- " + str(event.get("seq", "?")) + " [" + str(event.get("status", "?")) + "] "
            + str(event.get("kind", "?")) + ": " + str(event.get("summary", ""))
        )
    lines.extend([
        "",
        "## Interpretation boundary",
        "",
        "This dossier consolidates recorded project artifacts. Core-file hashes identify the exact plan, graph, "
        "decision log and optional ledger bytes included. The inventory is not a complete recursive workspace inventory. "
        "It does not certify source authenticity, scientific validity, replication, model correctness or physical execution. PASS means the "
        "available plan, evidence graph and optional event ledger satisfy their declared structural checks.",
        "",
    ])
    return "\n".join(lines), 0 if overall else 1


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
    dossier_parser = sub.add_parser("dossier")
    dossier_parser.add_argument("workspace")
    dossier_parser.add_argument("--out", help="create a Markdown dossier at a new path; existing files are not overwritten")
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
        if args.cmd == "dossier":
            content, status = build_dossier(args.workspace)
            if args.out:
                output_path = Path(args.out)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                with output_path.open("x", encoding="utf-8") as stream:
                    stream.write(content)
                print(str(output_path))
            else:
                print(content)
            return status
        return report(args.workspace)
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
