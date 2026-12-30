# Autonomous Integration v2

This increment implements five foundations with intentionally narrow guarantees.

## Adaptive Search Orchestrator
`tools/ufd_orchestrator.py` pilots every declared algorithm with an equal budget, then allocates remaining evaluation chunks using deterministic UCB over rank-normalized incumbent scores. It currently reuses Arjé's random search and Differential Evolution. The default `"mode": "continuous"` keeps one RNG stream per arm, including population, scores and cursor for DE, in memory for a single run. It does not resume after process exit. Use `"mode": "restart"` for the old independent-run policy. In continuous mode only the initial pilot must fund the DE population. Even a final one-call allocation can advance the search.

A trial's `budget` counts new evaluations. Its `spec.budget` and `result.evaluations` describe the complete trajectory up to this point. Sum only the outer trial budgets. The report binds both engine source hashes. Replay historical v1 reports using the original engine revision, for example commit 23edde2. The restart option reproduces the allocation behavior, not v1 hashes or file format.
 It does not yet schedule MAP-Elites, symbolic discovery, or representation transforms in one shared candidate space.

```bash
python tools/ufd_orchestrator.py run templates/autonomous-integration.example.json --out research/portfolio.json
python tools/ufd_orchestrator.py verify research/portfolio.json
```

The budget is objective evaluations. Unspendable remainder is reported. This is a heuristic, not a universal algorithm ranking.

## Simulator Interface Layer
`run_simulator` implements local JSON over stdin/stdout using an argv list, `shell=False`, timeout and 5 MB output limits. It is **not a sandbox**: the executable runs with the current user's OS permissions and may access available files or networks. Use only trusted executables. Container isolation, quotas, remote simulators, domain schemas and calibration remain future work.

## Validation Layer
`validate_candidate` independently checks finite coordinates, bounds and optional objective recomputation. It is not a theorem prover, proof assistant, physical validation or proof of scientific truth. Trusted proof-object verification needs a separate adapter and trusted verifier.

## Discovery Memory
`add_memory_record` stores content-addressed JSON records, including failed and inconclusive outcomes. Records link to a source artifact SHA-256 and are never promoted automatically to facts. The local store is append-only by convention, not tamper-proof: a user with filesystem access can alter or delete records. Trusted timestamps, signatures, multi-user concurrency and provenance graphs are not implemented. [Discovery memory](DISCOVERY_MEMORY.md) describes the command that searches these records and reports opposite outcomes.

## Representation Engine
The adaptive scheduler and representation tournament remain separate. Combining different encodings in one portfolio requires explicit per-variable mappings, domain equivalence and budget accounting; v2 deliberately avoids conflating these experiments.

## Limits
A passing deterministic replay establishes reproducibility under the same code and environment. It does not establish superiority, novelty, causality, global optimality or physical feasibility.
