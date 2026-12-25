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
**crossover_probability** (0.9) and **method**, either differential_evolution (default) or hybrid. Unknown fields are rejected.

## Solve directly

When only the answer matters, skip the race. **solve** applies split and project, then searches what is left with the
hybrid method. It accepts the same fields except race_runs and confirm_runs.

~~~sh
python tools/ufd_transform.py solve templates/transform-solve.example.json
~~~

The hybrid method (`tools/ufd_hybrid.py`) combines evolution, local refinement with finite-difference gradients, a
fallback for corners and restarts. Every difference counts against the budget. Its result is the best point found, not
a proven optimum.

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

A rerun with the current engine reproduced every decision and UFD audit value of this panel. SciPy was not rerun.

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
| Earlier UFD differential evolution | 0.561 | 55 / 35 / 10 | < 0.00001 |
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
[Data](https://github.com/FulhR/UFD/blob/main/benchmarks/bbob-201-210.json). The 24 noiseless BBOB functions of COCO in 5,
10 and 20 dimensions, 10 new instances each. COCO gives values only, so every method has the same information.

| Method | Solved at 100 evaluations per dimension | Solved at 500 | Curved valleys at 500 | Functions where the hybrid is better / equal / worse | One-sided p |
|---|---:|---:|---:|---:|---:|
| **Hybrid** | 23.9% | 40.7% | 60 of 60 | | |
| Hybrid before the change | 15.8% | 28.9% | 44 of 60 | 10 / 13 / 1 | 0.006 |
| SciPy L-BFGS-B, random restarts | 18.9% | 33.8% | 60 of 60 | 8 / 15 / 1 | 0.020 |
| CMA-ES, BIPOP restarts | 5.0% | 32.6% | 29 of 60 | 7 / 12 / 5 | 0.387 |
| SciPy dual annealing | 18.6% | 27.5% | 44 of 60 | 12 / 9 / 3 | 0.018 |
| SciPy differential evolution | 0.3% | 10.0% | 6 of 60 | 14 / 10 / 0 | 0.00006 |

**Verdict.** The change is confirmed against the previous version. Among external tools, the correction fixed beforehand
only confirms the lead over SciPy differential evolution. Dual annealing and L-BFGS-B stay just outside (corrected p
0.053 for both). In the curved valleys the hybrid ties with L-BFGS-B, which is faster there: 60% against 45% solved at
100 evaluations per dimension.

**Where it fails.** CMA-ES is clearly better on the attractive sector and step ellipsoid functions (6 and 7), with 44 runs
solved against 11. No method solved more than two runs of functions 15 to 20, 23 and 24, which are strongly multimodal.

**Limit.** The first measurement failed its main criterion, and the correction used its instances. The second one has new
instances and a new dimension of the same functions, not new kinds of function.
