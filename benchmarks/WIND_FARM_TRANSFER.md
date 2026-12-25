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
