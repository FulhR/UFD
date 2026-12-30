# Arjé claim and evidence graph v2

The machine-readable field schema is `schemas/evidence-graph.schema.json`. The executable validator is `tools/ufd_evidence.py`. JSON Schema checks record shape; the executable validator checks references, dependency cycles, appraisal state and claim-state constraints.

## Claim

A claim is one precise, scoped statement.

- `id`: stable identifier such as `C-000001`.
- `statement`: one proposition, not several conclusions hidden in one paragraph.
- `type`: established_fact, observation, derivation, computation, hypothesis, or speculation.
- `status`: proposed, evaluated, supported, contested, refuted, inconclusive, or withdrawn.
- `scope`: system, population, conditions and limits.
- `uncertainty`: known epistemic, measurement, statistical, structural or model uncertainty.
- `reviewer_level`: declared review level I0–I4. This is metadata, not proof that review occurred.
- `status_rationale`: mandatory after the claim leaves proposed.
- `legacy_status`: optional status from a v1 graph, preserved for history and not treated as a current conclusion.

The graph deliberately has no `verified` claim status. A valid record or linked publication cannot certify truth. supported and refuted describe the included, reviewed evidence within the stated scope, not universal or permanent truth.

## Evidence appraisal

Every evidence record begins as `review_status=recorded`. Literature imports and newly added local artifacts remain recorded and unreviewed. A person must run `review-evidence` with a substantive appraisal note before using that source in a `supports`, `contradicts` or `qualifies` relation.

```bash
python tools/ufd_evidence.py review-evidence ./research/demo --id E-000001 --note "Inspected study design, sample, comparator, outcome measures and limitations."
```

The note should explain what was actually inspected, not merely say "reviewed". Arjé stores the note and timestamp; it does not verify reviewer identity, independently grade the appraisal or prove source authenticity. Metadata-only records should not be promoted to reviewed without inspecting an adequate source record.

## Relations and statuses

Relations point from a claim to another claim or evidence record:

- supports, contradicts, qualifies: interpretation of reviewed evidence or a relation between claims.
- depends_on, derived_from: claim-to-claim dependency or derivation. Cycles are rejected.

Evidence interpretation relations require a reviewed evidence record. New relations to recorded evidence are rejected. Every relation requires a rationale. Duplicate edges and self-links are rejected.

evaluated requires a direct reviewed evidence link. supported requires reviewed support and no reviewed contradiction. refuted requires reviewed contradiction and no reviewed support. If both sides exist, the claim must be contested. contested requires both. Every status transition requires a rationale.

## Legacy migration

Loading a v1 graph migrates it conservatively to v2:

- Legacy evidence receives `review_status=recorded`; no source is silently promoted.
- Prior non-proposed claim statuses are preserved in `legacy_status` and the current status returns to proposed until the evidence is reappraised.
- Existing relation records are preserved. While old links remain unreviewed, strict validation reports them. Use `review-evidence` on each linked source; that command permits incremental migration while keeping ordinary validation strict.
- Once all interpreted sources are reviewed, validate the graph and reassess each claim explicitly.

The migration preserves historical status and rationale but does not claim the old conclusion remains justified.

## Integrity and concurrency

Each write validates the full graph and uses a temporary file followed by atomic replacement. Several processes of one machine can write at once: each waits for its turn with a lock file beside the graph. Do not rely on that lock on a network folder, or when writing through the Python functions without `ufd_lock.exclusive`. The event ledger is tamper-evident, not immutable, digitally signed or a trusted timestamp service.

## Limits

Validation checks structure, appraisal flags and declared link rules. It does not prove source authenticity, replication, unbiased interpretation, mathematical correctness, scientific validity or novelty. A review note records a declared appraisal, not independent peer review.
