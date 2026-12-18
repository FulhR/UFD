# UFD Computational Search and Benchmark Protocol

## Purpose and boundary

\`tools/ufd_search.py\` is a reproducible, bounded search instrument for explicit scalar objective functions. It is intended for mathematical optimization, parameter exploration, algorithm comparisons, and small computational experiments where the objective can be written exactly.

It is **not** a general scientific simulator, a theorem prover, a physical-world optimizer, a laboratory interface, or evidence that a proposed mechanism exists. A good score only means that the specified implementation found a candidate with that score under the specified bounds and evaluation budget.

The current engine is deliberately narrow:

- Algorithms: uniform random search and Differential Evolution (\`DE/rand/1/bin\`).
- Objectives: Sphere, Rastrigin, Rosenbrock, Ackley, or a bounded JSON expression.
- Domain: continuous real vectors with one shared finite lower/upper bound.
- Direction: minimize or maximize one scalar objective.
- Evaluation: deterministic objective functions only. No stochastic physical experiments, external code callbacks, constraints beyond box bounds, or multi-objective Pareto search yet.
- Safety: no \`eval\`, \`exec\`, plugin loading, shell commands, arbitrary Python functions, or external API execution.

## Quick start

One reproducible Differential Evolution run:

\`\`\`bash
python tools/ufd_search.py run templates/optimization.example.json --out research/run.json
python tools/ufd_search.py verify research/run.json
\`\`\`

A paired comparison of random search and Differential Evolution over ten seeds:

\`\`\`bash
python tools/ufd_search.py compare templates/optimization.example.json \\
  --seeds 0 1 2 3 4 5 6 7 8 9 \\
  --algorithms random differential_evolution \\
  --baseline random --out research/comparison.json
python tools/ufd_search.py verify research/comparison.json
\`\`\`

The same command and exact engine revision should reproduce the same artifact. \`verify\` checks the engine digest, replays each run, recalculates the objective at the recorded best vector, and recomputes comparison aggregates. This is a reproducibility check against the same implementation, **not independent validation of the algorithm or the scientific model**.

## Custom objective expression

Set \`objective\` to \`custom\`, provide an explicit \`bounds\`, and provide \`expression\`. The expression is a JSON abstract syntax tree, not source code.

Node forms:

\`\`\`json
{"var": 0}
{"const": 2.5}
{"op": "add", "args": [{"var": 0}, {"const": 2.5}]}
\`\`\`

Available operators: \`add\`, \`sub\`, \`mul\`, \`div\`, \`pow\`, \`neg\`, \`abs\`, \`sin\`, \`cos\`, \`tan\`, \`exp\`, \`log\`, \`sqrt\`, \`sum\`, \`min\`, and \`max\`. Variable indexes are zero-based. The parser enforces known operators, arity, variable ranges, finite constants, maximum depth, and maximum node count. Inputs outside an operator's mathematical domain count as invalid evaluations rather than silently disappearing.

Example objective for minimizing \`(x0 - 1.5)^2 + x1^2\`:

\`\`\`json
{
  "objective": "custom",
  "objective_name": "shifted quadratic",
  "direction": "minimize",
  "dimension": 2,
  "bounds": [-4.0, 4.0],
  "budget": 500,
  "algorithm": "differential_evolution",
  "seed": 17,
  "population_size": 24,
  "mutation": 0.8,
  "crossover_probability": 0.9,
  "expression": {
    "op": "add",
    "args": [
      {"op": "pow", "args": [{"op": "sub", "args": [{"var": 0}, {"const": 1.5}]}, {"const": 2}]},
      {"op": "pow", "args": [{"var": 1}, {"const": 2}]}
    ]
  }
}
\`\`\`

For \`direction: "maximize"\`, the reported \`best_value\` remains the original objective value; \`best_score\` is negated internally so comparisons consistently treat lower scores as better. In paired comparisons, a negative candidate-minus-baseline delta favors the candidate algorithm.

## Benchmark discipline

Before a result is used to claim that one search method is better:

1. State the objective, direction, domain, dimensionality, budget, and what counts as a valid evaluation.
2. Use the same objective, domain, and number of objective calls for all methods being compared. Differential Evolution's initial population is included in its budget.
3. Declare the baseline before running. Random search is a simple baseline, not a universal best baseline.
4. Pair the methods by seed and use multiple seeds. Ten is the default comparison set; increase it when variability is high or decisions are consequential.
5. Report medians, means, ranges, standard deviations, invalid-evaluation counts, paired wins/ties/losses, and the exact configuration. A few seeds are a smoke test, not a strong statistical claim.
6. Do not call a difference meaningful when it is small relative to run-to-run variation. Add more seeds or report inconclusive.
7. Freeze the objective and harness before comparing variants. Changing the evaluator after seeing results invalidates the comparison unless the change is versioned and all candidates are rerun.
8. Retain failed runs and do not select only the best seed. Explain limits, including local minima, scaling, bound effects, representation bias, and the possibility that the objective itself is wrong.

For iterative improvement, change one substantive factor at a time, measure against the frozen baseline, and keep a change only when it clears the predeclared criterion. Revert changes that fail. When several approaches fail the same gate, test their shared premise rather than stacking another patch on top.

## Evidence and reproducibility fields

Each run records:

- normalized specification and its SHA-256 digest;
- engine SHA-256 digest;
- algorithm, seed, objective, dimension, box bounds, and budget;
- exact evaluation count and invalid-evaluation count;
- best vector, raw objective value, and direction-normalized score.

A comparison records every per-seed run and summary statistics. The artifact is deterministic for the same engine, normalized specification, and seed list. The current artifact format does not prove source authenticity, code review, independent implementation correctness, statistical significance, physical validity, or scientific novelty.

## Next engineering gates

Do not broaden the algorithm list before adding tests and fair equal-budget comparisons. Priorities are: property-based and mutation testing of the evaluator; convergence/regression benchmark suites with known optima; confidence intervals and robust paired statistics; constrained and multi-objective search; noisy-objective protocols; versioned external evaluator adapters with explicit sandboxing; and independent cross-implementation replay.
