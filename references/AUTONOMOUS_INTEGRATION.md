# Autonomous Integration v1

This increment implements five foundations with intentionally narrow guarantees.

## Adaptive Search Orchestrator
`tools/ufd_orchestrator.py` pilots every declared algorithm with an equal budget, then allocates remaining evaluation chunks using deterministic UCB over rank-normalized incumbent scores. It currently reuses UFD's random search and Differential Evolution. Every pull is a fresh independent run; optimizer state is not transferred. It does not yet schedule MAP-Elites, symbolic discovery, or representation transforms in one shared candidate space.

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
`add_memory_record` stores content-addressed JSON records, including failed and inconclusive outcomes. Records link to a source artifact SHA-256 and are never promoted automatically to facts. The local store is append-only by convention, not tamper-proof: a user with filesystem access can alter or delete records. Trusted timestamps, signatures, multi-user concurrency, provenance graphs and retrieval ranking are not implemented.

## Representation Engine
The adaptive scheduler and representation tournament remain separate. Combining different encodings in one portfolio requires explicit per-variable mappings, domain equivalence and budget accounting; v1 deliberately avoids conflating these experiments.

## Limits
A passing deterministic replay establishes reproducibility under the same code and environment. It does not establish superiority, novelty, causality, global optimality or physical feasibility.
