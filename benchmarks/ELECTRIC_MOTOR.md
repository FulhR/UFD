# A compact 1,200 hp electric motor

**Question.** Starting from the wanted push and not from an existing motor, how light can a complete 895 kW motor be?

**Answer.** 11.5 kg in the nominal calculation, against about 15.2 kg for the best published motor scaled to the same power. The three goals fixed in advance are met with the nominal data. **The mass goal is not firm:** with 400 random and mostly pessimistic combinations of the data it is 11.5 to 13.4 kg, and only 30% stay under the 12.1 kg that was asked. All 400 stay under 15.2 kg. Everything is calculated. Nothing has been built or tested, and the rival is measured.

[Protocol](ELECTRIC_MOTOR_PROTOCOL.md) · [Programs and results](electricmotor)

## The design

The search began with random noise: any place could hold magnet, copper or nothing. It always arrived at one thin sheet of current between two shells of magnet, with no iron. A flat pair of rings was as good as anything it found from there.

An ordinary winding wastes that sheet, because its wires turn back outside the field. So the wire was drawn from nothing too. It became 96 curved petals in each of two mirrored layers.

- Two equal motors side by side, one for each rear wheel, with no differential. Software shares the torque.
- In each, two magnet rings of 128 blocks face a 5 mm sheet of petals. Gap 1.6 mm on each side. The magnets are thinner towards the inside.
- Wound carbon hoops hold the magnets at 18,650 rpm, 247 m/s at their outer edge.
- Oil runs between flat ribbons of fine strands. The sheet is held from outside, so the hole of 152 mm is free, and the reduction gear (8.2 to 1) sits there.

| | Value |
|---|---|
| Power, and torque of both rotors | 895 kW, 458 Nm |
| Torque at the wheels | 3,760 Nm |
| Mass of both motors | 11.53 kg, of which magnets 4.16, copper and resin 1.94 |
| Power by mass | 78 kW/kg calculated; rival 59 kW/kg measured |
| Efficiency | 94.8%: 41.6 kW in the copper, 6.8 in the air, 0.7 in the strands |
| Hot spot, 895 kW without stop | 157 °C with oil at 60 °C and 1 L/s; 143 to 227 °C with uncertain data |
| Hot spot, 480 kW without stop | 76 to 108 °C with uncertain data |
| Opposing field on the magnets | about 1,190 kA/m, against 1,350 that the chosen grade bears at 120 °C |
| Reduction gears, both sides, from the drawing | 6.7 kg |

| Goal | Nominal | With uncertain data |
|---|---|---|
| Mass at most 12.1 kg | met, 11.5 | 30% of the cases |
| Heat and speed, 480 kW continuous | met | met at 480 kW; at 895 kW without stop 80% stay under 200 °C |
| Car at most 1,200 kg | met, about 1,000 without and 1,080 with driver | rests on an assumed 550 kg for the rest of the car |

The three-dimensional drawing has 71 parts. A quick check found no overlap while it turns. Its motor parts add up to 10.0 kg, less than 11.5, because the bolts, seals, sensor and connections are not drawn, and those 1.2 kg were kept in the figure. Overall it is about 29 cm across the ring (32 cm with oil ports and terminals) and 22 cm long with both gears.

## Checks

- Field: 0.0317 T, and 0.0320 T with magpylib. Torque equals loss, and reciprocity holds, to all the digits printed.
- Published motor without iron: 0.64 T measured, 0.58 to 0.59 T calculated, so the model is on the low side.
- Real blocks in three dimensions give 0.992 of the winding constant of the model.
- Meshes of 1.0, 0.6 and 0.4 mm give the same mass, and the current density changes by 0.3%.
- With the same freedom, the best ordinary concentrated winding needs 12.25 kg, against 11.68 for the petals with the same data of an earlier round. The petals are worth about 5%. Most of the gain over the published motor comes from having no iron, the speed and the direct oil.

## In a car

A car of 1,080 kg with rear drive and road tyres reaches 100 km/h in 3.5 s, 200 in 7.3 s, and 283 km/h. **The tyres are the limit, not the motor.** Without wings they never take more than 712 kW. With a wing the car uses all the power. On slicks and with a wing: 2.9 s and 6.1 s.

The pack needs about 390 kg of high-power cells for 960 kW, about 59 kWh.

## What is not solved

- **The inverter.** The coil has almost no inductance. An ordinary inverter at 60 kHz would leave a ripple of about two thirds of the current. It needs more levels or a much higher frequency.
- **A broken rotor.** Each one stores about 63 kJ at full speed. The drawn covers are not designed to contain it.
- **It cannot be switched off.** The magnets always make voltage while the car rolls. A short circuit brakes one wheel. The terminals are drawn without covers.
- **The gears.** A hand estimate gives 1,440 MPa of contact and 640 MPa at the root of the tooth, without dynamic factors. That is close to the limit of good gear steel, and the life of the bearings is not calculated.
- The vibration of the rotor, the glue, and the heat of the magnets are only rough estimates.

## Is it new?

Not in its parts. Two independent rotors that share a housing are in US20220376592A1, a planetary gear inside an axial motor in US20230283145A1, and optimized windings without iron have been studied for years. The exact combination was not found in a short search, which proves nothing.

## Sources

[YASA 750 kW prototype](https://electrek.co/2025/12/02/yasa-record-setting-axial-flux-motor-in-wheel-powertrain-1000-bhp/) · [magnet grade](https://arnoldmagnetics.com/wp-content/uploads/2021/07/GB46EH.pdf) · [conductivity of stranded wire](https://nottingham-repository.worktribe.com/OutputFile/4266336) · [carbon sleeve at 1,400 MPa](https://publications.aston.ac.uk/id/eprint/28525/1/07088613.pdf) · [two rotors](https://patents.google.com/patent/US20220376592A1/en) · [gear inside](https://patents.google.com/patent/US20230283145A1/en)

## Run it

```
python -m benchmarks.electricmotor.design
python -m benchmarks.electricmotor.uncertainty
python -m benchmarks.electricmotor.vehicle
python -m benchmarks.electricmotor.gears
python -m benchmarks.electricmotor.drawing FOLDER   # Partdown files of the 3D model
```

`blocks`, `demag`, `coil3d`, `rivals` and `check_field` also need magpylib. The programs, the drawing and this text were written by the same model, and no person has reviewed them.
