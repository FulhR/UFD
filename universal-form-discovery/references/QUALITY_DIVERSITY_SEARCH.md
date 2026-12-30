# Quality-diversity search: MAP-Elites

## Why this exists

The scalar and Pareto tools optimize declared objectives. That is useful but can collapse a broad search to one best point or a Pareto front. Quality-diversity (QD) search adds an explicit behavior/descriptor space and retains the best candidate found in each descriptor cell. This lets Arjé preserve multiple high-quality families without rewarding unfamiliarity by itself.

Arjé implements a bounded, deterministic MAP-Elites-style search in tools/ufd_qd.py. It is a candidate generator and archive, not a scientific simulator, proof engine, or novelty detector.

## Two modes, two standards

- **Explore:** use inexpensive formal checks, bounded candidate evaluation and a QD archive. Do not reject a candidate merely because it is asymmetric, discontinuous or unfamiliar. Reject malformed expressions, undefined values, out-of-bounds vectors and candidates outside the declared descriptor map.
- **Validate:** promote selected elites to the normal Arjé protocol: fixed baseline, units, model-domain analysis, sensitivity, counterexamples, independent implementation/data and evidence appraisal. Exploration does not waive G0/G3/G6 safety or coherence requirements for consequential execution.

The archive does not certify that a candidate is novel relative to all literature. Descriptor diversity is not scientific novelty.

## Specification

A run declares a stable problem_id so artifacts from different tasks are not pooled; a bounded continuous decision vector and fixed budget; one scalar quality expression and direction; one to three behavior descriptors, each with a declared range and bin count; and deterministic seed/mutation/random-injection settings.

The quality expression and all descriptor expressions use the restricted JSON AST from tools/ufd_search.py. Arbitrary Python, imports, shell commands and callbacks are never executed. The archive grid is capped at 100,000 cells and the evaluation budget at 500,000.

For each candidate, MAP-Elites evaluates quality and descriptors. The descriptor tuple selects a cell; the cell retains the best quality seen so far. The algorithm begins with random candidates, then samples archived elites and applies bounded Gaussian mutation, with random injections to preserve global exploration. The random algorithm is available as an archive baseline under the same spec and budget.

## Run, compare and verify

Run one seeded search and verify its replay:

    python tools/ufd_qd.py run templates/quality-diversity-search.example.json --out research/qd-run.json
    python tools/ufd_qd.py verify research/qd-run.json

For an actual algorithm comparison, use the same problem, descriptor grid, objective and evaluation budget, with seed labels declared before seeing results:

    python tools/ufd_qd.py compare templates/quality-diversity-search.example.json --seeds 0 1 2 3 4 5 6 7 8 9 --out research/qd-comparison.json
    python tools/ufd_qd.py verify research/qd-comparison.json

The comparison runs both random search and MAP-Elites for every supplied seed. It seals the normalized benchmark specification, engine/evaluator digests, run outputs and summary with SHA-256. Verification checks the seal and deterministically replays every run and aggregate. The total comparison budget is capped at one million objective evaluations.

Seed pairing is by predeclared seed label. It is **not** common-random-number coupling: the algorithms consume their random streams differently. The paired bootstrap interval is a descriptive 95% percentile interval for the median per-seed difference, not a significance test or confirmatory evidence. Fewer than ten seed pairs should be treated as exploratory.

The comparison reports coverage and QD-score separately. Coverage is occupied cells divided by total cells. QD-score is the sum of final elite objective values, sign-adjusted so higher is better (objective value for maximize; its negative for minimize). QD-score is scale- and zero-point-dependent: compare it only for the exact same objective definition, units and transformation. Do not compare coverage across different grid resolutions or descriptor definitions, or raw objective values across different problems. MAP-Elites is not guaranteed to beat random search on every metric.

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
