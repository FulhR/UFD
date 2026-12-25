# Search without a formula on new problems, protocols fixed before measuring

## First measurement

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

**Result** ([data](bbob-1-15.json), code in commit d89de51). The first criterion failed. The new version was much faster in
the valleys (0.783 against 0.350 solved with 100 evaluations per dimension) but finished with 53 of 60 runs solved, and
the previous one with 60. The second held. The third passed only against SciPy differential evolution, as predicted.

**Cause.** The test for corners also fired on narrow smooth bowls. The slow fallback for corners then spent the rest of
the budget at one point. Forward differences also used too long a step for badly scaled functions.

## Second measurement

Fixed after the first one and before running any of its instances. The corner test now checks how the rise shrinks with
the step. The forward step went from 1e-7 to 1e-10, with central differences when rounding hides the slope. These changes
used the 212 SciPy cases and BBOB instances 1 to 15, all of them already seen.

**Problems.** The same 24 functions with instances 201 to 210, in dimensions 5, 10 and 20. No instance above 200 and no
problem in dimension 20 had been run. The functions are the same, so this does not test other kinds of function.
Budget, success, methods and restarts do not change.

**Criteria.**

1. Curved valleys, 60 paired runs: more runs solved than the previous version with 100 evaluations per dimension
   (one-sided sign test at 5%), and no fewer solved at the full budget.
2. All 24 functions at the full budget: better than the previous version, one-sided sign test per function at 5%.
3. Each external tool is beaten only if the sign test per function passes at the full budget, with Holm correction at 5%.

**Predictions.** The first two hold. The third passes against SciPy differential evolution. Against dual annealing,
L-BFGS-B and CMA-ES the mean is level or better, but the test does not pass, because most functions end in a tie.

```sh
pip install coco-experiment scipy cma
python -m benchmarks.bbob new.json 201 210 5,10,20
```

**Result** ([data](bbob-201-210.json), code in commit f8ef366). The first two criteria passed. In the valleys the new version
solved 27 runs against 13 with 100 evaluations per dimension (14 better, none worse) and 60 against 44 at the full budget.
Over the 24 functions it was better in 10 and worse in 1 (p 0.006). The third passed only against SciPy differential
evolution. After correction dual annealing and L-BFGS-B are at 0.053 and CMA-ES at 0.387.

## Third measurement: uneven slopes

Fixed before running any of its instances. CMA-ES solved 44 of 60 runs of functions 6 and 7 in the second measurement and
the hybrid 11. Gradients mislead there, because the slope jumps (6) or is zero on steps (7).

**Change.** The local refinement now reports whether gradients settled. If they are zero, or if fewer than 35% of the
recent steps were the ones its quadratic model predicts, the hybrid moves to an evolution strategy that adapts its
covariance matrix (the CMA-ES method, written here from Hansen's 2016 description, without its negative weights).

**Development.** The 212 SciPy cases and BBOB instances 1 to 15 and 201 to 210. On 16 functions and instances 1 to 5, runs
solved went from 118 to 137 of 240. On the SciPy cases mean success went from 0.811 to 0.804, a small loss.

**Problems.** Instances 301 to 310 of the 24 functions, in dimensions 5, 10 and 20. None had been run. The previous version
is commit 1ac92a7. Budget, success, external methods and restarts do not change.

**Criteria.**

1. Functions 6 and 7, 60 paired runs at the full budget: more solved than the previous version, one-sided sign test at 5%.
2. No loss elsewhere: no fewer curved valley runs solved, and over the 24 functions not worse than the previous version
   with the opposite one-sided sign test at 5%.
3. Each external tool is beaten only if the sign test per function passes at the full budget, with Holm correction at 5%.

**Predictions.** The first two hold. The third passes against SciPy differential evolution, dual annealing and L-BFGS-B,
and fails against CMA-ES, which stays ahead on function 7.

```sh
python -m benchmarks.bbob new.json 301 310 5,10,20
```

**Result** ([data](bbob-301-310.json), code in commit 019ebf6). The first two criteria passed. On functions 6 and 7 the new
version solved 40 runs, the previous one 12 and CMA-ES 45. In the valleys both versions solved all 60, and over the 24
functions the new one was better in 4 and worse in none. The third passed against SciPy differential evolution and dual
annealing (corrected p 0.019). It failed against L-BFGS-B (0.070), which was predicted to pass, and against CMA-ES.
