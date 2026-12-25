# External problems against current tools, protocol fixed before measuring

This file, the engine and the runner are committed before any method is run on the held-out functions.
Local exploratory design, with no external registration or independent audit.

**Problems.** The global optimization functions of SciPy 1.17.1's own benchmark suite, which UFD's authors did not
write. `benchmarks/external_import.py` traces each one into a UFD expression and checks the translation numerically.
It adds an 8-dimensional version of the functions that scale. Functions it cannot express are listed with the reason in
`external-problems.json`. The total is 212 cases.

**Split.** A function belongs to development when the SHA-256 of its name is a multiple of 3 (80 cases, 63 functions).
The rest are held out (132 cases, 100 functions). The search was tuned on development only.

**Boxes.** Many of these boxes are centered on the optimum, which favors a method that evaluates centers. Each side is
trimmed by a random amount up to 10%, keeping the documented optima inside. Every method gets the same box.

**Budget.** 500 evaluations per dimension, 10 seeds. Methods that stop early are restarted until it is spent. UFD pays
in visited expression nodes, converted to full evaluations, and is only read at 40 checkpoints.

**Methods.** Library defaults, not tuned: SciPy differential evolution, dual annealing, L-BFGS-B from random starts, and
CMA-ES with BIPOP restarts (step 0.3 on the unit box). From UFD: `ufd` (split, solve box quadratics, hybrid search),
`ufd_split`, `ufd_no_reformulation` and `ufd_previous` (the earlier differential evolution).

**Information.** `ufd` and `ufd_split` read the formula. The external tools only see values. That is UFD's intended
advantage, not a like-for-like comparison of search algorithms. `ufd_no_reformulation` only uses values, so it is the
like-for-like one.

**Success.** A run succeeds when it comes within 1e-6 * max(1, |reference|) of the reference, the best value among the
documented optima and every run of every method. The reference is not a proven optimum.

**Main criterion.** One-sided sign test per function, averaging its sizes, `ufd` against each of the four external
tools at the full budget, with Holm correction at 5%. UFD beats a tool only if its test passes.
Results at 100 and 200 evaluations per dimension, times and the other comparisons are descriptive.

**Development result, 5 seeds.** Mean success: `ufd` 0.780, dual annealing 0.742, `ufd_no_reformulation` 0.730,
L-BFGS-B 0.715, CMA-ES 0.688, SciPy differential evolution 0.528, `ufd_previous` 0.505.

**Predictions.** `ufd` passes against SciPy differential evolution and CMA-ES. Against dual annealing and L-BFGS-B it is
ahead on the mean but the test probably does not pass. Solving box quadratics adds nothing visible over splitting.
Everything is reported, whether or not the criterion is met.

```sh
pip install scipy cma
python -m benchmarks.external heldout 10 new.json
```
