# A compact battery for the two-seat car, where one burning cell should not light the next

**Question.** The [two-seat car](PETAL_CAR_2.md) carries 388 kg of battery. Starting from what the car needs and not from an existing battery, which source of energy is more compact, and what happens to the people if a crash sets one cell on fire?

**Answer.** A honeycomb of 460 wound cells with water inside its walls: 59.8 kWh, 975 kW for ten seconds, 225 kg, 440 × 895 × 307 mm. In calculation, the neighbours of a burning cell stay at 122 °C or less in all of 2,000 random combinations of doubtful data. **The volume goal is not met:** in the same calculator it is 7% smaller than the best ordinary battery found, against the 25% asked. It is 15% lighter than that one. A second study then put it through a crash, and it needed a stronger box: **244 kg and 462 × 930 × 309 mm**. In calculation no crash of the rules damages a cell, and neither does a pole that pushes with 250 kN. Nothing has been built, burned or crushed for real.

[Protocol](CAR_BATTERY_PROTOCOL.md) · [Programs and results](carbattery) · [The crash](#the-crash) · [The car](PETAL_CAR_3.md)

| Goal | Result |
|---|---|
| About 59 kWh, and 960 kW for 10 s from 30% of charge | met with new cells at 25 °C: 59.8 kWh, 975 kW. Aged cells give much less, very roughly 600 kW |
| At most 290 kg | met: 225 kg with casing, water and electronics, and 244 kg with the box that stands the crash, 37% less than before |
| At least 25% less volume than the best ordinary battery | **not met: 7% less** (107.5 against 115.8 litres) |
| One burning cell does not light the next, with pessimistic data | met in calculation, with water: at most 122 °C. If all the water is lost: below 180 °C in 98% to 99% of the cases and below 130 °C in 75% |

## The idea

A battery needs something that swallows the heat of a burning cell. Usually every gap between cells carries its own protection, although only one of them will ever be used. Here the protection is shared:

- The cells are hexagonal windings in one honeycomb. Neighbours share a wall, and no space is lost between round shapes.
- Each wall is two aluminium sheets of 0.3 mm with 1.0 mm of water and glycol between them, and 0.3 mm of insulation on each face.
- The water of all the walls is joined, with 3 kg in reserve. Where a cell burns, the water boils at about 109 °C and takes the heat away as steam. Water from around it takes its place, without pumps. All the heat of one cell, 754 kJ, boils 0.7 kg of the 7.5 kg on board.
- The insulation is there so that the heat arrives slowly enough for the water to keep up, and as the last defence if the water is gone.
- Two tiers of cells stand back to back and blow their gas into one duct between them, away from the people.

**None of the parts is new.** Tesla has a [patent](https://patents.google.com/patent/US7433794B1/en) on liquid around cells against this kind of fire, GM has an application for [hexagonal wound cells](https://patents.justia.com/patent/20250023088), and there is a [honeycomb battery patent](https://patents.google.com/patent/US5916706). The combination and its numbers come from the search, but it is not claimed as new.

## The search

Twelve families in a first round and nine in a second, with two kinds of cell and three starts each. In all, 304 million designs were weighed and measured with formulas, and the promising ones, 2.2 million, went through a simulated fire. Each design has its own electrodes, cell size, housing and layers between cells.

| Family, silicon cells, hard fire data | Litres | kg |
|---|---|---|
| **Honeycomb with joined water in the walls** | **107.5** | **217** |
| Flat cells in one block with joined water | 112.3 | 223 |
| Round cells in a boiling dielectric liquid (best ordinary) | 115.8 | 256 |
| Flat cells in metal boxes, joined water | 118.4 | 222 |
| Honeycomb, each gap with its own gel | 124.4 | 252 |
| Honeycomb, dry insulation | 132.5 | 229 |
| Round cells, insulation or gel between them | 132.8 | 256 |

- The table gives the thinnest design of each family. The chosen one has thicker walls and smaller cells for safety, which costs about 5 litres. Drawn with whole cells and round numbers it fills 121 litres.
- Flat cells with 2.3 mm of dry aerogel take 116.3 litres and 216 kg. A [published test](https://www.sciencedirect.com/science/article/abs/pii/S0957582024004075) stopped the fire with that thickness, but our model does not call it safe, so it is not counted as equal.
- With ordinary graphite cells, which last longer, the honeycomb needs 124 litres and 250 kg, still within the mass goal.
- The best ordinary battery is safe too in the same draws while its liquid lasts: at most 82 °C. The honeycomb wins on size and mass, not on safety.
- The first winner, a dry honeycomb found with usual data, stayed below 130 °C in only 54% of the doubtful cases. That is why there was a second round.

**What stops it from being smaller.** The electrodes alone take 66 litres. They have to be thin to give 1,200 hp: at the same power, thick ones would save about 16 litres of the 107.5. The electronics take 7.5.

## The crash

**Question.** Does the battery survive a crash without a cell being crushed until it shorts?

**The goals**, fixed before the calculation: 50 g in any direction, 100 kN on each face with half cylinders of 75 mm radius, 30 mm apart, as in the UN test (the shape is from memory), and 250 kN from a pole of 254 mm, without a cell squeezed by more than 15%. If several cells burn, the rest must not. At most 290 kg. The first two and the mass are met in calculation. The third is met only while the water stays.

**What the car delivers.** In the lumped model of the car, the crashes of the rules give the battery at most 29 g, and nothing reaches the box. The pole with 250 kN stands for a crash beyond the rules.

| Load | Windings, most squeezed | Floors, most strained |
|---|---|---|
| 50 g forwards or sideways | 0.3%, or 5% if all the glue fails | 0% |
| 100 kN of half cylinders | 0.6% | 0% |
| Pole with 250 kN on the long face | 3.0% | 1.5% |
| Pole with 250 kN on the end | 4.4% | 2.1% |
| The same poles, 136 random sets of doubtful data and places | 15% at worst, below 10% in 90% | 12% at worst, below 8% in 93% |

Published cells short when they lose about [33% to 38% of their diameter](https://scholarshare.temple.edu/server/api/core/bitstreams/d3a90915-f8d0-4908-b574-9e1366198039/content), although some [21700 cells](https://www.mdpi.com/1996-1073/16/1/211) had brief drops of voltage from 14% to 19%. Nobody has published this for the hexagonal silicon cells used here.

**The first box was not enough.** It was a thin sandwich without a frame. With a bare frame of 18 mm and the floors not joined to the cells, the pole on the end pushed the columns apart like a wedge, bent the long sides outwards and squeezed one cell by 15% at only 148 kN. Deeper end beams did not help. What helped was to glue every winding to the floors, so that they tie the pack like a belt:

- floors and lids with 7 mm of aluminium in all, net of holes, glued to the windings;
- a frame of rectangular aluminium tube around the pack, 18 mm deep with faces of 3 mm and inner webs;
- the water split in zones of about 20 cells, joined only by small holes, so that one leak does not empty the rest;
- six M12 bolts. At 50 g the pull is 120 kN. If only four carry it, that is 30 kN each, against about 50 kN that one can take.

It costs 19 kg and about 12 litres. Up and down, 50 g was only checked by hand: the glue between cells and floors carries 0.3 MPa and the floors about 50 MPa.

**Where it breaks.** The floors reach 8% of strain, where this kind of aluminium may tear, at about 330 kN. The first cell passes 15% between 340 and 410 kN on the end, and between 510 and 650 kN on the long face, if nothing tears before. By then the box has absorbed only 2 to 13 kJ, and the car at 32 km/h carries about 40 kJ. **So the battery must never be the part that stops the crash: the car has to do it.**

**If several cells burn at once:**

| Burning together | With water | Without any water |
|---|---|---|
| 1 | 95 to 107 °C | 88 to 124 °C |
| 3 | 105 to 107 °C | 156 to 231 °C |
| 7 | 106 to 108 °C | 196 to 281 °C |
| a whole zone of 19, empty, with its neighbours wet | 119 to 164 °C | |

The figure is the hottest point of the cells that do not burn, with usual and with hard data. Keeping it below about 150 °C is the aim. The water stops seven cells at once. **If a crash empties a zone and lights two or three of its cells, that zone probably burns whole**, and the wet walls around it should stop the fire. This rests on how fast water boils in a gap of 1 mm. If it is a quarter of what the formula gives, three cells already reach 139 to 223 °C, and the fire may pass. That is the first thing to test.

**Checks of the crash.**
- The model is a cut seen from above, with each winding as crushable foam and the published [law for the filling of cells](https://scholarshare.temple.edu/server/api/core/bitstreams/d3a90915-f8d0-4908-b574-9e1366198039/content). Without any fitting it gives 24 to 26 kN where the test of an 18650 cell measured 30, 50 to 58 where another measured 45, and 110 to 130 where a 21700 cell gave 90 to 110.
- CalculiX, an open program written by others, bent the frame and the floors without the windings. It found a mistake: our floors were 1.5 times too strong when pushed along the pack. After correcting it, and with inner webs as heavy as the frame assumes, the two agree within 5% at 6 mm of push: 208 and 210 kN against 213 and 218. Everything above was calculated again with the correction.
- Not in the model: tearing, crushing that tilts, the welds, and cells aged or swollen.

## Hits from below

**Question.** What do a stone, a kerb or something lying on the road do to the battery?

**The goal.** The [Chinese rule of 2025](https://www.avl.com/sites/default/files/2025-10/gl_pte_en_whitepaper_regulation_gb38031-2025_web_10.25.pdf) hits the pack from below three times with a ball of 30 mm and 150 J. The rule allows no leak, fire or explosion. Here the guard has to stay whole and the floor of the box has to stay off the cells. The case of 300 J was added as a margin. These limits were [not written down before the runs](CAR_BATTERY_PROTOCOL.md#hits-from-below).

**The floor drawn first would not do.** Its skins are of carbon, and the ball pierces them. The bare floor of the box would then be pushed 9 mm into the cells.

**What works in calculation.** A guard under the car: 1.2 mm of dual-phase steel (DP980) on 8.8 mm of aluminium honeycomb that crushes at 5 MPa. It takes 10 mm of the clearance and weighs about 7 kg without the glue and the bolts: 10.1 kg/m² over 1.12 m across the car and 0.475 m along it, plus a slope of 15 cm in front. With a slope of 50 cm it weighs 11 kg.

| Ball of 30 mm | Guard | Floor of the box |
|---|---|---|
| 150 J | whole in all of 160 random sets of doubtful data | 0.1 mm, 0.4 at worst |
| 300 J | whole in 84% of 160 | 0.1 mm, 0.4 at worst |

Among 108 guards of four metals, the stronger ones cracked first: hard steel, titanium and aluminium stretch less before they break. That order depends on assumed breaking strains. Only the one of DP980 comes from a test.

**Something fixed to the road is worse than a stone.** At speed the car has no time to rise over it, so the object enters the guard:

| Shape of the top | The guard cracks at | Tallest overlap at 30 km/h | at 80 km/h |
|---|---|---|---|
| Point of 15 mm radius | 41 kN | 20 mm | 18 mm |
| 25 mm | 75 kN | 30 mm | 26 mm |
| 50 mm | more than 160 kN | 48 mm | 41 mm |

The overlap is how much taller the object is than the lowest point of the guard. That point is 80 mm above the road in normal driving, and about 15 mm with the car lowered and the suspension at its end. **So the lowered car is the weak point.** It should be lowered only on a closed track, or rise as soon as a sensor sees an object. A kerb must not be driven over.

**What still pierces it.** In 2013 a piece of metal went through a plate of a quarter of an inch under a Tesla, with a force of [about 25 tons according to its maker](https://www.geekwire.com/2013/full-memo-teslas-elon-musk-responds-great-detail-fiery-model-accident-seattle-area-roadway/). This guard would not stop that either. Then a zone of about 20 cells may burn, as in the table above.

**Checks.** The model has plates that stretch and bend, and layers that crush. Nothing was fitted, but the strengths of the metals are assumed. A [published test](https://mdpi.com/2227-9717/13/6/1639) with 400 J left dents of 10.96 and about 7.1 mm in two plates that were not glued, and the model gives 11.5 and 6.9. Glued, the test gave 8.4 and 4.1, so the model errs on the bad side. In three slow tests of the same steels the crack came at 7.9, 9.0 and 12.3 mm, where the model has strains of 0.22, 0.25 and 0.29. The guard is judged with 0.24, and with 0.22 to 0.29 in the random sets.

**Not in the model:** three hits on the same place, hits at a slant, edges and bolts, rust, a car that lands after a jump, and the springs, which are assumed.

## Other sources of energy

For 53 kWh used. The storing part only, without pumps, casings or converters.

| Source | Why not |
|---|---|
| Fast capacitor-battery hybrid ([data sheet](https://www.skeletontech.com/hubfs/02-DS-SuperBattery-D60-view.pdf?hsLang=en)) | 815 kg and 390 litres |
| Supercapacitors, about 8 Wh/kg | about 6,600 kg |
| Carbon flywheel | the energy of 46 kg of TNT if it bursts beside the people |
| Superconducting coil | needs 69 T in 100 litres |
| Air at 300 bar | 1,115 litres |
| Hydrogen | 2.9 kg in a tank of about 51 kg, but it still needs a battery for the power, and that one alone has 153 kg of electrodes |
| A superheavy element | see below |

**Superheavy elements.** The [experiment](https://www.osti.gov/servlets/purl/936490) that made element 118 fired 4.1 × 10¹⁹ calcium nuclei and saw three atoms, with a half-life of 0.89 ms. With about 250 MeV for each nucleus (from memory, not in that summary), the beam spent 5.5 × 10⁸ J per atom. An atom can give back about 4 × 10⁻¹¹ J. The beam alone costs 10¹⁹ times more than it returns, and one charge of the car would need 4 × 10¹⁸ atoms.

## Heat

The person also asked to waste as little as possible. While cruising at 110 km/h, 0.3% of the energy is lost inside the battery. In a full burst of ten seconds it is about 18%, 2.1 MJ, and the cells warm by about 11 °C. Charging from 10% to 80% in 20 minutes makes about 4 kW of heat and leaves the top of the cells some 20 °C hotter than their base.

## Atoms

A machine-learned model of the forces between atoms, [CHGNet](https://github.com/CederGroupHub/chgnet), was used to look for a better cathode: 70 materials in three families of crystals, 210 relaxations and 6,575 steps of energy and forces. These are not thousands of separate experiments, and it is not a quantum calculation.

- On eight known materials the voltage is wrong by 0.29 V on average and by 0.57 V at worst. That is enough to discard materials but not to choose between similar ones.
- **Nothing better was found.** The crystals that store most let go of their oxygen most easily when charged, and that oxygen feeds the fire. Taking one oxygen out costs 0.36 eV in the nickel layers and 3.46 eV in iron phosphate, which stores 2.5 times less per litre.
- So the design keeps a nickel cathode that exists and puts the safety in the walls.

## Checks

- **Mass.** Three round cells that were measured come out 3% to 6% lighter than the real ones. The silicon coating was fitted to four real cells, so agreeing with them within 2% proves little.
- **Power.** A porous-electrode model (PyBaMM) with [measured data](https://iopscience.iop.org/article/10.1149/1945-7111/aea1c1/pdf) of one cell, with its reactions made twice as slow to match the resistance of a data sheet. For silicon cells it is more pessimistic than what the maker declares.
- **Fire.** Three published experiments. The model never called safe a case that burned. With wet mats and a cold plate it gives 108 °C where [the test](https://www.mdpi.com/2076-3417/15/3/1274) measured 90 to 100. It is too strict with dry mats: it rejects two thicknesses that held.
- **A second program**, written apart, for the drained battery with usual data: 77 °C at the neighbours, against 93 in the first one. With two cells burning side by side, 116 °C.

## What is not solved

- **Crush, beyond the limit.** See [the crash](#the-crash): above roughly 330 kN on a pole the floors may tear, and several cells may burn at once.
- **Gas.** One cell gives about 74 litres, of which some 19 may be carbon monoxide. A sealed way out under the tail is needed and is not drawn. Flames that pierce a wall, and hot gas that heats other cells in the duct, are not in the model.
- **Water beside 800 V.** A leak could cause a short circuit. The seals, corrosion and the car lying on its roof are not calculated. The limit for water boiling in such thin gaps is a formula for other shapes, varied between a quarter and all of its value.
- **Silicon cells** of this kind are sold, but the maker gives 200 to 900 cycles depending on the model ([catalog](https://amprius.com/documents/Amprius_Product_Catalog.pdf)), and they swell. Nobody sells this winding in a hexagon: it would have to be developed.
- **Rules.** A calculation is not an approval. The regulation of the UN on batteries and the Chinese one, which asks for [no fire for two hours](https://www.batterydesign.net/gb-38031-2025-no-fire-no-explosion/), demand real tests.
- The voltage falls from 966 V when full to 644 V at the end of a burst. The inverter has to accept it.
- The same AI model wrote the design, the programs and the checks. Nobody outside has reviewed them.

## To repeat it

It needs numpy, scipy, numba and, for the electrodes, pybamm. `python -m benchmarks.carbattery.final` checks the chosen battery. `HARD=1 python -m benchmarks.carbattery.search hex_leaf silicon 1 14` repeats one search of 14 seconds. `cell`, `fire`, `lattice`, `crush` and `sources` print their own checks. `python -m benchmarks.carbattery.crash_draws limit +y .01 .02 .03` pushes a pole into the end of the pack, `multi` burns several cells `below` hits it from below (`final`, `ride .015`, `draws 150 1`) and `crash_check` needs CalculiX (`ccx`). `surf` makes the table of power and `atoms.py` the screen of materials, which also needs chgnet.
