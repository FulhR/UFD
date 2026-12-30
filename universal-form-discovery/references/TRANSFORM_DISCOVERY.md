# Finding which transformation is worth exploring

`tools/ufd_transform.py` reads the expression of a bounded objective, proposes the reformulations its structure
allows, measures whether they help and drops the ones that add nothing. By default it recommends leaving the problem
as it is.

~~~sh
python tools/ufd_transform.py run templates/transform-discovery.example.json --out transform.json
python tools/ufd_transform.py verify transform.json
~~~

## Input

An expression in the [scalar search](COMPUTATIONAL_SEARCH.md) format, with one interval per variable in **bounds**.
Optional fields are **direction**, **budget** (equivalent evaluations per run, 512), **seed**, **race_runs** (5),
**confirm_runs** (10), **tolerance** (1e-9), **population_size** (16), **mutation** (0.5),
**crossover_probability** (0.9) and **method**, differential_evolution (default), hybrid or exact. Up to 100 variables. Unknown fields are rejected.

## Solve directly

When only the answer matters, skip the race. **solve** applies split and project, then searches what is left with
exact derivatives. It accepts the same fields except race_runs and confirm_runs.

~~~sh
python tools/ufd_transform.py solve templates/transform-solve.example.json
~~~

The hybrid method (`tools/ufd_hybrid.py`) combines evolution, local refinement with finite-difference gradients, a
fallback for corners and restarts. When gradients do not settle, on steps or where slopes jump, it moves to an
evolution strategy with covariance adaptation, the CMA-ES method. Every difference counts against the budget.

The exact method, the default of **solve**, is the same search with derivatives taken from the formula by reverse
accumulation. All of them together cost about three evaluations whatever the number of variables, and that cost counts
against the budget. Where the refinement does not settle, it adds damped Newton steps. The result of either method is the
best point found, not a proven optimum.

## What it proposes

| Name | Condition checked in the expression | Effect |
|---|---|---|
| split | The terms form groups that share no variables | Minimizes each group separately. Fixes unused variables |
| project | A group of up to four variables has joint degree two or less | Computes their optimum in the box and searches only the rest |
| log, reciprocal | The searched variable has a positive lower bound | Changes the sampling density, not the feasible set |

Every distinct combination is tried. **split** is exact because the minimum of a sum of functions of separate
variables is the sum of their minima. **project** is exact because, with the rest fixed, the objective is a quadratic
polynomial. Its values at the center, at both ends of each variable and at one corner per pair determine it. Its
minimum over the box is a stationary point of some face, and all faces are tried, so convexity is not needed.
Detection is conservative. It does not expand cancellations and can miss structure that exists.

These arguments hold in real arithmetic. The program uses floating point, so every reported value is recomputed with
the original objective. An interval that is huge compared with the minimum can cost **project** some precision.

## How it decides

1. **Race.** All forms share seeds, method and budget. They are compared at 1/8, 1/4, 1/2 and all of the budget, and
   continue their trajectories without restarting.
2. **Abandonment.** A form leaves if it loses to the leader on every seed (*dominated*), ties with it on every seed
   (*redundant*), or has not improved since the previous stage and loses on most seeds (*stalled*). The original form
   is never abandoned. The report keeps the reason and the budget of each decision.
3. **Confirmation.** The chosen form meets the original on fresh seeds. A one-sided sign test must reach p ≤ 0.05.
   Otherwise the original is recommended.
4. **Cost.** The same test is repeated with everything spent in the race added to the budget of the original.
   **worth_selection_cost** says whether the transformation still wins. If it is false, the recommended form only pays
   off when it will be reused in similar runs.

Cost is measured in visited expression nodes. A block pays its share and an elimination pays for every evaluation it
needs. This is not wall-clock time.

## Result

[Protocol](https://github.com/FulhR/UFD/blob/main/benchmarks/TRANSFORM_PROTOCOL.md) ·
[Data](https://github.com/FulhR/UFD/blob/main/benchmarks/transforms-730219.json). Seventy new problems, audited with
ten seeds that take no part in the decision. Each cell counts cases with a better median.

| Family | Changed | Better than the original | Better than the original with the added cost | Better than SciPy DE |
|---|---:|---:|---:|---:|
| Separable | 9/10 | 9 | 8 | 9 |
| Partly linear | 5/10 | 5 | 3 | 5 |
| Wide scale | 10/10 | 10 | 9 | 10 |
| Composite | 10/10 | 10 | 10 | 10 |
| Three controls with no expected advantage | 0/30 | 0 | 0 | 2 |

All 34 changes improved the audit median and no control changed. Of the 150 alternative forms, 82 were abandoned. The
test that includes the selection cost was also favorable in 22 of the 34 changes.

**What fails.** In five of ten partly linear regressions a better form did not pass confirmation. Some runs of the
original converge completely and others get stuck, and the sign test cannot separate them with ten seeds. When there
is nothing to exploit, selection is a wasted cost. SciPy DE beat the original form in 28 of the 30 controls, so the
internal optimizer is still weaker than SciPy's.

**Main limit.** The families were generated with structure that the selector can recognize. The result measures
whether it decides well when that structure exists, not how often it appears in real problems. It does not invent
transformations outside the table and it is not a proof of global optimality. The next section uses problems written
by others. Exact replay needs the same Python
version.

A rerun with the current engine reproduced every decision and Arjé audit value of this panel. SciPy was not rerun.

## External problems

[Protocol](https://github.com/FulhR/UFD/blob/main/benchmarks/EXTERNAL_PROTOCOL.md), committed before measuring ·
[Data](https://github.com/FulhR/UFD/blob/main/benchmarks/external-heldout.json). 132 held-out cases from 100 functions
of SciPy's own benchmark suite, 500 evaluations per dimension and ten seeds. Library defaults for the external tools.

| Method | Mean success | Functions where **solve** is better / equal / worse | One-sided p |
|---|---:|---:|---:|
| **solve** (split, project, hybrid) | 0.833 | | |
| SciPy dual annealing | 0.784 | 24 / 64 / 12 | 0.033 |
| SciPy L-BFGS-B, random restarts | 0.767 | 20 / 64 / 16 | 0.31 |
| Hybrid without reformulation | 0.766 | 18 / 77 / 5 | 0.005 |
| CMA-ES, BIPOP restarts | 0.710 | 34 / 58 / 8 | 0.00003 |
| Earlier Arjé differential evolution | 0.561 | 55 / 35 / 10 | < 0.00001 |
| SciPy differential evolution | 0.537 | 51 / 39 / 10 | < 0.00001 |

**Verdict.** With the correction fixed beforehand, **solve** beats SciPy differential evolution and CMA-ES. Its lead over
dual annealing (corrected p 0.065) and restarted L-BFGS-B is not confirmed.

**What the advantage is.** **solve** reads the formula and the other tools only see values. Without reformulation the
hybrid search ties with dual annealing (18 / 64 / 18) and L-BFGS-B (17 / 63 / 20). The lead comes from the
reformulation, which changed the success rate in 27 of the 132 cases. Solving box quadratics added little over
splitting (3 / 94 / 3). It did decide Meyer's regression, solved in 10 of 10 runs and by no external tool.

**Where it fails.** **solve** never reached the reference in ten cases. L-BFGS-B solved two of them, DixonPrice and
DeflectedCorrugatedSpring in eight dimensions, and dual annealing solved Shubert01 in eight. The panel has cheap
functions of low dimension. It says nothing about expensive, noisy or high-dimensional problems.

These figures belong to the hybrid search of commit 088015d. The next section measures the current one.

## Search without a formula

[Protocols](https://github.com/FulhR/UFD/blob/main/benchmarks/BBOB_PROTOCOL.md), each committed before its measurement ·
[Data](https://github.com/FulhR/UFD/blob/main/benchmarks/bbob-301-310.json). The 24 noiseless BBOB functions of COCO in 5,
10 and 20 dimensions, 10 new instances each, 500 evaluations per dimension. COCO gives values only, so every method has
the same information.

| Method | Solved | Curved valleys | Uneven slopes | Functions where the hybrid is better / equal / worse | One-sided p |
|---|---:|---:|---:|---:|---:|
| **Hybrid** | 46.4% | 60 of 60 | 40 of 60 | | |
| Hybrid before covariance adaptation | 40.7% | 60 of 60 | 12 of 60 | 4 / 20 / 0 | 0.063 |
| SciPy L-BFGS-B, random restarts | 36.0% | 60 of 60 | 15 of 60 | 7 / 16 / 1 | 0.035 |
| CMA-ES, BIPOP restarts | 32.9% | 30 of 60 | 45 of 60 | 8 / 10 / 6 | 0.395 |
| SciPy dual annealing | 26.8% | 48 of 60 | 8 of 60 | 12 / 10 / 2 | 0.006 |
| SciPy differential evolution | 9.7% | 8 of 60 | 0 of 60 | 14 / 10 / 0 | 0.00006 |

**Verdict.** With the correction fixed beforehand, the hybrid beats SciPy differential evolution and dual annealing
(corrected p 0.019). Its lead over L-BFGS-B (0.070) and CMA-ES is not confirmed. On uneven slopes the change is
confirmed against the previous version: 29 paired runs better and 1 worse.

**Where it fails.** CMA-ES stays ahead on the step ellipsoid (function 7), 15 runs against 10, and on some functions that
only it solves a few times. Nobody solves more than a few runs of the strongly multimodal functions 15 to 20, 23 and 24.
On the 212 SciPy cases used for development, the change lowered mean success from 0.811 to 0.804.

**Limit.** Three measurements used the same 24 functions with new instances, so another collection was measured next. The
adaptation is a known method. What is new here is only the rule that decides when to use it.

### Another collection

[Protocol and result](https://github.com/FulhR/UFD/blob/main/benchmarks/CUTEST_PROTOCOL.md) ·
[Data](https://github.com/FulhR/UFD/blob/main/benchmarks/cutest-5.json). The same search, unchanged, on 134 CUTEst problems
such as regressions with real data and engineering models. It solved 69.7%, restarted L-BFGS-B 70.7%, dual annealing
64.0%, CMA-ES 62.1% and SciPy differential evolution 15.7%.

The lead holds over differential evolution and dual annealing (corrected p 0.030). There is no lead over L-BFGS-B
(25 better, 84 equal, 25 worse), and the one over CMA-ES is not confirmed. For smooth problems with values only, restarted
L-BFGS-B is an equally good choice.

## Against tools that read the formula

[Protocol and result](https://github.com/FulhR/UFD/blob/main/benchmarks/FORMULA_PROTOCOL.md) · [Data](https://github.com/FulhR/UFD/blob/main/benchmarks/formula-5.json). In the external
problems above only Arjé read the formula. Here every tool received it, with five seconds per run, on 158 CUTEst problems never run before,
with up to 100 variables. Ipopt with random restarts solved 90.7%, L-BFGS-B with exact gradients 84.0%, **solve** 83.8%, SCIP 73.4% and MAiNGO
46.8%.

Ipopt is better (15 families against 3). There is a tie with L-BFGS-B, and a confirmed lead over the two global solvers, which also
work on a proof. Exact derivatives raised **solve** from 38.5% to 54.8% above 20 variables and changed nothing below. For a
smooth formula, prefer Ipopt if it is available.

## Does the reformulation help another solver?

[Protocol and result](https://github.com/FulhR/UFD/blob/main/benchmarks/REFORMULATED_PROTOCOL.md) · [Data](https://github.com/FulhR/UFD/blob/main/benchmarks/curves.json). No. On 341 fits to 159 real datasets, Ipopt was slower
with split and project in 147 datasets and solved 94.4% of runs instead of 98.2%. Both ideas were known before Arjé: variable projection dates
from 1973 and SCIP separates independent parts. They help Arjé's own search, not a solver with exact second derivatives.
