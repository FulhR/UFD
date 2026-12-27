# Rules that conflict, protocol fixed before the test problems exist

**Why.** Alone, UFD reached no correct conclusion in nine runs on [passive levitation](LEVITATION.md). The best designs lie where several rules are just met. A search that sees only a score with penalties stops there.

**Change in the engine.** A problem may give its `terms`: the values whose minimum is the score, and the rules as numbers that must not be negative. `ufd_rivals` and `ufd_investigate` then move along the edge of the rules with SciPy's SLSQP, from many starts. They also keep what they know of the rivals between rounds, settle each step when they simplify a design, and also simplify the best designs with fewer parts. When a rule changes the size of a gain and not its existence, the report says so and the conclusion is no longer left open for it. Problems without `terms` follow the same path as before, except that the audit may also improve the design when it removes a rule.

Levitation was used to develop this change, so it proves nothing about it.

## Test

Six fields, three cases with random numbers each. Their programs are written after the engine is committed, and the engine does not change after that. Mistakes in the problems may be corrected and are listed.

| Field | Parts | Score | Rules that conflict |
|---|---|---|---|
| shaft | segments | load | stress in every segment, deflection, mass |
| antenna | elements | gain | side lobes in every direction, width |
| doses | doses | lowest level | highest level, total, time between doses |
| coils | coils | field | evenness, stray field, power |
| wall | layers | insulation | temperature of each material, cost, weight |
| dampers | dampers | smallest margin over all frequencies | travel of each damper, mass |

- **Compared:** the same tool with and without `terms`, same score, 3,000,000 evaluations at most and same seeds. Each evaluation of the terms counts as one.
- **Referee:** separate code, SciPy with many starts for families with every number free and for families with equal numbers drawn at random. The best design and the best rival known count, from the referee or from either tool.
- **Correct:** as in [the first test](AUTONOMY_PROTOCOL.md): the conclusion agrees with the best known gain, threshold 1%, and the reported gain is within one percentage point or a tenth of it.

**Goal:** at least 15 of 18 correct with `terms`, and more than without them.

**Limits known now.** One Claude model writes the engine, the problems and the referee. Four of the fields appear in the earlier test with other rules. Levitation is a seen case.
