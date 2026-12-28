# A smaller engine for Starship

**Question.** Is there an engine smaller than Raptor 3 that lifts the whole Starship, 33 engines and 80.9 MN, without losing payload?

**Answer.** Smaller, yes. Better at carrying, no. A disc of 19 small nozzles is 37% shorter with its pumps upright and 57% shorter if they fit lying down, with the same thrust and the same diameter. But it weighs about 13% more and costs 1 to 3 tonnes of payload, so the goal fixed in advance was **not met**. Everything is calculated. Nothing has been built or tested.

[Protocol](COMPACT_ENGINE_PROTOCOL.md) · [Programs and the 2,908 designs tested](compactengine)

## The design

The length of a nozzle grows with its throat. Nineteen throats of 5.2 cm need nozzles of 0.45 m, and one throat of 22.8 cm needs 1.6 m. The exits are not round: they are sectors of rings (1 + 6 + 12) that fill the disc, and every meridian of the wall is its own parabola.

| | Raptor 3 | Disc of 19 cells | |
|---|---|---|---|
| Sea-level thrust | 2,452 kN, published | 2,452 kN | equal |
| Exit diameter | 1.3 m, published | 1.3 m | equal |
| Length, pumps upright | 3.10 m, published | 1.94 m (1.79 to 2.13) | 37% less |
| Length, pumps lying down | 3.10 m | 1.34 m (1.26 to 1.49) | 57% less |
| Specific impulse in vacuum | 348.0 s, model | 347.1 s | 0.9 s less, or 0.3 to 3.1 s with the uncertainty |
| Mass | 1,525 kg, published | 1,723 kg (1,650 to 1,910) | 13% more |
| Hottest throat wall | 900 K, assumed | 841 K | cooler |
| Heat flux at the throat | 97 MW/m² | 136 MW/m² | 41% more |
| Payload of the same vehicle | reference | -1.4 t; -0.9 to -3.2 t with the uncertainty | worse |

The ranges hold 95% of 600 combinations of the uncertain inputs. Their middle value for the payload is -2.1 t, lower than the nominal one, because the film that protects the wall can only cost more in small cells. In none of the 600 does the disc carry more. The vehicle of the model carries 177 t with a booster that keeps 400 t of propellant for its return, so only the differences are useful.

| Condition | Result |
|---|---|
| 1. Length and volume at most 70% | met: 63% with the pumps upright |
| 2. Same thrust and diameter | met |
| 3. Payload not lower | **not met** |
| 4. Wall not hotter, features of at least 0.5 mm | met in the model: 0.6 mm |
| 5. Stresses | met by construction: the jacket is sized for them |
| 6. Red team | the length advantage survives the checks that could be run |

## Against the other kinds

Best of each kind inside the same limits of temperature and film.

| Kind | Length, pumps upright | Payload against Raptor 3 |
|---|---|---|
| One bell, pumps beside the chamber | 2.50 m | -1.3 t |
| 19 round nozzles in the disc | 1.89 m | -3.8 t |
| Annular plug with the pumps inside | 1.20 m | -7.6 t with a wall of 950 K, over the limit |
| 19 cells that fill the disc | 1.89 m | -1.4 t |

- **The strongest rival is an ordinary bell.** Moving the pumps beside the chamber already shortens the engine to 2.5 m. The disc is 24% shorter than that with a similar payload, not 37%.
- **Why the plug loses.** Its throat is a slit of 1 cm and 4 m of length, which takes in too much heat, and the truncated plug loses about 2% of thrust.
- **Why the payload does not improve.** Small nozzles have more wall for the same gas: friction rises from 0.9% to 1.4% of the thrust. Longer nozzles recover part of it. The ducts to 19 chambers and the frame add about 190 kg.

## Two ways to recover the payload, not demonstrated

- **Longer tanks.** If the rocket keeps its height, the tank can grow 1.16 to 1.76 m into the space that the engine leaves, with 62 to 93 t more propellant. The model gives +0.6 to +1.8 t in total. It is another vehicle, and an ordinary bell with its pumps beside the chamber would get part of the same gain.
- **Outer engines shaped as sectors.** The 20 engines of the outer ring leave gaps between their round exits. Exits that fill the ring give 3 s more in vacuum. With the uncertainty the total is -1.5 to +0.8 t: undecided.

## Checks

- **Chemistry.** With one loss factor the model gives the three figures that the [DLR](https://elib.dlr.de/214509/1/s12567-025-00625-8.pdf) calculated for Raptor: 347.4 s and 326.4 s for Raptor 2, and 366.8 s against 365.9 s for the vacuum engine. The first one fixes the factor, so only the other two test it.
- **Flow.** The program written for this gives 0.9850 for a cone of 15 degrees and the classical formula 0.9830. Two different grids of the same round nozzle agree within 0.01%. An early version gave a false 0.3% advantage to hexagonal exits, because of an error at the planes of symmetry. It was found with a round nozzle and corrected before the search.
- **Exit shape.** Sectors lose 0.14% against round exits. The [1994 patent](https://patents.google.com/patent/US5343698A/en) gives 0.2% for hexagons.
- **Red team.** `ufd_redteam` passed 7 checks and left 3 without data: other kinds of rival, other seeds and limits at every point. Its verdict is "incomplete", not "stands".

## Is the idea new?

**No.** Clusters of 7, 19 or 37 nozzles with hexagonal exits are in patent US5343698A of 1994, and grids of many nozzles are used in missiles. Short engines with an annular nozzle were tested in the 1960s: the J-2T-250K was [1.25 m high](http://astronautix.com/j/j-2t-250k.html). What is calculated here is what such a disc would give at the size and pressure of Raptor 3.

## Limits

- The inside of Raptor 3 is not public. Its pressure (344 bar), wall temperature, chamber, film and the split of its mass are deduced or assumed. The published thrust used is the 250 t of the 2026 flights, not the 280 t announced in 2024.
- The size of the pumps is an estimate. Upright, they are as tall as the fuel pump of the RS-25. Lying down, 0.5 m is our own sizing and no layout was drawn.
- One-dimensional cooling, no fatigue, no combustion stability, no ignition of 19 chambers, no start or stop, no manufacturing test. 19 chambers are more parts that can fail.
- The flow between engines, the base of the rocket and the turning of the engines are not calculated.
- The tolerance of the payload is about the same size as the difference. A real design could move it either way, but the calculation gives no support for a gain.
- No specialist has reviewed this.

## Reproduce

~~~sh
python -m pip install numpy scipy numba cantera CoolProp
python -m benchmarks.compactengine.nozzle check
python -m benchmarks.compactengine.cells          # losses of the real exits
python -m benchmarks.compactengine.search         # all the designs, also the rejected ones, in designs.csv
python -m benchmarks.compactengine.system         # Raptor 3, the disc and the outer engine
python -m benchmarks.compactengine.trajectory     # payload
python -m benchmarks.compactengine.uncertainty
python universal-form-discovery/tools/ufd_redteam.py benchmarks/compactengine/redteam_case.py --budget 1500
~~~

Each takes less than a minute with 4 cores. In `designs.csv`, `ok` is 1 when the wall and the film are inside the limits, `Lf` is the nozzle length over that of a cone, `cr` the contraction ratio, `t` and `w` the copper wall and the channel, `L` and `L_up` the length with the pumps lying or upright, and `dpay` the payload change in tonnes. SI units.
