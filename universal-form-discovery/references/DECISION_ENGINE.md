# Decision engine

`tools/ufd_solve.py` answers one kind of question: does a bounded problem have a solution, and how good can it be? It proves its answer in either direction or says that it could not decide.

~~~sh
python tools/ufd_solve.py run templates/solve.example.json --memory research/memory --out research/decision.json
python tools/ufd_solve.py verify research/decision.json
~~~

## Write the problem

| Field | Content |
|---|---|
| `question`, `domain` | Text that identifies the result in memory |
| `variables` | 1 to 10 names, each with a finite `[lower, upper]` interval |
| `constraints` | Up to 64 comparisons with <=, >=, ==, < or > |
| `minimize` or `maximize` | Optional objective, with a positive `tolerance` |
| `budget` | Points plus boxes to examine, 4096 by default |
| `seed` | Seed of the point search |

Expressions accept +, −, *, /, abs and integer powers from 0 to 16. Decimals inside expressions are exact. Write bounds and tolerances as text to keep every digit.

## How it works

1. **Recall.** With `--memory`, a decided problem with the same mathematics is returned after its certificate is checked again. Unfinished work resumes from its stored proof.
2. **Contradictions first.** The affine constraints form a relaxation. If they are already impossible, their [multipliers](CERTIFICATES.md) refute the problem without any search. An affine objective is also bounded this way.
3. **Search and proof.** The rest of the budget is shared by two activities. Differential evolution looks for a good point. Best-first subdivision discards boxes on which a constraint must fail.
4. **Store.** The artifact and its outcome are saved, and any [conflict](DISCOVERY_MEMORY.md) with earlier results is returned.

The bounds on a box use exact rational intervals, intersected with the mean value form $f(c)\pm\sum_i \max|\partial_i f|\,w_i/2$. Long fractions are rounded outward.

## Results and evidence

| Status | Certificate | Stored outcome |
|---|---|---|
| `feasible` | An exact point, or a segment that contains a solution | supported |
| `optimal` | A solution and a lower bound that differ by at most the tolerance | supported |
| `infeasible` | Affine multipliers, or a tree of boxes that all fail | refuted |
| `undecided` | The best solution and bounds found so far | inconclusive |

A segment proves solutions with irrational coordinates, such as $x^2=2$. The residual of the only equality is continuous on the box spanned by the two endpoints and does not have the same sign at both, so it vanishes between them. Every other constraint holds on the whole box.

The tree lists its nodes in preorder. A number is the axis that is halved, in alphabetical order of the variables, and −1 is a leaf. The leaves cover the domain by construction, so a verifier only evaluates each one.

`verify` recomputes the status and bounds from the certificate and never repeats the search. It shares the parser and the interval arithmetic with the solver, so it is not an independent implementation.

`run` exits with 0 when decided, 1 when undecided and 2 on invalid input. `verify` exits with 0 or 2.

## Limits

- Undecided does not suggest either answer. More budget may decide the problem.
- The number of boxes can grow exponentially with the variables. Tight problems and tangent constraints are hard.
- A solution with several irrational equalities cannot be proved. The segment covers exactly one equality.
- Strict inequalities that exclude only a boundary, such as x < 1/2 with x >= 1/2, may stay undecided.
- Trigonometric, exponential and logarithmic functions are not accepted. Replacing them with an approximation changes the problem.
- A decision applies to the equations supplied, not to the physical system they describe.

The [measurements](../benchmarks/PROGRESS.md) compare search, proof and their combination.
