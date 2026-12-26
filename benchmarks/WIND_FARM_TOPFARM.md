# UFD's wind-farm search against TopFarm, on the same wind and the same computing time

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
