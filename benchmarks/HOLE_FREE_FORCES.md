# Would the cage without a hole survive real wire and forces?

The [protocol](HOLE_FREE_FORCES_PROTOCOL.md) was fixed before the runs. The success criterion is **met**: with the limits of a real superconductor and of the forces the [cage without a hole](HOLE_FREE_CAGE.md) stays 11.5 to 13.8 % deeper than its strongest rival. The designs were not changed. But this shape [cannot be wound](#building-plan-case-a), and without the wires that bend too tightly it loses. A [later cage](HOLE_FREE_WINDING.md) can.

## Result

Wall radius 5 cm, NbTi at 4.2 K, 80 % of the load line. Stresses are for a peak field of 5 T, the higher of two meshes.

| Case | Design | Scale allowed by the wire | Stress in the winding (limit 120 MPa) | Stress in the steel (limit 500 MPa) | Real depth | Gain |
|---|---|---:|---:|---:|---:|---:|
| A | Free form | 0.901 | 27.3 | 22.1 | 3.08 T | **13.6 %** |
| | Rival | 0.906 | 25.5 | 18.6 | 2.72 T | |
| B | Free form | 0.898 | 21.7 | 22.0 | 2.79 T | **13.8 %** |
| | Rival | 0.908 | 24.9 | 16.9 | 2.45 T | |
| C | Free form | 0.897 | 30.6 | 24.6 | 2.17 T | **13.8 %** |
| | Rival | 0.899 | 26.8 | 14.8 | 1.91 T | |
| D | Free form | 0.898 | 26.5 | 22.4 | 2.87 T | **11.5 %** |
| | Rival | 0.900 | 25.4 | 17.7 | 2.57 T | |

- **The wire decides, not the force.** Both designs must run about 10 % below 5 T. The stresses are between a quarter and a fifth of the limit.
- **Tension across the wires** reaches 32 MPa at 5 T. A [1976 study](https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nbsir76-837.pdf) gives a rough strength of 57 MPa for an epoxy winding in its weak direction. The margin is small, so it needs preload or a test piece.
- In case A the cage would hold ground-state antihydrogen up to about 2.1 K, with a field of at least 0.09 T inside.

## Checks

| Check | Outcome |
|---|---|
| Thick sphere under pressure, exact solution | Within 0.4 % |
| Net force | Below 0.02 % of the sum of the forces in the normal mesh, for every design |
| Finer mesh | Changes the largest stress in the winding by 3 to 7 %. The finer value is used |
| Winding of 40 or 95 GPa | Between 19 and 31 MPa |

## Building plan, case A

1. **Shape.** Two layers of winding on a sphere, from 55 to 67.5 mm and from 67.5 to 80 mm from the centre. Both ends of one axis stay open, 15° around it, for the entrance of particles.
2. **Sheets.** Five sheets per layer, 2.5 mm thick each. All sheets of a layer follow the same pattern, scaled to their radius.
3. **Wire.** Flat NbTi cable of about 2.5 by 0.7 mm with its insulation, 30 % of it superconductor, at 901 A. It must carry 540 A/mm² where the lines are closest.
4. **Paths.** 950 closed loops, 370 m in total. `holefree_wind A free 0 FILE.csv` writes every loop in millimetres, with a point every 2 mm. Neighbouring loops are joined in series as spirals, as in saddle coils. Those joints are not modelled.
5. **Support.** Vacuum impregnation with epoxy, and an outer steel shell of 10 mm bonded to the winding.
6. **Cooling.** Liquid helium at 4.2 K.

**This shape cannot be wound yet.** Built from all its wires the depth is 0.684, the same as the smooth design. But 366 of the 950 loops have a bend tighter than 5 mm, down to 1.6 mm, with a cable 0.7 mm thick. As a reference, the innermost turns of ALPHA's published octupole need a radius of
about 3.5 mm with a round cable of 1.156 mm, estimated from its number of wires and its radius.

| Case A | All loops | Without bends below 5 mm | Loops removed |
|---|---:|---:|---:|
| Free form | 0.684 | **0.320** | 366 of 950 |
| Rival | 0.599 | **0.436** | 504 of 1525 |

If those loops are only removed, the free form **loses its lead**. The 11.5 to 13.8 % above holds for the smooth current, not for a cage that can be wound. A [new search that respects the bends](HOLE_FREE_WINDING.md) solves this.

## Limits

- Calculated, not built. No cooling, thermal contraction, preload, slip, quench, joints or fatigue. A quench is a serious risk in a coil this compact.
- The winding is a uniform elastic solid. Real windings are stiffer along the wire than across it.
- Neither design was optimized for these limits, so a better one of each kind may exist.
- One author, a Claude model, wrote all the programs. No person has reviewed them.

## Reproduce

~~~sh
python -m benchmarks.holefree_forces A              # about 5 minutes per case, needs NumPy and SciPy
python -m benchmarks.holefree_forces sphere         # seconds
python -m benchmarks.holefree_wind A free 5          # about 2 minutes, needs contourpy. closed_smooth for the rival
~~~
