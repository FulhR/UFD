# Changelog — Arjé

## 4.24.0-dev — 2026-12-20 (unreleased)

- Reviewed the code with the Python checks of ECC and by altering saved results on purpose, and corrected what could be reproduced:
  - ufd_deviation verify said that the whole search had been repeated, but it compared only five parts of the answer. The causes, the chances between instruments, the largest effect and the next measurement could be changed without notice. Now it compares everything.
  - ufd_deviation, ufd_uses, ufd_matter and ufd_sources replaced an existing `--out` file, and with it an earlier result. Now they refuse, as the other tools do. `arje.py search` and `arje.py pareto` also refuse. Called directly, ufd_search.py and ufd_pareto.py still replace the file, because a change in them would stop earlier results from verifying.
  - One provider that closed the connection or gave an unexpected answer made ufd_sources lose the papers found by the others. Now it keeps them and names the provider that failed.
  - The verifiers of ufd_freeform and ufd_maxmin accepted a result whose statement of limits had been changed.
- UFD is now called Arjé. `tools/arje.py` is the main command and reaches every tool by a short name. The skill is called `arje`. The `ufd_*.py` files, the `ufd.*` formats and the package folder keep their names, so old commands work and saved results still verify.
- Added tools/ufd_uses.py, which goes from a known phenomenon to its uses and compares each one with its best rival under uncertain data. None of the first five uses passed. In a second round, chosen after seeing the first, setting two clocks through a closed wall of ordinary steel with the photon pairs of positron annihilation beat every rival considered in 97% of the draws. It is a calculation, not a test.
- Added tools/ufd_matter.py, which writes hypotheses of new compounds by exchanging ions and proves whether one has less energy than every mixture of the phases listed. In its first use Ba4Ca(IO6)2, absent from the databases that could be read, passed every test: it wins by 21 to 27 meV per atom in quantum calculations. It is a candidate, not a discovery, until a laboratory makes it. Two others were refuted or left undecided, and only 197 of 307,013 new formulas were calculated.
- Second round of new matter: 1,249 more structures calculated. Cs2Li2TiS4, RbGeON and KSiON, absent from the databases that could be read, passed every step and are unconfirmed candidates. The search also found, without knowing it, five compounds that laboratories had already made. Two borates fell once the simpler members of their family were calculated, and the guide now asks for that.
- Added tools/ufd_deviation.py, which compares measurements with the accepted theory and looks for behaviour that it does not explain, with up to 8 million hypotheses and a bar that rises with their number. In a hidden test it found 35 of 40 deviations with 2 false alarms in 60 traps, so two of the three targets were met. The third was not: an ordinary spline test detects them just as well, although the law found by the tool is closer to the truth. On real data it found by itself the accelerated expansion and shells of nuclei. A candidate in DES supernovae was not confirmed in Pantheon+, so there is no new physics.
- Hit the battery of the two-seat car from below. The floor of the car did not stand the 150 J of the Chinese rule in calculation. A guard of steel on honeycomb of about 7 kg does, in 160 of 160 draws, but not a sharp object fixed to the road and taller than the clearance by about 2 cm.
- Put the battery of the two-seat car through a crash, with a new program checked against three published tests of crushed cells and against CalculiX. It needed a frame and floors glued to the cells: 244 kg. No cell is squeezed by more than 15% with 50 g, 100 kN or a pole of 250 kN. Above about 330 kN the floors may tear, and if the water of a zone is lost, that zone may burn.
- Looked for a way to get 245 fusions from each muon by freeing those stuck to helium. Not reached: the best design gives 143 in calculation against 126 for a solid block. Beads with an accelerator beside them could pass 245 only with nearly perfect machines, and keeping the fuel frozen costs at least twice what each fusion gives, so the idea is closed.
- Searched for a stable element 115 with a deformed model that needs no correction. Mc-299 lasts about 8 hours, and nothing is stable in ordinary conditions. Under the pressure of the crust of a neutron star Mc-373 may be, but the 50% fixed in advance was not reached (31% to 42%).
- Calculated the energy balance of 12 ways to make antimatter and use it at once. None gives a gain, and muons for fusion come closest.
- Drew a third body for the two-seat car: one wide hull with the people side by side, the battery in the middle and crush zones on every side, after reading the crash rules of the UN and the United States. A table goes rule by rule and says what is drawn, what is only calculated and what is missing. It uses 14.4 kWh per 100 km at 110 km/h, so the goal of 11 was not met, and all the power reaches the ground from 244 km/h with only the driver, not from 200. In calculation, heat engines and superconductors do not pay in this car. Not built, not approved.
- Designed a battery for the two-seat car from its needs, with a simulated fire inside the search. A honeycomb with water in its walls weighs 225 kg in calculation, and one burning cell does not light the next while it keeps its water. It is 7% smaller than the best ordinary battery found, so the goal of 25% was not met. Not built.
- Calculated from protons and neutrons whether any isotope of element 115 could be stable. The longest-lived one, with 184 neutrons, has a middle half-life of about 23 seconds, and the chance of 20 years is about 1 in 10,000. One of the four tests fixed in advance was not met, and its errors favour a stable element.
- Drew a second body for the two-seat car, because the first one could not turn its front wheels far. The new one turns in a circle of 11.3 m and has a wing that moves by itself. It puts the full power on the ground from 188 km/h with only the driver. It uses 9.1 kWh per 100 km at 110 km/h, so the goal of 8 was not met. Not built.
- Designed a two-seat car around that motor: three slender hulls, with the people in tandem in the middle and the wheels and the battery at the sides. In calculation it weighs 1,064 kg with two people, reaches 100 km/h in 2.45 s and uses 7.1 kWh per 100 km at 110 km/h. The full power reaches the ground at 200 km/h only with two people. With uncertain data the energy goal holds in 46% of 400 cases and the power goal in 16%. Not built.
- Designed a compact 1,200 hp electric motor from the wanted push, without an existing one as a start. It weighs 11.5 kg in calculation against about 15.2 kg for the best published motor scaled to the same power. The goal of 12.1 kg holds in only 30% of 400 combinations of uncertain data. Not built.
- Raised the proved lower limit for spherical dynamos from 9.632 to 12.240, with a sharper bound for pairs of high frequencies. combine.py now accepts tail logs split in several files. A separate review with other programs repeated all 620 cases and found no gap.
- Added tools/ufd_simulate.py, seven simulators that give an error bar with every value: motion and reactions, coils and magnets, light on layers and spheres, frames, steady fields, slow flow and quantum states. In 280 new cases the answer of an independent program or an exact formula is inside the bar in 278. They agree with 77 published results, mark 21 cases outside their limits and reach five known optima. The skill no longer says that it is not a scientific model or a simulator. It still says that it does not guarantee discoveries.
- Raised the proved lower limit for spherical dynamos with a no-slip wall from 8.079 (Petkov, December 2026) to 9.632, with a new bound for the high magnetic frequencies. A second program written from the argument reproduces the three pieces and found no gap.
- The rival search now shares numbers between different kinds of part, such as a coil and another with the opposite current, and follows many chains of simplifications. It also tries every symmetric family of rivals and searches whole designs from nothing. In two rounds of 24 reserved cases of six new fields UFD is right in 19 and 18, and the version before in 9 and 7. The target of 21 was not met.
- Corrected the levitation gain with 1 g from 2.8% to 1.5%, because the new search found a stronger simple rival.
- Added references/OUTCOME.md and tools/ufd_outcome.py, a step before design: it starts from the wanted result and the limit that nature sets, not from an existing design, and then attacks the largest loss and what every idea takes for granted. On six new problems, judged without knowing the side, the same model gave a better design with it in 4 of 6 (target 5) and found 7 valid principles that it missed without it, against 5 in the other direction (target 1.5 times). Neither target was met.
- Reviewed the whole structure again and corrected what could be reproduced:
  - The separate checker of the decision engine accepted some false proofs. It took a product such as `y*1` for y squared when the constant equals the position of the variable. It also rejected a few correct ones. The solver did not have the fault, and the eleven stored engineering certificates pass the corrected checker.
  - ufd_freeform verify said that everything had been computed again, but it did not look at the score of the ideal field, most of the certificate or the real units of the coils. Now it does, and it says what it does not repeat.
  - Several agents writing at once lost claims of the evidence graph, a limit that only the documentation mentioned, and broke the chain of the ledger. Writers now wait for each other, with tools/ufd_lock.py.
  - ufd.py now lists, runs and verifies the law and loading tools, and mentions ufd_begin.
  - Absurd numbers in a specification give a message instead of a trace in six tools.
  - The tests that need SciPy never ran in the automatic checks. Now they do, also on Windows, and one version of Python stays without packages.
- Studied how to get more slow positrons from the electron beam of GBAR at CERN. A stack of thin foils cut in strips, displaced by half a strip from foil to foil, gives about 2.6 times as many as the best rival found, in simulation. It falls below twice with 0.1 V between foils or with very reflecting walls, so the target was met only in part.
- Studied how to hold a strong steady field with little electricity. A closed superconducting coil with one small cooler that visits its shield and then the coil holds 5 T in a 20 mm hole with about 7 W, against 21 W for the best ordinary design found. With every datum pessimistic the ordinary design wins, so the target was met only in part. A second round with two other designs and 300 random combinations of the data missed both of its targets.
- Studied a compact engine for Starship. A disc of 19 small nozzles is 37% shorter than Raptor 3 with the same thrust, but it costs 1 to 3 tonnes of payload, so the goal was not met. The 2,908 designs tested are stored.
- Added four exact models to tools/ufd_certify.py: the least worst error with and without a sensor, one action per ambiguous reading, the slowest control that satisfies every rule, and force and torque balance of beams in 3D. They agree with HiGHS in 599 decided problems of 600.
- A decimal number in the results of a certificate file is now rejected, because it could pass for a text label.
- UFD can now receive the signed errors that a design must cancel, as in coils, filters or lamps. On 18 reserved cases of six new fields it is right in 18, and the version before in 6. A stronger rival found later leaves 17. With only the score it is right in 8.
- Corrected the published figures of the autonomy test with a second referee that shares no code with the tool. Whole investigations are right in 27, 26 and 32 of 36, not 31, 28 and 33, so the 90% target was not met in any round. Known better kinds of rival are 148 of 157, not 153. Added benchmarks/autonomy_recheck.py.
- The autonomous investigation leaves a mesh that a design has fooled, repeats groups of parts with their own ties, accepts a function that generates new samples, and says "undecided" when its searches from nothing do not reach the best simple rival.
- Added tools/ufd_begin.py, which writes the problem from an ordinary simulator and a description, and lists what it cannot know. In five rounds with new problems it never met its targets for recovering facts, naming what is missing and giving a good start. In the last one it recovered 90 of 105 facts, named 8 of 12 missing facts, gave 6 of 12 good starts and stated 4 false facts of 174.
- The rival search no longer stops when a family has no number to change.
- The red team can now ask for as many new samples as it needs to tell whether a design is adjusted to its own data. It flags 67 of 67 in ten fields, four of them new, with no false alarm of that check in 57 clean cases. With a fixed list of 24 scenarios it flags 57 of 67.
- The rival search and the autonomous investigation can now receive the rules of a problem as constraints. On 18 new problems the target was not met: 17 correct with them and 18 without. On levitation, a case already seen, they are what lets UFD find the best arrangement alone.
- Protected the search against a crash of SciPy 1.16 to 1.18.
- Studied passive levitation with permanent magnets and graphite, a subject chosen by another person. Free arrangements leave 1.5% to 3.8% more free space than the strongest simple rival, so the 20% target was not met. The nine investigations without help did not reach a correct conclusion.
- Tested the spreading light sail with heat and a mechanism. The advantage survives in 2 of 8 cases, only with extremely pure silica or nitride, so the target was not met.
- Added a light sail whose ribbons move apart during the flight to follow the colour of the laser. In calculations it needs 25% to 88% less distance than the strongest fixed sail found, in eight cases.
- Added tools/ufd_rivals.py, which looks for a kind of rival that nobody proposed. It finds 148 of 157 known better kinds in three rounds (corrected), with no false alarm in 81 controls. The red team includes it as a tenth check.
- Added tools/ufd_investigate.py, which goes from a list of questions to an audited conclusion without help. It is correct in 27, 26 and 32 of 36 cases in three rounds (corrected), below its 90% target.
- Added a plan for a copper model of the cage without a hole, with printable parts and a table of points to measure. One wire of 34 turns keeps the depth within 1.4%. Calculated, not built.
- Added magnetic nozzles for an antimatter engine. Free coil shapes beat the best classical nozzle by only 1.5% to 2.9% in thrust, so the target was not met.
- Added tools/ufd_redteam.py, which attacks a claimed advantage before it is reported. It strengthens the rival by itself and flagged 302 of 304 planted mistakes of seven kinds, with no false alarm in 96 clean cases. Its check for designs adjusted to their own data flags 27 of 36, below the target.
- Added tools/ufd_maxmin.py, a search for fields that must be strong in some places and weak in others. It beats six standard methods on 72 unseen problems with equal time, with ties in more than half.
- Added a cage without a hole that can be wound: the search limits the bends of the wire. Made of separate loops with no bend below 5 mm it is 15.9% to 21.8% deeper than the best rival found under the same rule, and 11.3% to 13.8% deeper than the first ideal rival, which ignores the bends.
- Added superconductor limits, stresses and a building plan for the cage without a hole. The smooth design keeps an 11.5% to 13.8% lead, but many bends are too tight to wind and it loses without those wires.
- Added a magnetic cage for antimatter whose field never vanishes: 11.8% to 15.1% deeper than the strongest rival, checked by a second program.
- Proved by computer that the warp shell satisfies the energy conditions at every point. The first published version did not, in a thin strip at the axis, and was repaired without a change in mass.
- Added the same warp shell with Einstein's equations in full: 33.6% less mass than the best spherical shell found. The lower bound to leading order is now checked with exact fractions.
- The skill now requires checking a simulator against published results, including the position of the optimum, before searching with it.
- Tested free targets and magnets for a positron source with two simulators. None beats the published design, and an apparent 13% lead was a mistake of our first accelerator model.
- Added the lightest warp shell found to leading order in gravity, with all energy conditions, and a lower bound for every shape.
- Tested magnetic field concentrators for tiny sensors with real ferrite. Free shapes gain less than 4% over an ordinary optimized design, so the line is closed.
- Added tools/ufd_reality.py, which labels an advantage as robust, fragile or only present in a simple model. Tested on the vacuum force with real gold: no free shape found is much better than a plate with a hole.
- Added tools/ufd_freeform.py, which finds the shape of a field and its sources from a linear physical law, explains each decision and returns a building plan. Tested on a magnetic cage for antimatter: 8% to 10% deeper than the best classical pair of coils.
- Added computer-assisted proofs that the best known codes for reading any of five or six bits from one qubit are optimal, each checked by a second program.
- Added a computer-assisted proof that the best known code for reading any of four bits from one qubit is optimal, checked by a second program.
- Compared the wind-farm search with TopFarm on the same wind and computing time. UFD wins with 36 and 64 turbines, and there is no winner with 16.
- Added wind-farm layouts optimized for two wake models at once. They keep a small lead over the published ones in three reserved models.
- Tested the wind-farm layouts below, unchanged, with three more realistic wake models. Most of the advantage does not hold.
- Added a computer-assisted proof of the minimum L2 star discrepancy of up to 10 points in the square, checked by a second program up to 9.
- Added wind-farm layouts that beat the best published energy we found for 36 and 64 turbines of IEA Wind Task 37 case study 1, with a separate checker.
- Added a test of UFD's reformulation in front of Ipopt on 341 fits to real data. It does not help.
- Added a comparison with tools that read the formula on 158 new CUTEst problems. Ipopt is better than UFD.
- ufd_transform solve now searches with exact derivatives of the formula, and accepts up to 100 variables. Use method hybrid for the earlier behavior.
- Added a comparison on 134 CUTEst problems, where the hybrid search ties with restarted L-BFGS-B.
- The law tool widens its search to nested formulas, such as quotients of sums, when no short exact law appears. Its artifacts have a new `nested` field, and artifacts written before this change no longer verify.
- The hybrid search moves to covariance adaptation where gradients mislead. The same seed can give different points.
- The hybrid search no longer gets stuck in narrow curved valleys. The same seed now gives different points.
- Added tools/ufd_audit.py, a separately written checker for decisions of the engine. ufd.py verify now runs it as well.
- Added exact certificates for the optima of five classical engineering problems in eleven versions.
- The decision engine combines constraints for stronger bounds. Artifacts have a new optional `weights` field, and earlier artifacts still verify.
- Added --memory for every tool of ufd.py.
- Removed the second copy of the code. universal-form-discovery/ is now both the source and the installable skill, so run the commands from that folder.
- Fixed the check of the stored benchmark results, which had failed since the search code was compiled. It now requires intact data and names the source files that changed later.
- Added a hybrid search and a direct solve command, compiled expressions with identical results, and a held-out comparison on SciPy's benchmark functions.
- Added one entry point, tools/ufd.py, that lists, runs and verifies ten tools with JSON answers for any agent.
- Added the Heilbronn challenge with exact lower bounds for 7 to 20 points and a protocol fixed before the run.
- Added a decision engine that proves or refutes bounded problems with rational constraints, returns exact certificates, resumes unfinished proofs from memory and reuses earlier decisions.
- Added explainable evolution: a breeding core that records the parents and the edit behind every candidate, a recovery tool for short laws, and a vehicle-loading tool with bred placement rules and an independent plan checker.
- Translated the whole repository to English. The example identifiers and the text summaries of ufd_certify and ufd_inquiry changed. Report formats did not.
- Added a discovery-memory command that searches recorded outcomes and reports supported/refuted pairs, separating direct conflicts from results with different or undeclared conditions. Existing v1 records remain readable.
- Added a transformation selector that derives exact reformulations from an expression, races them, records why each is abandoned and confirms the survivor on fresh seeds, with a protocol frozen before measurement.
- Compile affine equations, absolute error bounds and box uncertainty into checkable rational inequalities.
- Avoid materializing every remaining pair in dense two-dimensional projections. This resolved case 955 at the existing pair limit.
- Added rational witness and infeasibility certificates, an independent arithmetic checker and an interval gain reduction.
- Added replayable inquiry batches with conditional regularity, spectral, momentum and Hessian checks.
- Added continuous optimizer trajectories to the v2 scheduler with an explicit restart control and per-prefix replay.
- Added an optional 100-instance evaluation, frozen per-family selector and a bounded exponential fitting tool with the NIST Misra1a example.

## 4.23.0-dev — 2026-12-19

- Integrated NCX noncanonical optimization guidance, MAP-Elites quality-diversity search, grammar-guided symbolic discovery, evidence canvas and Universal Creation Loop protocol.
- Added the first executable representation tournament: deterministic common-sample comparison of bijective affine, nonlinear, asymmetric, logarithmic and reciprocal coordinate maps under equal budgets, with hash-bound replay and mirrored tests.
- Added a strict limitation statement: v1 changes sampling density over the same box; it does not learn arbitrary representations, run physical simulators or establish global optimality.

- Added a bounded MAP-Elites quality-diversity search engine with problem-bound descriptor archives, deterministic mutation/random injection and a random archive baseline.
- Added strict specifications, safe-expression reuse, SHA-256 artifact sealing/replay, CLI, Rastrigin example and mirrored package tests.
- Enforced that declared run start times cannot precede the frozen protocol registration time, both when recording and when verifying a rehashed record.
- Added explicit Explore/Validate separation; descriptor diversity is not proof of scientific novelty or physical validity.
- Added paired MAP-Elites versus random comparisons across predeclared seed labels, descriptive bootstrap intervals and an oriented QD-score.
- Fixed the packaged Skill's preregistration example, aligned package/repository version metadata, and added regression coverage for version drift.
- Extended the Python 3.10–3.13 CI matrix to execute and replay the QD comparison in both repository and distributable package.
- Added grammar-guided symbolic equation search with genetic programming, compatible-subtree crossover/mutation, a random-grammar baseline, unit-aware operators and a training-only error/complexity Pareto archive.
- Added deterministic train/holdout splits, paired algorithm comparisons, SHA-256 data/spec/engine binding, replay verification, schemas, synthetic square-law example and package regression tests.
- Preserved best representatives of distinct symbolic tree/operator families alongside the error/complexity Pareto archive.
- Aligned unit-symbol validation with the JSON schema, rejected non-finite RMSE calculations, and documented that raw observations are embedded in reproducible artifacts.
- Added configurable random-candidate injection and a counter for the number of distinct expression-tree families encountered.
- Added paired symbolic-search diversity summaries for unique formulas and structural families, kept separate from predictive-error comparisons.

## 4.22.0-dev — 2026-12-19 (unreleased)

- Compared paired sample-size estimates with the frozen protocol's declared sample size.
- Reported below-target status and additional paired units required, without mutating registered protocols.
- Added schema coverage and regression tests for declared and undeclared sample-size cases.


## 4.21.0-dev — 2026-12-19 (unreleased)

- Required an explicit `sampling.paired_design: true` declaration before paired sample-size estimation.
- Kept the field optional for legacy protocol compatibility, while updating the example protocol, schema, docs and regression tests.


## 4.20.0-dev — 2026-12-19 (unreleased)

- Added an auditable paired sample-size sensitivity grid over supplied effect and paired-difference SD scenarios.
- Added per-scenario hashes, scenario verification, schema, CLI and monotonicity/invalid-grid regression tests.
- Explicitly documented that scenario grids assign no probabilities and are not confidence bounds or exact power analyses.


## 4.19.0-dev — 2026-12-19 (unreleased)

- Added explicit paired-seed coverage, unmatched-seed lists and counts of completed metric values excluded from paired deltas.
- Kept unpaired values in descriptive group summaries without mixing them into paired bootstrap calculations.
- Added schema fields and a regression test that verifies the comparison can be rebuilt from source run files.


## 4.18.0-dev — 2026-12-19 (unreleased)

- Added a hash-bound paired sample-size planning estimate using a documented large-sample normal approximation.
- Added protocol-bound plan verification, explicit alpha/power/effect/paired-SD/attrition inputs, schema and CLI regression tests.
- Documented assumptions and limitations; explicitly did not claim exact power or guaranteed achieved power.


## 4.17.0-dev — 2026-12-19 (unreleased)

- Added deterministic percentile-bootstrap 95% intervals for paired mean deltas alongside median intervals.
- Added sample standard deviation, explicit bootstrap method/seeds and conservative interpretation labels for paired-seed counts.
- Kept all paired summaries descriptive and non-confirmatory; expanded tests and schema documentation.


## 4.16.0-dev — 2026-12-19 (unreleased)

- Added hash-bound multi-metric experiment comparisons over one verified run set and frozen protocol.
- Preserved separate units, uncertainty semantics, per-metric directions and paired-seed summaries.
- Added strict multi-metric schema, verification/rebuild path, CLI support and regression tests.
- Explicitly avoided composite scores, multiple-testing corrections and confirmatory interpretations.


## 4.15.0-dev — 2026-12-19 (unreleased)

- Required explicit `uncertainty_type` when a metric reports uncertainty.
- Required a confidence level for confidence-interval half-widths, and rejected mismatched semantics.
- Preserved uncertainty type/level in comparison outputs without pooling unlike definitions.


## 4.14.0-dev — 2026-12-19 (unreleased)

- Enforced identical non-group environment fields across comparison groups to prevent unreported runtime/platform/hardware confounding.


- Added protocol-verified multi-run comparison grouped by declared environment fields.
- Added file-level provenance for each run input and a verify-comparison command that reloads/rebuilds the report.
- Preserved failed/inconclusive outcome counts separately from completed metric summaries; added paired-seed descriptive intervals.


## 4.13.0-dev — 2026-12-19 (unreleased)

- Added separate JSON schemas for experiment run-manifest input and normalized run-record output.
- Rejected unknown run-manifest, metric, artifact and run-record fields to prevent silently ignored typos.


## 4.12.0-dev — 2026-12-19 (unreleased)

- Removed absolute local workspace paths from exported dossiers.
- Added size/SHA-256 inventory for core plan, evidence graph, decisions and event ledger files.
- Rejected dossier core-file symlinks that resolve outside the workspace; added regression tests.


## 4.11.0-dev — 2026-12-19 (unreleased)

- Made protocol-lock and run-record output creation exclusive to prevent overwriting prior records.
- Hardened run verification for metric units/names, uncertainty/sample size, duplicate paths, artifact roles, SHA-256 format and byte sizes.


## 4.10.0-dev — 2026-12-19 (unreleased)

- Fixed the source catalog's trailing non-JSON characters, and added package CI checks for valid JSON resources and exact mirror parity.


- Added consolidated Markdown research dossiers covering predeclared plans, rival hypotheses, evidence graph/appraisal, decisions and event-ledger integrity.
- Added strict output-path no-overwrite behavior and regression tests for valid and tampered ledgers.


## 4.9.0-dev — 2026-12-19 (unreleased)

- Added paired bootstrap 95% intervals for median seed differences in scalar and Pareto comparisons.
- Added min/max and sample standard deviation of paired deltas with deterministic resampling and tests.

## 4.8.0-dev — 2026-12-19 (unreleased)

- Added an analytic ZDT1 reference benchmark with a known continuous Pareto front and hypervolume.
- Added a regression test for the theoretical hypervolume and a finite-budget NSGA-II convergence threshold.
- Added a conservative NSGA-II sorting-work cap based on budget × population_size.

## 4.7.0-dev — 2026-12-19

- Upgraded the claim/evidence graph to v2 with explicit recorded/reviewed appraisal state.
- Blocked supports/contradicts/qualifies relations to unreviewed evidence.
- Required reviewed direct evidence before evaluated/supported/contested/refuted claim states.
- Required contested status when both supporting and contradicting reviewed evidence exist.
- Added a conservative v1 migration and incremental review-evidence workflow.

## 4.6.0-dev — 2026-12-18

- Added SHA-256 artifact provenance, evidence graph, protocol registry, bounded scalar and two-objective Pareto search.

## Implementation boundary

The ZDT1 test validates the optimizer against a mathematical benchmark; it does not validate any physical model. Appraisal notes record declared human review; they do not verify reviewer identity, source authenticity, appraisal quality or scientific truth.
