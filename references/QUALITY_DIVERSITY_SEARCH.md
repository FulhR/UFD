# Quality-diversity search: MAP-Elites

## Why this exists

The scalar and Pareto tools optimize declared objectives. That is useful but can collapse a broad search to one best point or a Pareto front. Quality-diversity (QD) search adds an explicit behavior/descriptor space and retains the best candidate found in each descriptor cell. This lets UFD preserve multiple high-quality families without rewarding unfamiliarity by itself.

UFD implements a bounded, deterministic MAP-Elites-style search in tools/ufd_qd.py. It is a candidate generator and archive, not a scientific simulator, proof engine, or novelty detector.

## Two modes, two standards

- **Explore:** use inexpensive formal checks, bounded candidate evaluation and a QD archive. Do not reject a candidate merely because it is asymmetric, discontinuous or unfamiliar. Reject malformed expressions, undefined values, out-of-bounds vectors and candidates outside the declared descriptor map.
- **Validate:** promote selected elites to the normal UFD protocol: fixed baseline, units, model-domain analysis, sensitivity, counterexamples, independent implementation/data and evidence appraisal. Exploration does not waive G0/G3/G6 safety or coherence requirements for consequential execution.

The archive does not certify that a candidate is novel relative to all literature. Descriptor diversity is not scientific novelty.

## Specification

A run declares a stable problem_id so artifacts from different tasks are not pooled; a bounded continuous decision vector and fixed budget; one scalar quality expression and direction; one to three behavior descriptors, each with a declared range and bin count; and deterministic seed/mutation/random-injection settings.

The quality expression and all descriptor expressions use the restricted JSON AST from tools/ufd_search.py. Arbitrary Python, imports, shell commands and callbacks are never executed. The archive grid is capped at 100,000 cells and the evaluation budget at 500,000.

For each candidate, MAP-Elites evaluates quality and descriptors. The descriptor tuple selects a cell; the cell retains the best quality seen so far. The algorithm begins with random candidates, then samples archived elites and applies bounded Gaussian mutation, with random injections to preserve global exploration. The random algorithm is available as an archive baseline under the same spec and budget.

## Run and verify

    python tools/ufd_qd.py run templates/quality-diversity-search.example.json --out research/qd-run.json
    python tools/ufd_qd.py verify research/qd-run.json

The output is created exclusively; it will not overwrite an existing artifact. It binds the normalized specification, search-engine digest, expression-evaluator digest, seed, budget, all elites and archive metrics with SHA-256. Verification checks hashes and deterministically replays the run with the exact engine/evaluator revisions.

Compare MAP-Elites with random search using the same problem, descriptor grid, objective, budgets and predeclared seeds. Do not compare coverage between different grid resolutions or descriptor definitions. Do not compare raw objective values across different problems or objective units.

## Interpretation

- **Coverage** is occupied cells divided by total cells. It is meaningful only for the fixed descriptor grid.
- **Best value** is the best scalar objective value among archived elites, not a global-optimum certificate.
- **Archive size** counts occupied descriptor cells, not unique scientific discoveries.
- **Invalid evaluations** count undefined or non-finite expressions.
- **Out-of-map-domain** counts finite candidates whose descriptors lie outside the declared descriptor ranges. They are not silently clamped into a cell.
- Descriptor expressions should capture meaningful behavior or structure in real applications. Using decision variables as descriptors is acceptable for toy benchmarks but may only measure parameter-space coverage.

The algorithm currently supports continuous box-bounded vectors, deterministic scalar quality and up to three deterministic descriptors. It does not yet support mixed discrete/continuous variables, general constraints, stochastic objectives, noisy experiments, external simulators, distributed search, checkpoint/resume, symbolic expression mutation or autonomous LLM candidate generation. A MAP-Elites archive is not a Pareto archive; use tools/ufd_pareto.py when multiple performance objectives must remain separate.

## Safety against optimizer exploitation

An optimizer can exploit bugs or omissions in its evaluator. Freeze the evaluator and descriptor definitions before comparison; test them against analytic cases; inspect extreme candidates; and validate promoted elites against a more trusted model or independent implementation. A larger archive or higher score is not evidence that the underlying physical mechanism exists.
