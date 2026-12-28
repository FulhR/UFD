# Protocol: does UFD simulate, and does it know its own error?

Written on 2026-12-28, before the simulators exist. Changes are listed at the end.

## Question

The skill says that UFD "is not a scientific model, a simulator or a guarantee of discoveries". `tools/ufd_simulate.py` will add seven simulators: motion and reactions, coils and magnets, optical layers and spheres, frames, steady fields in two dimensions, steady viscous flow, and quantum states. The first two parts of that sentence may be removed only if the three tests below pass. The third part stays, because no tool can guarantee a discovery.

## Test 1. Published results

- At least 3 published results for each simulator, with their source, stated in the code with the digits of the source. A result is right when the difference is at most the error that UFD reports plus one unit in the last published digit.
- At least 4 comparisons with something that was measured, in at least 3 fields. These do not have a pass mark: the difference is published, because it shows the error of the model and not of the arithmetic.
- Target: all the published results that are not measurements.

## Test 2. The error that it reports

- 40 new cases for each simulator, generated at random with seed 20261228 from ranges written before running, and never used while the simulators are developed. Development uses seeds 1 to 9.
- The reference is a program written by other people (magpylib, tmm, miepython, PyNite, scikit-fem, SciPy), run at a finer level. Where there is no such program, it is an exact formula.
- A case is right when the reference is inside the error that UFD reports, for every value compared. The error of the reference, measured by refining it, is added to the bar.
- Target: at least 95% of the cases, and at least 90% in each simulator.
- An error bar that is always enormous would pass. So the median bar must be at most 1% of the value in each simulator.

## Test 3. Limits and optima

- Limits: for each simulator, 3 cases outside what it can calculate, and 3 clearly inside. Target: all the outside cases marked, and none of the inside ones.
- Optima: a search that only sees the simulator must arrive at 5 optima known from the literature or from an exact formula, within 1% of the optimum value.

## What will be published

The result of the first run of test 2 with seed 20261228, whatever it is. If a fault is found there and corrected, a second run uses a new seed and both are published.

One model writes the simulators, the cases and the comparison. The reference programs are the independent part.
