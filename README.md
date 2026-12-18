# UFD — Universal Form Discovery

**Development line:** 4.3.0-dev (unreleased)  
**Purpose:** evidence-first workflow and computational research toolkit for interdisciplinary exploration.

UFD helps users and AI agents formulate testable questions, map disciplines, compare rival hypotheses, search public scholarly metadata, run bounded computational searches, preserve provenance, and calibrate claims to evidence. It is not an autonomous scientist, proof engine, laboratory, or guarantee of discovery.

## Agent Skill package

`universal-form-discovery/` is the self-contained skill bundle. It includes its own `SKILL.md`, references, integrations, command-line tools, research templates, and offline tests. Copy the entire directory when installing it; do not separate `SKILL.md` from sibling folders.

For Claude Code, copy the folder to `.claude/skills/universal-form-discovery/` (project scope) or `~/.claude/skills/universal-form-discovery/` (user scope). See `universal-form-discovery/README.md` for PowerShell commands and verification.

## Repository layout

- `universal-form-discovery/`: distributable Agent Skill bundle.
- `references/`: research methods, domain selection, unconventional search, computational search, physics/transport checks and quality gates.
- `integrations/`: metadata source catalogue, optional external-skill guidance and reviewed pstack practices.
- `tools/`: Python command-line tools; standard library only.
- `templates/`: research-plan and optimization examples.
- `tests/`: offline unit tests.

## Quick start (Python 3.10+)

From the repository root:

```bash
python -m unittest discover -s tests -v
python tools/ufd_check.py
python tools/ufd_sources.py providers
python tools/ufd_engine.py validate templates/research-plan.example.json
python tools/ufd_search.py compare templates/optimization.example.json --out ./research/comparison.json
python tools/ufd_search.py verify ./research/comparison.json
python tools/ufd_engine.py init templates/research-plan.example.json ./research/demo
python tools/ufd_engine.py report ./research/demo
python tools/ufd_workspace.py verify ./research/demo
```

For live low-volume metadata searches:

```bash
python tools/ufd_sources.py search "cellular senescence" --providers europepmc pubmed openalex --limit 5 --out results.json
```

Live service calls require network access and may be rate-limited or changed by providers. Metadata search is not full-text review or scientific validation.

## Computational search boundary

`ufd_search.py` supports random search and Differential Evolution over benchmark functions or a restricted JSON expression. It is deterministic for fixed inputs, seeds and engine version. It does not execute arbitrary Python, external simulators, physical experiments, noisy objectives, general constraints or multi-objective optimization. Search results are candidates, not scientific discoveries. See `references/COMPUTATIONAL_SEARCH.md`.

## Integrity and safety

Distinguish proposed, written, executed, observed and independently verified. Numerical evidence is not proof; an AI response is not an experiment. The workspace SHA-256 chain is tamper-evident, not immutable or digitally signed. The search artifact's replay check is against the same implementation, not an independent proof. Do not store credentials, identifiable health data or confidential datasets in this repository.

## Development checks

CI runs unit tests, package-resource checks, plan validation, provider listing, seeded search comparisons and deterministic replay in both the repository and distributable skill package.
