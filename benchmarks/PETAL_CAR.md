# A two-seat car around the 1,200 hp motor

**Question.** Starting from the wanted result and not from an existing car, which architecture moves two people with the least energy without giving up 1,200 hp (895 kW)?

**Answer.** Three slender hulls side by side: people in the middle, one behind the other, and wheels and battery at the sides. In the nominal calculation it uses 7.1 kWh per 100 km at 110 km/h, weighs 1,064 kg with two people, and reaches 100 km/h in 2.45 s. **Three of the four goals are met with nominal data and the fourth only in part:** all 1,200 hp reach the ground from 197 km/h with two people, but from 205 with only the driver, against the 200 asked. **Two are not firm:** with 400 random and mostly pessimistic combinations of the data, mass and acceleration always hold, the energy goal holds in 46%, and the full power goal in 16%. Everything is calculated. Nothing has been built or driven.

**Later:** the front wheels of this body can hardly turn, and the feet of its driver overlap the front motors by an error found afterwards. A [second body](PETAL_CAR_2.md) corrects both and uses more energy.

[Protocol](PETAL_CAR_PROTOCOL.md) · [Programs and results](petalcar) · [The motor](ELECTRIC_MOTOR.md)

## The architecture

At 110 km/h the air takes more than half of the energy, so the shape was drawn around the people and not around the machine.

- **Two seats, one behind the other.** The cabin is only 0.74 m wide and 1.11 m high.
- **Everything else goes in two slender hulls at the sides.** Each one covers a front wheel, half of the battery and a rear wheel. The battery is between a person and a side impact, with foam outside it.
- **Two bridges join the three hulls.** They hide the arms of the suspension and the drive shafts. The last part of each bridge turns up 45 degrees: this presses the car down when the power is wanted, and brakes it.
- **Behind: the 1,200 hp pair of petal motors**, one for each wheel, with clutches that let them stop while the car cruises.
- **In front: a smaller pair of the same kind**, 115 Nm each. It moves the car while cruising and adds grip at the start. The battery limits the total to 895 kW.
- Length 5.07 m, width 1.79 m, height 1.11 m.

## Results

| Goal | Nominal | With 400 uncertain cases (5% to 95%) |
|---|---|---|
| At most 8 kWh/100 km at 110 km/h, two people | met, 7.11 | 6.9 to 9.3; holds in 46% |
| At most 1,200 kg with two people and battery | met, 1,064 | 1,081 to 1,144; always holds |
| 0 to 100 km/h in at most 3.0 s | met, 2.45 | 2.3 to 2.9; always holds |
| All the power on the ground at 200 km/h | in part: from 197 with two people, from 205 with the driver | from 194 to 239; holds in 16% |
| Two adults 1.90 m tall, with room to crush | met in the drawing; no crash was simulated | not varied |

| | Value |
|---|---|
| Mass empty, with driver, with two | 904, 984, 1,064 kg; the battery is 388 |
| 0 to 200 km/h, driver | 4.65 s with the flaps open |
| 0 to 100 km/h on a wet road (friction 0.7) | 4.3 s |
| Energy at 50, 90, 110 and 130 km/h | 4.5, 5.9, 7.1 and 8.6 kWh/100 km |
| WLTC cycle, driver, without the losses of charging | 6.4 kWh/100 km |
| Range at a constant 110 km/h, 90% of 59 kWh | about 750 km |
| Friction of the tyres on a dry road | 1.2, assumed; good summer tyres |

## The shape, tried in simulation

Air simulation with OpenFOAM v2412: half a car, moving road, turning wheels, about one million cells, 300 steps unless noted.

| Shape | Drag area, m² |
|---|---|
| **Three hulls, people in tandem, final** | **0.208** |
| The same with the flaps open, final | 0.395, pressing down with 0.81 m² in front and 0.74 behind |
| Three hulls with thinner bridges, where the arms did not fit | 0.192 (163 steps, not settled) |
| Three hulls, first tails | 0.198 |
| First version, with the wheels out in the air | 0.278 |
| One body around the same tandem cabin | about 0.30 (225 steps, not settled) |
| One body with the two seats side by side | 0.303, moving ±0.015 at the end |

Seats side by side cost about 46% more drag here. That body was refined less than the final one, so part of the difference may be polish.

The drag area used for the energy is 0.220 m²: the simulation plus 0.012 for cooling, mirrors and gaps, which are not simulated.

## Checks

- **Air.** A slender body: 7% below Hoerner's formula. Ahmed body without slant: 2% above the published drag. **Ahmed body with a slant of 35 degrees: 0.37 to 0.41 against about 0.26, a failure.** The simulation exaggerates the wake of a blunt slope. The final shape has no such slope, but the open flaps are one, so their figures are the least certain. The two published values of the Ahmed body were written from memory, and no source for them could be opened during this work.
- **Energy.** With the drag area that Volkswagen gives for Mission Efficiency and a guessed 1,500 kg, the same model gives 5.6 to 6.9 kWh per 100 km at 67.7 km/h, against 6.48 to 6.89 measured.
- **Strength, by hand formulas.** The lower arm bears 256 MPa against 830 of its titanium, and the bridges 20 MPa. The first arms, thin rods, would have failed.
- **Room.** A person 1.90 m tall has 36 mm over the head, with the back of the seat at 42 degrees. The feet and knees of the passenger beside the front seat are tight.
- **Drawing.** 125 parts. The parts drawn and the rest of the calculated mass add up to 904 kg. Small overlaps of 3 mm remain between the frame, the skin, the rear seat and the front flaps.
- **Moving model.** The scene repeats the calculated acceleration, but its contact with the road adds a loss of its own. A gain of 1.2 on the push and a higher friction make up for it. So the scene shows the calculation, it does not prove it.

## Against the best existing cars

| Car | What it gives | This design, calculated |
|---|---|---|
| [Volkswagen Mission Efficiency](https://insideevs.com/news/808168/volkswagen-mission-efficiency-concept-range-charging-test/), four seats | drag area 0.329 m²; 6.89 kWh/100 km measured at 67.7 km/h on average | 0.220 m² with two seats; 6.4 in the WLTC cycle |
| [Volkswagen XL1](https://www.volkswagen-newsroom.com/en/the-xl1-3163/the-xl1-the-car-3178), two seats | 795 kg, lighter, but it is a hybrid with a small battery | 904 kg |
| [Rimac Nevera](https://evkx.net/models/rimac/nevera/nevera/specifications/), two seats | 0 to 100 km/h in 1.81 s, faster; 2,300 kg; 21.8 kWh/100 km WLTP | 2.45 s; 904 kg; 6.4 |
| [Lucid Air Pure](https://electrek.co/2025/12/01/lucid-lcid-air-remains-most-efficient-ev-in-the-us/?extended-comments=1), five seats | about 12.4 kWh/100 km in the EPA test, with charging | 6.4 without charging |

Existing cars win in two things: the Nevera accelerates more, with 1,408 kW, and the XL1 is lighter. The gain here is having both low energy and 1,200 hp. All of this side is calculated and all of the other is real.

These figures come from different tests and cannot be compared to the last digit. The separate ideas are not new: Aptera also puts its wheels in slender pods, and patent US8746378 covers a high-efficiency vehicle of related layout (its text could not be read). Nothing here is claimed as new.

## What is not solved

- **Fire.** The battery sits at the sides, where a side impact arrives first. The crash has not been simulated.
- **Everything the motor leaves open**: a broken rotor of 63 kJ (a shield of aramid now stands between it and the passenger, but its strength is not calculated), voltage whenever the car rolls, and a short circuit that brakes one wheel. See [the motor](ELECTRIC_MOTOR.md).
- **Stability.** Side wind, yaw, lift over a crest and the behaviour on the limit are not calculated. If one flap fails or opens alone, the car would be pushed to one side.
- **Steering.** The covers close around the front wheels. They have to open for tight turns, and that mechanism is not drawn.
- **The road.** The skirts are 45 mm above it. A kerb or a ramp would hit them.
- **Heat.** The radiators are drawn, but the air through them is only the allowance of 0.012 m².
- Several masses are estimates, marked as such in `vehicle.py`.
- The same AI model wrote the design, the programs and the checks. Nobody outside has reviewed them.

- **Getting out.** The canopy is the only way out. If the car lies on its roof it may not open, and no emergency exit is drawn.

## To repeat it

`python -m benchmarks.petalcar.vehicle` and `python -m benchmarks.petalcar.checks` give the figures. `python -m benchmarks.petalcar.cars FOLDER triH` writes a case for OpenFOAM, and `--read` reads it back. The texts of the moving scene are in Spanish, because they are for the person who asked.
