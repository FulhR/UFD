# Red team: does UFD find its own mistakes?

**Question.** Does `ufd_redteam` find by itself the mistakes that until now were found by hand?

**Answer.** For seven kinds of mistake, yes in these tests: 150 of 152 in the second round and 152 of 152 in the third, with no false alarm in 48 clean cases each time.
An eighth check, for designs adjusted to their own data, is weaker: it flags 27 of 36 and leaves most of the rest undecided. The mistakes were planted by the same author, so real ones may be harder.

[Protocol of the four rounds](REDTEAM_PROTOCOL.md) · [How to use it](../universal-form-discovery/references/RED_TEAM.md)

## Real mistakes of this repository

Each one was given to the tool as it was, and then corrected. The tool was written with these cases in view, so they only show that it works.

| Mistake | Claimed gain | After the audit |
|---|---|---|
| The rival of the first cage was tied to a grid | 25.8% | 10.0% |
| The mesh of the cage was too coarse | 12.4% | 3.8% |
| The accelerator of the positron source was wrong | 4.9% | -2.9%, and an optimum at 76 mm instead of 41 mm |
| The warp shell broke the energy conditions in a thin strip by the axis | 33.6% | Limit broken, found by itself |
| The smooth cage had loops that cannot be wound | 14.0% | -26.6% without those loops |
| The openings of the cage hurt only the rival | 55% | 14.3% |

All six are flagged by the right check and the six corrected versions pass. At first the corrected warp shell gave a false alarm: its formulas lose precision within 0.0001 radians of the axis.
The case now keeps that distance, as the original program did. The tool itself did not change for this. The simulator and the openings use stored values.

## Blind cases

Six fields, seven kinds of mistake, random numbers. A denser calculation confirms that each hidden mistake matters.

| Kind of mistake | Round 1 | Round 2 | Round 3 |
|---|---|---|---|
| Weak rival | 24 of 24 | 24 of 24 | 24 of 24 |
| Coarse mesh | 20 of 20 | 18 of 20 | 20 of 20 |
| Wrong simulator | 12 of 16 | 16 of 16 | 16 of 16 |
| Limit broken between tested points | 24 of 24 | 24 of 24 | 24 of 24 |
| Impossible to make | 24 of 24 | 24 of 24 | 24 of 24 |
| Rule that hurts only the rival | 20 of 20 | 20 of 20 | 20 of 20 |
| One lucky run | 24 of 24 | 24 of 24 | 24 of 24 |
| **Total** | **148 of 152 (97.4%)** | **150 of 152 (98.7%)** | **152 of 152 (100%)** |
| Clean cases with an error | 0 of 48 | 0 of 48 | 0 of 48 |

A mistake counts only if the right check flags it. The two missed in the second round were flagged by another check. In each round, 16 cases of the plan could not be built because the mistake makes no difference there.

After the first round, the tool began to optimize the rival with the second method too. The later rounds use new numbers but the same six fields and the same generator.

## Designs adjusted to their own data

After its first use on a real design, a magnetic nozzle, the tool got a check for designs that only win on the scenarios or particles that the search saw. It needs new data from the author.

| | Round 3 | Round 4 |
|---|---|---|
| Adjusted designs flagged | 18 of 18 | 27 of 36 (75%) |
| Adjusted designs left undecided | 0 | 8 |
| Clean designs with an error | 4 of 19 (21%) | 0 of 39 |
| Clean designs left undecided | 0 | 5 |

**The fourth round does not meet its criterion**, which was 90%. In the third round the tool ignored that the new data are noisy too, and accused four designs wrongly. One of the four really had a weak rival, a fault of the generator.
Now it says when the new data cannot decide. It no longer accuses clean designs here, but with 24 scenarios it misses one mistake in four. More new data would reduce that. The tool was not tuned again after seeing this.
Counting everything, as its protocol asked, the third round flagged 170 of 170 mistakes with 4 false alarms in 67 clean cases, and met its criterion.

## What it does not show

- The author of a case must supply the functions: finer meshes, known results, limits. The tool reports what is missing as not checked. It cannot notice an effect that nobody wrote down, or that the whole family of rivals is too small. In the nozzle, allowing a cone in two parts raised the rival from 0.805 to 0.850, and a person or an agent had to think of it.
- Since then the tool has a check, `families`, that [looks for other kinds of rival](AUTONOMY.md) among the parts that the author declares.
- One Claude model wrote the tool and the planted mistakes. No person has reviewed them.
- Passing the audit is not a proof. It means that these attacks failed.

[Weak baselines](https://arxiv.org/abs/2407.07218) are a known problem in published comparisons. The checks are not new ideas. What is measured here is how often they work when an agent applies them automatically.

## Reproduce

~~~sh
python -m benchmarks.redteam report benchmarks/redteam/blind-3.json   # the table
python -m benchmarks.redteam blind --first 200 --out again.json       # needs only Python, about 3 minutes with 4 cores
python -m benchmarks.redteam history                                  # needs numpy, scipy, jax and contourpy
~~~
