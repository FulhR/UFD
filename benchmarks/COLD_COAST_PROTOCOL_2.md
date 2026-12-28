# Protocol, second round: an advantage that does not depend on one datum

Written on 2026-12-28, before these designs were calculated. In the [first round](COLD_COAST.md) the ordinary design won with every datum pessimistic, and the advantage depended on how much heat a cooler lets in when it is off.

## Two ways to join the cooler

- **Parked.** The cold tip never leaves the vacuum. It rests against the shield, and moves a few millimetres to touch the coil. What leaks through the cooler lands on the shield, where it is cheap, and the tip never warms to room temperature.
- **Two fluids.** Nothing moves. The cooler sits above and is joined by two closed tubes, one with argon to the shield and one with neon to the coil. Each fluid carries heat only if the tip is colder, and only while it is liquid: argon from 84 K up, neon from 25 to 44 K. As the tip gets colder, the argon freezes and the neon starts. When it stops, both stop.

## Data that are new

| Quantity | Nominal | Pessimistic | Reason |
|---|---|---|---|
| Fluid joint | 3 W/K | 1 W/K | Film condensation and boiling formulas give 3.4 to 8.6 |
| Tubes | stainless steel, 5 and 6 mm wide, 0.1 mm wall, fixed to the shield | twice the heat | Flooding limit above the lift of the cooler |

Everything else stays as in the first protocol, with the bolted rival.

## Targets, at 5 T in a 20 mm hole

1. At most half of the power of the best ordinary design with all the pessimistic data at once.
2. The same in at least 90% of 300 random combinations of data, with every design optimized again in each. Ranges, uniform in the logarithm: tape 0.64 to 0.95, insulation 0.5 to 3, hole wall 2 to 15 W/m², fibre 2 to 8 W/m/K, lift 0.75 to 1.1, pressed joint 0.3 to 3 W/K, fluid joint 1 to 6 W/K, tubes 0.7 to 2, cooler that is off 0.5 to 4 mW/K, tape joints 2 to 50 nΩ. The kind of our design is chosen once, with the nominal data, and not in each combination.

If only one is met, the result is "in part". A joined cooler that lets in very little heat is included on purpose.
