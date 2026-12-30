# Arjé (Agent Skill)

**Package version:** 4.24.0-dev (unreleased)
**Runtime:** Python 3.10+; standard library only.

This is the self-contained Agent Skill bundle. Copy the whole directory; do not install only SKILL.md.

## Automatic reformulation

Run `python tools/ufd_certify.py templates/reformulate.example.json`.
See [equations, assumptions and example](references/REFORMULATION.md).

## Exact linear feasibility

Run `python tools/ufd_certify.py --out checks.json` to solve seven examples.
Then use `python tools/ufd_certify.py --verify checks.json` to check witnesses
and contradictions without running the solver. For custom cases, pass the
same original input file before either option. The command covers bounded
shared controls, uncertain scalar gains and ideal planar beam balance.
[Guide, proofs and limits](references/CERTIFICATES.md).

## Mathematical checks

Run `python tools/ufd_inquiry.py` to try eight paired examples. Supply a JSON
batch for conditional regularity, Gaussian capacity, photon recoil and exact
Hessian checks. Use `--out result.json` followed by
`python tools/ufd_inquiry.py --verify result.json` for deterministic replay.
[Guide and mathematical arguments](references/INQUIRY.md).

## Continuous search and exponential fitting

The v2 scheduler resumes each optimizer in memory after each allocation. Set
`"mode": "restart"` in a portfolio spec to compare the old independent restarts.
Use the original engine revision to verify v1 artifacts.
See [allocation and replay semantics](references/AUTONOMOUS_INTEGRATION.md).

For pressure-volume data with a specified model y = a (1 − exp(−b x)), try

```sh
python tools/ufd_profile.py templates/misra1a.example.json
```

Supply [x, y] rows and nonnegative bounds for both parameters. The tool
solves for amplitude at each rate and assumes the resulting one-dimensional
loss is unimodal. The input includes the NIST source URL.

## Install for Claude Code

Project scope: .claude/skills/arje/. User scope: ~/.claude/skills/arje/. Remove an older copy called universal-form-discovery, so that the skill is not listed twice.

PowerShell from the Arjé repository root:

~~~powershell
New-Item -ItemType Directory -Force "$HOME\.claude\skills\arje" | Out-Null
Copy-Item -Recurse -Force ".\universal-form-discovery\*" "$HOME\.claude\skills\arje\"
~~~

## Install the standalone noncanonical-optimization skill

This cross-domain skill can be used independently of Arjé. From inside this package directory:

~~~powershell
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
Copy-Item -Recurse -Force ".\skills\noncanonical-optimization" "$HOME\.claude\skills\"
~~~

Use it for tasks where changing the representation, structure, assumptions, or simulator may improve the outcome. It applies to software, engineering, research, design, planning, learning systems, and workflows. It is deliberately proportional: simple tasks remain simple.

## Verify

~~~bash
python -m unittest discover -s tests -v
python tools/ufd_check.py
python tools/ufd_search.py compare templates/optimization.example.json --out ./research/scalar.json
python tools/ufd_search.py verify ./research/scalar.json
python tools/ufd_pareto.py compare templates/pareto-search.example.json --out ./research/pareto.json
python tools/ufd_pareto.py verify ./research/pareto.json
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
python tools/ufd_engine.py init templates/research-plan.example.json ./research/demo
python tools/ufd_engine.py dossier ./research/demo --out ./research/dossier.md
python tools/ufd_protocol.py validate templates/experiment-protocol.example.json
~~~

## Contents

- SKILL.md: research protocol.
- skills/noncanonical-optimization/SKILL.md: standalone cross-domain optimization skill; also included in the development repository at skills/noncanonical-optimization/SKILL.md.
- references/: domain methods, scientific quality gates, scalar, Pareto, quality-diversity and symbolic search, claim/evidence and experiment protocols.
- schemas/: machine-readable claim/evidence, experiment protocol, Pareto search and symbolic-discovery schemas.
- tools/: plan, metadata search, evidence graph, protocol manifest, scalar search, NSGA-II Pareto search, MAP-Elites quality-diversity search and grammar-guided symbolic discovery.
- tools/ufd_representations.py: deterministic tournament of bounded, bijective coordinate reparameterizations using common samples and equal budgets.
- templates/: research plans, scalar optimization, Pareto search, symbolic discovery and experiment manifests.
- tests/: offline tests for packaged tools.

Symbolic discovery evolves expression trees from numerical observations using a finite grammar, unit checks, a training-only error/complexity Pareto archive, representatives of distinct structural families and configurable random injection to reduce premature convergence. Comparisons report predictive performance and formula/family diversity separately. Its holdout results are diagnostics, not proof of generalization. Limits: Candidate search is not proof or physical validation. The Pareto front is limited to two declared objectives and includes a ZDT1 analytic reference benchmark. Protocol manifests do not prove an experiment occurred. Metadata search is not full-text appraisal.

## Representation tournament

The representation tournament compares several bounded coordinate maps without changing the objective or feasible box. It is a finite random-sampling experiment with common random numbers, not an adaptive universal representation learner or proof of algorithmic superiority. See references/REPRESENTATION_TOURNAMENT.md.

## Transformation discovery

Use tools/ufd_transform.py when the objective is an explicit expression. It derives separable blocks and box-constrained quadratic variables from the expression, combines them with positive-domain warps, races the forms, drops losers with a recorded reason and confirms the survivor on fresh seeds. It keeps the original form unless the advantage is confirmed, and reports whether the gain also covers the cost of selecting. To get an answer without the race, use its solve command. See references/TRANSFORM_DISCOVERY.md.

## Explainable evolution

Use tools/ufd_evolve.py to recover a short law from a table of numbers, and tools/ufd_loading.py to fill a vehicle with boxes. Both breed candidates, record the parents and the edit behind each one, and return the genealogy of the winner, what is lost without each of its parts and a replayable artifact. A law describes the supplied rows. A loading plan is proved optimal only when everything fits or no space is left. See references/EXPLAINABLE_EVOLUTION.md.

## Free-form design

Use tools/ufd_freeform.py when the shape itself is unknown and the law is linear in its sources. It explains each decision and, for magnets, returns a building plan. Then label the advantage with tools/ufd_reality.py, which marks a shape that only wins in a simple model. Use tools/ufd_maxmin.py when you already have a table of responses. See references/FREE_FORM_DESIGN.md.

## Red team

Use tools/ufd_redteam.py before reporting an advantage. It strengthens the rival by itself, looks for the usual mistakes and returns the gain that is left. See references/RED_TEAM.md.

## Missing rivals and whole investigations

Use tools/ufd_rivals.py to find the kinds of rival that nobody proposed, and tools/ufd_investigate.py to go from a list of questions to an audited conclusion. See references/AUTONOMY.md.

## Simulate

Use tools/ufd_deviation.py to ask whether measurements hold behaviour that the accepted theory does not explain. A candidate still needs other data and a search of the literature. See references/DEVIATION.md.

Use tools/ufd_matter.py to judge whether an invented compound is more stable than every mixture of the known phases listed, with an exact proof for the energies given. See references/MATTER.md.

Use tools/ufd_simulate.py to calculate what a physical case does, in seven fields. Every value comes with an error bar, and a case outside the model is refused or marked. In 280 new cases an independent answer was inside the bar in 278. See references/SIMULATE.md.

## Start from the wanted result

Use tools/ufd_outcome.py when nobody has chosen the technology. It starts from the result and the limit that nature sets, not from an existing design, and finds what limits the best idea and what all of them take for granted. In its first test it gave a better design in 4 of 6 problems, below its target of 5. See references/OUTCOME.md.

## Begin from a simulator

Use tools/ufd_begin.py to write the problem from an ordinary simulator and a description. It lists what it cannot know. It missed its targets in the last test, so review the plan. See references/BEGIN.md.

## Evidence appraisal

Evidence graph v2 requires every source to begin as recorded. Run review-evidence with a substantive note before linking it to a claim as support, contradiction or qualification. Previous v1 claim conclusions are kept as legacy metadata and must be reassessed.

Comparison artifacts include paired per-seed differences and a deterministic bootstrap interval for their median. Treat this as a descriptive uncertainty summary, not a significance test. Ten seeds are exploratory.

Protocol locks and run records use exclusive output paths; choose a new path for every revision/run. Verification also checks metric and artifact structure, not just the SHA-256.

Dossiers omit local absolute paths and include core-file SHA-256/size metadata. Symlinks that escape the workspace are rejected; the inventory is limited to core project files.

Protocol JSON contracts: schemas/experiment-run-manifest.schema.json documents operator input; schemas/experiment-run-record.schema.json documents the generated, protocol-bound output record.

Verified run comparison is available through tools/ufd_protocol.py compare and verify-comparison. Each report binds its source run files and hashes and can be rebuilt during verification. Failed/inconclusive outcomes are counted separately.

Comparisons require matching non-group environment fields; only the declared grouping factor may vary, preventing obvious environment confounding.

Metric uncertainty requires an explicit uncertainty_type; confidence-interval half-width also requires a confidence level. Comparisons preserve the per-run uncertainty metadata and do not average unlike definitions.

Multi-metric comparisons can analyze several outcomes from the same verified run set using repeated --metric arguments. Each outcome keeps its own units and uncertainty metadata; Arjé does not combine them into a weighted score or apply multiple-testing correction.

Paired protocol comparisons also report sample standard deviation and deterministic percentile-bootstrap 95% intervals for mean and median deltas. These remain descriptive, not confirmatory; fewer than ten paired seeds are labelled exploratory.

Paired sample-size planning requires sampling.paired_design: true in the frozen protocol and is available as a transparent normal-approximation aid for one predeclared primary outcome. It is not an exact power analysis or guarantee; see references/EXPERIMENT_PROTOCOLS.md.

Paired comparisons expose unmatched and missing-seed coverage so users can distinguish group summaries from the subset used for paired deltas.

Paired sample-size sensitivity grids evaluate combinations of predeclared effect and paired-difference SD scenarios. They assign no scenario probabilities and do not turn extrema into confidence bounds.

The sample-size plan reports whether its attrition-adjusted estimate exceeds the sample size declared in the frozen protocol. It reports a shortfall but never edits that protocol.
