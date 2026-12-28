# Rivals made of opposite parts

**Question.** UFD said that some designs win by far more than they do, because it missed a strong simple rival. Does the corrected search find those rivals in new problems?

**Answer.** Much more often, but the goal was **not met** in either of two rounds. It was at least 21 of 24 cases right, and at least 6 more than the version before.

| Round, 24 new cases each | New | Before |
|---|---:|---:|
| First | **19** | 9 |
| Second, after correcting the engine and with a stronger referee | **18** | 7 |

[Protocol](TWO_KINDS_PROTOCOL.md), each round fixed before its cases ran · [Program](twokinds.py) · [All rows](twokinds_results/)

## Why it missed them

It never tried the same number in two kinds of part, such as a coil and another with the opposite current. It also followed a single chain of simplifications, and gave up on a chain when one step broke a rule. The first round showed a third cause: from one symmetric family to another there are several changes at once, and the search made one at a time.

## What changed

- Parts of different kinds can share a number with the same name and the same limits.
- The final design is simplified along many chains, and a broken rule is repaired with linear programs.
- With `terms`, every rival made of one or two groups of equal parts is tried, each group alone or facing a mirrored or opposite one. This came after the first round.
- With `terms`, half of each search from nothing draws complete designs. This also came after the first round.

## Results

| Field | First: new | Before | Second: new | Before |
|---|---:|---:|---:|---:|
| gradient: coils with opposite currents | 5 of 5 | 1 | 4 of 5 | 0 |
| crane: pushes and brakes | 2 of 5 | 3 | 2 of 5 | 1 |
| sound: bars in phase or opposed | 4 of 5 | 1 | 5 of 5 | 1 |
| trap: rings of opposite charge | 4 of 5 | 0 | 4 of 5 | 1 |
| mirror: layers of two glasses | 2 of 2 | 2 | 1 of 2 | 2 |
| oven: pulses that heat or cool | 2 of 2 | 2 | 2 of 2 | 2 |

A case is right if the verdict is right and the size of the gain is within one percentage point, or a tenth of the gain. The next figures were not in the protocol:

| | First: new | Before | Second: new | Before |
|---|---:|---:|---:|---:|
| Verdict right, whatever the size | 24 | 23 | 21 | 22 |
| Rival equal to the best known, within 0.1% | 20 | 7 | 21 | 7 |
| Worst rival, against the best known | 71.6% | 2.1% | 61.2% | 22.7% |
| Mean time | 273 s | 175 s | 270 s | 172 s |

**The six failures of the second round**

| Case | Reported | Best known | Cause |
|---|---:|---:|---|
| gradient 8 | 96.1% | 20.1% | Misses the best rival |
| trap 7 | 133.2% | 120.4% | Rival 5.5% too low |
| crane 5 | 1.2% | 3.2% | Its own design is 1.9% too low |
| crane 7 | no advantage | 1.2% | Its own design is 0.7% too low |
| crane 8 | no advantage | 1.6% | Its own design is 0.9% too low |
| mirror 3 | undecided | 0.0% | Its searches from nothing do not reach the best rival, so it does not decide |

- **What is left is mostly the design, not the rival.** The three failures in crane come from a design about 1% too low, next to gains of 1% to 3%.
- **The version before announced gains that were far too large** in most cases where it was wrong, up to 5151% where the best known is 7.7%.
- **Verdicts did not improve.** Where the new version gains is in the size of the advantage.

**On the cases of the first round, already seen.** The new version joined with the [change for coils](CANCELLATION.md) was right in only 15, and four cases without an advantage ended as `undecided`. The final corrections bring it to 20. They also found a rival 22% better than all those known in `trap 0`, the one of the referee included. With what is known today the first round would be 19 against 7. These figures come from cases used to correct the engine and prove nothing.

## Earlier tests with the final engine

All of them are cases already seen, so they only show whether something got worse.

| Test | Before | Now |
|---|---:|---:|
| [Rules that conflict](CONFLICTING_RULES.md), with `terms` | 16 of 18 | 18 of 18 |
| [Problems that cancel errors](CANCELLATION.md) | 17 of 18 | 17 of 18 |
| [Missing rivals](AUTONOMY.md), third round | 52 of 53 | 52 of 53, no false alarm in 27. Both against the first reference, which was weak with coils: [50 of 53 before](AUTONOMY.md) with a better one |

- In `springs 2`, of the problems that cancel errors, it finds a stronger rival, and the gain falls from 84.0% to 53.7%. So the published 18 of 18 is 17 with what is known today. The final engine is right there, but it misses the best rival in `springs 0`.
- In `antenna 0` it finds a stronger rival than all those known, and the gain falls from 4.2% to 2.4%. So the published result of that test, 17 of 18, is 16 with what is known today, and 17 instead of 18 without `terms`.
- The missing rivals were run with the first engine joined with the change for coils. The later steps do not touch that search.
- Of the 36 whole investigations of [the older test](AUTONOMY.md) only 6 were repeated, because each one takes more than ten minutes with its referee. Two reactors keep their right answer. Two coatings keep the verdict, but the gain is too low: 14.9% where the best known is 19.4%, and 10.3% where it is 19.3%. Coatings already failed in 3 of 6 cases before. Two coils have no errors declared and are still wrong or undecided.

## Limits

- One Claude model wrote the engine, the problems and the referee.
- The fields were chosen because they have opposite parts, where the change should help most. The second round uses the same fields as the first, so it is new in its cases and not in its subjects.
- The best known values are not proved. In the second round the referee found a weaker rival than the new version in 7 cases and a stronger one in 3. If all miss the same rival, nobody notices.
- SciPy 1.18.1 closed the referee in `gradient 9`. It was run again, and SciPy 1.15.3 gives the same values.
- The new steps work only with `terms`, which need SciPy.

## Reproduce

~~~sh
pip install numpy scipy
export OMP_NUM_THREADS=1
python -m benchmarks.twokinds check
python -m benchmarks.twokinds report benchmarks/twokinds_results/{referee,old,new}.json
python -m benchmarks.twokinds report benchmarks/twokinds_results/second-{referee,old,new}.json
python -m benchmarks.twokinds run --second --engine universal-form-discovery --label again --out again.json     # half an hour with 4 cores
python -m benchmarks.twokinds referee --second --out referee-again.json                                       # more than an hour
~~~

The version before is commit cf575a7. The referee of the first round is weaker than the program of today, which is the one of the second.
