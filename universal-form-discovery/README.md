# UFD — Universal Form Discovery (Agent Skill)

Package version: 4.5.0-dev (unreleased)  
Runtime: Python 3.10+; standard library only.

This is the self-contained Agent Skill bundle. Copy the whole directory; do not install only SKILL.md.

## Install for Claude Code

Project scope: .claude/skills/universal-form-discovery/. User scope: ~/.claude/skills/universal-form-discovery/.

PowerShell from the UFD repository root:

    New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
    Copy-Item -Recurse -Force ".\universal-form-discovery" "$HOME\.claude\skills\"

## Verify

Run from this directory:

    python -m unittest discover -s tests -v
    python tools/ufd_check.py
    python tools/ufd_engine.py validate templates/research-plan.example.json
    python tools/ufd_search.py compare templates/optimization.example.json --out ./research/search.json
    python tools/ufd_search.py verify ./research/search.json
    python tools/ufd_evidence.py validate ./research/demo
    python tools/ufd_protocol.py validate templates/experiment-protocol.example.json
    python tools/ufd_sources.py providers

## Contents

- SKILL.md: scientific-research protocol.
- references/: methods, domains, computational search, claim graph, experiment protocols, quality gates and physics/transport audits.
- integrations/: scholarly sources, optional external-skill guidance and pstack practice review.
- schemas/: machine-readable claim/evidence and experiment protocol schemas.
- tools/ufd_engine.py: research-plan validator and workspace initializer.
- tools/ufd_search.py: seeded random search, Differential Evolution, comparisons and deterministic replay.
- tools/ufd_evidence.py: claim/evidence graph validation, provenance import, transitions and artifact hashing.
- tools/ufd_protocol.py: protocol freeze, run manifests and artifact verification. It does not execute experiments.
- tools/ufd_sources.py: low-volume public metadata search.
- tools/ufd_workspace.py: tamper-evident event ledger (not immutable).
- tools/ufd_check.py: package path checker.
- templates/: research, optimization and experiment protocol examples.
- tests/: offline tests for the tools.

Limits: A valid plan is not evidence. A well-formed graph is not truth. A metadata import is not full-text appraisal. A protocol record is not execution proof. Deterministic replay is not independent verification. UFD is not a theorem prover, laboratory, clinical system or guarantee of discovery.
