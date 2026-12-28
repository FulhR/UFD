# Protocol: can UFD begin by itself?

Written on 2026-12-28, before the reserved problems exist.

**Question.** UFD needs a written problem: the kinds of part, their bounds, the rules and the goal. Can it write that problem from an ordinary simulator and a description in plain English, and say what it cannot know instead of inventing it?

**Tool.** `tools/ufd_begin.py`. It gives each fact one of four labels: `said` (with the exact words), `measured` (by running the simulator), `proposed` (a choice of the tool, to be confirmed) and `missing`.

## Reserved problems

16 problems written by another agent, which receives only the instructions in `benchmarks/begin_cases/BRIEF.md` and is told not to look at the tool. The tool is committed before the agent starts. Each problem has

- a simulator, which is an ordinary Python function that knows nothing about UFD,
- a complete description,
- a description without one fact that is needed,
- the truth: goal, limits, ranges, counts, whether the order matters, and the missing fact,
- the same problem written by hand for `ufd_rivals`.

## Measures and targets

| Measure | Target |
|---|---|
| Facts of the truth recovered from the complete description | 90% |
| Facts labelled `said` or `measured` that are false | at most 2% |
| Incomplete descriptions where the tool stops and names the missing fact | 90% |
| Complete problems that start and whose best simple rival, scored by the problem written by hand, reaches 99% of the one found from that problem with the same effort | 80% |

A design that breaks a rule of the problem written by hand scores as a failure. The effort is 60,000 evaluations each and seed 0. An error in the truth or in a simulator is corrected only if it can be shown from the files of the case alone, and every correction is listed.

If a target is missed, the result is published as it is. Another round needs new problems by a new agent, and both rounds are reported.

## Limits known beforehand

The agent that writes the problems is the same Claude model as the one that wrote the tool, although it does not see it. The problems have to be written as functions that take the parts as lists, tuples, dictionaries or objects.

---

# Second round

Written on 2026-12-28, after the first result and before the new problems exist.

**What happened.** The agent that had to write problems 9 to 16 was stopped by a safety filter, and we did not ask for that content again. The first round has 8 problems instead of 16. It missed every target: see `begin_results/first.json`.

**What changed in the tool.** Reading free text by fixed rules gave false facts. Now the tool reads by itself only sentences in a plain form. An agent reads the free text and gives claims with their exact words, and the tool checks them. The tool also reads more forms of code and documentation. The first 8 problems were used to correct it, so they no longer count.

**What is measured now** is an agent with the tool, not the tool alone.

- 8 new problems, by a new agent with the same instructions and subjects from the fields of problems 1 to 8 (mechanical, civil, thermal and chemical engineering, optics, acoustics, electronics).
- The claims are written by two other agents that see only the simulator, one of the two descriptions of each problem and `references/BEGIN.md`. Neither sees both descriptions of the same problem, the truth, the problem written by hand or the output of the tool. There is one attempt: a refused claim is not corrected.
- Same targets and effort. The search is compared with the usual level of detail of the simulator, because the problems written by hand use it.
- The false claims of the agents before the checks are also counted, to see what the checks add.

8 problems are few: one more or one less changes a percentage by 12 points. Any result needs confirmation.

---

# Third round

Written on 2026-12-28, after the second result and before the new problems exist. It is the last round of this change, whatever its result.

**What happened.** The second round missed every target too: see `begin_results/second.json`. The two false facts came from the tool ("20 million" read as 20), not from the agents. Most of the facts lost were units that the tool did not find in the documentation of the simulator. When one claim fails, the tool stops, so no complete problem reached a good search.

**What changed in the tool.** It finds units in more styles of documentation, reads scale words such as "million", accepts a limit given in words as `proposed` when the agent explains it (`why`), and no longer narrows the range of one kind of part because a short search hardly used it. The 16 problems of the first two rounds were used to correct it, so they no longer count.

**What is measured now** is the way the tool is meant to be used: the agent sees the answer of the tool and may correct its claims once.

- 8 new problems by a new agent, with the same instructions, subjects different from the 16 earlier ones, and engineering fields as in the second round.
- Two other agents write the claims, under the conditions of the second round. The tool runs once on their first claims, and each agent sees its printed answer and may send a second and last version. If the text does not give a fact, the agent must leave it out.
- The first claims and the second ones are both kept and measured. **The targets apply to the second ones.** The first ones say how much the correction adds.
- A limit given with `why` counts as recovered if it is right and as false if it is wrong, although the plan calls it `proposed`.
- Same targets, effort and comparison.

---

# Fourth round

Written on 2026-12-28, after the third result was published and before the new problems exist. The third round was to be the last one of the first change. This is a new change, aimed at the two failures that were left, and the four rounds are reported together.

**What changed in the tool.**

- It tries a tenth of each size that nobody limits. If the design is better there, it goes on from it. If the goal gets a little worse, by less than 1%, and a larger size is at least as good, it says that a limit is missing. This is for goals that improve a little for ever.
- The ranges close around each better design, and not only once. This is for the coils, whose first ranges were far too wide.
- The corrections made after the third round, which were never measured on new problems.

**What is measured now.** The same procedure, measures, targets, effort and seed as in the third round, with 12 new problems instead of 8, by two new agents (6 each) that do not see each other's work, and two new agents for the claims. The second claims count. The fields stopped by the safety filter in the first round stay out, so the result says nothing about them.

The 24 earlier problems were used to correct the tool and do not count.

**Noted before measuring.** Problem 33, a train of compressor stages and coolers, is too close to problem 15 of the second round, because the agent that wrote it was not told about that subject. It stays, and the result is also given without it.

---

# Fifth round

Written on 2026-12-28, after the fourth result and before the new problems exist.

**What happened.** The fourth round met one target of four again: 2 false facts of 165, but 83 of 97 facts recovered, 8 of 12 missing facts named and 3 of 12 good starts. See `begin_results/fourth.json`. The new problems failed mostly for a common reason: the tool refused readings of the agent that were right but not written word for word, such as "4 m on either side".

**What changed in the tool.**

- A claim may give the number that follows from the words, with its reason (`why`). The plan calls it `proposed`.
- The unit that the agent quotes from the simulator replaces the one that the tool read, and an unknown unit stops the tool. Before, "30 milliohm" passed as 30.
- It finds a kind of part that only works beside another one.
- It looks first for a design that keeps the rules, tries two kinds of part in turns, and looks again at the sizes when the best design moves far.
- It notices that no size is large enough by trying sizes from two to twenty times larger.
- It uses the search of PR 50.

**What is measured now.** The same as in the fourth round: 12 new problems by two new agents, two new agents for the claims with one correction, the same measures, targets, effort and seed. Every limit or condition given with `why` counts as recovered if it is right and as false if it is wrong. The 36 earlier problems do not count, and the fields that the safety filter stopped stay out.

This is the last round of today, whatever its result. Five rounds are reported together: a target met only in the fifth one is weaker evidence than one met at first.
