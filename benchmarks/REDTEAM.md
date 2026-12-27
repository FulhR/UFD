# Red team: does UFD find its own mistakes?

**Question.** Does `ufd_redteam` find by itself the mistakes that until now were found by hand?

**Answer.** In these tests, yes: 150 of 152 hidden mistakes in the second round, and no false alarm in 48 clean cases. The mistakes were planted by the same author, so real ones may be harder.

[Protocol of both rounds](REDTEAM_PROTOCOL.md) · [How to use it](../universal-form-discovery/references/RED_TEAM.md)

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

| Kind of mistake | Round 1 | Round 2 |
|---|---|---|
| Weak rival | 24 of 24 | 24 of 24 |
| Coarse mesh | 20 of 20 | 18 of 20 |
| Wrong simulator | 12 of 16 | 16 of 16 |
| Limit broken between tested points | 24 of 24 | 24 of 24 |
| Impossible to make | 24 of 24 | 24 of 24 |
| Rule that hurts only the rival | 20 of 20 | 20 of 20 |
| One lucky run | 24 of 24 | 24 of 24 |
| **Total** | **148 of 152 (97.4%)** | **150 of 152 (98.7%)** |
| Clean cases with an error | 0 of 48 | 0 of 48 |

A mistake counts only if the right check flags it. The two missed in the second round were flagged by another check. In each round, 16 cases of the plan could not be built because the mistake makes no difference there.

Between rounds the tool changed once: it now optimizes the rival with the second method too. The second round uses new numbers but the same six fields and the same generator.

## What it does not show

- The author of a case must supply the functions: finer meshes, known results, limits. The tool reports what is missing as not checked. It cannot notice an effect that nobody wrote down.
- One Claude model wrote the tool and the planted mistakes. No person has reviewed them.
- Passing the audit is not a proof. It means that these eight attacks failed.

[Weak baselines](https://arxiv.org/abs/2407.07218) are a known problem in published comparisons. The checks are not new ideas. What is measured here is how often they work when an agent applies them automatically.

## Reproduce

~~~sh
python -m benchmarks.redteam report benchmarks/redteam/blind-2.json   # the table
python -m benchmarks.redteam blind --first 100 --out again.json       # needs only Python
python -m benchmarks.redteam history                                  # needs numpy, scipy, jax and contourpy
~~~
