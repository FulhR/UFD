# Changelog — UFD

## 4.5.0-dev — 2026-12-18 (unreleased)

- Added experiment protocol validation and preregistration freeze with a canonical SHA-256 digest.
- Added run-manifest capture for operator, environment, outcome, deviations, metrics and artifacts.
- Added artifact-root containment checks, symlink escape rejection, artifact size/hash verification, protocol revision matching and run-manifest integrity hashing.
- Added an offline protocol test suite and example schemas/templates.
- Integrated protocol freeze/record/verify into the skill and repository/package CI.

## 4.4.0-dev — 2026-12-18

- Added the versioned claim/evidence graph, JSON Schema, provenance import, status transitions, relation validation and reports.
- Connected research-plan initialization to a valid evidence graph and hardened malformed-plan handling.

## 4.3.0-dev — 2026-12-18

- Added bounded random search and Differential Evolution, safe custom expressions, paired multi-seed comparisons and deterministic replay.
- Added benchmark protocol and a pinned review of selected Cursor pstack practices.

## 4.2.0-dev — 2026-12-18

- Made the Agent Skill package self-contained and repaired plan/CI validation.

## Implementation boundary

Protocol manifests record what an operator says happened and verify hashes of referenced files; they do not prove that an experiment happened or was conducted correctly. The graph validates structure, not truth. Search optimization explores the declared mathematical objective, not the physical world. UFD has not shipped general scientific simulators, arbitrary experimental adapters, formal proof of the search implementation or independent cross-implementation replay.
