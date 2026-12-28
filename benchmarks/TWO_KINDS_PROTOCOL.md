# Rivals made of opposite parts, protocol fixed before the reserved cases ran

**Why.** On [levitation](LEVITATION.md) UFD missed the strongest simple rival. It never tried the same number in two kinds of part, as a magnet that points up and another that points down with the same radius. The [previous test](CONFLICTING_RULES.md) was too easy to separate two versions, so this one was checked first.

**Change in the engine.** A number can be shared by parts of different kinds, if it has the same name and the same bounds. A design is folded into a simple one along several chains of ties at once, and not only the cheapest one. When a tie breaks a rule, linear programs bring the design back before SLSQP goes on.

Levitation was used to develop the change, so it proves nothing about it.

## Test

Six new fields ([program](twokinds.py)). In each one there are two opposite kinds of part with the same numbers, and rules that conflict.

| Field | Parts | Score | Rules |
|---|---|---|---|
| gradient | coils with opposite currents | smallest slope of the field in a zone | even slope, stray field, power |
| crane | pushes and brakes | distance in a fixed time | load at rest at the end, sway, speed, energy |
| sound | bars in phase or opposed | pressure in a direction | quiet in the others, no overlap, power |
| mirror | layers of two glasses | light sent back over a band | two colours that pass, thickness |
| trap | rings with opposite charge | stiffness | even stiffness, pull at the centre and far away, charge |
| oven | pulses that heat or cool | temperature of the core | limits of the shell, end, energy |

- **Compared:** the version published before the change (cf575a7) and the new one. Same problems with `terms`, 2,000,000 evaluations at most and the same seeds.
- **Referee:** separate code that uses neither version: SLSQP from many random starts for each count of parts, and hundreds of random chains of ties, also between kinds. The best design and rival known count, from the referee or from either version.
- **Correct:** the conclusion agrees with the best known gain, threshold 1%, and the reported gain is within one percentage point or a tenth of it.

**Does the test separate them?** Cases 100 and 101 of each field are for trials. If the old version is right in more than 8 of these 12, the fields are changed before anything else runs. The new version may also be corrected with these cases.

**Goal,** in the 18 reserved cases 0, 1 and 2: at least 15 correct, and at least 4 more than the old version.

**Limits known now.** One Claude model writes the engine, the problems and the referee. The fields were chosen because they have opposite parts, where the change should help most, so the result does not describe problems without them.

