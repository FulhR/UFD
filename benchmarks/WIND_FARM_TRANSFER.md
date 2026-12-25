# Do the wind-farm layouts hold under more realistic models?

## Protocol, fixed before scoring any layout below

**Question.** The [layouts](WIND_FARM.md) were optimized for a simplified model. Without changing them, do they still beat the
best published layouts when wakes and wind are modeled more realistically?

**Layouts.** Our six, the 36 submissions of the twelve participants, and the best published 64-turbine layout
([V3R1T4S PR 953](https://github.com/elder-plinius/V3R1T4S/pull/953)). The best published 16-turbine layout has the same energy as ours, and its
coordinates were not compared. Participant layouts are scored as submitted, even those slightly outside the boundary.

**Models**, all from [PyWake](https://pypi.org/project/py_wake/) 2.6.20 with its defaults:

- Niayifar and Porté-Agel (2016) and Zong and Porté-Agel (2020), with Crespo-Hernández added turbulence;
- Nygaard and others (2022), known as TurbOPark;
- the same TurbOPark model with self-similar blockage (2020), as a sensitivity check.

**Wind and turbine.** PyWake's generic 3.35 MW turbine with a 130 m rotor and 110 m hub, whose thrust falls above rated speed.
Ambient turbulence 7.5%. Speeds from 3 to 25 m/s in steps of 1, Weibull with scale 9 m/s and shape 2. That speed
distribution is our choice, because the case does not define one. The official rose is interpolated linearly to 360 directions.

**Primary measure.** Annual energy with Weibull speeds and 360 directions. The fixed 9.8 m/s wind and the 16 directions are
secondary.

**Decision.** For each size, the advantage of a layout holds if it beats every published layout in all three wake models.
It is mixed if it does so in one or two, and lost if in none.

**Predictions.** The official-objective layouts lose their advantage with 360 directions. The all-direction layouts keep it,
with a smaller margin than the 1.8% to 2.3% of the simplified model.

Only the two example layouts of the case (`iea37-ex16`, `iea37-ex64`) were run before this text, to test the code.

## Result

**Mostly no.** Only the 16-turbine all-direction layout keeps its advantage in all three models. The table gives the
difference against the best published layout under each model, in annual energy with Weibull speeds and 360 directions.

| Layout | Niayifar | Zong | TurbOPark | Decision |
|---|---:|---:|---:|---|
| All directions, 16 | +0.19% | +0.72% | +0.35% | holds |
| All directions, 36 | -0.52% | -0.15% | +0.29% | mixed |
| All directions, 64 | -0.12% | +0.31% | +0.67% | mixed |
| Official objective, 16 | +0.19% | +0.17% | -0.46% | mixed |
| Official objective, 36 | -0.18% | -0.08% | -1.37% | lost |
| Official objective, 64 | -0.14% | -0.06% | -1.47% | lost |

Adding blockage to TurbOPark changes no sign: +0.29%, +0.24% and +0.73% for the all-direction layouts and -0.40%, -1.33% and
-1.32% for the official ones, from 16 to 64 turbines.

**Against the predictions.** The official-objective layouts of 36 and 64 turbines lose their advantage, as predicted. The prediction
for the all-direction layouts was right only for 16 turbines. With 36 and 64, the advantage depends on the wake model.

**Reading.**

- All differences are small. The largest gain is 0.72%, smaller than the spread between wake models for a single layout
  (5% to 8% for our 64-turbine layouts). It would be wrong to call any of these layouts better for a real farm.
- The strongest published rivals change with the model: participant 4 with 36 turbines and V3R1T4S PR 953 with 64 in the two
  Gaussian models, participant 9 in TurbOPark.
- With the wind restricted to the 16 official directions, our 64-turbine official layout still beats every published one in all three
  models (+0.19% to +0.76% with Weibull speeds). Its advantage comes from the directions, not from the simplified wakes.
- Varying wind speed shrinks the differences, because wakes cost nothing above rated speed.

**Limits.** These are still engineering models, not measurements or flow simulations. The speed distribution and turbulence are
our choice. The comparison between layouts tuned for this wind and a published layout tuned for the same wind was not made, because we
found none.

**Changes after freezing.** Choosing the models on the command line and scoring fewer directions per batch, for speed. Neither changes
the calculation.

## Reproduce

[Data](windfarm/transfer.json). Needs `py_wake` 2.6.20 and the published layouts from their repositories.

~~~sh
python -m benchmarks.windfarm_transfer out.json niayifar_2016,zong_2020,nygaard_2022 benchmarks/windfarm/*.txt
~~~
