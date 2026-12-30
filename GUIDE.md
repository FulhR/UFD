# Arjé · Command reference

Run the examples from the `universal-form-discovery` folder. Paths such as `tools/` and `templates/` are inside it. Create an output directory with `mkdir research` before writing reports. Use fresh filenames for each run.

## One entry point

An agent only needs these three commands. Every answer is JSON.

```bash
python tools/ufd.py list
python tools/ufd.py run solve templates/solve.example.json --out research/result.json
python tools/ufd.py verify research/result.json
```

`list` says when to use each tool and which example to copy. `run` exits with 1 when the answer is undecided. `verify` recognizes the artifact, and exits with 1 when it is not verified. For `certify`, add `--spec` with the original problem.

## Decision engine

Decide whether a bounded problem has a solution, or enclose its optimum:

```bash
python tools/ufd_solve.py run templates/solve.example.json --memory research/memory --out research/decision.json
python tools/ufd_solve.py verify research/decision.json
```

`run` exits with 0 when decided, 1 when undecided and 2 on invalid input. See `references/DECISION_ENGINE.md`.

## Exact linear feasibility

Run `python tools/ufd_certify.py --out checks.json` to solve seven examples.
Then use `python tools/ufd_certify.py --verify checks.json` to check witnesses
and contradictions without running the solver. For custom cases, pass the
same original input file before either option. The command covers bounded
shared controls, uncertain scalar gains and ideal planar beam balance. It also
finds [the worth of a sensor, the gentlest control and 3D beam balance](universal-form-discovery/references/EXACT_CONTROL.md).
[Guide, proofs and limits](universal-form-discovery/references/CERTIFICATES.md).

## Mathematical checks

Run `python tools/ufd_inquiry.py` to try eight paired examples. Supply a JSON
batch for conditional regularity, Gaussian capacity, photon recoil and exact
Hessian checks. Use `--out result.json` followed by
`python tools/ufd_inquiry.py --verify result.json` for deterministic replay.
[Guide and mathematical arguments](universal-form-discovery/references/INQUIRY.md).

## Continuous search and exponential fitting

The v2 scheduler resumes each optimizer in memory after each allocation. Set
`"mode": "restart"` in a portfolio spec to compare the old independent restarts.
Use the original engine revision to verify v1 artifacts.
See [allocation and replay semantics](universal-form-discovery/references/AUTONOMOUS_INTEGRATION.md).

For pressure-volume data with a specified model y = a (1 − exp(−b x)), try

```sh
python tools/ufd_profile.py templates/misra1a.example.json
```

Supply [x, y] rows and nonnegative bounds for both parameters. The tool
solves for amplitude at each rate and assumes the resulting one-dimensional
loss is unimodal. The input includes the NIST source URL.

In the [100-instance comparison](benchmarks/README.md), continuous scheduling
beat restarting on 44 of 50 held-out instances. SciPy differential evolution
beat continuous scheduling on 48. See the [fixed protocol](benchmarks/PROTOCOL.md)
and [raw results](benchmarks/results/) for evaluation costs and limitations.

## Agent Skill packages

- universal-form-discovery/ is the self-contained Arjé research skill bundle. Copy the entire directory when installing it.
- skills/noncanonical-optimization/ is a standalone cross-domain skill. It challenges conventional representations, explores irregular and idealized candidates, and chooses mathematics/simulators proportionally. It can be installed alongside Arjé or used independently.

## Quick start (Python 3.10+)

~~~bash
python -m unittest discover -s tests -v
python tools/ufd_check.py
python tools/ufd_engine.py validate templates/research-plan.example.json
python tools/ufd_engine.py init templates/research-plan.example.json ./research/demo
python tools/ufd_engine.py dossier ./research/demo --out ./research/dossier.md
python tools/ufd_search.py compare templates/optimization.example.json --out ./research/scalar-comparison.json
python tools/ufd_search.py verify ./research/scalar-comparison.json
python tools/ufd_pareto.py compare templates/pareto-search.example.json --out ./research/pareto-comparison.json
python tools/ufd_pareto.py verify ./research/pareto-comparison.json
python tools/ufd_pareto.py run templates/pareto-zdt1.example.json --out ./research/zdt1.json
python tools/ufd_pareto.py verify ./research/zdt1.json
python tools/ufd_qd.py compare templates/quality-diversity-search.example.json --seeds 0 1 2 3 4 5 6 7 8 9 --out ./research/qd-comparison.json
python tools/ufd_qd.py verify ./research/qd-comparison.json
python tools/ufd_symbolic.py compare templates/symbolic-discovery.example.json --seeds 0 1 2 3 4 5 6 7 8 9 --out ./research/symbolic-comparison.json
python tools/ufd_symbolic.py verify ./research/symbolic-comparison.json
python tools/ufd_representations.py run templates/representation-tournament.example.json --out ./research/representations.json
python tools/ufd_representations.py verify ./research/representations.json
python tools/ufd_transform.py run templates/transform-discovery.example.json --out ./research/transform.json
python tools/ufd_transform.py verify ./research/transform.json
python tools/ufd_evolve.py run templates/evolve-law.example.json --out ./research/law.json
python tools/ufd_evolve.py verify ./research/law.json
python tools/ufd_loading.py run templates/vehicle-loading.example.json --out ./research/loading.json
python tools/ufd_loading.py verify ./research/loading.json
python tools/ufd_evidence.py validate ./research/demo
python tools/ufd_protocol.py validate templates/experiment-protocol.example.json
python tools/ufd_sources.py providers
~~~

## Capability boundaries

Grammar-guided symbolic discovery (tools/ufd_symbolic.py) searches expression trees from observed numeric data using genetic programming and a random-grammar baseline. It separates training from holdout evaluation, keeps both an error/complexity Pareto archive and representatives of structurally distinct equation families, injects fresh grammar-generated candidates to reduce premature convergence, and compares predictive error and search diversity separately. It enforces dimensional consistency when units are declared. It remains bounded symbolic regression: a formula fitted to finite observations is not automatically causal, novel, generalizable or physically valid. See references/SYMBOLIC_DISCOVERY.md.

Quality-diversity search reports archive coverage and an oriented QD-score (the sum of elite objective values, sign-adjusted so higher is better). Its comparison command evaluates MAP-Elites and random search under the same specification, budget and predeclared seed labels, then reports paired descriptive differences and a bootstrap interval for the median difference. The QD-score depends on the objective's scale and zero point; compare it only for the same objective definition. Paired seed labels do not imply common-random-number coupling, and the interval is not confirmatory evidence.

Scalar search supports random search and Differential Evolution. Pareto search supports NSGA-II and random baseline for exactly two objectives. Both optimize declared bounded mathematical expressions; neither runs physical models or experiments. For physical cases in seven fields use tools/ufd_simulate.py, which gives an error bar with each value; see references/SIMULATE.md. Pareto hypervolume depends on a reference point selected before comparisons.

## Representation tournament

Use tools/ufd_representations.py to compare bounded coordinate reparameterizations (affine, quadratic, asymmetric, cosine, logarithmic and reciprocal) under common unit-cube samples and equal evaluation budgets. The supported transformations are bijections of the same declared box; they change sampling density, not the feasible set. Results are finite-budget candidate comparisons, not proof of superiority or global optimality. See references/REPRESENTATION_TOURNAMENT.md.

## Transformation discovery

Use tools/ufd_transform.py when the objective is an explicit expression. It derives separable blocks and box-constrained quadratic variables from the expression, combines them with positive-domain warps, races the forms, drops losers with a recorded reason and confirms the survivor on fresh seeds. It keeps the original form unless the advantage is confirmed, and reports whether the gain also covers the cost of selecting. To get an answer without the race, use its solve command. See references/TRANSFORM_DISCOVERY.md.

## Explainable evolution

Use tools/ufd_evolve.py to recover a short law from a table of numbers, and tools/ufd_loading.py to fill a vehicle with boxes. Both breed candidates, record the parents and the edit behind each one, and return the genealogy of the winner, what is lost without each of its parts and a replayable artifact. A law describes the supplied rows. A loading plan is proved optimal only when everything fits or no space is left. See references/EXPLAINABLE_EVOLUTION.md.

## Quality-diversity exploration (MAP-Elites)

Use tools/ufd_qd.py to retain the best candidate in each declared behavior-descriptor cell rather than collapsing a multimodal search to one solution. It supports bounded continuous vectors, a safe scalar expression, up to three deterministic descriptors, a random baseline, SHA-256 artifact sealing and deterministic replay. It is candidate generation, not scientific validation; see references/QUALITY_DIVERSITY_SEARCH.md.

## Evidence appraisal (graph v2)

New and imported evidence starts as recorded. Before linking a source to a claim as support, contradiction or qualification, add an appraisal note:

~~~bash
python tools/ufd_evidence.py review-evidence ./research/demo --id E-000001 --note "Inspected methods, sample, comparator, outcomes and limitations."
~~~

A review note records a declared appraisal, not verified reviewer identity or scientific validity. V1 graphs migrate conservatively; their previous claim statuses are preserved as legacy metadata and reopened for reassessment.

## Statistical comparison outputs

Scalar, Pareto and protocol comparisons report paired seed deltas, sample standard deviation and deterministic percentile-bootstrap 95% intervals for both median and mean deltas. These are descriptive summaries, not p-values or proof of algorithmic superiority; fewer than ten paired seeds are labelled exploratory, and ten or more remain non-confirmatory.

Protocol locks and run records are created exclusively; existing output files are never silently replaced. Run verification checks metric fields and artifact metadata in addition to the record hash.

Dossiers omit local absolute paths and include a SHA-256/size inventory of core project files. The check rejects core workspace symlinks that resolve outside the project root.

Protocol JSON contracts are documented separately for run-manifest input and generated run-record output in schemas/experiment-run-manifest.schema.json and schemas/experiment-run-record.schema.json.

Compare recorded experimental runs with ufd_protocol.py compare, then re-verify the report with verify-comparison. Each input run file and hash is bound into the report; failed and inconclusive outcomes remain counted separately from completed metric summaries.

Comparisons require matching non-group environment fields (runtime, platform and other declared controls); only the selected grouping factor may vary.

Run metrics now distinguish standard deviation, standard error, confidence-interval half-width, measurement uncertainty and other uncertainty types. A confidence interval half-width requires an explicit confidence level; comparison outputs retain rather than combine unlike uncertainty definitions.

## Multi-metric experiment comparisons

Run tools/ufd_protocol.py compare with repeated --metric arguments to compare outcomes such as quality and runtime independently from the same verified run records. Each metric retains its own units and uncertainty semantics; no weighted composite score or multiple-testing correction is implied. See references/EXPERIMENT_PROTOCOLS.md and schemas/experiment-multi-comparison.schema.json.

## Paired sample-size planning

tools/ufd_protocol.py plan-sample-size requires sampling.paired_design: true in the frozen protocol and creates a hash-bound, large-sample normal approximation for paired mean differences, with explicit alpha, target power and attrition assumptions. It is an initial planning aid only, not an exact noncentral-t calculation or a guarantee of achieved power. The artifact can be re-verified with verify-sample-size-plan.

Paired comparisons report seed coverage explicitly, including missing seeds, unmatched seeds and completed metric values excluded from paired deltas. Unpaired observations are not silently treated as paired data.

## Paired sample-size sensitivity

Paired sample-size sensitivity grids evaluate combinations of predeclared effect and paired-difference SD assumptions. They are scenario comparisons, not probability distributions or statistical confidence bounds, and can be re-verified against the frozen protocol.

Sample-size plans compare the attrition-adjusted estimate with the frozen protocol's declared sample-size field and report any shortfall without modifying the registered protocol.

## Adaptive orchestration and integration foundations

Use `tools/ufd_orchestrator.py` to pilot declared search algorithms equally and adaptively allocate a fixed evaluation budget:

```bash
python tools/ufd_orchestrator.py run templates/autonomous-integration.example.json --out research/portfolio.json
python tools/ufd_orchestrator.py verify research/portfolio.json
```

The current scheduler supports Arjé random search and Differential Evolution. It does not yet jointly schedule MAP-Elites, symbolic search and representation transformations. The local simulator JSON adapter, numerical validation checks and append-only-by-convention discovery memory are documented in `references/AUTONOMOUS_INTEGRATION.md`. Numerical checks are not formal proofs; simulator subprocesses are not sandboxed; memory records are not tamper-proof.

## Discovery memory

Before repeating an investigation, search earlier outcomes. After a run, store its result and read any conflicts returned:

```bash
python tools/ufd_memory.py add research/memory templates/discovery-memory.example.json
python tools/ufd_memory.py search research/memory "continuous scheduler"
python tools/ufd_memory.py conflicts research/memory
python tools/ufd_memory.py verify research/memory
```

Output is JSON. `conflicts` exits with 1 when a direct conflict exists and `verify` exits with 1 when a record fails its checks. See `references/DISCOVERY_MEMORY.md`.
