# Protocol: a strong steady field with little electricity

Written on 2026-12-28, before any design was calculated. The wish, from the owner of the project: "the best magnetic field with little energy". Size and use were not given, so they are chosen here.

## The result

A steady field in a hole 20 mm wide, open at both ends and at room temperature. The number is the **mean electric power at the wall while the field is held**, with the cooling, the electronics and the restarts. Reported apart: the energy to cool and charge it once, mass, tape and how fast the field can change.

A field that does not change needs no power, so the floor is zero. Everything spent is a leak.

## Targets, all calculated

1. At least 5 T with at most one tenth of the power of the best magnet published or on sale with a similar field and hole. Because the one found has a 70 mm hole and 6 T, the design is also calculated for that size and compared there.
2. At most half of the power of the best ordinary design, with the same model, the same leaks and the same search effort.

Both must survive the pessimistic case below. If only the nominal one passes, the target counts as met in part.

## Rivals

- Permanent magnets, which spend nothing. The highest field that they reach in this hole decides where the problem starts.
- A copper coil.
- The same superconducting coil, closed on itself and without leads, with a small Stirling cooler always joined to it: running all the time at part load, or going on and off. Its own temperature, tape, size and thermal store are optimized. Its cooler gets generous assumptions.
- The same with permanent leads.

## Data

| Quantity | Nominal | Pessimistic |
|---|---|---|
| Tape, 4 mm Fujikura FESC | six published values between 20 and 50 K, times 0.85 for the angle, used at 60% | 25% less |
| Insulation, room to cold | 1 W/m² with 30 layers, measured at the LHC, inversely with the layers up to 60 | 3 times more |
| Polished hole wall | 5 W/m² | 3 times more |
| Fibre supports | 4 W/m/K, 600 MPa, five times the weight on each side | 2 times more |
| Cooler | published lifts of CryoTel GT, GTLT and MT, 85% power supply | 25% less lift |
| Pressed joint to the cooler | 1 W/K | 0.3 W/K |
| Cooler that is off but joined | 2 mW/K, measured in another small cooler | 1 mW/K, in favour of the rival |
| Joints of the tape | 10 nΩ each | 50 nΩ |

## Checks before the search

Field against a second method, critical current against the six values, cooler against its published points, and insulation against seven NASA measurements.

## After the search

Second program for the field, pessimistic case, each datum alone, the red team, and a search for earlier publications of each idea. Nothing is called new without that search.
