# UFD claim and evidence graph

The machine-readable field schema is schemas/evidence-graph.schema.json. The executable validator is tools/ufd_evidence.py. JSON Schema checks field shape; the executable validator checks references, dependency cycles, timestamps, record IDs and state constraints.

## Claim

A claim is one precise, scoped statement.

- id: stable identifier such as C-000001.
- statement: one proposition, not several conclusions hidden in one paragraph.
- type: established_fact, observation, derivation, computation, hypothesis, or speculation.
- status: proposed, evaluated, supported, contested, refuted, inconclusive, or withdrawn.
- scope: system, population, conditions and limits.
- uncertainty: known epistemic, measurement, statistical, structural or model uncertainty.
- reviewer_level: declared review level I0–I4. This is metadata, not proof that review occurred.
- status_rationale: mandatory after the claim leaves proposed.
- created_at, updated_at: ISO-8601 timestamps with timezone.

The graph deliberately has no verified claim status. A valid record or linked publication cannot certify truth. supported and refuted describe the included evidence within the stated scope, not universal or permanent truth.

## Evidence

Each evidence record includes a stable ID, kind, title, locator, provider, time added and time retrieved. Optional fields preserve method, publication date, observation date, SHA-256 of a local artifact, and notes or identifiers. A DOI or URL gives provenance, not source quality. Metadata search is not a full-text review.

## Relations

Relations point from a claim to another claim or evidence record:

- supports, contradicts, qualifies: evidence interpretation or claim relationship.
- depends_on, derived_from: claim-to-claim dependency or derivation. Cycles are rejected.

Every relation requires a rationale. Duplicate edges and self-links are rejected. evaluated requires a direct evidence link. supported and refuted require direct evidence links of the corresponding kind. contested requires both. The CLI will not infer a status from an AI-generated assessment.

## State transitions

- proposed -> evaluated | withdrawn
- evaluated -> supported | contested | refuted | inconclusive | withdrawn
- supported | contested | refuted | inconclusive -> evaluated | withdrawn
- withdrawn is terminal.

A claim can return to evaluated when new evidence changes the assessment. Every transition requires a rationale.

## Commands

A workspace created by ufd_engine.py init contains a valid empty graph.

    python tools/ufd_evidence.py add-claim ./research/demo --id C-000001 --statement "The mechanism changes P." --type hypothesis --scope "System S under X." --uncertainty "Mechanism uncertain."
    python tools/ufd_evidence.py import-search ./research/demo ./research/literature.json
    python tools/ufd_evidence.py link ./research/demo --from C-000001 --to E-000001 --relation supports --note "The result agrees with prediction P."
    python tools/ufd_evidence.py set-status ./research/demo --id C-000001 --status evaluated --rationale "Inspected source and scope."
    python tools/ufd_evidence.py set-status ./research/demo --id C-000001 --status supported --rationale "Evidence supports within the declared scope."
    python tools/ufd_evidence.py validate ./research/demo
    python tools/ufd_evidence.py report ./research/demo

Import existing source results:

    python tools/ufd_sources.py search "cellular senescence" --providers europepmc pubmed openalex --limit 5 --out ./research/literature.json
    python tools/ufd_evidence.py import-search ./research/demo ./research/literature.json

Import preserves provider, locator and retrieval time, skips exact provider/locator duplicates, and records metadata as unreviewed. It does not read full text, assess study quality, or link a source to any claim. A researcher must review and explicitly add relations.

For a local computation artifact, use add-evidence --file ./research/result.json; UFD calculates the SHA-256 digest and streams the file. A manually supplied digest must match.

## Integrity and concurrency

Each write validates the full graph and uses a temporary file followed by atomic replacement. Each workspace must be treated as single-writer; concurrent writers can still overwrite each other's updates. For a separate tamper-evident event history use ufd_workspace.py. Neither system is immutable, digitally signed or a trusted timestamp service.

## Limits

Validation checks data structure and declared link rules. It does not prove source authenticity, replication, unbiased interpretation, mathematical correctness, scientific validity or novelty. A reviewer-level label is not independently certified by the CLI.
