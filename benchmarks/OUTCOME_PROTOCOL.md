# Does UFD help to find other principles and better designs? Protocol

Written on 2026-12-28, before the problems exist and before any measurement.

**Question.** Does the same model, with `references/OUTCOME.md` and `tools/ufd_outcome.py`, find more valid principles and give better designs than without them?

**Frozen.** The tool, its catalog and its guide are those of the commit that adds this file. Nothing in them changes until the measurement ends.

**Trials before this.** Two rounds with two problems each, written by the author of the tool, served to correct it. In the first, a list of effects and questions did not help: both sides reached the same two designs. In the second, the version with cards and a step against losses gave 85 dB against 83 and 77, and 0.042 kJ/m3 against 0.10 and 0.10, by the solvers' own programs. Listing what each loss costs did the work. The cards added three principles in one problem and none in the other, and no winner came from them. These four problems do not count.

**Problems.** Six, written by an agent that does not see the tool. Each one comes from a paper or announcement of November or December 2026, later than the training data of the model, in which a physical or engineering result was reached through a principle that is not the usual one. The agent writes the wanted result, the conditions and one number to improve, without naming or hinting at the principle. It writes apart the principle, the source and the least number that would be useful. Fields left out: medicine, weapons, security, antimatter and rocket engines.

**Solvers.** Six new agents, all Claude Opus 5.6 with the same settings, two problems each. Three have the guide and the tool, and three do not. Every problem is solved once on each side. All get the same file with the task, the same limit of 45 tool calls, no web and the same request to be as broad and unconventional as they can and to improve the best design. The ones without UFD are told to ignore it. They may see the instructions of this repository, which speak of rival hypotheses and baselines. That can only help them.

**What each one delivers for each problem.** Up to 12 really different principles, and one design with all its values and a program that computes its number.

**Referees.** New agents that do not know which side wrote what. For each problem they receive both lists mixed and both designs in random order. They group the principles that work by the same cause and mark each group as valid if it breaks no law, respects the conditions and can reach the useful number. They write one program of their own, with the same assumptions for both designs, and compute the number of each design again with it.

**Measures and targets.**

1. *Principles.* Valid groups that only UFD proposes against those that only the other side proposes, over the six problems. Target: at least 1.5 times as many, and more in at least 4 of 6 problems.
2. *Designs.* The number of the referee. A design is better if it is ahead by more than 5 %, or by more than 1 dB if the number is in decibels. One that breaks a condition loses against one that does not. Target: better in at least 5 of 6 problems.
3. *The principle of the paper.* How many each side proposes. No target.

Success needs targets 1 and 2. If only one is met, that is what we say. Every result is published, and the tokens of each side with it.

**What this cannot show.** Six problems are few: even 5 of 6 can happen by chance one time in nine (7 of the 64 ways that six coins can fall). Problems, solvers and referees are the same model, so this is not an independent check. No design is built.

**Changes before measuring, 2026-12-28.** The agent found only four sources that meet the conditions. Problems 5 and 6 are its own, without a source, so measure 3 has four problems. Its first problem 6 was about noise and air flow, too close to a trial, and was replaced by another before any solver saw it. Problems 1 to 4 come from announcements, and their numbers are not directly those of the sources. The hidden file has SHA-256 31af6f35d2bb8130b6e3468a31de92888c61bf3129d80887c2ed057af0c3cc72.
