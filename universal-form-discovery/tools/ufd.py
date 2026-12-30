#!/usr/bin/env python3
"""One entry point for every reproducible Arje tool, with JSON answers for any agent.

  ufd.py list                               what exists, when to use it and an example
  ufd.py run TOOL SPEC --out ARTIFACT       run a tool and save its artifact
  ufd.py verify ARTIFACT [--spec SPEC]      recognize the artifact and check it

Exit codes: 0 done, 1 undecided or not verified, 2 invalid input or failed tool.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, NamedTuple

try:
    from . import ufd_memory
except ImportError:
    import ufd_memory

HERE = Path(__file__).resolve().parent


class Tool(NamedTuple):
    script: str
    schemas: tuple[str, ...]
    example: str
    use: str
    evidence: str
    run: tuple[str, ...] = ("run", "{spec}", "--out", "{out}")
    verify: tuple[str, ...] = ("verify", "{artifact}")
    word: str = "VERIFIED"
    audit: str | None = None  # A checker that shares no code with the tool.


_PLAIN = ("{spec}", "--out", "{out}")
TOOLS = {
    "outcome": Tool("ufd_outcome.py", ("ufd.outcome.v1",), "outcome.example.json",
                    "Start here when nobody has chosen the technology: go from a wanted result to different principles, "
                    "find what limits the best one and what all of them take for granted",
                    "consequences of the agent's own formulas and measurements"),
    "solve": Tool("ufd_solve.py", ("ufd.solve.v1",), "solve.example.json",
                  "Decide whether bounded variables can satisfy rational constraints, or enclose an optimum",
                  "exact certificate, or undecided", audit="ufd_audit.py"),
    "certify": Tool("ufd_certify.py", ("ufd.feasibility.v1",), "reformulate.example.json",
                    "Solve affine constraints over a whole box of parameters, or find the exact worth of a sensor, "
                    "the gentlest control or a balance of force and torque",
                    "exact certificate, or inconclusive", _PLAIN, ("{spec}", "--verify", "{artifact}")),
    "inquiry": Tool("ufd_inquiry.py", ("ufd.inquiry.v1",), "inquiry.example.json",
                    "Check regularity, channel capacity, radiation recoil or stability assumptions",
                    "conditional results", _PLAIN, ("--verify", "{artifact}")),
    "transform": Tool("ufd_transform.py", ("ufd.transform-discovery.v1",), "transform-discovery.example.json",
                      "Find a reformulation that makes an explicit objective easier to optimize",
                      "measured advantage"),
    "search": Tool("ufd_search.py", ("ufd.search.run.v1", "ufd.search.compare.v1"), "optimization.example.json",
                   "Optimize one bounded objective", "best candidate found"),
    "portfolio": Tool("ufd_orchestrator.py", ("ufd.autonomous-integration.v2",),
                      "autonomous-integration.example.json",
                      "Share a budget between random search and differential evolution", "best candidate found"),
    "pareto": Tool("ufd_pareto.py", ("ufd.pareto.run.v1", "ufd.pareto.compare.v1"), "pareto-search.example.json",
                   "Trade off two objectives", "nondominated candidates found"),
    "diversity": Tool("ufd_qd.py", ("ufd.qd.run.v1", "ufd.qd.compare.v1"), "quality-diversity-search.example.json",
                      "Keep good candidates that behave differently", "archive of candidates found"),
    "symbolic": Tool("ufd_symbolic.py", ("ufd.symbolic.run.v1", "ufd.symbolic.compare.v1"), "symbolic-discovery.example.json",
                     "Find equations that fit observations", "candidate equations and holdout errors"),
    "law": Tool("ufd_evolve.py", ("ufd.evolve.law.v1",), "evolve-law.example.json",
                "Recover a short law from a table of numbers and see how each part was reached",
                "law of the supplied rows, with its genealogy", word="VERIFIED:"),
    "deviation": Tool("ufd_deviation.py", ("ufd.deviation.v1",), "deviation.example.json",
                      "Compare measurements with the accepted theory: is there behaviour that it does not explain, or is it an instrument, a drift or chance? "
                      "Needs NumPy and SciPy",
                      "candidate deviation with its chance level, never a confirmed discovery", word="VERIFIED:"),
    "uses": Tool("ufd_uses.py", ("ufd.uses.v1",), "uses.example.json",
                 "Go from a known phenomenon to new uses: chain effects, and test each use against its best rival with uncertain data",
                 "consequences of the agent's own formulas and searches", word="VERIFIED:"),
    "matter": Tool("ufd_matter.py", ("ufd.matter.v1",), "matter.example.json",
                   "Is an invented compound more stable than every mixture of the known phases listed?",
                   "exact comparison of the energies given, never proof that the compound exists", word="VERIFIED:"),
    "loading": Tool("ufd_loading.py", ("ufd.loading.v1",), "vehicle-loading.example.json",
                    "Fill a vehicle with boxes", "checked loading plan, optimal only if it says so", word="VERIFIED:"),
    "representations": Tool("ufd_representations.py", ("ufd.representation-tournament.v1",),
                            "representation-tournament.example.json",
                            "Compare coordinate maps for sampling a box", "measured comparison", word="PASS"),
    "freeform": Tool("ufd_freeform.py", ("ufd.freeform.v1",), "freeform.example.json",
                     "Find the shape of a field and its sources from a linear physical law, without giving any shape",
                     "best shape found, with a certified bound for vacuum fields", word="VERIFIED:"),
    "maxmin": Tool("ufd_maxmin.py", ("ufd.maxmin.v1",), "maxmin.example.json",
                   "Make a field strong everywhere it is wanted while it stays below a limit elsewhere. Needs NumPy",
                   "best shape found", word="VERIFIED:"),
    "reality": Tool("ufd_reality.py", ("ufd.reality.v1",), "reality.example.json",
                    "Label an advantage: does it survive realistic physics, finer meshes and small changes?",
                    "label that follows from the supplied scores", _PLAIN, ("{spec}", "--verify", "{artifact}")),
    "simulate": Tool("ufd_simulate.py", ("ufd.simulate.v1",), "simulate-motion.example.json",
                     "Calculate what a physical case does: motion, coils and magnets, light, frames, steady fields, slow flow or quantum states. "
                     "Four of the seven models need NumPy and SciPy",
                     "values with an error bar for the arithmetic, and whether the model applies", word="VERIFIED:"),
}


def catalog() -> dict[str, Any]:
    return {"tools": {name: {"use_when": t.use, "evidence": t.evidence, "independent_check": t.audit and "tools/" + t.audit,
                             "script": "tools/" + t.script,
                             "example": "templates/" + t.example} for name, t in TOOLS.items()},
            "related": {"begin": "tools/ufd_begin.py writes the problem from an ordinary simulator and a description",
                        "rivals": "tools/ufd_rivals.py PROBLEM.py finds the kinds of rival that nobody proposed",
                        "investigate": "tools/ufd_investigate.py FIELD.py --out FOLDER chooses a question, proposes rivals, searches, audits and concludes",
                        "redteam": "tools/ufd_redteam.py CASE.py attacks a claimed advantage: optimizes the rival and looks for usual mistakes",
                        "memory": "tools/ufd_memory.py stores, searches and compares outcomes",
                        "protocol": "tools/ufd_protocol.py freezes a plan before an experiment",
                        "evidence": "tools/ufd_evidence.py links claims to reviewed sources"}}


def _call(script: str, pattern: tuple[str, ...], **paths: Path) -> tuple[int, str, str]:
    command = [sys.executable, str(HERE / script)]
    command += [part.format(**{k: str(v) for k, v in paths.items()}) if part.startswith("{") else part
                for part in pattern]
    done = subprocess.run(command, capture_output=True, text=True, check=False, encoding="utf-8",
                          errors="replace")
    return done.returncode, done.stdout, done.stderr


def _schema(path: Path) -> str:
    data = json.loads(path.read_text(encoding="utf-8"))
    found = data.get("schema", data.get("schema_version")) if isinstance(data, dict) else None
    if not isinstance(found, str):
        raise ValueError("the file has no Arje schema")
    return found


def recognize(path: Path) -> str:
    schema = _schema(path)
    for name, tool in TOOLS.items():
        if schema in tool.schemas:
            return name
    raise ValueError("no registered tool produces " + schema[:80])


def _toolkit() -> str:
    """Identify the code, because a changed tool can give a different result."""
    return ufd_memory.sha256({p.name: ufd_memory.file_sha256(p) for p in sorted(HERE.glob("*.py"))})


def _recall(memory: Path, name: str, conditions: dict[str, Any], spec: Path) -> Path | None:
    """Return a stored artifact of the same tool, code and specification that still verifies."""
    for record in ufd_memory.load_records(memory):
        if record["record_type"] != name or record.get("conditions") != conditions:
            continue
        stored = memory / "artifacts" / (record["source_artifact_sha256"] + ".json")
        if stored.is_file():
            if ufd_memory.file_sha256(stored) != record["source_artifact_sha256"]:
                raise ValueError("stored artifact differs from its record: " + stored.name)
            if verify(stored, spec)["verified"]:
                return stored
    return None


def _store(memory: Path, name: str, conditions: dict[str, Any], spec: Any, out: Path) -> list[dict[str, Any]]:
    payload = out.read_bytes()
    digest = ufd_memory.file_sha256(out)
    folder = memory / "artifacts"
    folder.mkdir(parents=True, exist_ok=True)
    partial = folder / f".{digest}.{os.getpid()}.tmp"
    partial.write_bytes(payload)
    os.replace(partial, folder / (digest + ".json"))

    def text(field, limit, default):
        value = spec.get(field) if isinstance(spec, dict) else None
        return value if isinstance(value, str) and value.strip() and len(value) <= limit else default

    # A candidate or a measurement neither supports nor refutes the question.
    return ufd_memory.add_record(memory, {
        "record_type": name, "domain": text("domain", 120, name),
        "question": text("question", 2000, f"{name} {conditions['spec_sha256']}"),
        "conditions": conditions, "outcome": "inconclusive", "source_artifact_sha256": digest,
        "notes": "evidence: " + TOOLS[name].evidence})["conflicts"]


def run(name: str, spec: Path, out: Path, memory: Path | None = None) -> dict[str, Any]:
    if out.exists():
        raise ValueError("output already exists: " + str(out))
    pattern, paths, conditions, conflicts = TOOLS[name].run, {}, None, []
    if memory is not None and name == "solve":
        # The engine keeps its own records: it also resumes unfinished proofs.
        pattern, paths = pattern + ("--memory", "{memory}"), {"memory": memory.resolve()}
    elif memory is not None:
        conditions = {"spec_sha256": ufd_memory.file_sha256(spec), "toolkit_sha256": _toolkit()}
        stored = _recall(memory, name, conditions, spec)
        if stored is not None:
            with out.open("xb") as stream:
                stream.write(stored.read_bytes())
            return {"tool": name, "status": "done", "source": "memory", "artifact": str(out),
                    "evidence": TOOLS[name].evidence, "conflicts": [], "summary": "", "error": ""}
    code, printed, error = _call(TOOLS[name].script, pattern, **paths, spec=spec.resolve(), out=out.resolve())
    saved = out.is_file()
    status = "failed" if not saved or code not in (0, 1) else "done" if code == 0 else "undecided"
    if conditions is not None and status == "done":
        conflicts = _store(memory, name, conditions, ufd_memory._load_json(spec), out)
    return {"tool": name, "status": status, "source": "computed", "artifact": str(out) if saved else None,
            "evidence": TOOLS[name].evidence, "conflicts": conflicts, "summary": printed.strip()[-4000:],
            "error": error.strip()[-2000:]}


def verify(artifact: Path, spec: Path | None = None) -> dict[str, Any]:
    name = recognize(artifact)
    pattern = TOOLS[name].verify
    if "{spec}" in pattern and spec is None:
        raise ValueError(f"{name} artifacts are checked against the original problem: add --spec")
    paths = {"artifact": artifact.resolve()}
    if spec is not None:
        paths["spec"] = spec.resolve()
    code, printed, error = _call(TOOLS[name].script, pattern, **paths)
    # The exact word is required, so a changed tool cannot pass by exiting quietly.
    words = printed.split()
    verified = code == 0 and TOOLS[name].word in words and "NOT" not in words
    result = {"tool": name, "verified": verified, "independently_verified": None,
              "summary": printed.strip()[-4000:], "error": error.strip()[-2000:]}
    if TOOLS[name].audit:
        audit = ("{artifact}",) if spec is None else ("{artifact}", "--spec", "{spec}")
        code, printed, error = _call(TOOLS[name].audit, audit, **paths)
        agreed = code == 0 and printed.startswith("VERIFIED")
        result.update(independently_verified=agreed, verified=verified and agreed)
        if not agreed:
            result["error"] = (result["error"] + " Independent check: " + error.strip()[-2000:]).strip()
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    go = sub.add_parser("run")
    go.add_argument("tool", choices=TOOLS)
    go.add_argument("spec", type=Path)
    go.add_argument("--out", type=Path, required=True)
    go.add_argument("--memory", type=Path, help="reuse and store results in this directory")
    check = sub.add_parser("verify")
    check.add_argument("artifact", type=Path)
    check.add_argument("--spec", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "list":
            output, code = catalog(), 0
        elif args.command == "run":
            output = run(args.tool, args.spec, args.out, args.memory)
            code = {"done": 0, "undecided": 1, "failed": 2}[output["status"]]
        else:
            output = verify(args.artifact, args.spec)
            code = int(not output["verified"])
    except (OSError, ValueError) as exc:
        output, code = {"status": "failed", "error": str(exc)}, 2
    print(json.dumps(output, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
