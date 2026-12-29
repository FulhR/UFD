# A second body for the two-seat car: it turns, and its wing reacts

**Question.** The person who asked for the [first body](PETAL_CAR.md) found it ugly and doubted that it could turn. Which body looks aggressive, turns like an ordinary car and has a wing that moves by itself, without losing what the first one gave?

**Answer.** A car that turns in a circle of 11.3 m and whose wing and flaps move by themselves, at the cost of energy. Turning, full power, mass and acceleration meet their goals in the nominal calculation. **The energy goal is not met:** 9.1 kWh per 100 km at 110 km/h against the 8 asked, and 28% more than the 7.1 of the first body. No uncertain case saves it. Everything is calculated. Nothing has been built or driven. Whether it looks aggressive is for the person to say.

[Protocol](PETAL_CAR_2_PROTOCOL.md) · [Programs and results](petalcar2) · [First body](PETAL_CAR.md) · [The motor](ELECTRIC_MOTOR.md)

**Later:** a [third body](PETAL_CAR_3.md) puts the two people side by side and starts from the crash rules.

## Was the doubt right?

Yes. The covers of the first body closed around the front wheels, and its document already said that the mechanism to open them was not drawn. As drawn, it could follow only gentle bends. Drawing the second body also showed that the feet of the driver overlapped the front motors. The people now sit 130 mm further back.

## What changed

- **Front wheels that turn 40 degrees.** Each one has its own cover, which turns with it. The rest of the body stands clear of everything that the tyre reaches between both locks, going 55 mm up and 30 mm down. A stretch sleeve closes the gap to the bridge.
- **A rear wing in two halves** on tall end plates, 1.40 m wide and 0.46 m deep. Each half has its own motor. It lies flat while cruising, rises 16 degrees with power above 90 km/h, stands up to 58 degrees as a brake, and in a bend the outer half presses less than the inner one. Four flaps behind the bridges open with it.
- **Creased surfaces** in the place of smooth ones: a low nose, fenders with a ridge, a fin along the spine, blades along the sides, and claws of light. The three hulls, the motors, the battery and the seats are the same idea as before.
- The style of the Apollo cars was only a guide. No line, name or logo was copied.

## Results

| Goal | Nominal | With 400 uncertain cases (5% to 95%) |
|---|---|---|
| Circle of at most 11.5 m at the outer front tyre, no tyre touching the body | met, 11.3 m; 11.9 m between walls | not varied |
| Full power on the ground at 200 km/h, also with only the driver | met, from 188 with the driver and 185 with two | 183 to 219; holds in 64% |
| Wing flat while cruising | met | not varied |
| At most 8 kWh/100 km at 110 km/h, two people | **not met, 9.1** | 8.8 to 11.7; never holds |
| At most 1,200 kg with two people | met, 1,102 | 1,122 to 1,185; holds in all but one |
| 0 to 100 km/h in at most 3.0 s | met, 2.43 | 2.3 to 2.9; always holds |

| | First body | Second body |
|---|---|---|
| Circle at the outer front tyre | not possible as drawn | 11.3 m |
| Full power on the ground with the driver | from 205 km/h | from 188 km/h |
| Mass with two people | 1,064 kg | 1,102 kg |
| Energy at 110 km/h, two people | 7.1 kWh/100 km | 9.1 kWh/100 km |
| WLTC cycle, driver, without charging losses | 6.4 | 7.5 |
| Range at a constant 110 km/h, 90% of 59 kWh | about 750 km | about 580 km |
| 0 to 100 and 0 to 200 km/h, driver | 2.45 and 4.65 s | 2.43 and 4.57 s |
| Simulated drag area, cruising | 0.208 m² | 0.319 m² |

## Air

Simulated with OpenFOAM v2412 in the same way as the first body: half a car, moving road, turning wheels.

| Shape | Drag area, m² |
|---|---|
| First try: thick splitter, open wheel wells | 0.62 (173 steps, not settled) |
| Covers that turn with the wheels, thin splitter, slimmer tails | 0.36 (176 steps, not settled) |
| Pointed tails, no floor behind, softer noses | 0.32 (186 steps, not settled) |
| **Final, cruising** | **0.319**, with the front axle lifted by 0.10 m² and the rear one pressed by 0.13 |
| Wing raised to a steep 20 degrees, without rear flaps | 0.59, pressing down with 0.68 m² in front and 0.56 behind: the flow leaves the wing |
| A deeper wing at 11 degrees, without rear flaps | 0.56, pressing with 0.68 and 0.82 |
| **Final, with rear flaps too** | **0.73, pressing with 0.56 and 1.75** |

Five more shapes were tried with a coarser mesh, and one more wing angle was stopped early. All are in `results.json`. The energy uses 0.336 m², the simulation plus the allowance named below. The open front wheels, the creases and the fins are the likely reasons for the extra drag, but they were not separated one by one. The flap behind each bridge, kept from the first body, was needed: with the wing alone the full power arrived at 203 km/h with the driver.

## Checks

- **Tyres and covers.** With the body as drawn, the volume shared with the front tyres is zero every 10 degrees between both locks and at three heights. At full lock there are at least 10 mm around. The turning covers touch neither the body nor the cabin.
- **Steering.** The rack and tie rods keep both wheels within 1.7 degrees of rolling without slip. The circle in the moving model has the calculated radius.
- **Wing.** At 250 km/h, a half used as a brake receives about 1,040 N and 110 Nm on its hinge, by a hand formula for a flat plate.
- **Drawing.** 137 parts. Overlaps of up to 7 mm remain between the frame and the inverter, and smaller ones between trim, lights and sleeves.
- **Moving model.** Five scenes: accelerate, linked bends, a full circle between cones, the inside, and the canopy. The push of the wing is not simulated there. It moves by its law, but the grip in the scene is a fixed number.

## What is not solved

- **One half of the wing failing** at speed, in a bend or while braking, would push the car to one side. There is no spare motor and no fail-safe position in the drawing.
- **The turning covers and their sleeves**: snow, stones or a bent cover could jam the steering. Nothing measures that yet. The sleeve is drawn only with the wheels straight.
- **Low parts.** The sills are 45 mm above the road, the fenders 50 and the splitter 89. A kerb or a ramp would hit them.
- **Balance.** With everything open, about three quarters of the push falls on the rear axle. At high speed the front would slide first in a bend.
- **Lift.** With the wing flat, the air lifts the front axle slightly (0.10 m² of lift area). Side wind and yaw are not calculated.
- **The drag of the tie rods, the sleeves and the cooling** is an allowance of 0.017 m², not a simulation.
- Everything that the first body left open: a side impact on the battery, a broken rotor, the voltage of a rolling motor, and the only way out through the canopy.
- The air simulation failed one of its three checks on the first body. The same AI model wrote the design, the programs and the checks. Nobody outside has reviewed them.

## To repeat it

`python -m benchmarks.petalcar2.vehicle` gives the figures. `python -m benchmarks.petalcar2.skin FOLDER` writes the surfaces and `python -m benchmarks.petalcar2.clear FOLDER` checks the tyres and the circles. `python -m benchmarks.petalcar2.sim FOLDER NAME closed` writes a case for OpenFOAM. The texts of the moving scenes are in Spanish, because they are for the person who asked.
