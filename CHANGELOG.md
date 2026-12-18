# Changelog — UFD

## 4.2.0-dev — 2026-12-18 (unreleased)

- Converted `universal-form-discovery/` into a self-contained Agent Skill bundle: copied the actual references, integrations, Python tools, example plan and unit tests alongside `SKILL.md`.
- Updated the skill instructions to use paths within the installed skill directory and added commands for validating and initializing research plans.
- Added `tools/ufd_check.py` to detect missing local resources referenced from `SKILL.md`, with unit tests.
- Corrected the example research-plan JSON. The previous file contained trailing literal characters; this caused the plan-validation CI step to fail even though the unit tests passed.
- Expanded CI so it checks both repository-level development files and the independently packaged skill folder.
- Removed documentation references to an acceptance evaluator, benchmark and template directory that were not present in the repository tree. The quality gate remains a documented review framework, not an automated scientific judge.

## 4.1.0 — 2026-12-18

- Added the interdisciplinary domain taxonomy and discipline-specific research guidance.
- Added research-method, unconventional-search, transport/space-time, orchestration and quality-gate references.
- Added the metadata source catalogue and low-volume search adapters for Europe PMC, PubMed/NCBI, OpenAlex, Crossref, arXiv and UniProt.
- Added the research-plan CLI, local SHA-256 chained workspace ledger, example plan and initial offline tests.

## Implementation-status note

Earlier draft changelog text described a 17-test adversarial benchmark, an automated acceptance evaluator, artifact hashing and additional templates. Those components are not present in the repository at this revision and are therefore not represented as shipped capabilities. They remain future work unless implemented and covered by tests.
