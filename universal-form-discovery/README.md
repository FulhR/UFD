# UFD — Universal Form Discovery (Agent Skill)

**Package version:** 4.6.0-dev (unreleased)  
**Runtime:** Python 3.10+; standard library only.

This is the self-contained Agent Skill bundle. Copy the whole directory; do not install only `SKILL.md`.

## Install for Claude Code

Project scope: `.claude/skills/universal-form-discovery/`. User scope: `~/.claude/skills/universal-form-discovery/`.

PowerShell from the UFD repository root:

```powershell
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
Copy-Item -Recurse -Force ".\universal-form-discovery" "$HOME\.claude\skills\"
```

## Verify

```bash
python -m unittest discover -s tests -v
python tools/ufd_check.py
python tools/ufd_search.py compare templates/optimization.example.json --out ./research/scalar.json
python tools/ufd_search.py verify ./research/scalar.json
python tools/ufd_pareto.py compare templates/pareto-search.example.json --out ./research/pareto.json
python tools/ufd_pareto.py verify ./research/pareto.json
python tools/ufd_evidence.py validate ./research/demo
python tools/ufd_protocol.py validate templates/experiment-protocol.example.json
```

## Contents

- `SKILL.md`: research protocol.
- `references/`: domain methods, scientific quality gates, scalar and Pareto search, claim/evidence and experiment protocols.
- `schemas/`: machine-readable claim/evidence, experiment protocol and Pareto search schemas.
- `tools/`: plan, metadata search, evidence graph, protocol manifest, scalar search and NSGA-II Pareto search.
- `templates/`: research plans, scalar optimization, Pareto search and experiment manifests.
- `tests/`: offline tests for packaged tools.

Limits: Candidate search is not proof or physical validation. The Pareto front is limited to two declared objectives. Protocol manifests do not prove an experiment occurred. Metadata search is not full-text appraisal.
