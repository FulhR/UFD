# Problems that cancel errors, protocol fixed before the fields exist

**Why.** Coils failed in all rounds of [the test of whole investigations](AUTONOMY.md). A later check found that the referee of that test was weak too. For the first coil question it reached 6.19 digits of uniformity and UFD 5.31. SciPy with the signed error of each point reaches 8.75. So the errors reported there for coils were larger than published.

**Causes found.**

1. The score only tells the largest error, and the search gets lost in narrow curved valleys.
2. On the coarse mesh a free design passes exactly through the few points and fails between them.
3. No single change repeated a pair as a pair, so two pairs of coils were seldom reached.
4. The tool said "no advantage" although its searches from nothing did not even reach the best simple rival.

**Changes.** A problem can give the signed `errors` of a design. If a design fools the coarse mesh, the search moves to the next one. A group of parts that share numbers can be repeated with its own ties. In the fourth case the conclusion is now "undecided". Coils were used to develop all this, so they prove nothing about it.

## Test

Six new fields, written after the engine is committed. In each one a few parts must cancel an error over a range, and the score is the number of correct digits.

| Field | Parts | Error |
|---|---|---|
| decay | exponentials | against a power law in time |
| lamps | lamps over a table | uneven light |
| filter | delayed copies of a signal | against a flat pass band and a quiet stop band |
| delay | all-pass sections | uneven group delay |
| images | point charges | against the potential of a charged rod |
| springs | inclined springs | against a constant force |

- **Versions:** the published one (cf575a7) with the score; the same one with the errors written as `terms`, which is the same information; the new one with the score; and the new one with `errors`. At most 2,000,000 evaluations each, with the same seeds.
- **Referee:** separate code. SciPy (SLSQP on the largest error) from many random starts for each count of parts, and random families with equal, mirrored and repeated numbers. The best design and the best rival known count, from the referee or from any version.
- **Correct:** the conclusion agrees with the best known gain, threshold 1%, and the reported gain is within one percentage point or a tenth of it. `undecided` counts as wrong.
- **Trials:** cases 100 and 101 of each field may be used to correct mistakes in the fields and in the referee. The engine does not change after the fields are written.

**Corrected in the trials, before any version of the tool ran.** All 12 trial cases had an advantage above 19%, so a tool that always announces one would have the right verdict. Now case 1 of each field, and trial 101, allow designs of two parts only. There a simple rival does as well, or nearly.

**Goal,** in the 18 reserved cases 0, 1 and 2: the new version with `errors` is right in at least 15, and in at least 4 more than the published version with the score.

**Limits known now.** One Claude model writes the engine, the fields and the referee. The fields were chosen because an error is cancelled, where the change should help most. The new version with `errors` receives more information than the published one with the score; the comparison with `terms` shows how much of the difference comes from that.

**Trials, before the reserved cases ran.** The new version with `errors` was right in 12 of 12 and the published one with the score in 6 of 12, so the test separates them. Nothing was corrected in the engine. The referee gets 120 seconds for each reserved case, and 60 in the trials.
