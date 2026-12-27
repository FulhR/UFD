# A cage without a hole that can be wound

The first [cage without a hole](HOLE_FREE_CAGE.md) lost to its rival when the wires that bend too tightly were [removed](HOLE_FREE_FORCES.md). Here the search limits the bends from the start, for both. The [protocol](HOLE_FREE_WINDING_PROTOCOL.md) was fixed before the final runs and amended twice. The criterion is **met**: with no bend below 5 mm, the free form is 15.5 to 18.4 % deeper than the best rival found under the same rule. A [second round](#second-round-richer-shapes), with more freedom for both, gives 15.9 to 21.8 %. The free form improves in every case, but in case A the rival improves more.

![Wires of the cage in case A, and their field](holefree/wound.png)

## Result

Everything is measured on separate closed wires of 1000 A, after removing every loop with a bend below 5 mm. Wall radius 5 cm, 5 T at the wires. The field never vanishes inside.

| Case | Free form | Rival, same rule | Gain | Rival as a smooth current, no bend limit | Gain over that |
|---|---:|---:|---:|---:|---:|
| A | 0.644 | 0.549 | **17.4 %** | 0.599 | 7.5 % |
| B | 0.584 | 0.505 | **15.5 %** | 0.539 | 8.2 % |
| C | 0.466 | 0.394 | **18.3 %** | 0.424 | 9.8 % |
| D | 0.604 | 0.510 | **18.4 %** | 0.571 | 5.8 % |

Depths are fractions of the peak field. Rival: Ioffe trap with graded currents and no openings, the strongest kind known to us. The baseball coil and the traps with bars reach at most 0.441, 0.418, 0.376 and 0.414 without any bend rule.

- **The last column is the safest reading.** It does not depend on how well we searched the rival under the bend rule: the cage made of real loops also beats the ideal rival that ignores the bends.
- **The bends cost the free form 4 to 6 % and the rival 6 to 11 %.** So the gain is larger than the 11.8 to 15.1 % of the smooth designs.
- **The free form needs a single current** in all its loops. The rival needed lower currents in some groups in cases A, B and D.

| Case A | Free form | Rival |
|---|---:|---:|
| Loops kept, removed | 510, 20 | 804, 31 |
| Cable | 318 m | 301 m |
| Tightest bend | 5.6 mm | 5.2 mm |
| Scale allowed by NbTi at 4.2 K, 80 % of the load line | 0.911 | 0.927 |
| Stress in the winding at 5 T (limit 120 MPa) | 24.3 | 22.7 |
| Stress in the steel at 5 T (limit 500 MPa) | 20.8 | 16.6 |
| Depth with that wire | **2.93 T** | 2.54 T |

With real wire the gain in case A is **15.4 %**. The wire margin and the stresses use the smooth current, before removing loops.

## How the shape was found

1. **Unknowns.** The current of each layer flows along the level lines of a function on the sphere: splines with 8 knots from pole to pole times 7 harmonics around the axis.
2. **Bend.** A level line with unit tangent T bends with curvature |Hess ψ(T, T)| / |∇ψ|. The search adds the mean of max(0, |Hess ψ(T, T)| − K |∇ψ|)², with K the largest curvature allowed. It is zero where there is no current, and its gradient is exact.
3. **Path.** Start from the first cage and raise the weight of the bends little by little.
4. **Room.** Ask for a lowest field 1.3 times the required one, because removing loops lowers it.
5. **Wires.** Cut the function into loops of 1000 A, remove those below 5 mm, and find the lowest field again by descent.

## Building plan, case A

1. **Former.** A sphere of 55 mm radius, open 15° around the axis z at both ends.
2. **Winding.** Two layers of five sheets, 2.5 mm each, from 55 to 80 mm. `holefree_wind A wound_free 5 PATHS.csv` writes the 510 loops in millimetres, with a point every 2 mm.
3. **Cable.** Flat NbTi, 2.5 mm thick outwards and at most 0.68 mm wide with its insulation, 30 % superconductor, at 911 A. It bends along the narrow side, 5.6 mm at the tightest. A solid wire would stretch 6 % at its edge there, so the cable must be made of thin strands.
4. **Grooves.** Machine or print each sheet with the grooves of its loops, and join neighbouring loops in series as spirals.
5. **Support and cooling.** Epoxy impregnation, a bonded steel shell of 10 mm and liquid helium at 4.2 K.

It would hold ground-state antihydrogen up to about 2.0 K, with at least 0.08 T everywhere inside.

## Second round: richer shapes

The free form gets three layers, more knots and more harmonics. The rival gets a fourth layer or 16 knots. The [rules](HOLE_FREE_WINDING_PROTOCOL.md#second-round-richer-shapes-fixed-before-its-final-measurement) were written while the search was already running, before its final measurement.

| Case | Free form | Rival | Gain | Gain over the rival as a smooth current, no bend limit |
|---|---:|---:|---:|---:|
| A | 0.667 | 0.576 | **15.9 %** | 11.3 % |
| B | 0.614 | 0.505 | **21.5 %** | 13.8 % |
| C | 0.480 | 0.398 | **20.5 %** | 13.1 % |
| D | 0.640 | 0.526 | **21.8 %** | 12.2 % |

- The last column compares with the smooth rival of the first study, which had three layers and 12 knots.
- The free form improves by 3 to 6 %, and its bends are softer in cases A, B and D: at least 7.3 mm. In case A it has 560 loops and 329 m of cable.
- In case B the extra freedom did not help the rival, so its design of the first round counts.
- **Real wire, case A:** 3.02 T against 2.67 T, so the gain is **13.3 %**. The NbTi allows 0.906 and 0.927 of 5 T, and the stresses in the winding are 27.9 and 23.0 MPa.
- **Wires out of place, case A:** with every loop moved at random by 0.2 mm in each direction, three times, the depth changes by at most 0.1 % for the free form and 0.2 % for the rival. The lowest field stays above 0.019.
- The building plan above is for the simpler design of the first round, with two layers. The paths of the new one come from `holefree_wind A rich_free 5 PATHS.csv`.

## What went wrong on the way

- With the first rule the lowest field fell below 0.9 of the required one in case A, for both kinds. That led to the two amendments, made after seeing results. They apply to both kinds.
- In all, 9 to 16 measurements per kind and case kept the lowest field, and the best of each is reported.
- The best rival of case D came only in the last stage and is 6 % better than before. A better rival under the bend rule may exist, which is why the last column of the first table matters.

## Limits

- Calculated, not built. No joints, current leads, quench, thermal contraction or preload. Errors in the position of the wires were tested only as small random shifts of whole loops.
- The limit of 5 mm is our choice for a cable 0.7 mm wide. The rival's cable is 1 mm wide, so the same limit is kinder to it. We found no published figure for it. ALPHA's octupole implies about 3.5 mm with a round cable of 1.156 mm, by our estimate.
- The bend is checked within each sheet. Across it, the cable follows a sphere of at least 55 mm. Its twist along the path is not checked.
- No shape is proved optimal. One author, a Claude model, wrote all the programs, and no person has reviewed them.

## Reproduce

~~~sh
python -m benchmarks.holefree_wind A wound_free 5 PATHS.csv    # a few minutes. wound_ioffe for the rival, rich_free and rich_ioffe for the second round
python -m benchmarks.holefree_wind draw PATHS.csv FILE.png
python -m benchmarks.holefree_wind A search FILE.json          # one short search from the first cage: 0.631. The stored design took more stages
python -m benchmarks.holefree_wind A misplaced 0.2
python -m benchmarks.holefree_forces A wound                   # wire and stresses
~~~
