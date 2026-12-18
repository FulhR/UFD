# UFD operating model

## Research states

INTAKE -> MAP -> CANDIDATES -> MODEL -> TEST_DESIGN -> EXECUTION -> RED_TEAM -> INDEPENDENT_CHECK -> DECISION -> ARCHIVED

States are reversible when new evidence invalidates an earlier conclusion. A project may finish as PARTIAL, INCONCLUSIVE or STOPPED.

## Artifacts

- plan.json: question, objective, domains, constraints, baseline, rival hypotheses and predeclared success/failure criteria.
- claims.json: ufd.evidence-graph.v1 with claims, evidence and directed relationships. See CLAIM_SCHEMA.md and schemas/evidence-graph.schema.json.
- decisions.md: dated decisions and reasons, including rejected approaches.
- events.jsonl: optional SHA-256 chained event ledger. Tamper-evident, not immutable or signed.
- Search artifacts: normalized specifications, engine/spec digests, seeds, budgets, candidate vectors and replayable results.

## Evidence status

A claim is proposed until evidence is explicitly linked and reviewed. The allowed transition to evaluated requires a direct evidence link. supported, refuted and contested require corresponding direct relation edges. Each status change has a written rationale. A record's structural validity never certifies its scientific truth.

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

Use tools/ufd_search.py only when the objective is represented by the supported bounded scalar problem. Compare algorithms with equal evaluation budgets, paired seeds and a predeclared baseline. Preserve all runs. Deterministic replay is not an independent implementation or scientific validation.

## Reproducibility trail

Record engine and dataset versions, seeds, parameters, command, evaluation counts, invalid evaluations and artifact hashes when available. Keep rejected candidates when they change a decision. The SHA-256 event ledger is a separate convenience for detecting partial tampering and is not a signature.
