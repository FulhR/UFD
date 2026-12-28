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
