# A compact and safe battery for the two-seat car: protocol

The goals were fixed on 2026-12-29, before the calculation, and told to the person who asked. They had asked for a more compact source of energy, outside the usual, with millions of tries, and feared that any crash would make the battery explode. This file was written into the repository afterwards.

Success needs all of these, in calculation:

1. **Energy and power.** About 59 kWh, and the 1,200 hp during ten seconds even with 30% of charge. The thread of the car set 960 kW at the terminals.
2. **Mass.** At most 290 kg, against 388 kg in the first two bodies.
3. **Volume.** At least 25% less than the best ordinary battery, optimized with the same care and the same materials.
4. **Fire.** If one cell burns, the next one does not, not even with pessimistic data. This goal comes before the others.

Before trusting the model: published fire tests and published cells. After the design is frozen: random combinations of the doubtful data.

**Changed on the way.** The first search used usual data for the fire. Its winner stayed below 130 °C in only 54% of the doubtful cases, so the search was repeated with harder data: 25% more heat left in the pack, a warmer start and insulation 1.6 times worse. The goals did not change.
