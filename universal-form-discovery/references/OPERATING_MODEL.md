# Arjé operating model

## Research states

INTAKE -> MAP -> CANDIDATES -> MODEL -> TEST_DESIGN -> EXECUTION -> RED_TEAM -> INDEPENDENT_CHECK -> DECISION -> ARCHIVED

States are reversible when new evidence invalidates an earlier conclusion. A project may finish as PARTIAL, INCONCLUSIVE or STOPPED.

## Artifacts

- plan.json: question, objective, domains, constraints, baseline, rival hypotheses and predeclared success/failure criteria.
- claims.json: ufd.evidence-graph.v2 with claims, evidence appraisal state and directed relationships. See CLAIM_SCHEMA.md and schemas/evidence-graph.schema.json.
- decisions.md: dated decisions and reasons, including rejected approaches.
- events.jsonl: optional SHA-256 chained event ledger. Tamper-evident, not immutable or signed.
- Search artifacts: normalized specifications, engine/spec digests, seeds, budgets, candidate vectors and replayable results.
- Protocol locks and run manifests: preregistered protocol digest, declared outcome/deviations, environment and artifact hashes.

## Evidence appraisal

Every evidence record starts as recorded. Search metadata and newly attached local artifacts are not appraised evidence. Before using a source in supports, contradicts or qualifies, the operator must run review-evidence and write a note describing the inspected source and its limitations. The CLI records the declared appraisal but cannot verify the reviewer or guarantee review quality.

A claim is proposed until reviewed evidence is explicitly linked and assessed. evaluated requires a direct reviewed evidence link. supported and refuted require reviewed evidence on the matching side and no reviewed evidence on the opposite side. If both supporting and contradicting reviewed evidence exist, the claim must be contested. Each status change has a written rationale. Structural validity never certifies scientific truth.

Version-1 graphs migrate conservatively: legacy evidence becomes recorded, legacy conclusions are preserved in legacy_status, and current claims return to proposed for reassessment. Existing relation records remain; review-evidence allows sources to be appraised incrementally while strict validation stays blocked until all interpreted sources have been reviewed.

## Operational gates

- G0 capability, authorization, costs and safety.
- G1 well-defined problem and measurable objective.
- G2 source audit and baseline.
- G3 coherent model, units, assumptions and scope.
- G4 predictions and acceptance criteria set before testing.
- G5 robustness, counterexamples and adversarial checks.
- G6 transfer, ethics, regulation and real-world safety.

A critical failed gate cannot be compensated by an average score.

## Computational search

Use the scalar or two-objective engine only when the objective is represented by its supported bounded expression model. Compare algorithms with equal evaluation budgets, paired seeds and a predeclared baseline. Preserve all runs. Deterministic replay is not an independent implementation or scientific validation.


## Consolidated research dossier

Generate a Markdown snapshot consolidating the plan, rival hypotheses, success/failure criteria, validation state, full claim/evidence graph, decision log and event-ledger integrity:

```bash
python tools/ufd_engine.py init templates/research-plan.example.json ./research/demo
python tools/ufd_engine.py dossier ./research/demo --out ./research/dossier.md
```

The command refuses to overwrite an existing output path. PASS means the available artifacts pass structural checks; it does not certify source authenticity, scientific validity or physical execution. A tampered event ledger makes the dossier fail.


The dossier omits absolute local workspace paths to avoid leaking usernames or machine-specific directory names. It records byte sizes and SHA-256 hashes for the core plan/claims/decisions/ledger files, and refuses symlinks that resolve outside the workspace. The inventory covers those core files only, not every nested project artifact.
