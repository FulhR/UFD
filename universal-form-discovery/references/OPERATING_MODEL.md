# UFD operating model

This is a human/agent workflow contract, not an autonomous execution guarantee.

## State transitions
INTAKE -> MAP -> CANDIDATES -> MODEL -> TEST_DESIGN -> EXECUTION -> RED_TEAM -> INDEPENDENT_CHECK -> DECISION -> ARCHIVED.

Every transition must record its input, output, status, tool/method, and unresolved blockers. Backtracking is expected. A proposal cannot be labelled executed; an execution cannot be labelled verified without an independent check.

## Required artifacts
- plan.json: question, objective, domains, constraints, baseline, success/failure criteria, competing hypotheses.
- claims.json: claim ID, exact statement, claim type, evidence links, counterevidence, scope, uncertainty, status.
- events.jsonl: chronological event ledger from ufd_workspace.py.
- decisions.md: dated advance/modify/stop/inconclusive decisions and reasons.
- results/: raw outputs and derived results, with provenance and hashes where appropriate.

## Decision policy
Prefer the next test with highest expected information gain per unit cost/risk, but state how that judgment was made. Do not fabricate numerical information gain. If evidence is insufficient, choose inconclusive. Stop when constraints are violated, a key prediction fails reproducibly, or the next test is not justified.

## Hypothesis comparison
Compare mechanism, assumptions, predicted observations, discriminating test, feasibility, and falsifiers. Do not produce a single "truth score". A completeness checklist is not a probability of correctness.

## Independence
A reviewer using the same model, prompt, sources and method is not independent. Record shared dependencies and blind the reviewer when feasible.
