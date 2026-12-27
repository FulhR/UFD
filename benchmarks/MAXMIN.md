# Reheated search against standard methods

**Question.** Does `ufd_maxmin` find better shapes than standard methods with the same computing time, in fields that it has not seen?

**Answer.** Yes, by the criterion fixed before each run. In more than half of the problems it ties with the strongest rivals. Most of the lead over SLSQP comes from one field, the shaken plate.

[Protocol of both rounds](MAXMIN_PROTOCOL.md) · [How to use it](../universal-form-discovery/references/FREE_FORM_DESIGN.md#fields-from-a-table-of-responses)

## Second round

72 new problems in nine fields, 3 seconds of one core, three seeds. Each number is the mean score divided by the best one found by any method. Differences under 0.001 are ties.

| Method | Mean | Shaken plate | Scanner coils | Other seven fields, lowest | Better / equal / worse | Corrected p |
|---|---|---|---|---|---|---|
| **Reheated search** | **0.9966** | **0.983** | **0.999** | 0.993 | | |
| Ipopt, hot barrier, with jumps | 0.9708 | 0.926 | 0.865 | 0.983 | 31 / 39 / 2 | 3.3e-07 |
| L-BFGS, soft start, restarts | 0.9698 | 0.809 | 0.995 | 0.951 | 28 / 40 / 4 | 3.9e-05 |
| L-BFGS, soft start, sharper end | 0.9679 | 0.791 | 0.995 | 0.951 | 28 / 40 / 4 | 3.9e-05 |
| SLSQP, restarts | 0.9644 | 0.718 | 0.988 | 0.985 | 22 / 43 / 7 | 0.0041 |
| Ipopt, with jumps | 0.9573 | 0.928 | 0.842 | 0.955 | 39 / 31 / 2 | 2.4e-09 |
| SLSQP, growing set of points, with jumps | 0.9562 | 0.815 | 0.989 | 0.928 | 31 / 34 / 7 | 0.00012 |

The criterion was a lead over all six after Holm's correction, and it is met. The prediction that `lbfgs-sharp` might resist was wrong.

**Without the shaken plate**, an analysis chosen after seeing the results, the lead holds over five rivals but not over SLSQP: 14 better, 43 equal and 7 worse, corrected p = 0.095.
SLSQP is slightly ahead in levitation (1.000 against 0.998) and in tweezers of sound (0.994 against 0.993).

**Reliability.** 188 of the 216 runs of the reheated search end within 0.001 of the best score known, against 159 for SLSQP, the next of the three compared. The worst single run reaches 0.865 of the best score, so one run is not a guarantee.

## First round

42 problems in seven fields with nine rivals. The reheated search averaged 0.9971 and the best rival 0.9729, and it passed against all nine. With 15 seconds and one seed the averages were 0.9997 and 0.9867.
That test was too kind, because ties were set at 0.0001 and one rival stopped sharpening too early. The second round corrects both.

## What it does not show

- The fields are simple models with 14 to 50 unknowns. No device was designed, and larger problems were not tested.
- The best score is the best one found. No optimum is proved.
- The ideas are known: [graduated optimization](https://arxiv.org/abs/1507.02528), barrier methods and restarts by perturbation. The combination was tested here. A short search found no precedent for it, which does not prove that there is none.
- It was not compared with global solvers or with [recent methods for max-min beams](https://arxiv.org/abs/2504.06090).
- The same author wrote the search, the problems and the rivals. The rivals were strengthened with the main ideas of the search.

## Reproduce

~~~sh
pip install numpy scipy casadi clarabel cma
python -m benchmarks.maxmin report benchmarks/maxmin-round-2.json   # the table
python -m benchmarks.maxmin check benchmarks/maxmin-round-2.json    # measures every stored shape again
python -m benchmarks.maxmin run --round 2 --out again.json          # about 25 minutes with 4 cores
~~~

Times depend on the machine, so a new run gives slightly different scores. All data: [round 2](maxmin-round-2.json), [round 1](maxmin-3s.json), [round 1 with 15 seconds](maxmin-15s.json).
