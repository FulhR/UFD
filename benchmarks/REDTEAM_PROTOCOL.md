# Red team, protocol fixed before the blind cases exist

This file and the tool are committed before the program that hides mistakes is written. The tool is not changed after that. Mistakes in the program that hides them may be corrected, and are listed.

**Question.** Does `ufd_redteam` find by itself the mistakes that until now Claude found by hand?

**1. History.** Six real mistakes of this repository, as they were and corrected. Four are computed again: a rival tied to the grid, a coarse mesh, a strip of 0.1 degrees between the tested points and wires that cannot be wound.
Two use stored values: the simulator of positrons and the openings of the cage. The tool was written with these cases in view, so they only show that it works. Success: the right check flags the six, and passes the six corrected ones.

**2. Blind cases.** Six fields that the tool has not seen: shaped beams, cooling fins, fastest slides, vibration dampers, optical coatings and stock control. Each has its own model, rival and rules, with random numbers.
Seven kinds of mistake are hidden, one per case: weak rival, coarse mesh, wrong simulator, failure between tested points, impossible to make, unfair rule and lucky run. Every field has four cases per kind and eight clean cases, when the kind makes sense in it.
A separate, denser calculation confirms that each hidden mistake removes at least 20 % of the claimed gain or breaks a limit, and that a clean claim loses at most 3 %.

**Success.** At least 90 % of the hidden mistakes flagged by the right check, and at most 10 % of the clean cases with any error. Both, over all fields. Results by kind and field are reported.

**What this does not test.** The author of a case must supply the functions: other meshes, known results, limits as functions of a point. The tool reports what is missing as not checked. It cannot notice an effect that nobody wrote down.
One Claude model wrote the tool and the cases, so real mistakes may be harder than these.

## Second round, fixed before running it

The first round flagged 148 of 152 mistakes and no clean case. The four that escaped were wrong simulators: the second method measured the rival that the wrong program had chosen, which was a weak one.
The tool now optimizes the rival with the second method too. Because those cases were seen, the changed tool is measured once on new numbers, from 100 on, with the same criterion.

## Third round, fixed before running it

The tool was used on a real design, a magnetic nozzle, by another session that did not write it. It strengthened the rival in one case, and four defects appeared.

**Changes to the tool.**

- A slow second method is announced and can have its own number of evaluations.
- Each check is saved as soon as it ends.
- A rival that is stronger only with the coarse mesh no longer counts, and the finest mesh uses the best of both rivals.
- A new check, `samples`, measures both designs with data that the search did not use. Without data it is reported as not checked.
- Numbers of the rival that end at the edge of their bounds are named.

**Cases.** New numbers, from 200 on, for the seven earlier kinds of mistake and the clean cases. In addition, a design adjusted to its own two scenarios, with four cases per field, and clean cases with sixteen scenarios, four per field.
The program that hides this new mistake is written after this commit. Every case declares the scores without a sample as such.

**Criterion.** As before, over all the cases: at least 90 % flagged by the right check and at most 10 % of clean cases with any error. The result of `samples` is also given apart, because it is the only new evidence about new abilities.

**Not tested.** The tool still cannot notice that the whole family of rivals is too small. The author must run it with each family.

## Fourth round, only for new data, fixed before running it

The third round met the criterion, but its four false alarms were all in the new check: 4 of the 19 clean cases with scenarios. Two causes were found. The tool took 24 new scenarios as exact, when they are noisy too.
In one case the program that builds the cases had not optimized its rival well, so that case was not clean.

**Changes.** With three samples or more, the tool estimates their noise. A loss inside twice the standard error is reported as not checked. The generator gives the 24 scenarios in 8 groups and optimizes the rival from four starts.

**Cases.** Numbers from 300 on: only the kinds with scenarios, eight cases of each per field.

**Criterion.** At least 90 % of the adjusted designs flagged by `samples`, and at most 10 % of the clean ones with any error. The share of cases left undecided is reported.
