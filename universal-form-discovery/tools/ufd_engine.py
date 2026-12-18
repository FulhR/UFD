#!/usr/bin/env python3
"""Validate and initialize evidence-first UFD research plans. Standard library only."""
import argparse, json, re, sys
from pathlib import Path
from datetime import datetime, timezone

STATUSES = {"proposed", "written", "executed", "observed", "verified", "failed"}
REQUIRED = {
    "title": str, "question": str, "objective": str, "domains": list,
    "constraints": list, "baseline": str, "success_criteria": list,
    "failure_criteria": list, "hypotheses": list
}

def validate(plan):
    errors = []
    for key, typ in REQUIRED.items():
        if key not in plan: errors.append("missing: " + key)
        elif not isinstance(plan[key], typ): errors.append("wrong type: " + key)
    for key in ("title", "question", "objective", "baseline"):
        if isinstance(plan.get(key), str) and not plan[key].strip(): errors.append("empty: " + key)
    hs = plan.get("hypotheses", [])
    if isinstance(hs, list):
        if len(hs) < 2: errors.append("at least two rival hypotheses (including a null/baseline explanation) are required")
        ids = set()
        for i, h in enumerate(hs):
            if not isinstance(h, dict): errors.append("hypotheses[" + str(i) + "] must be an object"); continue
            for k in ("id", "mechanism", "prediction", "discriminating_test", "status"):
                if not h.get(k): errors.append("hypotheses[" + str(i) + "] missing " + k)
            if h.get("status") and h["status"] not in STATUSES: errors.append("invalid status for hypothesis " + str(i))
            hid = h.get("id")
            if hid in ids: errors.append("duplicate hypothesis id: " + str(hid))
            ids.add(hid)
    if not isinstance(plan.get("domains"), list) or not plan.get("domains"): errors.append("domains must be a non-empty list")
    if not isinstance(plan.get("success_criteria"), list) or not plan.get("success_criteria"): errors.append("success_criteria must be a non-empty list")
    if not isinstance(plan.get("failure_criteria"), list) or not plan.get("failure_criteria"): errors.append("failure_criteria must be a non-empty list")
    return errors

def init(plan_path, out):
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    errors = validate(plan)
    if errors: raise ValueError("\n".join(errors))
    root = Path(out); root.mkdir(parents=True, exist_ok=False)
    (root / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "claims.json").write_text(json.dumps({"claims": []}, indent=2) + "\n", encoding="utf-8")
    (root / "decisions.md").write_text("# Decision log\n\nAppend dated decisions, including rejected paths and reasons.\n", encoding="utf-8")
    (root / "README.md").write_text("# " + plan["title"] + "\n\nCreated by UFD engine. Initial state: PROPOSED. No hypothesis has been validated.\n", encoding="utf-8")
    return root

def report(path):
    root = Path(path)
    plan = json.loads((root / "plan.json").read_text(encoding="utf-8"))
    errors = validate(plan)
    claims_path = root / "claims.json"
    claims = json.loads(claims_path.read_text(encoding="utf-8")).get("claims", []) if claims_path.exists() else []
    print("# " + plan["title"])
    print("\nQuestion: " + plan["question"])
    print("\nDomains: " + ", ".join(plan["domains"]))
    print("\nPlan validation: " + ("PASS" if not errors else "FAIL"))
    for e in errors: print("- " + e)
    print("\nHypotheses: " + str(len(plan["hypotheses"])))
    for h in plan["hypotheses"]:
        print("- " + h.get("id", "?") + " [" + h.get("status", "untyped") + "] " + h.get("mechanism", ""))
    print("\nClaims recorded: " + str(len(claims)))
    print("\nImportant: a valid plan is a well-formed research proposal, not evidence that any hypothesis is true.")
    return 0 if not errors else 1

def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="cmd", required=True)
    v = s.add_parser("validate"); v.add_argument("plan")
    i = s.add_parser("init"); i.add_argument("plan"); i.add_argument("workspace")
    r = s.add_parser("report"); r.add_argument("workspace")
    a = p.parse_args()
    try:
        if a.cmd == "validate":
            plan = json.loads(Path(a.plan).read_text(encoding="utf-8")); errors = validate(plan)
            print("VALID" if not errors else "INVALID")
            for e in errors: print("- " + e)
            return 0 if not errors else 1
        if a.cmd == "init":
            print(init(a.plan, a.workspace)); return 0
        return report(a.workspace)
    except (OSError, json.JSONDecodeError, ValueError) as e:
        print("ERROR: " + str(e), file=sys.stderr); return 2

if __name__ == "__main__": sys.exit(main())
