# Reheated search, protocol fixed before measuring

This file, the search and the runner are committed before any method is run on these problems. Neither is changed afterwards.

**Question.** Does `ufd_maxmin` find better shapes than standard methods with the same computing time, in fields that it has not seen?

**Problem.** Choose the strength of the sources to maximize the smallest field on some points divided by the largest on others.
It is the problem of the [free-form engine](FREEFORM.md), where the earlier search only tied with SLSQP. It is not convex.

**What was seen.** Nothing was run on the fields below. The search was tuned on random matrices, real and complex, and on the magnetic cage. The rivals were tuned on the same cases.

**Fields, not seen.** Seven physical models with six random instances each, so 42 problems: ultrasound heating, coils of a magnetic resonance scanner,
electric stimulation, shaped antenna beams, levitation magnets, sound in a room and a shaken plate. They have 14 to 50 unknowns and simple physics. They test the search, not the devices.
Only their size and conditioning were printed before this commit.

**Budget.** 3 seconds of one core per run and seeds 1, 2 and 3. Preparing a solver does not count. A solve of Ipopt or of the earlier search in progress may finish.

**Rivals.** All receive the same scaled problem.

| Name | Method |
|---|---|
| `lbfgs-soft` | L-BFGS on a smoothed score that sharpens in ten stages |
| `ipopt`, `ipopt-hot` | Ipopt with exact second derivatives, with its default barrier or with a hot one |
| `slsqp`, `slsqp-set` | SLSQP with all points, or with a set of points that grows |
| `sca` | Successive convex approximation with Clarabel, usual for max-min beams |
| `cmaes` | CMA-ES with restarts |
| `earlier` | The search now in `ufd_freeform`, in plain Python |

`/multi` restarts from random shapes. `/hop` jumps around the best shape of the run, with four sizes of jump, and restarts after 40 failures. The rivals were
strengthened on purpose: the hot barrier and the soft start copy the main idea of the new search.

**Criterion.** For each problem, the mean over seeds of the score divided by the best score found by any method. Differences under 0.0001 are ties. One-sided sign test for each rival, with
Holm correction at 5 % over the nine. **Success: the test passes against all nine.** In addition, the mean in each field is reported, and any field where a rival is ahead is named.

**Second budget.** With 15 seconds and seed 1, the new search and the three rivals with the best mean at 3 seconds. It is descriptive.

**Prediction.** It passes against all. The closest rival is `lbfgs-soft/multi`, with many ties in easy fields.

**Known ideas.** Following a path from a smoothed problem is graduated optimization. The link between barriers and annealing is
[known for convex problems](https://arxiv.org/abs/1507.02528). [Max-min beams](https://arxiv.org/abs/2107.07540) have their own literature. What is tested here is the combination.
