# Does UFD simulate, and does it know its own error?

**Yes, in seven fields and within the limits below.** In 280 new random cases, the answer of an independent program or of an exact formula was inside the error bar of UFD in **278 (99.3%)**. The target was 95%. The [protocol](SIMULATE_PROTOCOL.md) was written before the simulators, the code was frozen in a commit before the final seed was used, and this is its first and only run.

**It does not make discoveries by itself, and it does not guarantee them.** It calculates known physics.

## Test 1. Published results

All 77 published results agree within the error of UFD plus one unit of their last digit, apart from the two hand calculations explained in the protocol. `python tools/ufd_simulate.py check` prints them with their sources. Among them are the reactions of Robertson, a three-body orbit, ten test cases of light on spheres, the ten-bar truss, two frames of NAFEMS, ducts, the L-shaped membrane, a cylinder in a channel, the box with a moving lid and the quartic oscillator.

Nine measurements in five fields show the error of the models and not of the arithmetic:

| Measured | UFD | Measurement | Difference |
|---|---:|---:|---:|
| Extra turn of the orbit of Mercury, arcseconds in a century | 42.98 | about 43 | below 0.1% |
| Light that polished silicon reflects at 633 nm | 34.77% | 34.54%, within 1% | 0.7% |
| Levels 1s, 2s and 3s of hydrogen, in eV | -13.59829, -3.39957, -1.51092 | -13.59843, -3.39962, -1.51094 | 0.0011% to 0.0015% |
| First and second frequency of a steel strip, in Hz | 13.05, 81.73 | 15.12, 89.53 | 14% and 8.7% |
| Drag coefficient of a cylinder in a stream at Reynolds 20 and 40 | 2.071, 1.544 | 2.22, 1.48 | 6.7% and 4.3% |

The strip is the worst, and we do not know why. The arithmetic is not the reason, because its bar is thousands of times smaller.

## Test 2. The error bar

| Simulator | Reference | Cases right | Median bar |
|---|---|---:|---:|
| Motion | SciPy | 40 of 40 | 0.000015% |
| Magnets | magpylib, and the double integral of Neumann | 39 of 40 | 0.00000015% |
| Optics | tmm and miepython | 40 of 40 | below 0.0000001% |
| Frames | PyNite | 40 of 40 | below 0.0000001% |
| Fields | scikit-fem and exact solutions | 39 of 40 | 0.0033% |
| Flow | Exact solutions, and equations assembled with scikit-fem | 40 of 40 | 0.20% |
| Quantum | Exact formulas, and a basis of sines solved with SciPy | 40 of 40 | 0.00000013% |
| **All** | | **278 of 280** | |

The bar of a case is that of its worst value. The targets were 90% in each simulator and a median bar of at most 1%. No bar was wider than a tenth of the value.

- **The two wrong cases.** In one, a point lies inside the wire of a coil. Our reference divided that coil in a way that is not exact there. Dividing it at the point gives the digits of UFD, but the case still counts as wrong. In the other, UFD and scikit-fem agree in ten digits and the bar of UFD was too short.
- **When the reference is worse than UFD.** The error of the reference is added to the bar, as the protocol says. Without it, 2,654 of the 2,679 values are still inside, and 18 of the other 25 are forces on loops.
- **Marked cases.** UFD marked 12 of the cases as outside its limits, mostly because the random parts overlap or the random frames move too much. They count like the others.

## Test 3. Limits and optima

**Limits.** All 21 cases outside were marked or refused, and none of the 21 inside. They include weather that cannot be predicted, a post that buckles, a wake that oscillates, air near the speed of sound and an electron that is too fast. Two of them, magnets in the same place and more liquid in than out, were not noticed in the first trial. The faults were corrected before the final seed, so this list shows that they are fixed and not that nothing else is missing.

**Optima.** Searches that only see the simulator reach five known optima within 1%:

| Optimum | Found | Known | From |
|---|---:|---:|---:|
| Coil with the most field for its power | 0.179227 | 0.179227 | 0.090 |
| Lightest ten-bar truss, in pounds | 5060.854 | 5060.85 | 8392.9 |
| Light lost by the best mirror of eight layers | 4.32395% | 4.32395% | 63.4% |
| How high the rocket of Goddard climbs, in radii | 0.012836 | 0.01283 | 0.012523 |
| Stiffness against turning of a bar of 16 sides, for its area squared | 0.15881 | 0.15915, the circle | 0.1303 |

The start of the rocket was already within 3% of its optimum, so it is the weakest of the five.

## What this does not show

- Real objects differ from the models. The tables above say how much in nine cases, and each model lists what it leaves out.
- The models are of two dimensions in fields and flow, and of steady states in both. There is no turbulence, no iron and no atom with several electrons.
- The random cases come from ranges that we chose. The outlines compared with scikit-fem are made of rectangles, and the others are compared with exact solutions.
- One model of AI wrote the simulators, the cases and the comparison, and corrected the faults found with the development seeds, which the protocol lists. The programs used as reference are of other people. Nobody outside has reviewed it.

## Reproduce

~~~sh
python -m pip install numpy scipy magpylib tmm miepython PyNiteFEA scikit-fem
python -m benchmarks.simulate errors --seed 20261228 --jobs 3 --out errors.json    # about 20 minutes
python -m benchmarks.simulate limits --out limits.json
python -m benchmarks.simulate optima --out optima.json
python -m benchmarks.simulate report benchmarks/simulate_results/errors-20261228.json
~~~

The [stored results](simulate_results/) contain each case, both answers, the versions of the programs and the hashes of the code. Only the printing of the summary changed after the run.
