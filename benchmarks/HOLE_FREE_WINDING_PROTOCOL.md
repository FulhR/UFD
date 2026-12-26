# A cage without a hole that can be wound: protocol, fixed before the final runs

**Question.** The [cage without a hole](HOLE_FREE_CAGE.md) loses its lead when the wires that bend too tightly are removed ([study](HOLE_FREE_FORCES.md)). Does a free form still win if the search respects the bends from the start, with the same rule for the rival?

**Rule.** The design is built from separate closed wires of 1000 A in 5 sheets per layer, 5 T and a wall of 5 cm. Every loop with a bend radius below 5 mm is removed. The depth is what remains: the lowest field at the wall minus the lowest field inside, over the larger of 5 T and the
peak field at the wires. It is measured on a cable 0.6 mm thick in the softened Biot-Savart law.

**Search.** The same for both kinds, with a penalty on the curvature of the level lines. For each kind and case 24 runs: 3 starting forms, a target radius of 5.5 or 7 mm, and four weights (0.03, 0.1, 0.3, 1). A quick version with fewer wires chooses the best three, and the full rule chooses among them.

- Free form, openings of 15°: the stored design, a new two-fold start and a new start with one mirror plane.
- Ioffe trap with graded currents: the stored design with openings of 2°, and new starts with 5° and 8°.
- The baseball coil and the traps with bars count with their depth without this rule, in their favor.

**Success.** The free form is deeper in the four cases, and its lowest field stays above 0.9 of the floor. The gain is reported whatever it is, also below 10 %. For the winner of case A and its rival, the wire margin and stresses are computed again as in the [earlier protocol](HOLE_FREE_FORCES_PROTOCOL.md).

**Known before writing this,** in case A, quick version: 0.589 for the free form and 0.488 for the rival, with 5 and 3 runs.

**Amendment, before the final measurement.** With the rule above, removing loops lowered the floor in case A to 0.013 and 0.009, so the criterion of the floor failed, for both kinds. Two changes, the same for both:

- The weights 0.03 to 1 suited the rival worse than the free form. Lighter weights (0.01, and 0.003 for the rival only) and a target radius of 9 mm were added, starting from the lightest designs found.
- After removing the loops, the wires are grouped in six bands of consecutive lines per layer. The current of each band may be lowered by up to 10 % to restore the floor and gain depth. The rival has three layers, so 18 bands, and the free form has 12. The best four designs of each kind and case are
  measured this way with the full number of wires, and the deepest one that keeps the floor is reported.

**Second amendment, after measuring cases A and B.** In case A no free form recovers the floor by lowering currents: it stays at 0.012 to 0.018. A third stage is added for both kinds and all cases. It searches again from the best design of every starting form with a higher floor, 1.3 or 2 times the required one (1.05 or 1.15 in case D),
so that it survives the removal of loops. In case A the two-fold start of the free form, which had failed, is replaced by the two-fold design of the first study. The final result is the deepest design of any stage that keeps 0.9 of the floor.
