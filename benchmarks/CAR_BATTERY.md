# A compact battery for the two-seat car, where one burning cell should not light the next

**Question.** The [two-seat car](PETAL_CAR_2.md) carries 388 kg of battery. Starting from what the car needs and not from an existing battery, which source of energy is more compact, and what happens to the people if a crash sets one cell on fire?

**Answer.** A honeycomb of 460 wound cells with water inside its walls: 59.8 kWh, 975 kW for ten seconds, 225 kg, 440 × 895 × 307 mm. In calculation, the neighbours of a burning cell stay at 122 °C or less in all of 2,000 random combinations of doubtful data. **The volume goal is not met:** in the same calculator it is 7% smaller than the best ordinary battery found, against the 25% asked. It is 15% lighter than that one. Nothing has been built, burned or crushed.

[Protocol](CAR_BATTERY_PROTOCOL.md) · [Programs and results](carbattery) · [The car](PETAL_CAR_2.md)

| Goal | Result |
|---|---|
| About 59 kWh, and 960 kW for 10 s from 30% of charge | met with new cells at 25 °C: 59.8 kWh, 975 kW. Aged cells give much less, very roughly 600 kW |
| At most 290 kg | met: 225 kg with casing, water and electronics, 42% less than before |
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

- **Crush.** The car thread asks for 100 kN on any face and 50 g. Neither was simulated. The usual formula for honeycombs, with aluminium of 150 MPa, says that the walls alone fold at about 9 kN from the side, so the windings or an outer frame would have to carry the rest. If a crash crushes several cells at once, this design does not promise that they do not burn.
- **Gas.** One cell gives about 74 litres, of which some 19 may be carbon monoxide. A sealed way out under the tail is needed and is not drawn. Flames that pierce a wall, and hot gas that heats other cells in the duct, are not in the model.
- **Water beside 800 V.** A leak could cause a short circuit. The seals, corrosion and the car lying on its roof are not calculated. The limit for water boiling in such thin gaps is a formula for other shapes, varied between a quarter and all of its value.
- **Silicon cells** of this kind are sold, but the maker gives 200 to 900 cycles depending on the model ([catalog](https://amprius.com/documents/Amprius_Product_Catalog.pdf)), and they swell. Nobody sells this winding in a hexagon: it would have to be developed.
- **Rules.** A calculation is not an approval. The regulation of the UN on batteries and the Chinese one, which asks for [no fire for two hours](https://www.batterydesign.net/gb-38031-2025-no-fire-no-explosion/), demand real tests.
- The voltage falls from 966 V when full to 644 V at the end of a burst. The inverter has to accept it.
- The same AI model wrote the design, the programs and the checks. Nobody outside has reviewed them.

## To repeat it

It needs numpy, scipy, numba and, for the electrodes, pybamm. `python -m benchmarks.carbattery.final` checks the chosen battery. `HARD=1 python -m benchmarks.carbattery.search hex_leaf silicon 1 14` repeats one search of 14 seconds. `cell`, `fire`, `lattice` and `sources` print their own checks. `surf` makes the table of power and `atoms.py` the screen of materials, which also needs chgnet.
