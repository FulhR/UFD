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

## Second round, fixed before running it

The first round passed, but its test was too kind. Most of the 33 wins over `lbfgs-soft/multi` were smaller than 0.0003, because that rival stopped sharpening too early. With ties at 0.001 the count is 9 to 6, which shows nothing. The rival was also ahead in
the field of the scanner, where the new search never started near the best summit.

**Changes.** Half of the starts of the search now use logarithms, which reach that summit, and restarts have 8 or 16 shapes. The seven fields served to choose this. The rival gets three sharper stages, as `lbfgs-sharp/multi`.

**Problems.** 72 new ones: instances 101 to 108 of the seven fields, and of two fields written now, on which nothing has been run: heaters on a sheet and tweezers of sound.

**Criterion.** As before, against the six strongest rivals, but differences under 0.001 are ties. **Success: the test passes against all six** after Holm's correction.

**Prediction.** A clear lead in the shaken plate, where the wanted movement can point up or down, and ties in most of the other fields. The test against `lbfgs-sharp/multi` may fail.
