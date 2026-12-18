# UFD Computational Search and Benchmark Protocol

## Purpose and boundary

`tools/ufd_search.py` is the bounded scalar-search engine. It supports uniform random search and Differential Evolution (`DE/rand/1/bin`) over Sphere, Rastrigin, Rosenbrock, Ackley or a restricted JSON expression.

For two competing objectives, use `tools/ufd_pareto.py`, documented in `references/PARETO_SEARCH.md`. It implements NSGA-II and random search, paired seed comparisons, non-dominated fronts and exact 2D hypervolume relative to a fixed reference point.

Neither engine is a general scientific simulator, physical-world optimizer, laboratory interface, theorem prover, or evidence that a proposed mechanism exists. A high score describes only the specified implementation under the declared objectives, bounds and evaluation budget.

## Scalar search

One reproducible Differential Evolution run:

```bash
python tools/ufd_search.py run templates/optimization.example.json --out research/run.json
python tools/ufd_search.py verify research/run.json
```

A paired comparison of random search and Differential Evolution over ten seeds:

```bash
python tools/ufd_search.py compare templates/optimization.example.json --seeds 0 1 2 3 4 5 6 7 8 9 --algorithms random differential_evolution --baseline random --out research/comparison.json
python tools/ufd_search.py verify research/comparison.json
```

Custom scalar objectives use a bounded JSON abstract syntax tree, not source code. The parser constrains operators, arity, variable ranges, finite constants, depth and node count. Arbitrary Python, imports, shell commands and external callbacks are not executed.

## Pareto search

For two competing scalar objectives, use `tools/ufd_pareto.py`:

```bash
python tools/ufd_pareto.py compare templates/pareto-search.example.json --seeds 0 1 2 3 4 5 6 7 8 9 --algorithms random nsga2 --baseline random --out research/pareto-comparison.json
python tools/ufd_pareto.py verify research/pareto-comparison.json
```

The reference point for hypervolume must be defined in minimization-oriented objective space before the comparison and remain fixed. A Pareto front represents trade-offs; it does not decide which trade-off is desirable.

## Benchmark discipline

1. Define objective(s), directions, units, domain, dimensionality, budget and invalid-evaluation behavior before running.
2. Use equal objective-evaluation budgets and declare a baseline before comparing.
3. Pair methods by seed; preserve every run, failed run and Pareto front.
4. Report distributions and invalid evaluations. Ten seeds are a smoke-test baseline, not strong inferential evidence for consequential decisions.
5. Freeze the evaluator and configuration before comparing variants. A change after observing results requires a new revision and rerunning all candidates.
6. Do not infer meaningful superiority when differences fall within run-to-run variability.
7. Validate candidate solutions against a more trusted model, independent implementation, dataset or experiment when the conclusion matters.
8. A high score cannot compensate for an invalid objective or simulator.

Scalar search is limited to one deterministic bounded objective. Pareto search is limited to two deterministic bounded objectives and box constraints. Neither engine currently supports noisy objectives, general constraints, mixed discrete variables, external simulators or physical experiments. Deterministic replay is against the same implementation, not an independent proof.
