# Rivals made of opposite parts, protocol fixed before the reserved cases ran

**Why.** On [levitation](LEVITATION.md) UFD missed the strongest simple rival. It never tried the same number in two kinds of part, as a magnet that points up and another that points down with the same radius. The [previous test](CONFLICTING_RULES.md) was too easy to separate two versions, so this one was checked first.

**Change in the engine.** A number can be shared by parts of different kinds, if it has the same name and the same bounds. A design is folded into a simple one along several chains of ties at once, and also by whole chains drawn at random, with equal copies of a part when there is room. When a tie breaks a rule, linear programs bring the design back before SLSQP goes on. With `terms`, 35% of the effort of the duel is kept to fold the final design.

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

**Does the test separate them?** Cases 100 and 101 of each field are for trials, and the new version was corrected with them. There the old version is right in **7 of 12**: both cases of sound, mirror and oven, one of gradient, and none of crane and trap. The new one is right in 11, which only shows that it was adjusted to them. In mirror and oven a simple rival does as well as the best design, so they only show whether a version announces false advantages. For this reason they get fewer reserved cases than the other fields.

**Reserved cases:** 0 to 4 of gradient, crane, sound and trap, and 0 and 1 of mirror and oven. 24 in total. Neither version has run on them.

**Goal:** at least 21 of 24 correct, and at least 6 more than the old version.

**Also measured, without a goal:** the 18 cases of the [previous test](CONFLICTING_RULES.md) and the reserved problems of the [first one](AUTONOMY.md) again with the new version, to see whether anything got worse. All of them are already seen.

**Limits known now.** One Claude model writes the engine, the problems and the referee. The fields were chosen because they have opposite parts, where the change should help most, so the result does not describe problems without them. If the referee and both versions miss the same rival, nobody notices.

## Second round, fixed after the first and before its cases ran

The first round gave 19 of 24. Then the engine was corrected on those 24 cases, which no longer prove anything:

- **Symmetric families.** With `terms`, a quarter of the effort of the duel tries every rival made of one or two groups of equal parts, each alone or facing a mirrored or opposite group.
- **Whole designs from nothing.** With `terms`, half of each search from nothing draws complete designs, instead of adding parts one by one. Once the engine was joined with the [change for coils](CANCELLATION.md), these searches were too weak and four cases without an advantage ended as `undecided`.

**Referee.** It gains a search of its own among random symmetric families, a third more time, and it now stores its rivals.

**Reserved cases:** 5 to 9 of gradient, crane, sound and trap, and 2 and 3 of mirror and oven. 24 in total. No version and no referee has run on them.

**Compared:** cf575a7, as before, and the new version. Same budget, seeds, rule for a correct case and **goal: at least 21 of 24, and at least 6 more than the old version**. There will be no third round with these fields.
