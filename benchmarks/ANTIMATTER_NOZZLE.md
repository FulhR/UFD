# A magnetic nozzle for an antimatter engine

When protons and antiprotons annihilate, charged pions fly out in all directions. A magnet can turn them backwards, and the engine moves forward. Does a free coil shape waste less thrust than the best classical nozzle with the same stored energy? The [protocol](ANTIMATTER_NOZZLE_PROTOCOL.md) was fixed before the final search. The criterion, 20 % less lost thrust in four cases, is **not met**: the free form is better in all four, but only one reaches 20 %.

![Free form and best rival in case C](nozzle/case-c.png)

## Result

| Case | Stored energy | Free form | Best rival | Lost thrust avoided | Extra thrust |
|---|---:|---:|---:|---:|---:|
| A | 80 MJ | 0.816 | 0.802 | 7 % | 1.7 % |
| B | 150 MJ | 0.872 | 0.851 | 14 % | 2.5 % |
| C | 360 MJ | 0.914 | 0.888 | **23 %** | 2.9 % |
| D | 150 MJ, shield at 1.5 m | 0.865 | 0.852 | 9 % | 1.5 % |

Efficiency is the share of the pions' momentum that pushes the engine. All designs have the same peak field, 12 T, and keep the conductors 1 m from the source, or 1.5 m in case D. The values are from the finest mesh. Between fine meshes they move by up to 0.008, so the gains are known to about one point.

- **The gain in thrust is small,** 1.5 to 2.9 %. The best classical nozzle is close to the free form.
- **The gain in the magnet is larger.** To push the same, the rival needs roughly 1.2 to 1.6 times the energy in cases A, B and D. In case C it does not get there with 2.2 times: the peak field stops it, not the energy.
- **Two things matter most in the shape:** a long narrow throat with a strong current, and a wide skirt with a weak current behind it. A cone in two parts already has both.
- **Heat.** From the source, the free form covers 0.66 to 0.73 of the sphere and its rival 0.61 to 0.70. Gamma rays heat what they hit, and in cases B, C and D the free form is worse. Three separate coils cover less than half in case B, with 0.82 of the thrust.

## The published nozzle

The [best published design](https://arxiv.org/abs/1205.2281) claims 85 %, up from 36 %. That calculation sets the field to zero outside the coil, and a real field cannot end like that.

| Nozzle 3.8 m long, 1.5 m of radius, 12.5 T | Efficiency |
|---|---:|
| Published, field cut at the ends | 0.85 |
| Our program with the same cut | 0.75, and 0.78 with the published beam of 10 MeV |
| Our program with the true field of the coil | **0.55** |
| Best classical nozzle with the true field, 360 MJ | 0.89 |

Our program finds the published place of the source, near 75 % of the length. We do not know why the values differ by 0.07. The paper used another pion spectrum, which it trusts to 10 %, and gives no tables to compare. We have not contacted the authors.

## Checks

| Check | Outcome |
|---|---|
| Second program: motion in three dimensions in the field of polygons | Within 0.013 with the same 200 pions, for the eight designs, and within 0.005 in seven |
| Other pions, finer tables and shorter steps | Within 0.003 |
| Source of 2 to 10 cm instead of a point | Changes at most 0.008. The order holds |
| Pions with 20 % less or more momentum | The free form stays ahead, by 1.2 to 3.0 %, without a new search |
| [Red team](../universal-form-discovery/references/RED_TEAM.md) | Verdict "overstated" in the four cases. It found a better rival in case C, now in the table. With a newer version, the gains left are 1.6, 2.5, 2.4 and 1.5 % (A to D): in A, B and D the coarse mesh flatters or has not settled, and in C the coarse mesh gives less than the finest one. In every case the lead remains with eight groups of particles that the search never used. The checks for gaps, rules and repeated searches had no data |

## What went wrong on the way

- The first search looked better than it was, 0.863 against 0.805. The rival family was too small. With a cone in two parts it rose to 0.850.
- The first program depended on the number of loops that replace the sheet, and the search fitted its own sample of pions. Both were corrected before the results above, and every search was repeated.

## Limits

- Calculated, not built. Only shapes with symmetry around the axis. Pions do not decay and do not touch each other, and there is no gas, plasma or neutral thrust.
- A stored energy of 80 to 360 MJ, forces, quench, cooling and gamma heating are not solved. The two thirds of the energy in gammas and neutrinos are lost.
- Antimatter is the real obstacle. No nozzle changes how hard it is to make.
- No shape is proved optimal. One author, a Claude model, wrote all the programs, and no person has reviewed them.

## Reproduce

~~~sh
python -m benchmarks.nozzle score       # needs NumPy, SciPy and g++
python -m benchmarks.nozzle second
python -m benchmarks.nozzle published
python -m benchmarks.nozzle search C free 0 100   # about 5 minutes. The stored designs took several searches and a finer polish
~~~
