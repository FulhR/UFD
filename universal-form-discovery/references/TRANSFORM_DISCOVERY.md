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
**confirm_runs** (10), **tolerance** (1e-9), **population_size** (16), **mutation** (0.5) and
**crossover_probability** (0.9). Unknown fields are rejected.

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
transformations outside the table and it is not a proof of global optimality. Exact replay needs the same Python
version.
