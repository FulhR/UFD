# UFD — Universal Form Discovery

**Development line:** 4.2-dev  
**Purpose:** evidence-first workflow and small Python toolkit for structured interdisciplinary research.

UFD is not an autonomous scientist, proof engine, laboratory, or guarantee of discovery. It helps users and AI agents formulate testable questions, map disciplines, compare rival hypotheses, search public scholarly metadata, preserve provenance, and calibrate claims to evidence.

## Repository layout
- `universal-form-discovery/SKILL.md`: main agent skill.
- `references/`: research methods, domain selection, unconventional search, physics/transport checks and quality gates.
- `integrations/`: source catalogue and optional external skill integration guidance.
- `tools/`: Python command-line tools; standard library only.
- `templates/`: example research plan.
- `tests/`: offline unit tests.

## Quick start (Python 3.10+)
```bash
python -m unittest discover -s tests -v
python tools/ufd_sources.py providers
python tools/ufd_engine.py validate templates/research-plan.example.json
python tools/ufd_engine.py init templates/research-plan.example.json ./research/demo
python tools/ufd_engine.py report ./research/demo
python tools/ufd_workspace.py verify ./research/demo
```

For live low-volume metadata searches:
```bash
python tools/ufd_sources.py search "cellular senescence" --providers europepmc pubmed openalex --limit 5 --out results.json
```

Live service calls require network access and may be rate-limited or changed by providers. Metadata search is not full-text review or scientific validation. Verify licenses and current terms.

## Integrity and safety
Distinguish proposed, written, executed, observed and independently verified. Numerical evidence is not proof; an AI response is not an experiment. Do not store credentials, identifiable health data or confidential datasets in this repository.

## Development checks
Run `python -m unittest discover -s tests -v`. CI runs the same offline tests on pushes and pull requests.
