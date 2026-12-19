# Changelog — UFD

## 4.7.0-dev — 2026-12-19 (unreleased)

- Upgraded the claim/evidence graph to v2 with explicit recorded/reviewed appraisal state.
- Blocked supports/contradicts/qualifies relations to unreviewed evidence.
- Required reviewed direct evidence before evaluated/supported/contested/refuted claim states.
- Required contested status when both supporting and contradicting reviewed evidence exist.
- Added a conservative v1 migration: legacy sources become recorded, prior claim conclusions are preserved in legacy_status and reopened for reassessment.
- Added incremental review-evidence workflow and regression tests for multi-source legacy graphs.

## 4.6.0-dev — 2026-12-18

- Added SHA-256 artifact provenance, evidence graph, protocol registry, bounded scalar and two-objective Pareto search.

## Implementation boundary

Appraisal notes record declared human review; UFD does not verify reviewer identity, source authenticity, appraisal quality or scientific truth. Search engines generate candidates, not proofs or physical validation.
