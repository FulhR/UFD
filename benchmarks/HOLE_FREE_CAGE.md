# A magnetic cage without a hole

Atoms escape from a magnetic trap where its field is zero, because there they can flip their spin. The [earlier cage](FREEFORM.md) had that hole. This one does not: its field is never below 0.1 T, or 0.5 T in one case.

The [protocol](HOLE_FREE_CAGE_PROTOCOL.md) was fixed before the final runs. The success criterion is **met**, also against rivals that were made stronger afterwards.

## Result

Depth of the cage, in units of the peak field at the conductors. Every value in this table was measured on a fine mesh, or is the higher one of two meshes for a rival.

| Case | Conductor | Lowest field | Free form | Best rival, same openings | Gain | Best rival, no openings | Gain |
|---|---|---:|---:|---:|---:|---:|---:|
| A | 1.1 to 1.6 | 0.02 | 0.6847 | 0.4400 | 56 % | 0.5992 | **14.3 %** |
| B | 1.15 to 1.75 | 0.02 | 0.6209 | 0.4396 | 41 % | 0.5394 | **15.1 %** |
| C | 1.3 to 1.9 | 0.02 | 0.4836 | 0.3698 | 31 % | 0.4242 | **14.0 %** |
| D | 1.1 to 1.6 | 0.1 | 0.6382 | 0.4235 | 51 % | 0.5707 | **11.8 %** |

**Use the last column.** The large gains come mostly from orientation. The protocol leaves both ends of the $z$ axis open, and a classical trap needs its end coils there. The free form lies on its side and avoids the problem. A classical trap could do the same,
so the last rival has no openings to respect, while the free form keeps them. If neither has openings, the free form gains 20.3, 20.7, 19.0 and 16.9 %.

With a peak field of 5 T and a wall radius of 5 cm, case A is 3.4 T deep. That holds ground-state antihydrogen up to about 2.3 K. The earlier cage, with a hole, reaches 0.777 to 0.798 in the same space.

![Windings of the free form, and the field inside it and inside a rival](holefree/cage.png)

The upper maps are the free form and the lower ones the best trap with bars and the same openings, in case A. The windings follow the lines on the left.

## Why it looks like that

A field without zeros covers the sphere of directions zero times over the wall. A cage with a simple hole covers it once. So one cannot be deformed slowly into the other, and a search that starts at random usually falls into cages with a hole, which are deeper.
The search therefore starts with a high floor for the field and lowers it. It then keeps only one mirror plane, or a two-fold symmetry. The gain comes from the fine angular detail of the windings, as in this list for case A:

- two-fold with orders 0 and 2, which is an Ioffe trap with smoothly graded currents: 0.44;
- two-fold with orders up to 8: 0.65;
- one mirror plane, orders up to 6: 0.63, 0.64, 0.69 and 0.63 with four seeds. Only one in four found the best shape, so a better one may exist.

## Rivals

Every rival could choose all its dimensions and two extra pairs of ring coils. Its peak field counts only at its own conductors, while that of the free form counts in the whole shell.

| Depth, higher of two meshes | A | B | C | D |
|---|---:|---:|---:|---:|
| Baseball coil | 0.4053 | 0.4396 | 0.3698 | 0.3192 |
| Ioffe, 2 pairs of bars | 0.4183 | 0.3986 | 0.3467 | 0.4140 |
| Ioffe, 3 pairs | 0.3508 | 0.3195 | 0.2561 | 0.3540 |
| Ioffe, 4 pairs | 0.2951 | 0.2543 | 0.1589 | 0.2954 |
| Ioffe with graded currents (added later) | 0.4400 | 0.4214 | 0.3497 | 0.4235 |
| The same without openings, three layers (added later) | 0.5992 | 0.5394 | 0.4242 | 0.5707 |

Without openings, bars and baseball coils reach at most 0.4163, 0.4407, 0.3763 and 0.3934. That search was shorter and was stopped before all its seeds had run.

## Checks

| Criterion | Outcome |
|---|---|
| 1. Depth | **Met** in the four cases |
| 2. Direct integral of the currents, without spherical harmonics | **Met**: it differs by less than 0.003 % of the peak field |
| 3. div B = 0, curl B = J, no jumps, denser mesh | **Met**: curl within 0.22 % of the largest J. The mesh with ten times more points lowered the depths by 0.4 to 0.9 % |
| 4. Lowest field by descent, and degree | **Met**: at least 0.0199 and 0.0996, and degree 0 |

- **Errors in manufacture.** With every number of the design wrong by up to 1 %, in 50 trials, the depth stays above 0.671, 0.611, 0.475 and 0.626, and the field never reaches zero.
- **Separate wires.** Case A built from closed wires of 1000 A along those lines keeps a depth of 0.684, with a peak field at the wires of 0.99. Many of those wires [bend too tightly](HOLE_FREE_FORCES.md#building-plan-case-a) to be wound.

## Mistakes found on the way

- Fields with an order above zero were twice too strong in the first program. The second program exposed it before the final runs. Checking a different program against the published ALPHA design had not.
- The first rivals were measured badly. A thin coil between two sampled depths escaped the current limit in the search and lost most of its score on the final mesh, and overlapping coils were penalized. All rivals were run again with the rule corrected in their favor. This departs from the protocol.
- The protocol's openings favored the free form. The two last rivals were added for that reason, after seeing the results.

## Limits

- Calculated, not built. [Forces and real wire](HOLE_FREE_FORCES.md) were studied afterwards. Quenches, cooling, supports, joints and the entrance of the atoms are not modelled. The windings are thicker and more complex than those of a classical trap.
- Best shapes found, not proved optimal. The holes were searched numerically, which is not a proof that there is none.
- Not comparable with ALPHA, whose trap is long, has 1 T along its axis and must also hold charged particles.
- We found no published optimum of the depth for a given peak field, in a short search. [Performance bounds of magnetic traps](https://arxiv.org/abs/2208.13192) treats curvature for a given power.
  [Topological constraints](https://arxiv.org/abs/cond-mat/0604273) describes how zeros merge into traps without a hole. ALPHA's [design paper](https://physics.berkeley.edu/sites/default/files/bulk/MagneticTrapforHbar.pdf) compares numbers of bars.
- One author, a Claude model, wrote all the programs. No person has reviewed them.

## Reproduce

~~~sh
python -m benchmarks.holefree score             # all depths, about 5 minutes, needs NumPy and SciPy
python -m benchmarks.holefree_check             # second program, about 2 minutes per case
python -m benchmarks.holefree_wind A free 0      # separate wires, about 2 minutes, needs contourpy
python -m benchmarks.holefree_check alpha       # the published ALPHA design
python -m benchmarks.holefree search A 1 6 102 new.json
python -m benchmarks.holefree_rivals baseball A 300 4000    # needs cma
~~~

The stored numbers are in `holefree/designs.json`. The final searches ran with earlier drafts of these programs. The stored designs were measured with the versions here.
The search is sensitive to rounding: with the version here, seed 102 of case A ended at 0.636, the common result, and not at the stored 0.685. To find the best shape again, run several seeds.
