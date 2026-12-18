# Changelog — UFD

## 4.6.0-dev — 2026-12-18 (unreleased)

- Added two-objective NSGA-II Pareto search with non-dominated sorting, crowding distance, simulated binary crossover and polynomial mutation.
- Added a random-search baseline, paired seed comparisons, equal evaluation budgets, a predeclared 2D hypervolume reference point, complete front retention and deterministic artifact replay.
- Added bounded safe-expression specifications, Pareto schema/template, offline tests and comparison documentation.
- Integrated Pareto search into the research skill, installer guide and root/package CI.

## 4.5.0-dev — 2026-12-18

- Added preregistered protocol freezing, run manifests, artifact hashes and revision-aware verification.
- Added artifact-root containment and symlink-escape protection.

## 4.4.0-dev — 2026-12-18

- Added the versioned claim/evidence graph, JSON Schema, provenance import and rationale-required status transitions.

## 4.3.0-dev — 2026-12-18

- Added bounded scalar search and a pinned review of selected Cursor pstack practices.

## 4.2.0-dev — 2026-12-18

- Made the Agent Skill package self-contained and repaired plan/CI validation.

## Implementation boundary

The multiobjective engine supports exactly two bounded scalar objectives and box constraints. Neither search engine proves global optimality or validates an objective against physical reality. Protocol and evidence ledgers verify structure and provenance, not scientific truth.
