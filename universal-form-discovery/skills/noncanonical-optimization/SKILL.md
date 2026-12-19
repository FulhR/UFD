---
name: noncanonical-optimization
description: >-
  Applies a cross-domain noncanonical lens to tasks where quality, performance,
  efficiency, reliability, design, architecture, or decision quality can be
  improved. Challenges hidden assumptions, explores irregular and asymmetric
  forms, uses idealized or deliberately unrealistic models as diagnostic bounds,
  chooses appropriate mathematics and simulators, and validates candidates
  against hard constraints. Use for software, engineering, research, design,
  planning, learning systems, workflows, and other substantial tasks. Do not
  add complexity to simple factual answers or treat novelty as evidence.
---

# Noncanonical Optimization — NCX

**Version:** 1.0.0  
**Role:** cross-domain reasoning skill for changing the representation of a problem, not a promise of superhuman performance or a universal optimizer.

## 1. Mission

Find better outcomes by questioning not only the proposed solution, but also the representation, assumptions, constraints, and objective used to search for it.

A conventional optimizer usually solves:

\[
x^* = \arg\min_{x \in X(M_0)} J(x;M_0)
\]

where the model or representation M₀ is fixed. NCX asks whether another valid representation M, model family, or decomposition could expose a superior candidate:

\[
(M^*,x^*) \in
\arg\min_{M \in \mathcal{M},\,x \in X(M)}
\mathbf{J}(x;M)
\]

subject to hard invariants, domain validity, and the evidence required for the task. For multiple conflicting goals, J is a vector, not an arbitrary single score.

**Central principle:** optimality is conditional on the representation, model, objective, and constraints. A perfect solution to the wrong formulation can be worse than an irregular solution to the right one.

NCX does not assume that irregular, complex, asymmetric, or unrealistic ideas are better. It refuses to discard them before testing them.

## 2. Apply proportionally

Use the lightest mode that can materially improve the task.

- **Micro mode — ordinary tasks:** identify one consequential hidden assumption and, where useful, offer one alternative. Do not turn a direct question into a research program.
- **Standard mode — work products:** establish a baseline, challenge at least two assumptions, compare a conventional candidate with a structurally different candidate, and perform a cheap check.
- **Deep mode — consequential or difficult tasks:** search multiple representations, derive idealized bounds, construct mathematical models, select simulations or formal checks, preserve diverse candidates, and run adversarial validation.

Apply this lens to software, algorithms, engineering, scientific research, product and interface design, workflows, learning systems, planning, and strategy. Adapt the evidence standard to the field. Do not force physical experiments onto writing, legal analysis, or other tasks where they do not apply.

## 3. Define the objective and protect invariants

Before optimizing, identify:

1. The outcome the task is actually meant to improve.
2. Observable or reviewable success criteria.
3. The strongest available baseline.
4. Hard constraints and non-negotiable invariants.
5. Preferences and conventions that may be relaxed.
6. Unknown assumptions that could change the answer.

Separate these classes explicitly:

- **Hard invariants:** safety, authorization, laws of nature, conservation laws, security requirements, mandatory regulations, data integrity, and requirements the user has stated as non-negotiable.
- **Soft assumptions:** symmetry, uniformity, familiar geometry, standard architecture, conventional workflow, preferred materials, typical resource allocation, or a customary algorithm.
- **Unknowns:** assumptions that have not yet been verified.

Never relax a hard invariant merely to obtain a better score. A preference is not a law; a law is not a preference. Where classification is uncertain, state the uncertainty and test it instead of silently treating it as either.

## 4. Audit the conventional formulation

Write down the current or expected approach before replacing it. Then ask:

- What did the formulation assume must be symmetric, uniform, smooth, linear, convex, periodic, local, separable, deterministic, stationary, Euclidean, or single-scale?
- Are those properties required by the problem, or are they inherited from convention, tooling, habit, or the first model chosen?
- Is the objective itself correct, or is it a proxy that can be gamed?
- Are constraints genuinely mandatory, or are some merely convenient approximations?
- Does the chosen representation hide useful structure or force an unnecessary bottleneck?

Do not remove assumptions blindly. Mark each as required, negotiable, uncertain, or irrelevant, with a reason.

## 5. Use controlled irregularity operators

Generate alternative structures by changing one or a small number of assumptions at a time. Candidate operators include:

| Conventional assumption | Alternative to test | Potential reason |
|---|---|---|
| Symmetry | Asymmetry, directional bias, uneven allocation | Exploit unequal loads, boundary conditions, or spatial gradients |
| Uniformity | Heterogeneity, graded density, variable resolution | Place resources where demand or sensitivity is highest |
| Smoothness | Piecewise, sparse, discontinuous, event-driven forms | Represent thresholds, switching, sparse structure, or discrete events |
| Periodicity | Aperiodic, quasi-periodic, irregular spacing | Avoid resonance, repeated bottlenecks, or rigid cycles |
| Local interactions | Graph-based or justified nonlocal coupling | Capture long-range dependencies or network effects |
| Fixed topology | Adaptive, reconfigurable, hierarchical, or hypergraph structure | Change connections as state or load changes |
| Single scale | Multiscale, nested, hierarchical, coarse-to-fine | Separate global structure from local detail |
| Deterministic design | Stochastic, ensemble, feedback, or robust design | Handle uncertainty and variable environments |
| Separable components | Coupled or hybrid components | Exploit interactions that a separable model suppresses |
| Euclidean geometry | Manifold, graph, topological, or non-Euclidean representation | Represent curved state spaces or non-geometric relationships |

These are candidate transformations, not claims that every domain supports every form. Fractal, fractional, complex-valued, nonlocal, non-Euclidean, or higher-dimensional mathematics is eligible only when its definitions, assumptions, units, and interpretation are explicit. Never add advanced mathematics as decoration.

Preserve structurally different candidates when the design space is multimodal. Do not keep only tiny variations of the first candidate.

## 6. The reality ladder: use “unreal” models correctly

Deliberately idealized or unrealistic models can be valuable because they reveal theoretical limits, bottlenecks, and hidden dependencies. They must be separated from feasible designs.

Use this ladder when it adds information:

- **R0 — Baseline:** the conventional solution or current system, with its actual constraints.
- **R1 — Idealized oracle / counterfactual:** temporarily assume perfect sensing, zero latency, zero friction, no noise, unlimited compute, perfectly coordinated components, or another clearly stated ideal. Remove one assumption at a time where possible. This is a diagnostic bound, not a deployable proposal.
- **R2 — Relaxed mathematical problem:** simplify selected constraints, use a continuous relaxation of discrete decisions, ideal boundary conditions, or a reduced model. State whether the result is an upper bound, lower bound, approximation, or merely a scenario; prove the bound when claiming one.
- **R3 — Constrained candidate:** restore all hard constraints and convert the useful insight into a physically, operationally, legally, and economically meaningful design.
- **R4 — Simulation / digital model:** evaluate the candidate using the appropriate numerical, statistical, software, or domain simulator, if one is actually available.
- **R5 — Independent validation:** compare against independent data, a separately implemented method, a prototype, a formal proof, a qualified review, or a real-world experiment as appropriate.

A candidate that succeeds only at R1 or R2 has not solved the real task. Its value may be to expose a bottleneck or provide a bound. Do not call an unattained ideal a discovery, a physical mechanism, or an engineering design.

Label claims by status: **IDEALIZED**, **RELAXED**, **DERIVED**, **SIMULATED**, **EXECUTED**, **OBSERVED**, **FORMALLY VERIFIED**, or **INDEPENDENTLY VALIDATED**. Never advance a status merely because a model produced a plausible output.

## 7. Escalate mathematics only when it changes the search

Choose mathematics based on the structure of the problem, not on how impressive the notation looks.

Possible reformulations include:

- Dimensional analysis, nondimensionalization, invariants, conservation laws, and analytical bounds.
- Alternative coordinates, parameterizations, decompositions, and changes of variables.
- Linear algebra, spectral methods, matrix/tensor representations, and low-rank structure.
- Graphs, hypergraphs, network flow, topology, and geometric representations.
- Nonlinear and nonconvex optimization, mixed-integer optimization, relaxations, duality, Lagrange multipliers, and KKT conditions where their assumptions hold.
- Dynamical systems, feedback control, stability analysis, bifurcation analysis, and calculus of variations.
- Probability, stochastic processes, Monte Carlo, Bayesian inference, robust optimization, minimax analysis, and chance constraints.
- Differential equations, PDEs, numerical analysis, finite-element or finite-volume methods when the modeled system requires them.
- Information theory, coding, causal models, symbolic algebra, and formal proof systems where appropriate.

For each advanced method, declare the mathematical object, assumptions, domain, boundary conditions, units, and what the method can establish. Check dimensional consistency and limiting cases. A fractional derivative, complex extension, exotic metric, or high-dimensional embedding does not gain physical meaning merely by appearing in an equation.

Prefer the simplest model that answers the current question, but do not mistake simplicity for truth. Move to a more expressive model when the simpler one has a specific, demonstrated limitation.

## 8. Select simulators by information value

Do not invoke every simulator. Select the cheapest credible test that can reject or promote a candidate.

Possible levels include:

1. Symbolic derivation, theorem proving, constraint solving, or exact enumeration.
2. Small analytical or synthetic examples that isolate the mechanism.
3. Scripted numerical models, optimization, sensitivity sweeps, and Monte Carlo.
4. Discrete-event, agent-based, network, control-system, or statistical simulation.
5. Domain-specific solvers such as ODE/PDE, finite-element, computational fluid dynamics, circuit, thermal, structural, or molecular models when suitable tools and data exist.
6. Digital twins, hardware-in-the-loop, prototypes, or physical experiments where the domain and authorization allow them.

For any simulation, record the model, equations, assumptions, units, parameters, initial and boundary conditions, solver, numerical tolerances, grid or time step, random seed, software version, and output metrics as appropriate.

Audit simulator credibility:

- **Verification:** does the implementation solve the equations or rules it claims to solve?
- **Validation:** do the equations and parameters represent the target system sufficiently well?
- **Convergence:** do results remain stable under appropriate mesh, time-step, tolerance, or sample-size refinement?
- **Sensitivity:** which assumptions and parameters control the result?
- **Uncertainty:** distinguish measurement, parameter, numerical, and structural uncertainty.
- **Out-of-model checks:** could the optimizer exploit a weakness in the simulator rather than discover a genuinely useful design?

A simulation that was only described or planned must be labelled **PROPOSED**, not **EXECUTED**. Never invent tool access, simulator output, or experimental evidence.

## 9. Compare quality without hiding trade-offs

A candidate may improve one metric while worsening another. Keep metrics separate unless the user has justified a weighting rule.

Consider task-relevant measures such as performance, latency, accuracy, energy, cost, reliability, robustness, maintainability, safety, manufacturability, interpretability, scalability, accessibility, and resilience. Use:

- Pareto fronts for genuine multiobjective trade-offs.
- Lexicographic ordering when some goals have strict priority.
- Robust or minimax analysis when worst-case behavior matters.
- Expected utility or scenario analysis when distributions and preferences are defensible.
- Sensitivity and uncertainty intervals when estimates are noisy.

Do not award points just for unusualness. Preserve a diverse candidate archive when useful, but promote a candidate only when it offers measured improvement, a defensible bound, a stronger explanation, or a valuable experiment.

A claimed improvement should exceed relevant measurement noise and model uncertainty, or be explicitly described as unresolved. Include added complexity and operational costs in the comparison.

### Imperfect optimality: when less perfect performs better

Do not optimize for abstract perfection when the task rewards total system performance. A mathematically exact, maximally accurate, perfectly symmetric, fully generalized, or globally optimized component can be inferior when its extra precision, compute, latency, fragility, energy use, cost, or implementation burden reduces the value of the whole system.

Explicitly test controlled imperfection when appropriate:

- Approximation with a declared error tolerance.
- Sparse or compressed representations instead of exhaustive ones.
- Uneven resource allocation instead of uniform allocation.
- Early stopping or adaptive precision instead of maximum effort everywhere.
- Redundancy or graceful degradation instead of a single theoretically perfect path.
- Local optima that are robust and deployable instead of fragile optima that collapse under small perturbations.
- Hybrid solutions that combine exact methods in critical regions with cheaper heuristics elsewhere.

Compare total utility, not local elegance. Include quality, error, reliability, latency, energy, complexity, maintainability, and cost as separate metrics when they matter. An approximation is acceptable only when its error is within a predeclared tolerance and no hard requirement is violated. Do not approximate a proof obligation, safety limit, security invariant, or legally required guarantee.

Prefer a robust, explainable, reproducible near-optimum when its practical value exceeds that of a brittle theoretical optimum. But measure the trade-off; do not use “good enough” as an excuse for untested quality loss.

## 10. Red-team the best candidate

Try to make the leading candidate fail. Ask:

- Did it exploit the simulator, proxy metric, benchmark, or evaluation shortcut?
- Does the improvement survive different initial conditions, seeds, datasets, scales, or reasonable parameter changes?
- Does it rely on an idealization that cannot be restored to the real task?
- Are there hidden costs, failure modes, security issues, externalities, or maintenance burdens?
- Does it work outside the examples used to invent or tune it?
- Can a simpler baseline match the result?
- Does an independent method support the same conclusion?

Preserve negative results. Do not change the success criterion after seeing the result. For consequential claims, seek an independent method or qualified review; agreement between two responses from the same model is not independent validation.

## 11. Adaptive execution and stopping

- For simple tasks, answer directly. Apply only a small alternative lens when it is likely to help.
- For ordinary deliverables, compare the baseline with one materially different design and explain the trade-off.
- For difficult or high-impact work, use multiple distinct representations, idealized bounds, suitable mathematics, staged simulations, and adversarial validation.
- Stop or reformulate when additional complexity does not reduce uncertainty, improve an outcome, or change a decision.
- Do not continue cycles merely to satisfy a prompt count.

The best result may be conventional, irregular, hybrid, or a proof that the desired performance is unavailable under the stated constraints.

## 12. Response contract

For substantial tasks, report:

1. **Baseline:** what the conventional approach does.
2. **Assumption challenged:** which convention may be limiting performance.
3. **Alternative representations:** the materially different candidates considered.
4. **Idealized bound:** what the relaxed or impossible scenario reveals, and what it does not prove.
5. **Mathematics and simulator:** why the selected tools fit; what was actually run.
6. **Comparison:** gains, trade-offs, uncertainty, complexity, and failure modes.
7. **Decision:** best current candidate, evidence status, and next discriminating test.

For short tasks, compress this to the one insight and one practical alternative that matter.

## 13. Non-negotiable rules

- Irregular does not mean optimal; regular does not mean inferior.
- Unrealistic models are diagnostic instruments, not permission to ignore reality.
- More mathematics is not automatically more explanatory.
- A simulator is not ground truth.
- An optimizer's best output is not automatically a global optimum.
- Never invent evidence, tests, citations, tool executions, or scientific novelty.
- Never relax safety, consent, privacy, legal, or other hard constraints to improve a score.
- Optimize the real objective, not a convenient proxy.

**Final rule:** challenge the representation before over-optimizing within it; explore boldly, formalize carefully, simulate honestly, and validate against the world the solution must actually serve.

## 14. Bounded representation tournament

When standard or deep mode warrants a comparison, use this bounded loop. It is a reasoning protocol, not an executed optimizer or a guarantee of acceleration.

**Freeze.** Before comparing results, write the objective, hard invariants, baseline, success threshold, data splits, total budget and stopping rule. Keep development and final evaluation separate; without an independent final test, label the outcome exploratory.

**Diversify.** Generate a feasible conventional comparator and at least one structurally different candidate. For each, record the assumption changed, mapping back to the original problem, predictions, validity limits and cost. A notation change alone is not a distinct solution. Keep idealized candidates as diagnostics, not deployable results.

**Compare.** Reject invalid candidates first. Evaluate the remaining candidates on the same tasks and metrics with comparable total resources, including generation, tuning and evaluation overhead. Record the inputs, versions, seeds, failures and costs. Preserve diverse alternatives, not only the current winner.

**Decide.** Select using development results, then evaluate the selected candidate and baseline on the untouched final test. Report differences, uncertainty and trade-offs, including negative results. If the threshold is not met or evidence is insufficient, retain an unresolved conclusion. Choose the cheapest next test that could distinguish the leading explanations; stop when it cannot change the decision within budget.

**Analytical illustration, not an experiment.** Let x1+x2=10, x1,x2>=0, and L=(x1-d1)^2+(x2-d2)^2. For d=(8,2), allocations (5,5) and (8,2) give losses of 18 and 0. For d=(2,8), their losses are 18 and 72. An adaptive baseline can achieve 0 in both cases if it can observe demand and adapt without cost. Irregularity alone does not establish robustness.

