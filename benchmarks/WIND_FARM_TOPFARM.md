# UFD's wind-farm search against TopFarm, on the same wind and the same computing time

**Outcome.** UFD wins with 36 and 64 turbines, by 0.10% to 0.62% in the three reserved models. With 16 there is no winner. The condition to continue
this line was not met, so it is closed.

## Protocol, fixed before the comparison runs

**Question.** The layouts of the [previous test](WIND_FARM_ROBUST.md) beat every published one in the reserved models, but nobody had tuned
the published ones for that wind. Does UFD's search still win against a recognized tool that optimizes the same objective?

**Rival.** [TopFarm](https://topfarm.pages.windenergy.dtu.dk/TopFarm2/) 2.7.1, the layout optimizer of the Technical University of Denmark, in two
setups:

- **as normally used**: it optimizes the two PyWake selection models themselves (Niayifar 2016 and Nygaard 2022), with equal weight and
  exact gradients. This favors TopFarm in accuracy and UFD in speed;
- **with our compiled energy**: it optimizes the same function as UFD, at the same speed. Only the optimizer differs.

**UFD.** `search_multi.c` from new random starts. No earlier layout is given to it.

**Same for all.** Official boundary and spacing, 64 directions, 4 speeds (6, 8, 10 and 12 m/s) and 4 processes of one core. Each process
has 10, 20 and 30 minutes for 16, 36 and 64 turbines. The runs of one setup do not share the machine with another setup. In the compiled
runs, the first model weighs 0.75 in two processes and 0.85 in the other two.

**TopFarm's methods.** Short pilot runs, scored only with the optimizer's own objective, compared four: random starts with SLSQP,
smart start with SLSQP, stochastic gradient descent followed by SLSQP, and random search. The best ones are used:

| Turbines | TopFarm with compiled energy | TopFarm as normally used |
|---:|---|---|
| 16 | 2 random + SLSQP, 2 gradient descent + SLSQP | 2 random + SLSQP, 2 smart + SLSQP |
| 36, 64 | 3 smart + SLSQP, 1 random + SLSQP | 3 smart + SLSQP, 1 random + SLSQP |

**Choice.** Each process gives its best legal layout. In each setup, the final layout for a size is the one with the largest smallest
margin over the best published layout in the two selection models, with 360 directions. The rival for a size is the better of the two TopFarm
finals by the same rule. TopFarm therefore has twice the computing time of UFD.

**Reserved.** Zong 2020, Blondel 2020 and Cumulative 2021. They scored earlier layouts, but no optimizer or choice in this test uses them.
The finals are committed before they are scored there.

**Decision.** For each size UFD wins if it beats the rival by more than 0.01% in all three reserved models, loses if the rival does so in all three,
and otherwise there is no winner. Below 0.01% is a tie, because of numerical differences between runs of the models.

**Predictions.** No winner with 16 turbines. UFD ahead by less than 0.5% with 36 and 64.

**Afterwards.** This line of work continues only if UFD wins all three sizes by at least 0.1% in every reserved model. Otherwise it is closed.
The result is reported in either case.

## Choice, written before scoring the reserved models

Margins over the best published layout in the selection models:

| Turbines | Setup | Niayifar | Nygaard | Layout |
|---:|---|---:|---:|---|
| 16 | UFD | +0.359% | +0.098% | `race-ufd-16` |
| 16 | TopFarm, compiled energy | +0.302% | +0.068% | `race-topfarm-16` (rival) |
| 16 | TopFarm, as normally used | +0.137% | +0.027% | `race-topfarm-pywake-16` |
| 36 | UFD | +0.217% | +0.225% | `race-ufd-36` |
| 36 | TopFarm, compiled energy | +0.082% | +0.137% | `race-topfarm-36` (rival) |
| 36 | TopFarm, as normally used | -0.127% | -0.039% | `race-topfarm-pywake-36` |
| 64 | UFD | +0.505% | +0.484% | `race-ufd-64` |
| 64 | TopFarm, compiled energy | +0.235% | +0.218% | `race-topfarm-64` (rival) |
| 64 | TopFarm, as normally used | -0.158% | +0.010% | `race-topfarm-pywake-64` |

## Result

Annual energy of UFD's final layout against each TopFarm final, with Weibull speeds and 360 directions:

| Turbines | TopFarm setup | Zong (reserved) | Blondel (reserved) | Cumulative (reserved) | Niayifar (selection) | Nygaard (selection) |
|---:|---|---:|---:|---:|---:|---:|
| 16 | compiled energy (rival) | -0.002% | +0.027% | +0.050% | +0.056% | +0.031% |
| 16 | as normally used | +0.141% | +0.079% | +0.016% | +0.221% | +0.071% |
| 36 | compiled energy (rival) | +0.157% | +0.135% | +0.098% | +0.135% | +0.088% |
| 36 | as normally used | +0.326% | +0.501% | +0.327% | +0.344% | +0.264% |
| 64 | compiled energy (rival) | +0.349% | +0.621% | +0.435% | +0.269% | +0.266% |
| 64 | as normally used | +0.637% | +0.816% | +0.557% | +0.664% | +0.475% |

**Decision.** No winner with 16 turbines, because Zong's model is a tie. UFD wins with 36 and 64.

**Against the predictions.** Right about who wins. The margin with 64 turbines is larger than predicted in Blondel's model (0.62%, not below 0.5%).

**Is it luck?** With 64 turbines, all four UFD runs beat the best of the eight TopFarm runs by the selection rule. With 36, three of four do.
With 16, all four do, by at most 0.03%, and the reserved models do not confirm it. Every run is in
[the list of candidates](windfarm/race-candidates.json).

**Where the advantage comes from.** Against the rival with the compiled energy, from the search alone: UFD removes and reinserts a few turbines and
repairs the layout, while TopFarm improves each start until it settles and then starts again. The gap to TopFarm as normally used also includes
speed. PyWake's gradients take 0.2 to 1.7 seconds here, so TopFarm finished 2 to 3 starts with 16 turbines, 1 with 36, and
none with 64.

**Limits.**

- UFD's program was written for this problem and TopFarm is a general tool. TopFarm also handles uneven boundaries, terrain, costs and turbine types, and UFD's
  program does not. This is not a comparison of the tools as a whole.
- We chose TopFarm's settings from short pilots. An expert user could get more out of it, and with more time the setup with PyWake could catch up.
- One repetition with four runs per setup. We make no statistical claim.
- The margins are still below the known errors of these models, which are not measurements. This is evidence of a better optimizer for this objective,
  not of a better wind farm.
- UFD's three layouts here are new. With 16 and 36 turbines they are slightly worse than the `multi` layouts of the previous test (by up to 0.17% and
  0.08%), which had more computing time and earlier layouts to start from. With 64 they are better by 0.01% to 0.06%.
- With 16 turbines, UFD's layout falls 0.04% behind the best published one in the cumulative model.

## Reproduce

[Scores](windfarm/race.json) · [Layouts](windfarm/) (`race-*.txt`) · [TopFarm runner](windfarm_topfarm.py) · [Search](windfarm/search_multi.c)

~~~sh
gcc -Ofast -march=native -o search_multi benchmarks/windfarm/search_multi.c -lm
gcc -Ofast -march=native -shared -fPIC -o energy.so benchmarks/windfarm/energy.c -lm
export OMP_NUM_THREADS=1
./search_multi 64 3000 1800 101 ufd-64-0.txt .75
python -m benchmarks.windfarm_topfarm fast-64-0.txt 64 1800 101 .75 smart energy.so
python -m benchmarks.windfarm_topfarm native-64-0.txt 64 1800 101 .5 smart pywake
~~~

Seeds are 101 to 104. Run limits are in seconds, so a new run gives similar layouts, not identical ones.
