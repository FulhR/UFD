# UFD — Universal Form Discovery (Agent Skill)

**Package version:** 4.3.0-dev (unreleased)  
**Runtime:** Python 3.10+; standard library only.

This directory is the self-contained Agent Skill bundle. Keep `SKILL.md`, `references/`, `integrations/`, `tools/`, `templates/` and `tests/` together. Do not install or copy only `SKILL.md`.

## Install for Claude Code

Project-level installation: copy this entire directory to `.claude/skills/universal-form-discovery/` in the project. User-level installation: copy it to `~/.claude/skills/universal-form-discovery/` (on Windows, typically `%USERPROFILE%\\.claude\\skills\\universal-form-discovery\\`).

PowerShell, run from the UFD repository root:

```powershell
New-Item -ItemType Directory -Force "$HOME\\.claude\\skills" | Out-Null
Copy-Item -Recurse -Force ".\\universal-form-discovery" "$HOME\\.claude\\skills\\"
```

## Verify the bundle

Run from this directory:

```bash
python -m unittest discover -s tests -v
python tools/ufd_check.py
python tools/ufd_engine.py validate templates/research-plan.example.json
python tools/ufd_search.py compare templates/optimization.example.json --out ./research/search.json
python tools/ufd_search.py verify ./research/search.json
python tools/ufd_sources.py providers
```

The tests and package checks are offline. Live metadata searches in `ufd_sources.py` need network access and may be rate-limited.

## Included components

- `SKILL.md`: research protocol and agent behavior.
- `references/`: discipline selection, research methods, adversarial quality gates, unconventional search, computational search and transport/space-time audits.
- `integrations/`: metadata source catalogue, optional external-skill guidance and pstack engineering-practice review.
- `tools/ufd_engine.py`: research-plan validation, workspace initialization and plan report.
- `tools/ufd_sources.py`: low-volume public scholarly metadata searches (Europe PMC, PubMed, OpenAlex, Crossref, arXiv and UniProt).
- `tools/ufd_workspace.py`: local event ledger with SHA-256 hash chaining (tamper-evident, not immutable).
- `tools/ufd_search.py`: seeded random search and Differential Evolution, custom bounded JSON objectives, paired comparisons and deterministic replay.
- `tools/ufd_check.py`: checks local paths referenced by `SKILL.md`.
- `templates/`: validated research plan and optimization example.
- `tests/`: offline unit tests, including tamper-detection tests for search artifacts.

**Limits:** UFD is a research workflow and small toolkit, not an autonomous scientist, theorem prover, laboratory, clinical system or guarantee of discovery. A valid plan is not evidence; metadata search is not full-text review; a hash chain is not immutable; deterministic replay is not independent verification.
