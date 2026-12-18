# Changelog — UFD

## 4.3.0-dev — 2026-12-18 (unreleased)

- Added `ufd_search.py`: seeded random search and Differential Evolution for bounded scalar objectives, custom safe JSON expression trees, minimize/maximize modes, equal-budget paired comparisons, evaluation caps, and deterministic artifact replay.
- Added offline tests for known benchmark optima, exact evaluation budgets, seed reproducibility, bounds, custom expression validation, domain errors, tampered artifacts, and replay.
- Added `references/COMPUTATIONAL_SEARCH.md` with benchmarking protocol, limitations and next research-engine gates.
- Reviewed Cursor pstack at pinned commit `6ddd43568b1b1629fa4a51a7e834324e8fae88eb`; adapted benchmarking, verifier-sensitivity, decision-trail, premise-testing and verifiable-unit practices. Documented provenance and excluded Cursor-specific dependencies in `integrations/PSTACK_ADOPTION.md`.
- Mirrored the search engine, tests, optimization template and documentation into the self-contained Agent Skill package.
- Expanded CI to run seeded comparisons and replay verification in both root and distributable skill trees.

## 4.2.0-dev — 2026-12-18

- Converted `universal-form-discovery/` into a self-contained Agent Skill bundle.
- Added a resource-path checker and fixed the malformed example research-plan JSON.
- Expanded CI to test both repository and packaged skill copies.

## 4.1.0 — 2026-12-18

- Added the interdisciplinary domain taxonomy and discipline-specific research guidance.
- Added research-method, unconventional-search, transport/space-time, orchestration and quality-gate references.
- Added metadata search adapters for Europe PMC, PubMed/NCBI, OpenAlex, Crossref, arXiv and UniProt.
- Added the research-plan CLI, local SHA-256 chained workspace ledger, example plan and initial offline tests.

## Implementation-status note

UFD's search engine is a bounded deterministic optimizer, not a general scientific simulator or autonomous discovery system. The repository has not yet shipped general constraints, multi-objective optimization, noisy/physical experiment adapters, formal proof of the optimizer, or independent cross-implementation replay.
