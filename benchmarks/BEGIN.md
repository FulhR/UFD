# Can UFD begin by itself?

`tools/ufd_begin.py` takes an ordinary simulator and a description, and writes the problem that UFD needs: goal, rules, kinds of part and ranges. It has to say what it cannot know instead of inventing it.

**Answer: not reliably yet.** In five rounds with new problems it never met its targets for recovering facts, naming what is missing and giving a good start. It improves, and it seldom states something false, but a person has to review the plan. [Protocol](BEGIN_PROTOCOL.md), written before each round.

| Measure | Target | Round 1 | Round 2 | Round 3 | Round 4 | Round 5 |
|---|---|---|---|---|---|---|
| New problems | | 8 | 8 | 8 | 12 | 12 |
| Who reads the description | | the tool alone | an agent | an agent, one correction | same | same |
| Facts recovered | 90% | 12 of 65 (18%) | 35 of 59 (59%) | 41 of 52 (79%) | 83 of 97 (86%) | 90 of 105 (86%) |
| Missing fact named | 90% | 4 of 8 | 5 of 8 | 6 of 8 | 8 of 12 | 8 of 12 |
| As good a start as the problem written by hand | 80% | 0 of 8 | 0 of 8 | 3 of 8 | 3 of 12 | 6 of 12 |
| False facts | at most 2% | 14 of 37 (38%) | 2 of 71 (2.8%) | **0 of 75, met** | **2 of 165 (1.2%), met** | 4 of 174 (2.3%) |

Before the correction, the first claims gave 40, 76 and 80 facts in rounds 3, 4 and 5, and 4, 8 and 7 missing facts named.

In round 4, problem 33 is close to one of round 2. Without it: 75 of 89 facts, 7 of 11 missing facts, 2 of 11 good starts and 2 false of 150.

In round 5, three of the four false facts are the right number under another name: the simulator calls the thickness of a ply `t` in its code and "thickness" in its comments. They count as false because the protocol compares names. The fourth, in an incomplete description, is a real addition of the agent: a limit that the text did not state.

## What failed

Each round failed on ways of writing that the earlier problems did not have. That is the main result: 48 problems have not been enough to cover how people write simulators.

- **Round 3.** Classes of parts seen only through two calls, results fixed exactly (a ratio of 25), sizes that must be scaled together, and ranges that shrank around a poor first design.
- **Round 4.** The tool refused readings that were right but not written word for word, such as "4 m on either side". It read "30 milliohm" as 30. It missed a kind of part that only works beside another one. The search preferred designs that broke the rules.
- **Round 5.** Parts unpacked inside the loop, 8 kHz used as 8 in the first trial call, a name given in a comment, and parts that lost their own limits after sharing a fixed total.

## The same problems with the corrected tool

**This is not evidence that it works on new problems**, because these cases were used to correct it. The claims are the last ones of each round, written for the tool of that moment.

| Measure | Round 2 | Round 3 | Round 4 | Round 5 |
|---|---|---|---|---|
| Facts recovered | 58 of 59 | 52 of 52 | 86 of 97 | 98 of 105 |
| Missing fact named | 8 of 8 | 8 of 8 | 9 of 12 | 7 of 12 |
| As good a start | 7 of 8 | 7 of 8 | 3 of 12 | 6 of 12 |
| False facts | 0 of 107 | 0 of 91 | 0 of 168 | 1 of 186 |

The false facts of round 5 fall partly because the laminate panel is now refused: the tool uses the name in the comment and the old claims say `t`. That case started before and does not start now. The cooling line improves from 0 to 8 facts of 10, but it does not start either, for the same reason.

## Not solved

- **Hard starts.** The uniform-field coils of round 3 reach about half of the problem written by hand, and it changes with the seed. With the claims of round 4, the microphone array does not start at all, because two of its facts are refused.
- **Limits that do not show.** If the goal has a best value at a strange size, the tool shows the size and does not stop. In a wall without its height, the least stone is a very low wall.
- **False alarms.** It stops in the mooring line of round 5 and says that a rule is missing, although the description is complete. In the constant-phase network it asks how much "the same total capacitance" is, instead of accepting it as a comparison.

## Limits

- 8 or 12 problems per round are few: one more or less changes a percentage by 8 to 12 points.
- The same Claude model wrote the tool, the problems and the claims, although each agent worked without seeing the others. Problems written by people may be harder.
- The first round should have had 16 problems. A safety filter stopped the agent that was writing the other 8, on subjects such as medicine and energy. We did not ask for that content again, so those fields are not tested in any round.
- The third round was announced as the last one. The fourth and the fifth came after a new change, so a target met only there is weaker evidence. Every round is reported here.
- Before the checks of the tool, the agents made 0 false claims of 96, 0 of 84, 1 of 162 and 9 of 180 in rounds 2 to 5.
- In round 1 the problems by hand of the water main, the silencer and the low-pass filter used the level of detail as the number of points. We corrected them to the usual number afterwards. No case of that round reached the search, so its result does not change.
- "As good a start" compares short searches of 60,000 evaluations with one seed. Runs with two seeds on earlier cases differ by some percent in several problems. Rounds 4 and 5 used different versions of the search, before and after PR 50.

## Reproduce

~~~sh
python -m benchmarks.begin run --cases benchmarks/begin_cases/fifth --out fifth.json      # current tool
python -m benchmarks.begin report benchmarks/begin_results/fifth.json                     # the official result
~~~

The official results were measured with the tool of commits `89d7bac`, `39a67a1`, `96caaa6`, `2dab341` and `f6e1796`. `first_claims_*.json` are the claims before the correction, where it changed something. SciPy is needed for the search with rules.
