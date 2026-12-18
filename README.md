# UFD — Universal Form Discovery

**Development line:** 4.2.0-dev (unreleased)  
**Purpose:** evidence-first workflow and small Python toolkit for structured interdisciplinary research.

UFD helps users and AI agents formulate testable questions, map disciplines, compare rival hypotheses, search public scholarly metadata, preserve provenance, and calibrate claims to evidence. It is not an autonomous scientist, proof engine, laboratory or guarantee of discovery.

## Agent Skill package

`universal-form-discovery/` is the self-contained skill bundle. It contains its own `SKILL.md`, references, integrations, command-line tools, research-plan template and offline tests. Copy the entire directory when installing it; do not separate `SKILL.md` from its sibling folders.

For Claude Code, copy the folder to `.claude/skills/universal-form-discovery/` (project scope) or `~/.claude/skills/universal-form-discovery/` (user scope). See `universal-form-discovery/README.md` for PowerShell commands and verification.

## Repository layout

- `universal-form-discovery/`: distributable Agent Skill bundle.
- `references/`: research methods, domain selection, unconventional search, physics/transport checks and quality gates.
- `integrations/`: source catalogue and optional external skill integration guidance.
- `tools/`: Python command-line tools; standard library only.
- `templates/`: example research plan.
- `tests/`: offline unit tests for repository-level tools.

## Quick start (Python 3.10+)

From the repository root:

```bash
python -m unittest discover -s tests -v
python tools/ufd_check.py
python tools/ufd_sources.py providers
python tools/ufd_engine.py validate templates/research-plan.example.json
python tools/ufd_engine.py init templates/research-plan.example.json ./research/demo
python tools/ufd_engine.py report ./research/demo
python tools/ufd_workspace.py verify ./research/demo
```

From inside the distributable skill directory, run the same commands against its local `tools/`, `templates/` and `tests/` directories.

For live low-volume metadata searches:

```bash
python tools/ufd_sources.py search "cellular senescence" --providers europepmc pubmed openalex --limit 5 --out results.json
```

Live service calls require network access and may be rate-limited or changed by providers. Metadata search is not full-text review or scientific validation. Verify licenses and current terms.

## Integrity and safety

Distinguish proposed, written, executed, observed and independently verified. Numerical evidence is not proof; an AI response is not an experiment. The workspace SHA-256 chain is tamper-evident, not immutable or digitally signed. Do not store credentials, identifiable health data or confidential datasets in this repository.

## Development checks

CI runs offline unit tests for both the repository tools and the distributable skill package, validates the example research plan in both locations, checks skill resource paths, and lists configured metadata providers.
