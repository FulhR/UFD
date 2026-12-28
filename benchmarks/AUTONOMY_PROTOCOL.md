# Autonomy, protocol fixed before the unseen problems exist

> The counts of right conclusions and of kinds found below are the ones judged at the time. They were too high. [Corrected figures](AUTONOMY.md).

Two tools are measured. `ufd_rivals` looks for kinds of rival that nobody proposed. `ufd_investigate` goes from a list of questions to an audited conclusion without help.

## Fields

26 groups. In each one, history or a theorem says whether a simple solution has a better kind of rival. A group marked with a control also has a version where theory says that no better kind exists.

| | Group | From | To | Control |
|---:|---|---|---|---|
| 1 | coils | pair of equal coils | four coils | |
| 2 | compressor | one stage | stages with intercooling | without intercooling |
| 3 | rocket | one stage | several stages | |
| 4 | coating | one antireflection layer | several layers | |
| 5 | transformer | one quarter-wave section | several sections | one frequency |
| 6 | reactor | one tank | tank and tube | first-order reaction in a tube |
| 7 | column | uniform column | stepped column | |
| 8 | cantilever | uniform beam | stepped beam | |
| 9 | pulses | one pulse | composite pulse | |
| 10 | dampers | one tuned damper | several | |
| 11 | achromat | one lens | two glasses | |
| 12 | antennas | equal spacing | unequal spacing | |
| 13 | tariff | price per unit | fee and price | identical customers |
| 14 | doses | equal doses | loading dose | |
| 15 | shaper | one step | several steps | fastest move of a mass |
| 16 | network | straight links | links that meet at new points | wide triangle |
| 17 | orbits | two burns | three burns | near orbits |
| 18 | mirror | sphere | conic | paraboloid |
| 19 | quadrature | one point | several points | linear functions |
| 20 | solar | one junction | several | |
| 21 | cryogenics | no heat intercept | intercepts | |
| 22 | slide | one straight ramp | several | |
| 23 | markdown | one price | falling prices | lotteries for one item |
| 24 | insulation | one order of materials | the other | one material |
| 25 | warehouses | one | several | high fixed cost |
| 26 | sampling | one sample | two samples | |

Eight groups are for development and 18 are reserved. The split is random, with the commit of `main` before this work as seed (`python -m benchmarks.autonomy split`). Problems of the reserved groups are written only after both tools are committed, and the tools do not change after that. Mistakes in the problems may be corrected and are listed.

## Test 1: rivals that are missing

Three versions with random numbers per reserved group and per control. The tool receives the starting family, the kinds of part and the score. It does not receive the better family.

- **Truth.** The reference is the published solution, evaluated with the same score, or that published family optimized with many starts by SciPy. A version counts as positive only if the reference beats the starting family by more than 1 %. Otherwise it is discarded and reported.
- **Found.** The tool reports a missing kind and, with the allowed count of free numbers, recovers at least 90 % of the improvement of the reference.
- **False alarm.** The tool reports a missing kind in a control. If it is a real improvement, the control was wrong and is listed.
- **Compared with**, on the same score and with the same limit of free numbers: a mixed-variable genetic algorithm (pymoo) with the same evaluations, the usual practice of adding whole free parts with the same evaluations, and Optuna's TPE with the same time.

**Success:** at least 90 % found, at most 10 % false alarms, and more found than the genetic algorithm.

## Test 2: a whole investigation without help

One catalogue per reserved group, with eight questions made of random conditions. Two catalogues per group. The tool chooses the question, proposes the rivals, freezes the rules, searches, audits and concludes. Nobody touches it.

- **Referee.** Written apart. It attacks the final conclusion with ten times the evaluations, other seeds and SciPy's optimizers, on the finest mesh.
- **Correct.** The conclusion, advantage or no advantage, agrees with the referee, and the reported gain is within one percentage point of the referee's or within a tenth of it.
- **Choice.** The gain of the chosen question is compared with the mean of its eight questions, all measured by the referee with a smaller budget.

**Success:** at least 90 % correct. A crash or a run without a conclusion counts as wrong.

## Fixed after development and before writing the reserved problems

- Budgets: 100,000 evaluations for `ufd_rivals` and 600,000 for `ufd_investigate`. The other methods of test 1 get the evaluations that the tool really used, and Optuna its time.
- In development the genetic algorithm found as many kinds as the tool, 24 of 24. It uses the description of families written for this tool, with equal, mirrored and usual numbers. A tie would fail the third part of the criterion of test 1, and the criterion stays.
- A second measure is added because of that: in how many versions each method ends with a stronger rival, with ties below 0.1 %.
- The referee of test 2 spends about ten times 600,000 evaluations. The choice is measured with 60,000 per question.
- The first version of `ufd_investigate` was wrong in development: a weakly optimized rival gave false advantages of up to 63 % in one group. The referee and repeated seeds showed it. The search of rivals, the design search and the audit were changed because of that.
- A lucky run is reported but does not block a conclusion, because the scores here are deterministic.

## Second round, fixed before running it

**First round.** Test 1 passed: 51 of 52 found, no false alarm in 27 controls, 42 for the genetic algorithm. Test 2 failed: 31 of 36 correct, 86.1 %, and the criterion was 90 %.

- Corrections to the test, not to the tool. The referee ignored the rival of the tool, which was sometimes stronger than its own and is as valid; now the strongest of both counts. It searches on the mesh before the finest and settles and measures on the finest, because the finest alone would have taken many hours. It stopped once with an error caused by the simplification of a design at the edge of a rule, and went on without that design.
- The five errors: two weak searches of the design (coils, sampling), one weak rival that gave a false advantage of 7.3 % (quadrature), one rival slightly weak in a correct advantage (transformer) and one open conclusion because the gain changed with the mesh (coating).

**Changes.** After the first searches, the design and the rivals answer each other until neither improves in three rounds. Families with twice the numbers of a rival are a ladder towards the free design. Both searches also use covariance adaptation from the best known point. If the finest mesh changes the gain, both are settled and measured on it. A design at the edge of a rule no longer stops the tool. The limit goes from 600,000 to 3,000,000 evaluations.

**Cases.** The same 18 groups with new numbers: versions 3 to 5 for test 1 and catalogues 2 and 3 for test 2. The groups have been seen, so this is weaker evidence than the first round. The criteria do not change. The referee keeps its 6,000,000 evaluations, twice the limit of the tool.

## Third round, fixed before running it

**Second round.** Test 1 passed again: 50 of 52 found, no false alarm in 27 controls, 43 for the genetic algorithm. Test 2 failed again, with 28 of 36 correct, 77.8 %. Three were crashes caused by the changes above. Of the other five, four gave the right conclusion with a wrong size of the gain, and one missed an advantage (coils).

**Changes.** The crashes are corrected. The main cause of weak rivals was a missing change: giving a number of one part the value that another part already has. It was added, together with families drawn at random. Several short hunts replace a long one, the effort doubles in each round of the duel, and both the design and the rival are always settled on the finest mesh before concluding.
These changes were chosen with the cases of the first two rounds, where coils and one cryogenic case still fail.

**Cases.** New numbers again: versions 6 to 8 for test 1 and catalogues 4 and 5 for test 2. The criteria do not change. The referee makes twelve hunts of 300,000 evaluations instead of one of 3,600,000, which makes it stronger.
This is the last round. Its result is reported as it comes out, with the two failures before it.

## What this does not test

One Claude model wrote the tools, the list and the problems, and knows the history of these fields. The operations of the tool were designed with that knowledge. The parts are declared by the author of each problem, so a kind of part that nobody declares stays invisible.
A good result shows that the tool rediscovers known kinds of rival, not that it finds new ones. The catalogue of questions is also given.
