# Wind-farm layouts: better than the published ones, under a simplified model

**Question.** Can UFD find turbine layouts that a designer would not draw and that produce more energy than the best
published ones, under the same rules? And does the usual objective reward the right designs?

**Answer.** Yes to the first, for 36 and 64 turbines, against every value we found by 2026-12-25. For 16 turbines the search
reaches the best published value and does not pass it. To the second, no: under the official objective, the best layouts lose
11% to 15% of their energy when the wind can blow from any direction. Optimizing for all directions gives a very
different shape and more energy there.

These are results of a simple wake model. They are not designs for a real farm. In a later
[test with more realistic models](WIND_FARM_TRANSFER.md), only the 16-turbine all-direction layout kept its advantage in every model.

## Problem

[IEA Wind Task 37, case study 1](https://github.com/byuflowlab/iea37-wflo-casestudies) (commit `af88908`): place 16, 36
or 64 identical turbines in a disc of radius 1300, 2000 or 3000 m, at least two rotor diameters (260 m) apart, to maximize
annual energy. The wake model, the wind speed (9.8 m/s) and a wind rose with 16 directions are fixed.

## Official objective

Energy in MWh per year. All our values were reproduced with the official `iea37-aepcalc.py`.

| Turbines | Best published value found | UFD | Difference |
|---:|---:|---:|---:|
| 16 | [424,131.9503](https://github.com/elder-plinius/V3R1T4S/pull/578) | 424,131.9504 | tie |
| 36 | 882,383.3040 (participant 12, 5 mm outside the boundary) | **885,182.8250** | +2,799.5 (+0.32%) |
| 64 | [1,543,800.4665](https://github.com/elder-plinius/V3R1T4S/pull/953) | **1,560,165.0942** | +16,364.6 (+1.06%) |

Six of seven runs with different seeds reached the 36-turbine value, and two of eight the 64-turbine one. That suggests they are hard to
improve with this method, but it is not a proof. The best
[proved upper bounds](https://github.com/joangorting/ainders-iea37-wflo-global-bounds/releases/tag/v1.0.0) are far
above: 463,201.57, 1,039,835.13 and 1,860,663.86. A better layout may also exist somewhere we did not find.

**Why it works.** With 16 fixed directions, wakes only travel along 16 lines. A slightly rotated and skewed lattice puts
almost every turbine between those lines. The search first looks for the best lattice, which has only six parameters, and then removes
and reinserts a few turbines at a time with gradient polishing. Participant 12's layouts already looked like lattices, and
[another study](https://github.com/NBC777/wflo-ga-iea37) found that a rotated regular grid beats the mean of its genetic
algorithm, so the idea is not new. Starting from it matters. Medians of three seeds, 60 seconds each on one core:

| Method | 36 turbines | 64 turbines |
|---|---:|---:|
| Lattice, then repair | 885,182.8 | 1,557,305.3 |
| Random start, then repair | 876,685.1 | 1,521,940.4 |
| Multi-start gradient ascent | 845,220.9 | 1,480,128.1 |

## Wind from any direction

Real wind does not blow from exactly 16 directions. We interpolated the same rose linearly, optimized with 64 directions and
measured with 240. The official rules on boundary and spacing did not change.

| Turbines | Our best official layout | Best participant (9) | UFD, all directions | Against participant 9 | Its official energy |
|---:|---:|---:|---:|---:|---:|
| 16 | 375,638.8 | 385,549.9 | **393,332.0** | +2.0% | 396,495.2 |
| 36 | 755,808.6 | 802,507.1 | **816,738.3** | +1.8% | 821,330.1 |
| 64 | 1,326,814.3 | 1,413,531.8 | **1,445,753.6** | +2.3% | 1,454,357.9 |

- **It is a different objective.** The all-direction layouts lose 6.5% to 7.2% on the official one. They do not win both.
- **The participants did not optimize for this measure**, so beating them is weak evidence. A fairer reference is the
  [study cited above](https://github.com/NBC777/wflo-ga-iea37), which optimized with 64 directions and measured with 240. The medians
  of its genetic algorithm are 385.6, 795.1 and 1,384.4 GWh. Ours are 2.0%, 2.7% and 4.4% higher, but they are our best
  runs against its medians, with different budgets.
- **The loss from a coarse rose was already known.** That study reports no significant correlation between the two measures over the
  published layouts. We confirm the reversal: participant 9 has the lowest official energy of the twelve with 16 turbines and the
  highest with 240 directions.
- **The shape.** With 64 turbines, 51 stand within 100 m of the boundary and 12 of the other 13 form one diagonal line. Neighbors are often
  close to the minimum spacing, where this wake model is least reliable.

## Limits

- One wind speed, one simplified wake model, flat terrain, and no costs, cables, loads or turbulence.
- The success criterion (beat the best published energy under the same rules) was set before searching. There was no frozen
  protocol, and the method was changed while looking at results on these three cases.
- The literature search covered the official results, papers and public repositories. An unpublished or missed better value is possible.
- Run limits are in wall-clock seconds, so the search does not repeat bit for bit. The stored layouts can be checked exactly.

## Reproduce

~~~sh
python -m benchmarks.windfarm
python -m benchmarks.windfarm score path/to/layout.yaml
gcc -Ofast -march=native -o search benchmarks/windfarm/search.c -lm
./search 64 3000 16 400 12 official-64.txt
./search 64 3000 64 240 302 all-winds-64.txt
~~~

The checker shares no code with the search. It tests the boundary and the spacing in exact rational arithmetic.
Layouts: [windfarm/](windfarm/). The stored official layouts for 16, 36 and 64 turbines came from earlier versions of the search with other
restart settings.
