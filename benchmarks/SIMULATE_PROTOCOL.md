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

## Changes made before the first run with seed 20261228

These were decided while the simulators were developed with seeds 1 to 5, and committed before the final seed was used.

- **Tolerance of the hand calculations of 1912.** Two mutual inductances of Rosa and Grover (1912) were calculated by hand with logarithms of seven digits. Exact arithmetic with other software differs from them by 5 parts in ten million, so their tolerance is wider than one unit of the last digit.
- **Sources left out.** The second value of arXiv quant-ph/0305128 for a well with walls (10.2632444) is not used: an independent calculation in a basis of sines gives 10.263256, as UFD does. The table of a cryogenic coil in arXiv 2503.05459 is not used, because its field and its current are not consistent with each other.
- **What a bar is compared with.** For a component of a vector, the size of the vector. For a movement, a reaction or a flow, the largest of its kind in the case. For the pressure of a liquid, the largest difference or that of its speed. Otherwise a value that is zero by accident would have an infinite relative error.
- **Fields and flow.** The outlines compared with scikit-fem are made of rectangles, because the reference needs a mesh that is much finer at the corners. Other outlines are compared with exact solutions. Zones inside the region are tested with circles.
- **Natural frequencies.** PyNite takes the torsion constant as the inertia against turning, so the sections of those cases have both equal.
- **Closed regions of flow.** Only differences of pressure are compared, because its level is arbitrary.
- **Refusals.** A case that UFD refuses counts as wrong. A case that it marks as outside its limits still counts, right or wrong.
- **Also reported.** How many bars are wider than a tenth of the value, and how many values are right without the error of the reference.

## Faults found with the development seeds and corrected

- The largest and smallest values of a movement had bars that were too short. Now the place where the slope is zero is found.
- A population that almost disappears and grows again could not be predicted. Now the calculation is repeated with each value counted against itself.
- The constants of nature were those of 2018, and one had been rounded. Now they are those of 2022, and their uncertainty is part of the bar.
- The pressure in a closed region hung from a single corner. Now its mean is zero.
- One component of a speed or a force could look settled by accident. Now its bar is at least half that of the other.
- Two magnets in the same place, and a region where more liquid enters than leaves, were not noticed. Now they are.
