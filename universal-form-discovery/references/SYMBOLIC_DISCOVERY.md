# Grammar-guided symbolic discovery

## What this layer adds

The numerical search tools optimize parameters inside a fixed mathematical form. This module searches over the mathematical form itself. It evolves expression trees using a restricted grammar, so candidate equations can differ in operators, nesting, variables and constants.

The first supported task is **single-output symbolic regression from a finite table of observations**. It is a bounded program-synthesis experiment, not an autonomous scientist, theorem prover, causal-discovery method, or proof that a formula is novel or physically true.

## Run, compare and verify

Run a single search:

    python tools/ufd_symbolic.py run templates/symbolic-discovery.example.json --out research/symbolic-run.json
    python tools/ufd_symbolic.py verify research/symbolic-run.json

Compare genetic programming with random grammar sampling on matching train/holdout splits:

    python tools/ufd_symbolic.py compare templates/symbolic-discovery.example.json --seeds 0 1 2 3 4 5 6 7 8 9 --out research/symbolic-comparison.json
    python tools/ufd_symbolic.py verify research/symbolic-comparison.json

The comparison uses the same dataset and deterministic split for both algorithms within each seed. It reports paired differences for training and holdout RMSE, plus separate paired differences in unique formulas and structural-family counts. Positive diversity deltas mean the genetic search encountered or preserved more distinct forms; they do not mean those forms are scientifically novel. The holdout set is evaluated only after search and is never used to select or breed candidates. Seed labels pair data splits; the algorithms' random streams are not coupled. The bootstrap interval is descriptive and is not a significance test.

## Representation and grammar

Expressions are JSON trees with variable, constant and operator nodes. The initial grammar supports:

- Binary arithmetic: add, subtract, multiply, divide.
- Restricted integer powers: -3, -2, -1, 2 and 3.
- Unary functions: negation, absolute value, sine, cosine, exponential, logarithm and square root.
- Binary min/max.

The grammar is explicit in the input specification. It is not arbitrary Python: imports, callbacks, shell commands, attribute access and executable source strings are not accepted. Constants come from a declared finite library; mutation may perturb a constant while retaining its unit.

The engine uses grammar-guided initialization, compatible-subtree crossover and subtree/constant mutation. It keeps a Pareto archive over training RMSE and tree-node count instead of hiding accuracy and expression complexity inside one weighted score. The genetic-programming population uses the same two objectives. Random search samples the same grammar and supplies a baseline.

Genetic programming reinserts candidates generated from scratch with the probability declared in `random_injection_probability` (0.10 by default). The result reports the number of injections. This reduces the exclusive dependence on recombination and mutation, but does not guarantee escaping local minima.

The search maintains two complementary archives: a Pareto front over training RMSE and expression node count, plus up to 128 representatives of distinct structural families. A family is the same operator/tree pattern with constant values abstracted but variable positions and constant units retained. The family archive preserves alternative mathematical forms even when one candidate is dominated on the error/size trade-off; its representative is selected using training data only.

## Dimensional analysis

Every input variable and the target may declare base-unit exponents, such as:

    "variable_units": [{"m": 1}, {"s": -1}],
    "target_units": {"m": 1, "s": -1}

Constants also declare units. Addition, subtraction, min and max require matching units; multiplication and division combine exponents; powers require a declared integer exponent; square root requires even exponents; and trigonometric/exponential/logarithmic functions require dimensionless arguments.

The engine rejects type-inconsistent expressions before numeric evaluation. This is a dimensional-consistency check, not a complete physical theory: it does not infer missing units, derive conservation laws, model measurement uncertainty, or establish that a proposed equation represents a real mechanism.

## Data handling and validation

A specification contains finite numeric observations `(x, y)`. The split is deterministic for a given seed. The search uses only the training rows. The final Pareto archive is then evaluated against the holdout rows and reports both errors.

This reduces direct selection on the holdout metric, but does not guarantee generalization. A single holdout split can be noisy, small datasets can be unrepresentative, and repeatedly trying many seeds/specifications while inspecting holdout outcomes can still create researcher degrees of freedom. Use a predeclared external test set or nested cross-validation for consequential comparisons.

Input observations are embedded in the normalized specification and replay artifact. Do not include credentials, personal identifiers, confidential measurements or restricted datasets in these JSON files unless the repository and artifact storage are authorized for that data. A SHA-256 digest provides integrity checking, not confidentiality or access control.

## Artifact integrity and limits

Artifacts bind the normalized specification, input data, symbolic engine and expression evaluator with SHA-256. Verification reruns the exact deterministic search and reconstructs the artifact. A hash proves byte-level consistency with the supplied inputs; it does not authenticate data provenance, instrument identity, operator identity, trusted time, or scientific truth.

Current limits:

- One scalar output and numeric input rows; no missing values or categorical variables.
- Up to eight input variables, six base-unit symbols, 5,000 rows, 10,000 candidate evaluations, depth eight and 127 AST nodes.
- The expression grammar is intentionally finite and excludes differential operators, integrals, implicit equations, piecewise conditions, matrices, tensors and arbitrary user-defined functions.
- No uncertainty-aware likelihood, Bayesian model evidence, causal graph search, symbolic proof, external simulator, distributed evolution, or automatic literature-novelty checking.
- A candidate can interpolate a finite dataset for the wrong reason. Validate units, domains, boundary behavior, sensitivity, residual structure, alternative models and independent data before interpreting it scientifically.

The included square-law example is synthetic and deliberately has a known answer. It is a software regression benchmark, not a scientific discovery.
