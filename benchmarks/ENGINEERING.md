# Certified optima of classical engineering problems

New search algorithms are often compared on the same few design problems. Published best values differ, and a heuristic cannot tell whether a lower one is possible. The decision engine encloses each optimum with exact fractions, and the [independent audit](../universal-form-discovery/references/DECISION_ENGINE.md#results-and-evidence) accepts every certificate.

| Problem | Version | Proved lower bound | Proved upper bound |
|---|---|---:|---:|
| Spring | Standard | 0.0126652324 | 0.0126652491 |
| Pressure vessel | Any thickness, length up to 200 | 5885.332772 | 5885.339300 |
| | Any thickness, length up to 240 | 5804.376216 | 5804.376229 |
| | Multiples of 1/16, length up to 200 | 6059.714300 | 6059.714336 |
| | Multiples of 1/16, length up to 240 | 5850.383000 | 5850.383061 |
| Welded beam | $J$ with $x_2^2/12$ | 1.724731 | 1.724923 |
| | $J$ with $x_2^2/4$ | 1.695140 | 1.695336 |
| Speed reducer | $x_5$ from 7.3 | 2994.471055 | 2994.473973 |
| | $x_5$ from 7.8 | 2996.348164 | 2996.351034 |
| Himmelblau | Coefficient 0.0006262 | −30665.539506 | −30665.533730 |
| | Coefficient 0.00026 | −31025.560244 | −31025.559993 |

The exact formulas are in [engineering.py](engineering.py) and the certificates in [engineering-certificates](engineering-certificates/). Checking all of them takes about one minute and does not run the solver.

~~~sh
python -m benchmarks.engineering check benchmarks/engineering-certificates
~~~

## What this settles

**Small differences between formulas change the optimum.** For the welded beam, [[1]](https://arxiv.org/html/1005.2908v2) prints a polar moment $J$ equivalent to $x_2^2/12$, and [[4]](https://pmc.ncbi.nlm.nih.gov/articles/PMC11762550/) prints $x_2^2/4$. The second version admits a cost of 1.695336. No beam of the first version costs less than 1.724731, so a lower cost there would not be an improvement but another problem. The length limit of the vessel, the lower limit of $x_5$ in the reducer and one coefficient in Himmelblau's problem have the same effect. Compare algorithms only on the same version.

**Some published values are impossible for the standard formulas.**

| Reported value | Standard version | Finding |
|---|---|---|
| Spring 0.007492298 [[1]](https://arxiv.org/html/1005.2908v2) | At least 0.0126652324 | The reported design breaks the first constraint: its left side is 0.652 and must not be positive. The page prints the constant 7178 where the standard one is 71785. With 7178 that constraint holds. |
| Vessel 6059.131 and 6059.702, listed in [[2]](https://ar5iv.labs.arxiv.org/html/1403.7793) | Above 6059.7143 | Already called invalid in [2]. |
| Reducer 2876.22, 2990.12 and 2993.74, listed in [[3]](https://www.academia.edu/97317476/Design_Optimization_of_a_Speed_Reducer_Using_Deterministic_Techniques) | At least 2994.471055 | [3] already reports constraint errors for them. |
| Reducer 2988.375969 and 2989.849257 [[4]](https://pmc.ncbi.nlm.nih.gov/articles/PMC11762550/) | At least 2994.471055 | No design is given. The text we could read prints 16.9 instead of 157.5 in the sixth constraint, so these runs may solve another problem or violate a constraint. We cannot tell which. |

## What was known before

- For the vessel with standard thicknesses, [2] already derives the optimum 6059.714335 by analysis.
- For the reducer, [3] reports 2994.471921 from a deterministic method within numerical tolerances.
- For the spring and the welded beam, 0.012665 and 1.724852 are long-standing best values [1]. We claim no better design for any problem.

What we add is a lower bound in exact arithmetic for every version, with a certificate that anyone can check. We found no earlier exact certificates for these problems on 2026-12-25, but the search was limited to a few queries and pages.

## How the proofs avoid approximations

- **Irrational constants.** $\pi$ and $\sqrt{30/48}$ are replaced by a fraction that loses no design for the lower bound, and by one that admits no wrong design for the upper bound.
- **Square roots.** The stress constraints compare nonnegative quantities, so both sides are squared.
- **Spring.** The cost grows with the number of coils $N$, and the first constraint is $N\ge 71785\,d/c^3$ with $c=D/d$. Replacing $N$ by that bound leaves two variables. The resulting design is then checked in the original formulas. The direct version with three variables stayed undecided after 20,000 evaluations.
- **Standard thicknesses.** The cost grows with both thicknesses, so each radius needs only the smallest allowed ones. They are constant between breakpoints of the radius, and each range is refuted separately.

These reductions are short arguments written by hand. The audit checks the resulting problems, not the reductions.

## Limits

- The formulas come from the literature and simplify real components. Nothing here is design advice.
- The versions and tolerances were chosen after exploratory runs, not in advance. That does not affect the validity of a certificate.
- The number of teeth in the reducer is treated as continuous. The optimum is at 17, so the whole-number version has the same lower bound.
