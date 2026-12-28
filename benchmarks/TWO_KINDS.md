# Rivals made of opposite parts

**Question.** UFD said that some designs win by far more than they do, because it missed a strong simple rival. Does the corrected search find those rivals in new problems?

**Answer.** Much more often, but the goal was **not met**. In 24 reserved cases of six new fields the new version is right in **19** and the version before in **9**. The goal was at least 21, and at least 6 more than before.

[Protocol](TWO_KINDS_PROTOCOL.md), fixed before the reserved cases ran · [Program](twokinds.py) · [All rows](twokinds_results/)

## Why it missed them

It never tried the same number in two kinds of part, such as a coil and another with the opposite current. It also followed a single chain of simplifications, and gave up on a chain when one step broke a rule.

## Results

| Field | Cases | New | Before |
|---|---:|---:|---:|
| gradient: coils with opposite currents | 5 | 5 | 1 |
| crane: pushes and brakes | 5 | 2 | 3 |
| sound: bars in phase or opposed | 5 | 4 | 1 |
| mirror: layers of two glasses | 2 | 2 | 2 |
| trap: rings of opposite charge | 5 | 4 | 0 |
| oven: pulses that heat or cool | 2 | 2 | 2 |
| **Total** | **24** | **19** | **9** |

A case is right if the verdict is right and the size of the gain is within one percentage point, or a tenth of the gain. The next figures were not in the protocol:

| | New | Before |
|---|---:|---:|
| Verdict right, whatever the size | 24 | 23 |
| Rival equal to the best known, within 0.1% | 20 | 7 |
| Worst rival, against the best known | 71.6% | 2.1% |
| Mean time | 273 s | 175 s |

**The five failures.** All have the right verdict and the wrong size.

| Case | Reported gain | Best known gain | Cause |
|---|---:|---:|---|
| trap 4 | 294.6% | 182.5% | Misses the best rival |
| sound 4 | 14.5% | 3.4% | Misses the best rival |
| crane 2 | 11.3% | 9.9% | Rival 1.2% too low |
| crane 1 | 1.8% | 2.8% | Its own design is 1% too low |
| crane 4 | 1.4% | 2.7% | Its own design is 1.6% too low |

In crane the new version does worse than the old one: 2 against 3. Part of the effort that the design had now goes to the rival.

REGRESSION
## Limits

- One Claude model wrote the engine, the problems and the referee.
- The fields were chosen because they have opposite parts, where the change should help most. The result does not describe other problems.
- The best known values are not proved. In 9 of the 24 cases the referee found a weaker rival than the new version, and in 3 a stronger one. If all miss the same rival, nobody notices.
- The referee kept its values but not its designs, so its rivals can only be checked by running it again.
- Rivals and designs were followed with SciPy and `terms`. Without `terms` the engine has less help.

## Reproduce

~~~sh
pip install numpy scipy
export OMP_NUM_THREADS=1
python -m benchmarks.twokinds check
python -m benchmarks.twokinds report benchmarks/twokinds_results/{referee,old,new}.json
python -m benchmarks.twokinds run --engine universal-form-discovery --label again --out again.json     # half an hour with 4 cores
python -m benchmarks.twokinds referee --out referee-again.json                                       # half an hour
~~~

The version before is commit cf575a7 and the new one a2f256b.
