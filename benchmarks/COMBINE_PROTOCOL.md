# Does calculating every mixture of effects beat the original? Protocol

Committed before the problems are drawn. The original is main at 5b2bd6a: later commits only rename the project.

**What is compared.** The experimental version adds `tools/ufd_combine.py`. It changes no other tool, test or check of the original.

**Problems.** Twelve, drawn by `python -m benchmarks.combine_cases COMMIT`, where COMMIT is the full hash of the commit that adds this file.
They are not looked at before that commit exists. If a problem turns out to be wrong it stays in the table and counts as no win for both.

**Order.**

1. Original. One solver, Claude, follows `references/OUTCOME.md` and writes devices by hand from the same parts, up to ten for each problem.
   It sees their results and the prices of each balance (its largest losses), and then writes up to five more. The file is committed.
2. Experimental. `ufd_combine.py run` alone, without those devices. At most 120 s for each problem.

Both use the same laws and numbers, the same number of kinds of parts, and get the best sizes for the parts that they choose.

**Rivals.** What somebody would buy today, listed in `combine_cases.py` before the draw, each with a battery and a tank. With two products or two sources, every pair side by side.

**Judge.** `judge`, 300 draws of the uncertain numbers, seed 0, sizes chosen again in every draw, and the best of the four strongest rivals in that draw. A loss of 0 to 3% is
drawn for every kind of part beyond two. A device **wins** if its median gain is 10% or more and it is ahead in 90% of the draws or more.

**Target.** The experimental version wins in at least 3 problems more than the original. If not, it is not merged as an improvement.

Also reported, without a target: median gain of one over the other in each problem, and `verify` of every file.

**Limits known before starting.**

- The solver by hand is the author of the tool, has seen the library and 21 practice problems solved by the tool. That favours the original.
- The experimental version searches everything that the solver by hand could write, so in this model it cannot do worse before the draws. The question is whether it finds enough more.
- Cost, size, weight, start and wear are not counted. Of the 67 numbers, 29 were read in a source and 37 are recalled, with wider ranges.
- Practice: with seeds `development`, `dev2` and `dev3` the rivals were too weak in the first two and were made stronger. With the final rivals, the tool won 2 of 10.
