# UFD Pareto search and NSGA-II

## Purpose

`tools/ufd_pareto.py` searches a bounded two-objective space and returns an approximation to the non-dominated Pareto front. It includes NSGA-II and uniform random search as a simple baseline. It is intended for explicit mathematical objective functions and parameter trade-offs.

This is not a scientific simulator, physical experiment, theorem prover, or proof of global optimality. A Pareto front describes trade-offs under the declared objectives, expressions, directions, bounds and evaluation budget. It does not select the user's preferred trade-off automatically.

## Quick start

Run NSGA-II on the example:

```bash
python tools/ufd_pareto.py run templates/pareto-search.example.json --out research/pareto-run.json
python tools/ufd_pareto.py verify research/pareto-run.json
```

Compare NSGA-II with random search using equal objective-evaluation budgets and paired seeds:

```bash
python tools/ufd_pareto.py compare templates/pareto-search.example.json --seeds 0 1 2 3 4 5 6 7 8 9 --algorithms random nsga2 --baseline random --out research/pareto-comparison.json
python tools/ufd_pareto.py verify research/pareto-comparison.json
```

## Specification

The example uses one decision variable (x) in ([0,2]) and two competing objectives:

- (f_1(x)=x^2), minimize.
- (f_2(x)=(x-2)^2), minimize.

The objective expressions use the same restricted JSON arithmetic AST as `tools/ufd_search.py`. No Python code, imports, shell commands or arbitrary callbacks are executed.

Each objective declares a unique name, direction and expression. For maximization, the engine negates the raw value internally; the artifact still retains the original value. The `reference_point` is expressed in minimization-oriented objective space even if one raw objective is maximized.

## Algorithm and metric

NSGA-II uses non-dominated sorting, rank/crowding tournament selection, simulated binary crossover and polynomial mutation. Random search samples the same bounded domain. Both consume exactly the configured number of objective evaluations.

The current implementation supports exactly two objectives and reports exact 2D hypervolume for the returned front relative to the user-supplied reference point. Pick a point that is worse than the relevant feasible candidates in minimization-oriented space. Use the identical reference point for all algorithms, seeds and revisions in a comparison. Do not move the reference point after looking at results.

A larger hypervolume means a larger region dominated by the candidate front under this particular reference point. It does not measure model validity, scientific importance, risk or user preference. Inspect the front itself; hypervolume alone can hide where the trade-off changed.

## Comparison discipline

1. Define each objective operationally, with units and direction.
2. State bounds and ensure the expressions represent the actual decision problem.
3. Set a fixed reference point before any comparison.
4. Choose a simple baseline and equal evaluation budgets.
5. Pair seeds and preserve every front, including weak runs.
6. Report median, mean, range, standard deviation and paired wins/ties/losses for hypervolume.
7. Do not infer meaningful superiority from a small number of seeds or differences within run-to-run variation.
8. Validate candidate solutions independently against the real system or a more trusted model.

## Limitations

- Exactly two scalar objectives.
- Continuous decision vectors with one shared box bound for every dimension.
- No general inequality/equality constraints, mixed discrete variables, noisy functions or stochastic simulators.
- No parallel execution, checkpoint/resume or distributed population.
- No guarantee that the returned front is globally optimal or evenly covers every useful trade-off.
- Deterministic replay verifies the artifact against the same implementation, not an independent implementation.
- The output is candidate generation, not experimental evidence.
