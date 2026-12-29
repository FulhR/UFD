# UFD log

## 2026-12-20 · Certificate cycle

**Baseline.** Private version 725c9f9 already contained the analysis of regularity, information, momentum and stability. We kept the eight earlier examples and the verifier of their report.

**Improvement.** We added rational Fourier–Motzkin elimination, an arithmetic check independent of the solver, three models and seven examples. The [Certificates](../universal-form-discovery/references/CERTIFICATES.md) guide proves why two endpoints are enough for an interval of static gains. The general problems of delayed fields and curved geometry remain open.

**Measurement.** For each system we require either a witness that satisfies every row or a nonnegative sum that proves a contradiction. The external comparison uses scipy.optimize.linprog with HiGHS, zero objective and variables without sign restrictions. Inconclusive cases are counted separately and differences are kept. To repeat with Python 3.11.9 and SciPy 1.17.1, run from UFD

~~~sh
python -m benchmarks.feasibility 123
python -m benchmarks.feasibility 9876
~~~

The matrices and right-hand sides contain random fractions, with one to four variables and one to thirteen rows. Indices start at zero.

| Panel | Feasible | Infeasible | Inconclusive | Different decisions |
|---|---:|---:|---:|---:|
| Development, seed 123, initial | 454 | 543 | 3 | 0 |
| Development, seed 123, final | 454 | 546 | 0 | 0 |
| Validation, seed 9876, final | 444 | 555 | 1 | 0 |

The initial record is in feasibility-results.json. Indices 164, 310 and 684 reached the limit of 8192 pairs. Detecting opposite rows during the projection allowed them to be certified without raising it. The files feasibility-123.json and feasibility-9876.json record the final version. Agreement with a numerical solver serves as a contrast. The rational check of each certificate is the decisive evidence for the declared system. The development panel was used to improve the algorithm and is not an independent validation.

**Tests.** 260 tests ran in both copies, with 258 passed and two skipped because of symbolic link creation on Windows. The copies contain the same tests.

**Next priority.** Study index 955 of seed 9876 (4 variables, 13 rows, pair budget exhausted). Measure elimination order or reduction of redundant constraints on another reserved batch, without forcing conclusions when resources run out. Keep the verifier independent. Keep the earlier certificates and check their validity.

## 2026-12-20 · Automatic reformulation and case 955

Solved with 234 combinations and 1010 bound evaluations on the complete system.
The certified reduction from 13 to 5 rows left 16 combinations after preprocessing.
Each route was verified on the original rows. See [the report](case955.json) and
[the proof](../universal-form-discovery/references/REFORMULATION.md). The limit of 8192 pairs is unchanged.

| Seed | Use | Feasible | Infeasible | Inconclusive | Differences with HiGHS |
|---|---|---:|---:|---:|---:|
| [123](projection-123.json) | Regression | 454 | 546 | 0 | 0 |
| [9876](projection-9876.json) | Regression, includes 955 | 445 | 555 | 0 | 0 |
| [42679](projection-42679.json) | New validation | 460 | 540 | 0 | 0 |

These three panels evaluate the solver with rational matrices. The translator and
the reduction are tested separately. The earlier results are kept.
The agreement is limited to these small systems. To repeat, run
`python -m benchmarks.feasibility 42679` and change the seed as needed.
The next objective is to contrast the total cost of the reformulations and extend
the test set with external examples of higher dimension.

## 2026-12-25 · Decision engine

**Question.** Does one engine that proves and searches decide more than either activity alone, at the same budget?

**Setup.** `python -m benchmarks.solve SEED` generates 50 problems in each of four families with 2 to 4 variables and gives every method 1024 evaluations. An evaluation is one point or one box, and a box costs more time. Seed 1 guided development. Seed 2 was reserved for the table. The problems were generated here, so they do not represent an external benchmark.

| Method, seed 2 | Decided of 200 |
|---|---:|
| First version, direct bounds and no sign-change proof | 152 |
| Search only | 52 |
| Proof only | 160 |
| Even split | 163 |
| Default | 178 |

**Negative results.** Allocating by the last observed gain of each activity decided no more than proof alone on seed 1 (157 each), so it was removed. On the two families with an objective, proof only decided 87 of 100 and the default 81. The default wins because search supplies the points that the sign-change proof needs. No row was checked against an external global solver. The first version is not in the repository, so its row cannot be repeated. The other data are in [solve-2.json](solve-2.json).

## 2026-12-25 · Automatic selection of transformations

Added [ufd_transform](../universal-form-discovery/references/TRANSFORM_DISCOVERY.md). It proposes reformulations from the expression, measures
their advantage and drops the ones that add nothing.

**Negative result in development.** The first variable elimination only accepted variables with no products between
them. In the partly linear regressions it left two dimensions to search and passed confirmation in none of four cases.
Minimizing the coupled variables together leaves one dimension, and all four were confirmed. Waiting for two losses
before abandoning a form was also discarded, because it cost more without deciding better.

**Measurement.** [Protocol fixed beforehand](TRANSFORM_PROTOCOL.md) · [Data](transforms-730219.json). Seed 730219, 70 cases.

| Criterion fixed beforehand | Threshold | Result |
|---|---:|---:|
| Controls changed | ≤ 1 of 30 | 0 |
| Changes that improve the audit | ≥ 95% | 34 of 34 |
| Cases with structure that improve | ≥ 32 of 40 | 34 |

The prediction that separable and composite would always win after paying for selection did not fully hold. In the
audit they did so in 8 and 10 of 10. Five improvements in partly_linear were left unconfirmed.

**Next priority.** External problems whose structure was not designed here, and an internal optimizer that matches
SciPy DE when no transformation is useful.

## 2026-12-25 · External problems and compiled expressions

**Question.** Does the reformulation help on problems that were not designed here, against current tools?

**Setup.** [Protocol fixed beforehand](EXTERNAL_PROTOCOL.md) · [Data](external-heldout.json). Functions of SciPy's own
benchmark suite, 80 cases for development and 132 held out.

| Prediction | Held-out result |
|---|---|
| Beats SciPy differential evolution and CMA-ES | Yes, after correction |
| Ahead of dual annealing and L-BFGS-B on the mean, without passing the test | Yes. 0.833 against 0.784 and 0.767 |
| Box quadratics add nothing visible over splitting | Yes, 0.833 against 0.825. Meyer is the exception |

**Negative results.** The hybrid search alone only ties with dual annealing and restarted L-BFGS-B. In development,
changes to the population, the crossover and the refinement frequency gave no clear gain. Rosenbrock in eight
dimensions is still solved in a minority of runs.

**Speed.** Expressions are now compiled to Python with the same results bit for bit. `python -m benchmarks.speed`
measured the whole differential evolution loop on the 80 development cases: 2.5 times faster in the median, from 1.4 to
8.9. After compiling, the objective takes about 20% of the time, so a faster evaluator alone, in Rust for example,
could gain at most about 1.25 times there. Moving the whole loop to Rust was not measured. In the external panel
UFD took 57 seconds and the other tools between 167 and 2,626. Other work shared the machine, and these functions are so
cheap that library overhead dominates. The gap would shrink with expensive objectives.

**Next priority.** Curved valleys in eight dimensions, and structure that split and project cannot see.

## 2026-12-25 · Heilbronn challenge

[Protocol and result](../universal-form-discovery/references/HEILBRONN_CHALLENGE.md) · [Data](heilbronn.json). The published records for 7 to 14
points were matched to 8 decimals and none was improved. The prediction that breaking a symmetric optimum is best in
most sizes from 13 on failed: it won 3 of 8.

## 2026-12-25 · Independent audit

The separate checker accepted the 400 artifacts of generated problems (seeds 1 and 2) without dividing any leaf. Three
deliberate mistakes in the solver's mathematics produced false decisions that the solver's own check accepted. The audit
rejected all three.

## 2026-12-25 · Explainable evolution

**Improvement.** We added a breeding core that keeps the parents and the edit behind every candidate, a tool that recovers short laws from data and a vehicle loader with bred rules. The [guide](../universal-form-discovery/references/EXPLAINABLE_EVOLUTION.md) has the method, the results and the failed ideas.

**Measurement.** The [protocol](EVOLVE_PROTOCOL.md) was committed before the runs. Three of its six predictions failed. While the runs were in progress we limited the number of terms by the number of rows, for tables with fewer than 26 rows. Afterwards we removed an option that did not help. Twelve stored results, repeated with the final code, gave identical laws. To repeat, run from the repository root

~~~sh
python -m benchmarks.laws laws.json --methods previous,screen,breed,ufd_gp
python -m benchmarks.laws noise.json --noise 0.01 --methods previous,ufd_gp
python -m benchmarks.laws gplearn.json --methods gplearn --budget 20000
python -m benchmarks.loading breed --seed 14
python -m benchmarks.loading judge DATA_DIR loading.json
~~~

## 2026-12-25 · Combined constraints

`python -m benchmarks.bounds 3 4 --out new.json` compares the engine with its earlier version on 400 unseen problems.
The protocol is in the script and was committed (422bce3) before the run. [Data](bounds-3-4.json).

| Engine | Budget | Decided | Constrained optimum family | CPU seconds |
|---|---:|---:|---:|---:|
| Combined constraints | 1024 | 374 of 400 | 96 of 100 | 256 |
| Earlier | 1024 | 342 of 400 | 65 of 100 | 200 |
| Earlier | 4096 | 393 of 400 | 95 of 100 | 306 |

- **First prediction held.** With the same budget the new engine decided 32 more problems and lost none.
- **Second prediction failed.** Four times the budget helped the earlier engine more: it decided 22 problems that the new
  one did not, against 3 the other way. Of those 22, 20 are in the quartic
  family, which has no constraints to combine.
- For constrained optima, the new engine at 1024 matched the earlier one at 4096 with 30% less CPU time. On the ratio
  family it cost 76% more time than before and decided no more problems.
- The audit accepted all 400 new artifacts. No two engines contradicted each other.

**Next priority.** Second-order bounds for objectives without constraints, where combining cannot help. An exact
certificate for 10 Heilbronn points stays far away: it needs 20 variables and the engine accepts 10.

## 2026-12-25 · Curved valleys

**Question.** Can the hybrid search stop getting stuck in curved valleys, without losing elsewhere?

**Cause.** The refinement had no scale for its first matrix, so it took three to five times more evaluations than
L-BFGS-B to cross a valley.

**First measurement, failed.** [Protocols](BBOB_PROTOCOL.md) · [Data](bbob-1-15.json). The new version was faster but
solved 53 of 60 valley runs, and the previous one all 60. It took narrow bowls for corners and spent the budget there.

**Second measurement, passed.** [Data](bbob-201-210.json). On new instances it solved 60 of 60, against 44. Over the 24
functions its success went from 28.9% to 40.7%. The best external mean was 33.8%, from L-BFGS-B, but only the lead over
SciPy differential evolution is confirmed after correction.

## 2026-12-25 · Certified engineering optima

[Result and limits](ENGINEERING.md). The engine enclosed the optima of five problems that other authors use, in eleven
versions and up to seven variables. The audit accepted every certificate. The spring needed a reformulation by hand.
Small Heilbronn cases were discarded as a target because computer proofs for most of them appeared in recent weeks.

**Next priority.** Find reductions like the one of the spring automatically, and let other people check the certificates.

## 2026-12-25 · Uneven slopes

**Question.** Can the hybrid search recognize functions where gradients mislead, and lose nothing elsewhere?

**Change.** When fewer than 35% of the recent steps are the ones the quadratic model predicts, or the gradient is zero, it
switches to covariance adaptation.

**Negative results in development.** Running the adaptation in every round lost multimodal and valley cases (118 to 105
of 240). Limiting refinement by evaluations also lost valleys. Switching at corners lost SciPy cases.

**Measurement.** [Protocol](BBOB_PROTOCOL.md#third-measurement-uneven-slopes) · [Data](bbob-301-310.json). On 60 new runs of
the two functions it solved 40, against 12 before and 45 for CMA-ES. Over the 24 functions it solved 46.4%, and the best
external tool 36.0%. The lead is confirmed against SciPy differential evolution and dual annealing, not against
L-BFGS-B or CMA-ES.

**Next priority for the search.** Strongly multimodal functions, which no compared method solves at this budget.

## 2026-12-25 · Nested formulas

**Question.** Does the law tool recover more unseen laws when it can write quotients of sums and functions of a sum?

**First measurement, not confirmed.** [Protocol](NESTED_PROTOCOL.md). On 53 new laws and with equal time it recovered 21 in
most seeds, against 16 for the released search, but it won 14 laws and lost 10 (p = 0.54). Quotients that imitate simple
laws crowded them out. Data: [Feynman](nested-feynman.json), [other](nested-other.json).

**Change.** The narrow grammar runs first and the nested one only if no exact law appeared.

**Second measurement, not confirmed.** [Protocol](STAGED_PROTOCOL.md) · [Data](staged-bonus.json). On 40 other new laws it
recovered 8 against 5, and 44 of 200 runs against 26. By law it won 6 and lost 1 (p = 0.125, threshold 0.05). The tool
keeps the change because it lost only one law, but the advantage is not proven. The [guide](../universal-form-discovery/references/EXPLAINABLE_EVOLUTION.md#results) has
the noise results and the failed predictions.

~~~sh
python -m benchmarks.laws nested.json --panel feynman
python -m benchmarks.laws staged.json --panel bonus --methods staged,previous_long
~~~

In the stored files of the first panel, the method called `evolve` is the one now called `previous`.

**Next priority for laws.** A panel large enough to confirm an advantage of this size, and a comparison with a dedicated
symbolic regression system. All 123 laws used so far are spent.

## 2026-12-25 · CUTEst

**Question.** Does the lead on BBOB hold on another collection, without adjusting the search?

**Result.** [Protocol and table](CUTEST_PROTOCOL.md) · [Data](cutest-5.json). Only in part. On 134 problems the hybrid solved
69.7% and restarted L-BFGS-B 70.7%, with 25 problems better and 25 worse. The lead over dual annealing (64.0%) and SciPy
differential evolution (15.7%) is confirmed. The one over CMA-ES (62.1%) is not, against the prediction.

**Reading.** The clearest wins on BBOB were functions with uneven slopes or bad scaling. On mostly smooth
problems a good local method with restarts is just as effective.

These problems have now been seen and cannot serve as a new test for a later version of the search.

## 2026-12-25 · Tools that read the formula

**Question.** UFD reads the formula and its earlier rivals did not. Does it hold against tools that do, with equal time?

**Change.** Exact derivatives by reverse accumulation in `solve`, tuned on problems already seen.

**Result.** [Protocol and table](FORMULA_PROTOCOL.md) · [Data](formula-5.json). No. On 158 new CUTEst problems Ipopt solved 90.7%,
L-BFGS-B with exact gradients 84.0%, UFD 83.8%, SCIP 73.4% and MAiNGO 46.8%. Only the leads over SCIP and MAiNGO are
confirmed. The change raised UFD from 79.1%, all of it above 20 variables.

**Next priority for the search.** Exact second derivatives, which may explain part of the distance to Ipopt. These problems have
now been seen.

## 2026-12-25 · Reformulating before Ipopt

**Question.** Does UFD's reformulation help by itself, with the same solver on both sides?

**Result.** [Protocol and table](REFORMULATED_PROTOCOL.md) · [Data](curves.json). No. On 341 new fits to real data it made Ipopt slower in
147 of 159 datasets and solved fewer runs (94.4% against 98.2%). The prediction was right and the line stops here.

**A mistake found before freezing.** In the first trial, some runs paid for loading CasADi and Ipopt, which
favored UFD. Both are now loaded beforehand, and the trial was repeated.

## 2026-12-25 · Constant-weight codes

**Question.** Can UFD find a constant-weight code larger than any published one?

**Result.** [Write-up](CW_CODES.md). No. A cyclic orbit search, a tabu search and an inversive-plane construction found
no code above the values in recent preprints. The construction reproduces three values that a 2026 preprint
reported as new ($A(57,12,8)\ge 374$, $A(58,12,8)\ge 401$, $A(59,12,8)\ge 425$), so those follow from a classical
design. Twenty minutes of tabu search per cell added no word. Discovery is not raised by this test.

## 2026-12-25 · Optimal sets for the L2 star discrepancy

**Question.** Can UFD prove an optimum that was only known numerically?

**Result.** [Proof and table](L2_DISCREPANCY.md) · [Data](l2disc/proofs.json). Yes. The minimum for up to 10 points in the
square, with one optimal set up to reflection. The case of 8 points is in a public table of records without proofs. Its record is optimal.
We found no earlier proof for 3 points or more. The points themselves are not new, and no person has reviewed the argument.

**What made it possible.** In the optimum each point satisfies two short equations, so the search runs over orders of the points and not over all positions.

## 2026-12-25 · Wind-farm layouts

**Question.** Can UFD find unconventional layouts that beat the best published ones under the same rules, and is the usual
objective the right one?

**Result.** [Write-up](WIND_FARM.md). Yes for 36 and 64 turbines of IEA Wind Task 37 case study 1 (+0.32% and +1.06% over the best
values found), and a tie for 16. Starting from a skewed lattice made the difference. Those layouts exploit the 16 wind
directions of the case and lose 11% to 15% with 240. Optimizing for all directions gives a ring with an inner line and 1.8% to
2.3% more than the best participant there, at 6.5% to 7.2% less official energy.

**Limits.** A simplified model with one wind speed, no frozen protocol and no proof of optimality.

## 2026-12-25 · Wind-farm layouts under more realistic models

**Question.** Without changes, do the layouts still beat the best published ones with better wake models and varying wind speed?

**Result.** [Protocol and table](WIND_FARM_TRANSFER.md) · [Data](windfarm/transfer.json). Mostly no. In three PyWake models only the
16-turbine all-direction layout wins every time (+0.19% to +0.72%). With 36 and 64 turbines those layouts win in one and two
models of three. The official-objective layouts of 36 and 64 turbines lose in all three.

**Next priority.** Optimize directly for several wake models at once, since the winner depends on the model.

## 2026-12-25 · Wind-farm layouts for several models at once

**Question.** Does optimizing for two wake models give layouts that also win in models kept out of the optimization?

**Result.** [Protocol and table](WIND_FARM_ROBUST.md) · [Data](windfarm/robust.json). Yes for 16, 36 and 64 turbines, by 0.07% to 0.47% in the
three reserved models. The published layouts were not tuned for this wind, and the margins are below the known errors of the models.

**Next priority.** A rival optimized by an established tool for the same wind and turbines, or a flow simulation.

## 2026-12-26 · Reading four bits from one qubit

**Question.** Is the code published in 2008 for storing four bits in one qubit the best possible?

**Result.** [Proof](QUBIT_BITS.md) · [Certificates](qubitbits/certificates.json.gz). Yes: no code is right more than 74.148% of the time. Fractions check
947 regions, and a second program with another method agrees. The code is not new, and no person has reviewed the argument.

**What made it possible.** Searching over the linear relation between the vectors, with three numbers, makes the rest of the problem concave.
A certificate that varies linearly inside each region then covers large regions. Others used the same relation in 2026 for a related problem.

**Next priority.** Five bits, which need about $10^{10}$ regions with this version. That is a rough estimate.

## 2026-12-26 · Wind-farm search against TopFarm

**Question.** Does UFD's search still win when an established tool optimizes the same objective for the same time?

**Result.** [Protocol and table](WIND_FARM_TOPFARM.md) · [Data](windfarm/race.json). Yes with 36 turbines (0.10% to 0.16%) and 64 (0.35% to 0.62%) in the three
reserved models. No winner with 16. TopFarm is a general tool and UFD's program was written for this problem.

**Next priority.** None here. The condition fixed in advance to continue was not met, so the wind-farm line is closed.

## 2026-12-26 · Reading five and six bits from one qubit

**Question.** Are the codes published in 2008 for five and six bits also the best possible?

**Result.** [Protocol and proof](QUBIT_BITS.md#five-and-six-bits). Yes: no code is right more than 71.358% of the time for five bits, or 69.405% for six. Two programs with
different coordinates and arithmetic leave no region undecided. The prediction was that six bits was doubtful. The codes are not new, and no person has reviewed the argument.

**What made it possible.** A quadratic bound around each region whose curvature mostly cancels, and a local argument that treats one almost flat direction apart.
With them, five bits need 42 and 63 million regions and not the $10^{10}$ estimated before.

**Next priority.** A review by a person who works in quantum information, or a proof assistant for the lemmas. A seventh bit would add less.

## 2026-12-26 · Magnetic cage without a hole

**Question.** Can a free form keep antimatter in a field that never vanishes, and be at least 10% deeper than the best known traps of that kind?

**Result.** [Protocol](HOLE_FREE_CAGE_PROTOCOL.md) · [Results](HOLE_FREE_CAGE.md). Yes, in four cases: 11.8% to 15.1% deeper than the strongest rival. Two programs agree. It is a calculation, and no shape is proved optimal.

**What made it possible.** Starting with a high floor for the field and lowering it. The larger gains of the protocol, 31% to 56%, came mostly from orientation, so they are not the headline.

**Next priority.** Forces and stresses in the windings, which decide whether it could be built.

## 2026-12-26 · Real wire and forces in the cage without a hole

**Question.** Does the lead survive the limits of a real superconductor and of the stresses?

**Result.** [Protocol](HOLE_FREE_FORCES_PROTOCOL.md) · [Results and building plan](HOLE_FREE_FORCES.md). For the smooth current, yes: 11.5% to 13.8%. The wire limits the field, not the force. As separate wires, no: without the loops that bend too tightly it loses to the rival.

**Next priority.** A limit on the bends of the wire inside the search. 366 of 950 loops bend too tightly.

## 2026-12-26 · A cage without a hole that can be wound

**Question.** Does the lead survive if the search respects the bends of a real cable, for the free form and its rival?

**Result.** [Protocol](HOLE_FREE_WINDING_PROTOCOL.md) · [Results and building plan](HOLE_FREE_WINDING.md). Yes, in four cases: 15.5% to 18.4% deeper, made of separate wires with no bend below 5 mm. It also beats the ideal rival without a bend limit by 5.8% to 9.8%. The protocol was amended twice after seeing results. Calculated, not built.

**What made it possible.** A penalty on the curvature of the level lines with an exact gradient, and a higher floor in the search to leave room for the loops that are removed.

**Second round.** With more freedom for both the gain is 15.9% to 21.8%, and 11.3% to 13.8% over the first ideal rival. Shifts of 0.2 mm in the loops hardly change it.

**Next priority.** Joints and quench. They decide whether a prototype makes sense.

## 2026-12-27 · A tool that finds its own mistakes, and a better search

**Question.** Can UFD find by itself the mistakes that were found by hand, and search better than standard methods with the same time?

**Result.** Yes to both, within limits. [Red team](REDTEAM.md): 302 of 304 planted mistakes of seven kinds flagged in two rounds and no false alarm in 96 clean cases. Designs adjusted to their own data are harder: 27 of 36, below the target of 90%. [Reheated search](MAXMIN.md): it beats six standard methods on 72 unseen problems, with ties in more than half.
Without the shaken plate, its lead over SLSQP is not confirmed.

**What made it possible.** For the search, a hot start in which every point counts, and Newton steps that reuse the few unknowns. For the red team, optimizing the rival with the second method too.

**What went wrong.** The first test of the search was too kind: a tie was set so small that differences without practical value counted as wins. The second one corrects it. The check for adjusted designs first took noisy new data as exact and accused clean designs.

**Next priority.** Mistakes planted by another person, larger problems, and the red team applied to each new result from its first day.

## 2026-12-27 · Magnetic nozzle for an antimatter engine

**Question.** Does a free coil shape waste at least 20% less thrust than the best classical nozzle with the same stored energy?

**Result.** [Protocol](ANTIMATTER_NOZZLE_PROTOCOL.md) · [Results](ANTIMATTER_NOZZLE.md). No. It is better in the four cases, by 1.5% to 2.9% in thrust, but only one reaches the target. The published 85% depends on a field that ends abruptly. With the true field, the same coil gives 55% in our program.

**What we learned.** A larger family of rivals removed most of the first lead. The red team found one more rival by itself.

**Next priority.** Another problem with a larger gap to its best design.

## 2026-12-27 · Plan for a copper model of the cage

**Idea.** The shape of a field does not depend on the current, so a copper wire with 5 A can check the calculated field of the cage without a hole.

**Result.** Calculated, not built. One wire of 34 turns, with its joints, keeps the depth within 1.4 % (target: 5 %). `benchmarks/holefree_model.py` writes the printable shells, the plugs that guide the sensor, the wire path and the table of points to measure. The [plan](HOLE_FREE_MODEL.md) fixes what counts as a success before anything is built.

**Next priority.** Build it, or draw the parts of the classical rival too, so that both can be compared on the desk.

## 2026-12-27 · Missing rivals and whole investigations

**Question.** Can UFD notice that a kind of rival is missing, and investigate from start to end without correction?

**Result.** [Protocol](AUTONOMY_PROTOCOL.md) · [Results](AUTONOMY.md). Yes to the first in three rounds: 153 of 157 known kinds, no false alarm in 81 controls, more than a genetic algorithm. To the second, 31, 28 and 33 of 36 correct with 90% required, so only the third round passes. **Corrected later:** 148 of 157, and 27, 26 and 32 of 36, so no round passes.

**What went wrong.** Weakly optimized rivals gave false advantages, and a new version crashed in three cases. Pairs of coils still fail.

**Next priority.** Confirm it on subjects chosen by another person, and use it on a real open question.

## 2026-12-27 · A light sail that spreads

**Question.** Does a sail that opens its spacing during the flight need at least 10% less distance than the best fixed one?

**Result.** [Protocol](LIGHTSAIL_PROTOCOL.md) · [Results](LIGHTSAIL.md). Yes in the eight cases, 25% to 88% less, with the spacing known to 1% and a second program that agrees. Calculated, not built.

**What went wrong.** The first idea, flat sheets with growing gaps, gained only 1% to 5%.

**Next priority.** Heat and absorption with real materials, a grid in two directions, and a mechanism. Then a specialist.

## 2026-12-27 · Heat of the spreading sail

**Question.** Does its advantage survive a limit of temperature and the weight of a mechanism, with the same freedom for the fixed sail?

**Result.** [Protocol](LIGHTSAIL_HEAT_PROTOCOL.md) · [Results](LIGHTSAIL_HEAT.md). Only in 2 of 8 cases, with the lowest absorption that we found measured in silica and nitride, 76% and 50% less distance. With common materials a fixed sail wins.

**What we learned.** A narrow mirror saves mass but stores light. The first study should have included heat before announcing the gain.

**Next priority.** Closed unless a ribbon of nitride or silica with k below 1e-8 is measured near 1200 nm.

## 2026-12-27 · Passive levitation

**Question.** Which fixed magnets leave the most free space around a body that floats without power, and is an unusual arrangement at least 20% better than the best simple one?

**Result.** [Protocol](LEVITATION_PROTOCOL.md) · [Results](LEVITATION.md). No: 4.9% more with 1 g, 19.8 mm against 18.9 mm. Two plain rings leave 16.7 mm and tolerate the largest pushes.

**What went wrong.** `ufd_investigate` was wrong or undecided in its nine runs. It cannot follow the ridge where several rules are just met.

**Next priority.** Let `ufd_investigate` receive the rules as constraints, and repeat it on another subject chosen by a person.

## 2026-12-27 · Rules that conflict

**Question.** Does UFD investigate better alone when it receives the rules as constraints?

**Result.** [Protocol](CONFLICTING_RULES_PROTOCOL.md) · [Results](CONFLICTING_RULES.md). Goal not met: 17 of 18 new cases right with them and 18 of 18 without. On levitation, already seen, it goes from 12.3 to 18.2 mm up to 19.8 to 20.8 mm.

**What went wrong.** The new problems were too easy. SciPy 1.16 to 1.18 can crash, which cost one case. In levitation UFD still misses the strongest rival, 20.5 mm, so its gain is wrong in size. The figures of the previous entry were corrected: 21.1 mm against 20.5 mm, 2.8%.

**Next priority.** Look for the rival by making the numbers of the best design equal or mirrored in pairs, and measure it on new problems as hard as levitation.

## 2026-12-28 · Designs adjusted to their own data

**Question.** Can the red team flag at least 90% of the designs that only win on the data that the search saw?

**Result.** [Protocol](REDTEAM_PROTOCOL.md) · [Results](REDTEAM.md). Yes, if it can ask for new data: 67 of 67, with 32 of them in four new fields, and none of 57 clean designs flagged by that check. With a fixed list of 24 scenarios, 57 of 67.

**What we learned.** The limit was the amount of data and not the rule. A better rule with the same data found no more mistakes.

**Next priority.** Use it on a real design with random data, and let `ufd_investigate` pass such a function to the red team.

## 2026-12-28 · Begin from a simulator

**Question.** Can UFD write its own problem from an ordinary simulator and a description, and say what it cannot know?

**Result.** [Protocol](BEGIN_PROTOCOL.md) · [Results](BEGIN.md). Not reliably. In the third round 0 of 75 facts were false (target met), but 41 of 52 were recovered, 6 of 8 missing facts named and 3 of 8 starts as good as the problem written by hand.

**What went wrong.** Reading free text by rules invented facts, so an agent reads and the tool checks. The third round failed on classes behind two calls, exact results, and ranges that shrank too early. All but the coils and one missing limit are corrected on the same cases, without new evidence.

**Next priority.** Measure the corrected tool on problems written by people.

## 2026-12-28 · Problems that cancel errors

**Question.** Why does UFD fail with coils, and does the correction work on other problems?

**Result.** [Protocol](CANCELLATION_PROTOCOL.md) · [Results](CANCELLATION.md). Goal met: 17 of 18 reserved cases right in six new fields, against 6 before. They were 18 until a stronger rival was found in one of them. It needs the signed errors of the design. With only the score, 8.

**What went wrong.** The referee of the earlier test was weak with coils. Two conclusions that counted as right were not, and the figures were corrected.

**Next priority.** Let the tool that writes problems from a simulator find the errors by itself, and judge the other subjects again with a stronger referee.

## 2026-12-28 · Rivals made of opposite parts

**Question.** Does UFD find the strong simple rivals that it missed?

**Result.** [Protocol](TWO_KINDS_PROTOCOL.md) · [Results](TWO_KINDS.md). Goal not met: 19 of 24 reserved cases right, against 9 before, and 18 against 7 in a second round. The goal was 21. The levitation gain with 1 g falls from 2.8% to 1.5%.

**What went wrong.** Some rivals are still missed, one of them by far in the second round. With small gains, a design 1% too low is enough to be wrong. The first engine, joined with the change for coils, left four cases without a decision, and it had been published for some hours.

**Next priority.** Better designs when the gain is small, measured on subjects written by other people.

## 2026-12-28 · Begin from a simulator, rounds 4 and 5

**Question.** After correcting the coils and the missing limits, does `ufd_begin` meet its targets on new problems?

**Result.** [Results](BEGIN.md). No. Round 4: 83 of 97 facts, 8 of 12 missing facts named, 3 of 12 good starts, 2 false of 165. Round 5: 90 of 105, 8 of 12, 6 of 12 and 4 false of 174.

**What went wrong.** Every round brings ways of writing a simulator that the tool did not know. The general cause of round 4 was refusing right readings that are not word for word. They are now accepted as `proposed`, for the person to confirm.

**Next priority.** Simulators and descriptions written by people, instead of more rounds written by the same model.

## 2026-12-28 · The whole structure, reviewed from nothing

**Question.** Which faults does UFD have that its own tests do not see?

**Method.** Random problems for the decision engine against exact evaluation on a grid, one changed field at a time in the artifact of every tool, malformed specifications, several writers at once, every command of the documentation, and the stored data behind the main figures.

**Result.** The solver gave no wrong answer in 6,784 small random problems. Its separate checker did have a fault: it accepted false proofs in which a constant equals the position of a variable. `ufd_freeform verify` claimed more than it checked, and simultaneous writers lost claims and broke the ledger. All are corrected and have tests. The figures that were recomputed agree with the stored data. The summary of the red team left out four false alarms and is corrected.

**What went wrong.** The checker had been tested with mistakes placed in the solver, and never with mistakes of its own. The tests that need SciPy were always skipped in the automatic checks.

**Next priority.** One model wrote the tools and this review, so an outside reviewer is still missing.

## 2026-12-28 · Exact balance, sensors and gentle control

**Question.** Do exact models for sensors, rate of change and torque add answers that UFD did not give?

**Result.** [Results](EXACT_CONTROL.md). Yes, on small problems. They agree with HiGHS in 599 decided problems of 600. Ignoring torque fails in 75 of 199, looking at the middle of each reading range in 28 of 200 and comparing scenarios in pairs in 60 of 200.

**What it does not show.** The problems are generated and small, and the ideas are known. No scientific result follows from them.

**Next priority.** Use the worth of a sensor in a real design, where the scenarios come from measurements.

## 2026-12-28 · A smaller engine for Starship

**Question.** Is there an engine smaller than Raptor 3 with the same thrust that does not lose payload?

**Result.** [Protocol](COMPACT_ENGINE_PROTOCOL.md) · [Results](COMPACT_ENGINE.md). Smaller, yes: a disc of 19 cells is 37% shorter with upright pumps. Better at carrying, no: it costs 1 to 3 tonnes. The goal needed both and was not met.

**What went wrong.** The first version of the flow solver gave hexagonal exits a false advantage of 0.3%. Solving a round nozzle with the same grid showed it. The first final design also let the film of the wall travel twice as far as in Raptor 3, and correcting it cost about half a tonne.

**Next priority.** A layout of the pumps, which decides between 37% and 57%, made by somebody who designs turbopumps.

## 2026-12-28 · The published conclusions, judged again

**Question.** Were the 31, 28 and 33 right conclusions of 36 really right?

**Result.** [Protocol](AUTONOMY_RECHECK_PROTOCOL.md) · [Results](AUTONOMY.md). No. They are 27, 26 and 32, so the third round does not meet its 90% target either. The known kinds of rival found are 148 of 157, not 153.

**What went wrong.** The first referee used the search code of the tool, so it missed the rivals that the tool missed. The new one also had an error at first, which made four conclusions look worse, and that pass was discarded.

**Next priority.** Referees that share no code with what they judge, from the start. UFD announces advantages that are too large, so its search of rivals is still the weak part.

## 2026-12-28 · More slow positrons from the same beam

**Question.** Is there a structure that gives twice the slow positrons of the best rival with the electron beam of GBAR?

**Result.** [Protocol](SLOW_POSITRONS_PROTOCOL.md) · [Results](SLOW_POSITRONS.md). In part. Foils cut in strips, displaced by half a strip, give about 2.6 times as many with the published properties of tungsten. With walls that reflect 80%, or with 0.1 V between foils, a rival tuned to it leaves less than 2.

**What went wrong.** The main program emitted positrons at slightly wrong places, which the second program showed. Its grid also moved the edges of the strips, and a search profited from it by up to 20%: most of the best pitches were multiples of the grid. The protocol had forgotten unwanted voltages, which decide the result.

**Next priority.** Two displaced foils and a 22Na source, to measure whether the escape survives real contact voltages.

## 2026-12-28 · From a wanted result, without an existing design

**Question.** Does the same model find more principles and better designs when it follows UFD from the wanted result?

**Result.** [Protocol](OUTCOME_PROTOCOL.md) · [Results](OUTCOME.md). Not shown. With UFD the design is better in 4 of 6 new problems (target 5), and there are 7 valid principles that the other side missed, against 5 the other way (target 1.5 times). In one problem UFD found a principle that the other side missed, and it gave 9 C instead of 31.

**What went wrong.** A long list of physical effects hardly helped, because the model already knows them. One problem was lost because the solver improved a number that was not the one asked.

**Next priority.** Put the effort where the gains came from: the floor, the largest loss and what every design takes for granted. Measure again with problems and referees that are not the same model.

## 2026-12-28 · A strong steady field with little electricity

**Question.** Starting from the result, how little power can hold 5 T or more in a 20 mm hole at room temperature?

**Result.** [Protocol](COLD_COAST_PROTOCOL.md) · [Results](COLD_COAST.md). About 7 W in calculation, with one cooler that visits a shield and then the coil. The best ordinary design needs 21 W. In part: the advantage depends on how much a cooler leaks when it is off, and with every datum pessimistic it disappears.

**What went wrong.** The first rival had the same poor thermal joint as our design, although its cooler can be bolted. The correction took its power from 28 to 21 W. The first search also used the tape formula up to 63 K, beyond its data.

**Next priority.** Measure the leak of the real cooler when it is off, and its lift between 35 and 50 K. Those two numbers decide.

## 2026-12-28 · Is the low-power magnet better whatever the data?

**Question.** Does a design exist that spends half of the best ordinary one without depending on one uncertain datum?

**Result.** [Protocol](COLD_COAST_PROTOCOL_2.md) · [Results](COLD_COAST.md#second-round). Not found. Two new ways to join the cooler do not win with all the data pessimistic. In 300 random combinations the first design spends less in 292 and half or less in 149, against a target of 270.

**What it showed.** One datum decides, the leak of a cooler that is off.

**Next priority.** Measure it in a real cooler. More calculation will not settle it.

## 2026-12-28 · A compact 1,200 hp electric motor

**Question.** Starting from the wanted push, how light can a complete 895 kW motor be?

**Result.** [Protocol](ELECTRIC_MOTOR_PROTOCOL.md) · [Results](ELECTRIC_MOTOR.md). 11.5 kg nominal, against about 15.2 kg for the best published motor scaled to that power. The goal of 12.1 kg is met with nominal data and in only 30% of 400 uncertain cases.

**What went wrong.** The first model treated the winding as a perfect sheet and promised more than twice what real wire gives. Drawing the real path of the wire corrected it.

**Next priority.** Build one petal sheet and measure its heat, because the hot spot decides the power.

## 2026-12-28 · A two-seat car around the motor

**Question.** Which architecture moves two people with the least energy without giving up the 1,200 hp?

**Result.** [Protocol](PETAL_CAR_PROTOCOL.md) · [Results](PETAL_CAR.md). Three slender hulls: 1,064 kg with two people, 2.45 s to 100 km/h and 7.1 kWh per 100 km at 110 km/h. All the power reaches the ground from 197 km/h with two people and from 205 with the driver, against 200 asked. The energy goal holds in 46% of 400 uncertain cases and the power goal in 16%.

**What went wrong.** The first bridges looked good in the air, but they were too thin to hold the arms of the suspension. Drawing the real parts showed it, and the final shape has about 9% more drag. The air simulation failed one of its three checks, a blunt slope of 35 degrees.

**Next priority.** A check of the air by another program or a scale model, because the drag decides the energy goal.

## 2026-12-29 · A second body that turns

**Question.** Can the car turn like an ordinary one, look aggressive and have a wing that reacts, without losing what the first body gave?

**Result.** [Protocol](PETAL_CAR_2_PROTOCOL.md) · [Results](PETAL_CAR_2.md). It turns in a circle of 11.3 m, and all the power reaches the ground from 188 km/h with only the driver. It weighs 1,102 kg with two people. It uses 9.1 kWh per 100 km at 110 km/h, against 8 asked and 7.1 for the first body, so the energy goal was not met.

**What went wrong.** The first try had three times the drag of the first body. Raising the wing more did not help, because the flow left it. Drawing the car again also showed that the feet of the driver overlapped the front motors in the first one.

**Next priority.** Find which of the open wheels, the creases and the fins costs most, and check the air with another program or a scale model.

## 2026-12-29 · Would element 115 be stable?

**Question.** Does any isotope of element 115 last long enough to be the fuel that Bob Lazar described?

**Result.** [Protocol](ELEMENT_115_PROTOCOL.md) · [Results](ELEMENT_115.md). No. The longest-lived isotope, Mc-299, has a middle half-life of about 23 seconds. The chance of 20 years is about 1 in 10,000, and 3.4% without any correction by measurements.

**What went wrong.** One correction taken from slightly deformed nuclei would have made the element look less stable than it is near 184 neutrons, so a second one from round nuclei near lead was added after seeing it. The known isotopes come out up to 135 times too long-lived, so that test was not met.

**Next priority.** A model with deformed nuclei, which would remove the largest correction.

## 2026-12-29 · A compact battery that does not spread a fire

**Question.** Which source of energy for the two-seat car is the most compact, and can one burning cell be kept from lighting the next?

**Result.** [Protocol](CAR_BATTERY_PROTOCOL.md) · [Results](CAR_BATTERY.md). A honeycomb of 460 cells with joined water in its walls: 59.8 kWh, 975 kW and 225 kg, against 388 kg before. The neighbours of a burning cell stay at 122 °C or less in 2,000 draws of doubtful data. It is 7% smaller than the best ordinary battery found, against 25% asked, so that goal was not met.

**What went wrong.** The first winner was dry and held in only 54% of the doubtful cases, so the search was repeated with harder data. The first check with a second program was wrong because of its mesh and was rewritten. One family of crystals was built with a wrong geometry and was removed.

**Next priority.** The crush of the pack, which the fire model does not cover, and a real test of three cells with one wall of water.

## 2026-12-29 · A wider search for a stable element 115, and antimatter at birth

**Question.** Does any shape, state or surrounding make element 115 last? Can antimatter be used at once with a gain?

**Result.** [Protocol](ELEMENT_115_SEARCH_PROTOCOL.md) · [Search](ELEMENT_115_SEARCH.md) · [Antimatter](ANTIMATTER_AT_BIRTH.md). Mc-299 lasts about 8 hours with the better model. Under about 2e28 Pa Mc-373 has every checked decay closed in four models, but it holds in only 31% to 42% of the draws at a fixed pressure. No route with antimatter gives a gain.

**What went wrong.** The method for excited states failed its test with polonium-212 and needed a fitted term.

**Next priority.** Fission of Mc-299 and Mc-373 through lopsided shapes, which the model does not allow.

## 2026-12-29 · A third body, side by side, around the crash rules

**Question.** What does the car give, and what does it cost, with the two people side by side and with the safety rules of today as the start?

**Result.** [Protocol](PETAL_CAR_3_PROTOCOL.md) · [Results](PETAL_CAR_3.md) · [Rule by rule](PETAL_CAR_3_RULES.md). With the new battery it weighs 1,057 kg with two people and turns in a circle of 11.5 m. In simple calculations, the crushing of a side pole at 32 km/h stops before the people and the battery. It uses 14.4 kWh per 100 km at 110 km/h against 11 asked, so the energy goal was not met. All the power reaches the ground from 244 km/h with only the driver, so that goal was not met either.

**What went wrong.** The drag is about twice that of the second body. Three of the runs that tried to lower it had the flap of the wing raised by mistake, so they had to be left out, and the one repeated only tied.

**Next priority.** Lower the drag of the nose, the front wheels and the tail one change at a time. Then calculate the crash with a real simulation, with the battery and its mounts inside.

## 2026-12-29 · More fusions for each muon

**Question.** Can each muon make 245 fusions instead of 150, so that they give back the energy of the beam?

**Result.** [Protocol](MUON_RECYCLING_PROTOCOL.md) · [Results](MUON_RECYCLING.md). Not reached. The best design gives 143 in calculation against 126 for a solid block, and none of 60 draws reaches 245. With a perfect field sheets stop at about 223 to 234, wires at 259 and beads at 276. The cheapest muon on which two nuclear models agree costs 5.3 GeV.

**What went wrong.** The coat of tritium, our own addition, did not help. The model fails its check with hot electrons, so the published values are used there.

**Last round.** An accelerator beside beads of 0.3 mm. Pumping the heat of each fusion out of frozen fuel needs at least 40 MeV, twice what the fusion gives, so the idea is closed.

**Next priority.** None with frozen fuel. Hot, dense fuel depends on measurements of sticking that others are making now.

## 2026-12-29 · The battery in a crash

**Question.** Does the battery of the two-seat car survive a crash without crushing a cell, and what happens if several burn?

**Result.** [Protocol](CAR_BATTERY_PROTOCOL.md) · [Results](CAR_BATTERY.md#the-crash). With a frame and floors glued to the cells it weighs 244 kg. At 50 g, 100 kN and a pole of 250 kN no cell is squeezed by more than 15% in 136 draws of doubtful data. With water, seven cells burning at once do not light the others. Without it, three may, so that goal is met only in part.

**What went wrong.** The first model had no floors, and the pole split the pack. The first floors were 1.5 times too strong. CalculiX showed it, and every load was calculated again.

**Next priority.** A test of boiling water in a gap of 1 mm beside a very hot wall. The crash from below is not calculated.

## 2026-12-29 · The battery hit from below

**Question.** What do a stone, a kerb or something on the road do to the battery of the two-seat car?

**Result.** [Results](CAR_BATTERY.md#hits-from-below). The floor of the car does not stand the 150 J of the Chinese rule. A guard of 1.2 mm of steel on honeycomb, about 6 kg, does in 160 of 160 draws of doubtful data, and in 84% with twice the energy. A sharp object fixed to the road cracks it when it is about 2 cm taller than the clearance.

**What went wrong.** At first the carbon skins were allowed to stretch without cracking, which made the old floor look good. The first version of this entry gave the guard 7 kg: the areas add up to 6.1 kg. It also said that the limits were set before the search, and they had not been written down.

**Next priority.** The lowered position of the car, which leaves about 35 mm.
