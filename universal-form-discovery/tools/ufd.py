#!/usr/bin/env python3
"""One entry point for every reproducible UFD tool, with JSON answers for any agent.

  ufd.py list                               what exists, when to use it and an example
  ufd.py run TOOL SPEC --out ARTIFACT       run a tool and save its artifact
  ufd.py verify ARTIFACT [--spec SPEC]      recognize the artifact and check it

Exit codes: 0 done, 1 undecided or not verified, 2 invalid input or failed tool.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, NamedTuple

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


_PLAIN = ("{spec}", "--out", "{out}")
TOOLS = {
    "solve": Tool("ufd_solve.py", ("ufd.solve.v1",), "solve.example.json",
                  "Decide whether bounded variables can satisfy rational constraints, or enclose an optimum",
                  "exact certificate, or undecided"),
    "certify": Tool("ufd_certify.py", ("ufd.feasibility.v1",), "reformulate.example.json",
                    "Solve affine constraints that must hold over a whole box of parameters",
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
    "representations": Tool("ufd_representations.py", ("ufd.representation-tournament.v1",),
                            "representation-tournament.example.json",
                            "Compare coordinate maps for sampling a box", "measured comparison", word="PASS"),
}


def catalog() -> dict[str, Any]:
    return {"tools": {name: {"use_when": t.use, "evidence": t.evidence, "script": "tools/" + t.script,
                             "example": "templates/" + t.example} for name, t in TOOLS.items()},
            "related": {"memory": "tools/ufd_memory.py stores, searches and compares outcomes",
                        "protocol": "tools/ufd_protocol.py freezes a plan before an experiment",
                        "evidence": "tools/ufd_evidence.py links claims to reviewed sources"}}


def _call(name: str, pattern: tuple[str, ...], **paths: Path) -> tuple[int, str, str]:
    tool = TOOLS[name]
    command = [sys.executable, str(HERE / tool.script)]
    command += [part.format(**{k: str(v) for k, v in paths.items()}) if part.startswith("{") else part
                for part in pattern]
    done = subprocess.run(command, capture_output=True, text=True, check=False, encoding="utf-8",
                          errors="replace")
    return done.returncode, done.stdout, done.stderr


def _schema(path: Path) -> str:
    data = json.loads(path.read_text(encoding="utf-8"))
    found = data.get("schema", data.get("schema_version")) if isinstance(data, dict) else None
    if not isinstance(found, str):
        raise ValueError("the file has no UFD schema")
    return found


def recognize(path: Path) -> str:
    schema = _schema(path)
    for name, tool in TOOLS.items():
        if schema in tool.schemas:
            return name
    raise ValueError("no registered tool produces " + schema[:80])


def run(name: str, spec: Path, out: Path, memory: Path | None = None) -> dict[str, Any]:
    if out.exists():
        raise ValueError("output already exists: " + str(out))
    pattern, paths = TOOLS[name].run, {}
    if memory is not None:
        if name != "solve":
            raise ValueError("only solve stores its results in memory so far")
        pattern, paths = pattern + ("--memory", "{memory}"), {"memory": memory.resolve()}
    code, printed, error = _call(name, pattern, **paths, spec=spec.resolve(), out=out.resolve())
    saved = out.is_file()
    status = "failed" if not saved or code not in (0, 1) else "done" if code == 0 else "undecided"
    return {"tool": name, "status": status, "artifact": str(out) if saved else None,
            "evidence": TOOLS[name].evidence, "summary": printed.strip()[-4000:],
            "error": error.strip()[-2000:]}


def verify(artifact: Path, spec: Path | None = None) -> dict[str, Any]:
    name = recognize(artifact)
    pattern = TOOLS[name].verify
    if "{spec}" in pattern and spec is None:
        raise ValueError(f"{name} artifacts are checked against the original problem: add --spec")
    paths = {"artifact": artifact.resolve()}
    if spec is not None:
        paths["spec"] = spec.resolve()
    code, printed, error = _call(name, pattern, **paths)
    # The exact word is required, so a changed tool cannot pass by exiting quietly.
    words = printed.split()
    verified = code == 0 and TOOLS[name].word in words and "NOT" not in words
    return {"tool": name, "verified": verified, "summary": printed.strip()[-4000:],
            "error": error.strip()[-2000:]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    go = sub.add_parser("run")
    go.add_argument("tool", choices=TOOLS)
    go.add_argument("spec", type=Path)
    go.add_argument("--out", type=Path, required=True)
    go.add_argument("--memory", type=Path, help="reuse and store decisions of solve")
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
