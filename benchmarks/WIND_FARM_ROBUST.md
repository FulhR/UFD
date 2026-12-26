# Optimizing wind-farm layouts for several wake models at once

## Protocol, fixed before optimizing

**Question.** The [previous test](WIND_FARM_TRANSFER.md) showed that the winner depends on the wake model. If a layout is optimized
for two different models at once, does it beat the published ones in models that took no part in the optimization?

**Setting.** As in the previous test: same turbine, turbulence, Weibull speeds and 360 directions, and the official
boundary and spacing.

**Used for optimizing.** Fast approximations, written for the search, of a linear-superposition Gaussian model and of
TurbOPark. Among the candidates, one final layout per size is chosen by its smallest margin over the best published layout in two PyWake
models: Niayifar and Porté-Agel (2016) and Nygaard and others (2022).

**Reserved.** Three PyWake models that neither the search nor the choice may use:

- Zong and Porté-Agel (2020). Its scores for earlier layouts were already seen, so it is the weakest of the three as a check;
- Blondel and Cathelain (2020), super-Gaussian, with Crespo-Hernández turbulence. Never scored on any of these layouts;
- Bastankhah and others (2021), cumulative wake. Never scored on any of these layouts.

**Rivals.** The same 37 published layouts. Our layouts from the first study are reported too, but do not count as rivals.
No published layout is used as a starting point. Our own earlier layouts may be.

**Decision.** For each size the advantage holds if the final layout beats every published layout in all three reserved models. It is
mixed with one or two, and lost with none.

**Predictions.** It holds for 64 and 16 turbines, with margins below 1%. For 36 it is uncertain, and we predict mixed.

The reserved models are scored once, after the three final layouts are committed. Before that, only the example layout
`iea37-ex16` is run in them, to test the code.

## Choice, written before scoring the reserved models

28 candidates came from the new search, with weights of 0.5 to 0.97 for the first approximation. The ones with the largest
smallest margin in the two selection models are `multi-16`, `multi-36` and `multi-64`:

| Turbines | Niayifar | TurbOPark |
|---:|---:|---:|
| 16 | +0.449% | +0.178% |
| 36 | +0.258% | +0.226% |
| 64 | +0.445% | +0.470% |

With 16 turbines, the earlier `all-winds-16` layout has a slightly larger smallest margin (+0.19%). We keep the one from the new search,
because that is what this test is about, and report both.

## Result

**The advantage holds for all three sizes**, in every reserved model. Margins are small, from 0.07% to 0.47%. Annual energy with Weibull
speeds and 360 directions, against the best published layout under each model:

| Turbines | Zong (reserved) | Blondel (reserved) | Cumulative (reserved) | Niayifar (selection) | TurbOPark (selection) |
|---:|---:|---:|---:|---:|---:|
| 16 | +0.40% | +0.30% | +0.07% | +0.45% | +0.18% |
| 36 | +0.25% | +0.29% | +0.23% | +0.26% | +0.23% |
| 64 | +0.45% | +0.47% | +0.40% | +0.45% | +0.47% |

**Against the predictions.** Right for 16 and 64 turbines, with margins below 1%. For 36 we predicted mixed, and it held.

**What optimizing for two models gained.** Consistency, not a higher peak. The earlier all-direction layouts, tuned to the simplified model, have
larger margins than these in the three reserved models with 16 and 64 turbines (up to +1.05%), but fall behind the published
ones in Niayifar with 36 and 64 turbines and in Zong with 36. With 16 turbines the earlier layout also leads in all five models.

**Limits.**

- **The rivals were not optimized for this wind.** The participants worked with 16 directions and one speed. We found no published layout for the
  same turbines, boundary and wind as ours. A specialist using the same objective might match or beat these.
  The [later comparison with TopFarm](WIND_FARM_TOPFARM.md), tuned for this wind, tests that.
- **The margin depends on the wind.** With a fixed 9.8 m/s wind, the 36 and 64-turbine layouts fall behind in Blondel's model (-0.14%
  and -0.55%) and stay ahead in the other four. With only the 16 official directions they lose 2.5% to 6.6% everywhere.
- The reserved models are not independent evidence of reality. All five are engineering models with Gaussian-like wakes, and some share parts.
  None is a measurement or a flow simulation, and differences below 0.5% are smaller than their known errors.
- The speed distribution, the turbulence and the turbine curve are our choice.
- Zong's model is solved iteratively in PyWake, so its energies change by up to 0.011 GWh with the number of directions per batch.

## Reproduce

[Data](windfarm/robust.json) · [Layouts](windfarm/) (`multi-*.txt`) · [Search](windfarm/search_multi.c)

~~~sh
gcc -Ofast -march=native -o search_multi benchmarks/windfarm/search_multi.c -lm
./search_multi 64 3000 500 3 first.txt .75 benchmarks/windfarm/official-64.txt
./search_multi 64 3000 420 11 multi-64.txt .85 first.txt
python -m benchmarks.windfarm_transfer out.json zong_2020,blondel_2020,cumulative_2021 benchmarks/windfarm/multi-*.txt
~~~

Run limits are in seconds, so a new search gives similar layouts, not identical ones.
