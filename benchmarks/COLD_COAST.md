# A strong steady field with little electricity

**A closed superconducting coil can hold 5 T in a 20 mm hole at room temperature with a mean of about 7 W, in calculation.** One small cooler visits first a cold shield and then the coil, and is taken away for 34 hours. The best ordinary design found needs 21 W. That advantage of 3 times is not solid: it is 1.8 times if a cooler that is off leaks half of what was assumed, and with every datum pessimistic at once the ordinary design wins.

Calculated, not built, not reviewed by a person and not called new.

[Protocol](COLD_COAST_PROTOCOL.md) · [Programs and results](coldcoast)

## Targets

| Target | Result |
|---|---|
| 5 T or more with a tenth of the power of the best magnet published or on sale | **Met.** For the 6 T and 70 mm of the [HTS-110 magnet](https://www.hts-110.com/product/hts-self-compensating-magnetometer/), 12 W against 4.6 to 6.4 kW. With every datum pessimistic, 65 W |
| Half of the power of the best ordinary design, also in the pessimistic case | **Met only in part.** 3.0 times less at 5 T in the nominal case. It fails in the pessimistic case |

Two warnings about the first target. That magnet can change its field quickly and ours cannot. And most of the saving is not ours: an ordinary design with a small cooler, warmer tape and no leads would already spend 26 W.

## How it was reached

The start was the result and not a machine. A steady field needs no power, so everything spent is heat that leaks, and each round attacked the largest leak.

1. **Current leads.** They carry most of the heat, so the coil is closed on itself.
2. **The cooler.** A cooler that is off but joined leaks about 0.5 W, several times more than all the rest. It is taken away.
3. **Heat from the room.** A shield at 101 to 112 K stops it where taking it out is cheap. The leak into the coil falls from 138 to 32 mW.
4. **The restart.** The same cooler has to go from room temperature to 39 K in any case, so on its way it cools the shield. The restart is still 29% of the energy.

Blocks of ice store cold for the shield (2.7 kg at 5 T). The coil needs none.

## Results

Mean watts at the wall. In brackets, a second program that shares no code and follows the temperatures in time.

| Hole and field | Visits shield and coil | Visits the coil, no shield | Bolted cooler, on and off | Cooler always on | Best ordinary / ours | Tape | Mass inside |
|---|---|---|---|---|---|---|---|
| 20 mm, 3 T | **6.5** (5.9) | 13.7 | 20.0 | 35.6 | 3.1 | 0.6 km | 6 kg |
| 20 mm, 5 T | **7.0** (6.4) | 13.9 | 21.0 | 35.6 | 3.0 | 1.0 km | 8 kg |
| 20 mm, 7 T | **8.5** (7.6) | 14.4 | 22.8 | 35.6 | 2.7 | 2.4 km | 15 kg |
| 20 mm, 10 T | **13.5** (12.1) | 20.2 | 27.7 | 35.6 | 2.0 | 4.8 km | 27 kg |
| 20 mm, 12 T | **18.4** (16.6) | 28.5 | 35.3 | 55.4 | 1.9 | 7.0 km | 37 kg |
| 20 mm, 15 T | **29.5** (26.9) | 51.7 | 59.6 | none | 2.0 | 11.0 km | 55 kg |
| 70 mm, 6 T | **12.1** (10.7) | 20.2 | 26.5 | 35.6 | 2.2 | 4.4 km | 26 kg |

The bolted cooler was first calculated with the same poor joint as ours (28.2 W at 5 T). A bolted joint is better, and with it the rival fell to 21.0 W. The table uses the strong rival.

**Permanent magnets** spend nothing. One [on sale](https://www.amtc.org/en/production/permanent-magnet-systems/highly-intensive-halbach-type-magnetic-field-systems) gives 2.6 T in the same 20 mm, with about 330 kg. Up to there they are the better choice. The [5 T record](https://cerncourier.com/?p=6872) was in a gap of 0.15 mm. **Copper** would need about 90 kW for 5 T, by the usual formula for a uniform coil.

## One datum at a time, 5 T

| Change | Ours, W | Best ordinary, W | Ratio |
|---|---|---|---|
| Tape carries 25% less | 7.4 | 21.8 | 2.9 |
| Insulation leaks 3 times more | 12.0 | 24.8 | 2.1 |
| Hole wall leaks 3 times more | 8.9 | 22.1 | 2.5 |
| Supports conduct twice as much | 8.5 | 21.5 | 2.5 |
| Coolers lift 25% less | 8.8 | 27.7 | 3.1 |
| Pressed joint of 0.3 W/K | 9.8 | 21.1 | 2.1 |
| Joined cooler leaks 1 mW/K when off, not 2 | 7.0 | 12.4 | 1.8 |
| Tape joints 5 times worse | 8.3 | 21.6 | 2.6 |
| Joined cooler leaks 0.5 mW/K when off | 7.0 | 8.1 | 1.2 |

Every design was optimized again. All the pessimistic data together:

| | Ours, W | Best ordinary, W |
|---|---|---|
| 20 mm, 5 T | 31.6 | 26.6 |

**What decides is the leak of a cooler that is off but joined.** The 2 mW/K were [measured in another small cooler](https://cryocoolerorg.wildapricot.org/resources/Documents/C21/143.pdf), and no value was found for the one used here.

The red team says "overstated", for that datum. It reproduced the gain of 202% and the smallest that it left was 78%.

## What the number does not see, at 5 T

- Cooling it the first time takes about 10 hours and 5 kWh. Charging it needs a flux pump or leads that are taken away, which were not designed.
- The field falls about 1.7% a day with ordinary joints and has to be topped up. The heat of the joints is counted four times for that.
- It changes 1.5% within 10 mm, which is too much for magnetic resonance.
- At half a metre there are still 2.8 mT, enough to be dangerous for pacemakers. At 10 T, 18 mT.
- Without electricity it holds for up to 34 hours. After that, or if the vacuum is lost, the coil loses its field and heats up. Protection was not designed.
- The moving cooler, its vacuum bellows and the contact are the hard parts, and were not designed.
- It needs about 1 km of tape, and 4.8 km at 10 T.

## Checks

- The tape formula is within 6.5% of the six [published values](https://snf.ieeecsc.org/files/ieeecsc/slides/Iijima%20presentation_0.pdf). No design uses it above 50 K, except the rival that is always on.
- The centre field of the second program agrees within 0.02%, and its power is 8% to 12% lower.
- The insulation formula gives 0.97 W/m² for the [1 W/m² of the LHC](https://arxiv.org/pdf/1501.07154). It is 1.4 to 1.9 times above six of seven [NASA measurements](https://ntrs.nasa.gov/api/citations/20100034929/downloads/20100034929.pdf), and the seventh, very tightly packed, is below a formula that was not used at that density.
- The lift of the CryoTel [GTLT](https://www.sunpowerinc.com/products/stirling-cryocoolers/cryotel-cryocoolers/gtlt) is published at 28, 30 and 35 K. **From 35 to 50 K it was extended in a straight line**, and its 240 W are those of the GT. This is a weak point, shared with the rival.
- The least power of each cooler comes from its [maker](https://www.sunpowerinc.com/support-center/cryocooler-faq).
- Assumed without a source: 1 W/K in the pressed joint, 5 W/m² at the polished wall, 0.3 kg of cold tip, 3 mW through the closed opening of the shield, and the strength and conduction of the fibres.

## Earlier work

- Magnets that hold their field with the cooler off, on a store of cold, have been studied at MIT and Korea University since about 2000 ([thesis](https://dspace.mit.edu/handle/1721.1/88893), [0.5 T with 70 hours intended](https://pure.korea.ac.kr/en/publications/stand-alone-solid-nitrogen-cooled-permanent-high-temperature-supe/)). A [2020 design](https://library.psfc.mit.edu/catalog/reports/2020/22ja/22ja040/22ja040_full.pdf) detaches the cooler.
- A [portable magnet](https://iopscience.iop.org/article/10.1088/1361-6668/ae3cc6) of 1.6 T at 40 K has a hole at room temperature, a flux pump and a low-power Stirling cooler. Only its abstract could be read, and it gives no watts. It may be the closest rival.
- Removable cooler joints are in patents of the 1980s, and [one](https://patents.google.com/patent/US4930318A/en) covers the interface of a cold head.
- No publication was found of one single-stage cooler that visits the shield and the coil by turns. The search was short and several patents could not be opened.

## Repeat

~~~sh
python -m benchmarks.coldcoast.search OUT.json nominal 20 5
python -m benchmarks.coldcoast.second OUT.json benchmarks/coldcoast/results/nominal-20mm-5T.json
python -m benchmarks.coldcoast.sensitivity OUT.json
python -m benchmarks.coldcoast.extras OUT.json
~~~
