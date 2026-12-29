# A compact and safe battery for the two-seat car: protocol

The goals were fixed on 2026-12-29, before the calculation, and told to the person who asked. They had asked for a more compact source of energy, outside the usual, with millions of tries, and feared that any crash would make the battery explode. This file was written into the repository afterwards.

Success needs all of these, in calculation:

1. **Energy and power.** About 59 kWh, and the 1,200 hp during ten seconds even with 30% of charge. The thread of the car set 960 kW at the terminals.
2. **Mass.** At most 290 kg, against 388 kg in the first two bodies.
3. **Volume.** At least 25% less than the best ordinary battery, optimized with the same care and the same materials.
4. **Fire.** If one cell burns, the next one does not, not even with pessimistic data. This goal comes before the others.

Before trusting the model: published fire tests and published cells. After the design is frozen: random combinations of the doubtful data.

**Changed on the way.** The first search used usual data for the fire. Its winner stayed below 130 °C in only 54% of the doubtful cases, so the search was repeated with harder data: 25% more heat left in the pack, a warmer start and insulation 1.6 times worse. The goals did not change.

## The crash

Fixed on 2026-12-29 and told to the person before the pack was calculated, after the crash pulses of the car were known:

1. 50 g in any direction and 100 kN on each face, without damaging a cell.
2. A pole that pushes the box with 250 kN, without damaging a cell.
3. If several cells break anyway, the fire does not pass to the rest.
4. Below 290 kg and inside its bay.

The goals did not say what "damaged" means. The program counted the cells squeezed by more than 10%, 15% and 30% from the first run, and 15%, less than half of what published cells stand, was chosen as the line while the runs were being read.

**Changed on the way.** The box was made stronger after the first runs. A second program showed that the floors were too strong in the model, so the floors were corrected, made 2 mm thicker in all, and every load was run again. The earlier draws were thrown away.

## Hits from below

Studied after the crash, on 2026-12-29. The goal is taken from the Chinese rule: a ball of 30 mm with 150 J. The 10 mm of clearance came from the design of the car. **The other limits were not written down before the runs**, and the person was not told them first: the guard whole, the floor of the box off the cells, about 10 kg, and the case of 300 J as a margin. So this part has no goal fixed in advance, unlike the rest of the study.
