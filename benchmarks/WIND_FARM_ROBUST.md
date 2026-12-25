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

24 candidates came from the new search, with weights of 0.5 to 0.97 for the first approximation. The ones with the largest
smallest margin in the two selection models are `multi-16`, `multi-36` and `multi-64`:

| Turbines | Niayifar | TurbOPark |
|---:|---:|---:|
| 16 | +0.449% | +0.178% |
| 36 | +0.258% | +0.226% |
| 64 | +0.445% | +0.470% |

With 16 turbines, the earlier `all-winds-16` layout has a slightly larger smallest margin (+0.19%). We keep the one from the new search,
because that is what this test is about, and report both.
