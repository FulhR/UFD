# Unconventional search and noncanonical optimization

For a cross-domain method that can be applied independently to software, engineering, research, design, planning, learning systems, workflows, and other work products, load skills/noncanonical-optimization/SKILL.md. It formalizes assumption-challenging, irregular candidate generation, idealized/relaxed models, mathematical reformulation, simulator selection, and adversarial validation.

Do not reject candidates merely because they are irregular, asymmetric or unfamiliar. Do not reward novelty without measurable performance.

Representations may include Euclidean/non-Euclidean, smooth/non-smooth, discrete/continuous, graph, topological, manifold, fractal/multiscale, stochastic, cellular, adaptive, reconfigurable, asymmetric and hybrid forms when mathematically defined.

Algorithm families include exact enumeration, symbolic methods, constraint programming, SAT/SMT, integer/nonlinear optimization, gradient and derivative-free methods, evolutionary algorithms, Bayesian optimization, active learning, Monte Carlo, graph search and novelty search.

## Separate exploration from validation

Exploration should use cheap eligibility checks: valid representation, declared variables, compatible dimensions/types, finite evaluations where required, explicit bounds and safety constraints. It should not require a complete evidential dossier for every generated candidate. An unusual candidate remains eligible when it is formally well-defined, even if its mechanism is not yet understood.

Validation remains strict for promoted candidates. Apply the full model, baseline, sensitivity, falsification, provenance and independent-check requirements before making scientific or deployment claims. Do not relax critical safety, conservation-law or mathematical-coherence checks for consequential execution.

For multimodal design spaces, use quality-diversity methods such as MAP-Elites: declare behavior descriptors, retain elites per descriptor cell, and compare coverage and quality against random baselines under identical grids and evaluation budgets. See references/QUALITY_DIVERSITY_SEARCH.md and tools/ufd_qd.py. Descriptor diversity is not proof of literature novelty.

## Minimum protocol

Define problem identity, design space, hard constraints, baseline/null model, objective units/direction and behavior descriptors before search. Generate diverse candidates with recorded seeds; evaluate within a stated model domain; preserve failures and out-of-map candidates; independently test top candidates; report budget, evaluations, coverage, invalid candidates and sensitivity. Heuristics do not prove global optimality. Optimizers can exploit simulator defects, so validate the evaluator independently.

## Cross-task integration

Use the noncanonical-optimization skill as a proportional lens, not as a mandatory long workflow. For a routine task, at most challenge one assumption and offer one useful alternative. For substantial tasks, compare a conventional baseline with genuinely different representations. For difficult tasks, use the reality ladder (idealized bound → relaxed model → constrained candidate → simulation → independent validation) and preserve structurally diverse candidates. Keep hard invariants intact and never present an idealized or simulated result as real-world validation.
