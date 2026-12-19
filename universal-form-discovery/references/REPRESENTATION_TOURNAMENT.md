# Representation tournament (v1)

tools/ufd_representations.py compares bounded coordinate parameterizations for scalar optimization. It is the first executable component of the representation-engine direction; it is deliberately narrower than a general-purpose representation learner.

## Run

~~~bash
python tools/ufd_representations.py run templates/representation-tournament.example.json --out research/representation-tournament.json
python tools/ufd_representations.py verify research/representation-tournament.json
~~~

The engine creates deterministic points in the unit hypercube and evaluates every selected representation on the same points (common random numbers). Each representation receives exactly the declared evaluation budget. Supported maps are affine, lower/upper quadratic, asymmetric lower/upper, cosine, logarithmic and reciprocal coordinates. Logarithmic and reciprocal maps are included only when every declared lower bound is strictly positive.

Every supported map is a monotone bijection from [0,1] onto the same declared coordinate interval. It changes sampling density in the original coordinates without changing the feasible box or objective. This is a reparameterization, not a relaxation, new physical mechanism or change in the underlying optimization problem.

The artifact records the normalized specification, engine hash, per-representation valid/invalid evaluations, best observed value, ranking and SHA-256 integrity hash. Verification checks the hash and deterministic replay against the same engine version.

## Interpretation and limitations

- A better score means only that this finite random sample found a better point under that representation and seed.
- The tournament currently uses random sampling only. It does not adapt transformations, learn arbitrary representations, combine per-coordinate transforms, run Differential Evolution/NSGA-II/MAP-Elites internally, or allocate budgets adaptively.
- The objective must be an included function or the safe expression AST supported by ufd_search.py; arbitrary Python is never executed.
- Shared unit-cube samples make the comparison paired at the sample level, but do not establish statistical superiority. Repeat across preregistered seeds and held-out problems.
- Coordinate warps can help or hurt depending on the objective and where good solutions lie. There is no universally best representation.
- This is not a simulator, formal proof, scientific novelty detector, or global-optimum certificate.

The next extensions should be earned by benchmarks: per-variable representation composition, adaptive allocation, non-coordinate representations, and integrations with domain-specific simulators. Preserve equivalence metadata and distinguish bijections from relaxations/approximations.
