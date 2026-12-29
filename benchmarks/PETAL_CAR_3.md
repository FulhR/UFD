# A third body for the two-seat car: two people side by side, drawn around the crash rules

**Question.** The person who asked for the car wanted the two people side by side, a body that does not look like the first two, and a car that follows the safety rules of any vehicle of today. They feared that a weak side impact would destroy it and set the battery on fire. What does such a car give, and what does it cost?

**Answer.** One wide hull with the battery in the middle, behind the seats, as far from the sides as the car allows. With the new battery it weighs 1,057 kg with two people, reaches 100 km/h in 2.48 s and turns like an ordinary car. In simple calculations, the crushing of a pole from the side at 32 km/h stops before the people and the battery. **Two goals are not met.** It uses 14.4 kWh per 100 km at 110 km/h against the 11 asked, and the full power reaches the ground from 244 km/h, not from 200. Everything is calculated. Nothing has been built, driven or crashed, and **nobody has approved this car under any rule**.

[Protocol](PETAL_CAR_3_PROTOCOL.md) · [Rule by rule](PETAL_CAR_3_RULES.md) · [Programs and results](petalcar3) · [Second body](PETAL_CAR_2.md) · [The motor](ELECTRIC_MOTOR.md)

## The goals

Two batteries are compared. The *new* one holds 59.8 kWh. [Its study](CAR_BATTERY.md) gave 225 kg, and a frame for crashes, calculated afterwards, takes it to 241. It is only calculated. The one *of today* is the 388 kg pack that the first two bodies used.

| Goal, fixed before the calculation | New battery | Battery of today | 400 uncertain cases, 5% to 95% (new / today) |
|---|---|---|---|
| Two adults of 1.90 m, side by side | met, 8 cm between them | the same | not varied |
| Circle of at most 11.5 m at the outer front tyre | met, 11.46 m; 12.0 m between walls | the same | not varied |
| All 1,200 hp on the ground at 200 km/h, with only the driver | **not met**, from 244 km/h | **not met**, from 233 km/h | 227 to 245, holds in 0% / 218 to 235, holds in 0% |
| At most 1,200 kg with two people | met, 1,057 | **not met**, 1,204 | 1079 to 1155, holds in 100% / 1225 to 1295, holds in 0% |
| 0 to 100 km/h in at most 3.0 s | met, 2.48 | met, 2.48 | 2.33 to 2.96, holds in 99% / 2.41 to 2.97, holds in 99% |
| At most 11 kWh/100 km at 110 km/h, two people | **not met**, 14.4 | **not met**, 14.8 | 14.1 to 18.7, holds in 0% / 14.5 to 19.1, holds in 0% |
| Side pole at 32 km/h stops before the people and the battery | met, 18 cm of the 23 that the core can give | met, 21 cm | not varied |

| | Second body | Third, new battery | Third, battery of today |
|---|---|---|---|
| Seats | one behind the other | side by side | side by side |
| Mass with two people | 1,102 kg | 1,057 kg | 1,204 kg |
| 0 to 100 and 0 to 200 km/h, driver | 2.43 and 4.57 s | 2.48 and 4.95 s | 2.48 and 5.15 s |
| Energy at 110 km/h, two people | 9.1 kWh/100 km | 14.4 | 14.8 |
| WLTC cycle, driver, without charging losses | 7.5 | 10.4 | 11.0 |
| Range at a constant 110 km/h, 90% of 59 kWh | about 580 km | about 370 km | about 360 km |
| Simulated drag area, cruising | 0.319 m² | 0.66 m² | the same |

## Crashes

Lumped masses and crush forces, not a crash simulation. The car weighs 1,057 kg, with the new battery and two people.

| Impact | Crushed | Peak of the cell | Peak of the person, 3 ms |
|---|---|---|---|
| Front, flat wall, 50 km/h (UN R137) | 46 cm | 24 g | 31 g |
| Front, flat wall, 56 km/h (FMVSS 208) | 56 cm | 24 g | 31 g |
| Front, flat wall, 64 km/h (beyond the rules) | 68 cm | 47 g | 31 g |
| Front, one side only, 40% of the width against a block that yields, 56 km/h (UN R94) | 57 cm | 15 g | 31 g |
| The same at 64 km/h (beyond the rules) | 72 cm | 36 g | 31 g |
| Side, pole 254 mm, 32 km/h, at the centre of mass (UN R135, FMVSS 214) | 18 cm | 24 g | 26 g |
| Side, pole, 40 km/h (beyond the rules) | 26 cm | 49 g | not calculated |
| Side, barrier 1368 kg, 53 km/h (FMVSS 214) | 1 cm | 28 g | 26 g |
| Side, barrier 950 kg, 50 km/h (UN R95) | 1 cm | 23 g | 26 g |
| Rear, barrier 1368 kg, 80 km/h (FMVSS 305a) | 52 cm | 28 g | not calculated |
| Rear, rigid 1100 kg, 50 km/h (UN R153) | 22 cm | 27 g | not calculated |
| Rear, rigid 1368 kg, 80 km/h (harder than the rules) | 56 cm | 34 g | not calculated |

- In front there are 80 cm between the beam and the motors, and the tubes can use 60 of them. At 64 km/h they run out, and the force jumps. The rules ask for 50 and 56.
- On the sides, the core has 31 cm between the skin and the wall of the cell, and can use 23. At 40 km/h against a pole it runs out. The rules ask for 32.
- The crush stress of the core (3.2 MPa at 110 kg/m³) is an assumption, not a figure from a datasheet. The core would absorb 21 kJ/kg. Good [composite tubes](https://www.ornl.gov/publication/strain-rate-effects-energy-absorption-rapidly-manufactured-composite-tubes) reach 55 or more.
- With 3 times the empty weight on one side of the roof, the worst steel tube works at 316 MPa of 1,100 and gives 3 mm. The joints and buckling are not calculated.
- The 40% offset case rests on an assumption: that one side of the front gives 62% of the whole force. No head, neck, chest or leg injury is calculated in any case.
- With the battery of today, 147 kg heavier, the same tubes would go beyond their usable length at 56 km/h against the wall: 63 cm of 60.

## If the battery burns

No battery is free of this risk. The drawing gives it four barriers: distance from every side, a rigid cell, a double wall of steel and insulation towards the people, and two pipes that lead the gas under the tail.

- With gas at 900 °C against the wall without a pause, the side of the people takes 11 minutes to reach 60 °C, in a one-dimensional calculation. The [new UN text](https://globalautoregs.com/documents/37068) asks for 5 minutes after the warning.
- One of the 460 cells gives about 75 litres of gas, by [that study](CAR_BATTERY.md). It would leave at 10 m/s, but twenty cells at once, which only an impact beyond the rules should cause, would need 197 m/s and press the box from inside with about 0.15 bar. Nobody has checked that the lid holds that. The gas is poisonous and can burn. The ends of the pipes are under the car, where rescuers also work.
- Cells of a more stable kind cost weight for the same 59 kWh and power. Tubular cells of today at their [printed current](https://www.fsaeonline.com/content/Molicel-TDS--INR-21700-P50B-80122.pdf): 469 kg. [Iron phosphate power cells](https://lithiumwerks.com/wp-content/uploads/2022/08/26650-Power-Cell-080322.pdf): 706 kg. BYD's short blade, with [press figures](https://carnewschina.com/2026/03/10/byd-blade-2-0-breakdown-short-blade-8c-flash-vs-long-blade-210-wh-kg/) of 160 Wh/kg and 16C: 583 kg. All with a pack 1.35 times heavier than its cells. The 388 kg of the first two bodies asked more current from the cells than that datasheet prints.

## Where the energy goes

At a constant 110 km/h with two people and the new battery, the car takes 15,810 W.

| Part | W | Share |
|---|---|---|
| Air | 11,502 | 72.8% |
| Tyres | 3,169 | 20.0% |
| Copper | 159 | 1.0% |
| Wind of the rotors | 170 | 1.1% |
| Strands | 45 | 0.3% |
| Gears | 236 | 1.5% |
| Inverter | 215 | 1.4% |
| Lights computers cabin | 250 | 1.6% |
| Battery | 63 | 0.4% |

- From the battery to the wheels, 94% arrives, without counting lights, computers and cabin. The heat of the whole drive is 888 W, and the cooling liquid is only about 4 °C warmer than the air. Ten seconds of full power add about 10 °C.
- **Braking** gives back energy worth 18% of the use in the WLTC cycle. That already pays, and it is counted.
- **Making electricity from the heat does not pay enough.** Between 70 and 25 °C nature allows at most 13%. A good small machine would give 52 W, and carrying it costs 25 W. The gain, 0.2%, does not justify a machine with moving parts.
- **Superconductors lose here.** They would save the 159 W of the copper. Keeping them cold takes about 1,196 W at 77 K and 7,097 W at 30 K. Most of it goes into the heat that enters through the cables. This is an estimate, not a design.
- More than 93% of the energy goes to the air and the tyres. An efficiency of 99.999999% for the car is not possible, because moving through air always costs energy.

## Air

OpenFOAM v2412, half a car, moving road and turning wheels, as for the other bodies. The mesh is coarse and no run is fully settled. Three runs had the flap of the wing at 20 degrees instead of flat, by a mistake in the command. The third shape shows what that costs: 0.12 m². They stay in the table, but they cannot be compared with the rest. The last shape ties with the chosen one within the noise of the runs, and lifts the front axle more. After its run, the chosen shape got 32 mm more room for the front wheels when they drop, and a splitter 3 cm shorter at its tips. Cruising was not simulated again with these two changes.

| Shape, cruising | Drag area, m² | Steps | Pressed down in front, m² | Behind, m² |
|---|---|---|---|---|
| First try | 0.81 | 107 | -0.51 | +0.72 |
| Lower floor, softer nose | 0.82 | 126 | -0.10 | +0.59 |
| **Longer nose, thinner parts: chosen** | 0.66 | 169 | -0.09 | +0.45 |
| Sharper nose, wing that sinks 25 cm while cruising | 0.70 | 193 | -0.04 | +0.44 |
| Narrow tail, splitter further back, wing flap left at 20 degrees by mistake | 0.89 | 121 | -0.34 | +1.15 |
| Wider tail, splitter further back, the same mistake | 0.88 | 137 | -0.35 | +1.10 |
| Third shape again, the same mistake | 0.77 | 215 | -0.21 | +1.09 |
| Wider tail and splitter further back, flap flat | 0.64 | 185 | -0.15 | +0.40 |
| The chosen shape, wing at 12 degrees, shutters open | 1.23 | 189 | -0.42 | +1.92 |

The wing stands behind the rear axle, so when it presses it also lifts the nose, by 0.42 m². That is why the full power arrives later than in the second body. The front needs its own way to press down, and this shape does not have one.

The energy uses 0.017 m² more, as an allowance for the flow through the car and small gaps. A wide car with open wheels pushes about twice the air of the second body. That is the price of sitting side by side in this shape. The likely places are the blunt nose, the wake of the front wheels and the wide tail.

## Checks

- **Tyres.** Between both locks and at three heights, the front tyres share no volume with the body. The least gap is 12 mm.
- **People.** The two bodies of 1.90 m stay inside the skin. The least gap to the steel tubes is only 28 mm, at the head.
- **Battery.** 50 cm of car on each side of its box.
- **Drawing.** 136 parts and 897 kg, like the table of masses. Turning the wheels showed that the brake disc met the front arms at full lock. The arms were reshaped and the caliper moved to the top. The joints of the front shafts are drawn stiff, so they still touch the uprights at full lock, and the doors rub the body by 7 mm when they open. Two overlaps of 3 mm remain, at the joints between the steering and the uprights.
- **Moving model.** Five scenes. The push of the air on the wing is not simulated there.

## What is not solved

Worst first.

- **Fire after a crash.** Only simple models say that nothing reaches the battery. Beyond the rules, its box absorbs little before it tears. Its six mounts are not drawn. At 50 g they must hold about 118 kN.
- **The head and the roof tube.** With so little room, the head of a tall person could hit steel in a side impact or a rollover. The tube is the rail beside the head. It needs padding, an air bag for the head and probably a wider cabin.
- **A broken rotor.** The motors turn at about 18,600 rpm. The shield of the rear one is drawn but not calculated.
- **One half of the wing failing** would push the car to one side at speed.
- **Voltage.** The new battery falls to 644 V at the end of a burst of full power. The inverter and the motor were designed without checking that.
- **Pedestrians.** The fenders stand close above the tyres, so a head could hit something hard. A low nose does not solve that by itself.
- **Rules not met as drawn:** the bumper heights of the United States, and the lamps, belts, bags and driver aids that nobody has designed. The [table](PETAL_CAR_3_RULES.md) lists them.
- **Balance at high speed.** The air presses the rear axle and lifts the front one. The faster the car goes, the less it steers. This has to change before anyone thinks of building it. Side wind is not calculated.
- The same AI model wrote the design, the programs and the checks. Nobody outside has reviewed them.

## To repeat it

`python -m benchmarks.petalcar3.vehicle`, `.crash`, `.energy` and `.clear` print the figures. `python -m benchmarks.petalcar3.skin FOLDER` writes the surfaces. `python -m benchmarks.petalcar3.sim FOLDER NAME ANGLE FLAP [open]` writes a case for OpenFOAM. The texts of the moving scenes are in Spanish, because they are for the person who asked.

