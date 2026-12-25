# Curved valleys on new problems, protocol fixed before measuring

This file, the engine and the runner are committed before any method is run on the measured instances. One smoke test used
instances 101 and 102 of the sphere, which are not measured. Local exploratory design, without independent audit.

**Change.** Local refinement in `tools/ufd_hybrid.py` now scales its matrix from the first step, looks further along each
direction, keeps the matrix when an update is invalid, and does not polish a point that is clearly worse than the record.

**Development.** All 212 cases of the [previous panel](EXTERNAL_PROTOCOL.md), which are no longer held out. With six
seeds, mean success of the hybrid without reformulation went from 0.755 to 0.781, and of `solve` from 0.821 to 0.844.

**New problems.** The 24 noiseless BBOB functions of COCO, a public benchmark that UFD's authors did not write and that no
version of UFD had used. Dimensions 5 and 10, the 15 instances 1 to 15, one seed each. Instances shift and rotate the
function. COCO gives values, not formulas, so nothing is reformulated and every method has the same information.

**Budget and success.** 500 evaluations per dimension. A run succeeds at 1e-6 * max(1, |optimum|) from the known optimum.
COCO's own final target is stricter, 1e-8.

**Methods.** The new hybrid, the previous one (commit 088015d), and the four external tools with library defaults and
restarts, exactly as in the previous protocol.

**Criteria.**

1. Curved valleys, functions 8 and 9 (Rosenbrock, original and rotated): the new hybrid solves more of the 60 paired
   runs than the previous one, one-sided sign test at 5%.
2. No general loss: over the 24 functions, the new hybrid is not worse than the previous one, with the opposite one-sided
   sign test at 5%.
3. Each external tool is beaten only if the sign test per function passes, with Holm correction at 5% over the four.

**Predictions.** The first two hold. The third passes against SciPy differential evolution only. L-BFGS-B stays level or
ahead in the valleys. CMA-ES is ahead on the strongly multimodal functions, which mostly nobody solves at this budget.
Everything is reported, whether or not the criteria are met.

```sh
pip install coco-experiment scipy cma
python -m benchmarks.bbob new.json
```
