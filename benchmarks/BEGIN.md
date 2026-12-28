# Can UFD begin by itself?

`tools/ufd_begin.py` takes an ordinary simulator and a description, and writes the problem that UFD needs: goal, rules, kinds of part and ranges. It has to say what it cannot know instead of inventing it.

**Answer: not reliably yet.** It missed its targets in three rounds with new problems. What it does well is not invent: in the last round none of the 75 facts that it gave was false. [Protocol](BEGIN_PROTOCOL.md), written before each round.

| Measure | Target | Round 1 | Round 2 | Round 3 |
|---|---|---|---|---|
| Who reads the description | | the tool alone | an agent, one attempt | an agent, one correction |
| Facts recovered | 90% | 12 of 65 (18%) | 35 of 59 (59%) | 41 of 52 (79%) |
| Missing fact named | 90% | 4 of 8 | 5 of 8 | 6 of 8 |
| False facts | at most 2% | 14 of 37 (38%) | 2 of 71 (2.8%) | **0 of 75, met** |
| As good a start as the problem written by hand | 80% | 0 of 8 | 0 of 8 | 3 of 8 |

Each round had 8 problems that the tool had not seen: 24 in all. In round 3 the first claims, before the correction, gave 40 of 52 facts, 4 of 8 missing facts and 0 false of 73.

## What failed in round 3

- **Storm basin (8 of the 11 facts lost).** The tool did not see the classes of the parts when a helper calls another helper, so it could not call the simulator.
- **Gearbox and achromat.** The text fixes a result exactly, a ratio of 25 or a focal length of 500 mm. A penalty made the search too hard.
- **Canal.** The size of the section can be set aside only if width and depth are scaled together, and the tool tried one number at a time.
- **Field coils.** A first look found one coil at the centre, and the range of the position shrank around zero.
- **Catalyst bed without its depth limit.** The pressure drop keeps falling a little with ever larger beds and pellets, and the corrected tool proposes one 38 km deep. It shows the size as something to confirm, but it does not stop. This is not solved.

## After the corrections

The same files, run again with the corrected tool. **This is not evidence that it works on new problems**, because these cases were used to correct it.

| Measure | Round 2 problems | Round 3 problems |
|---|---|---|
| Facts recovered | 58 of 59 | 52 of 52 |
| Missing fact named | 8 of 8 | 7 of 8 |
| False facts | 0 of 107 | 0 of 92 |
| As good a start | 7 of 8 | 7 of 8 |

Field coils still start badly: 3.4 against 5.2 for the problem written by hand, and 7.09 is possible with mirrored coils. The protocol said that the third round was the last one of this change, so there is no fourth until someone supplies problems.

## Limits

- 8 problems per round are few: one more or less changes a percentage by 12 points.
- The same Claude model wrote the tool, the problems and the claims, although each agent worked without seeing the others. Problems written by people may be harder.
- The first round should have had 16 problems. A safety filter stopped the agent that was writing the other 8, on subjects such as medicine and energy. We did not ask for that content again, so those fields are not tested.
- The agents made no false claim among 96 in round 2 and 84 in round 3. The checks of the tool therefore did not have a wrong reading to catch in these tests.
- In round 1 the problems by hand of the water main, the silencer and the low-pass filter used the level of detail as the number of points. We corrected them to the usual number afterwards. No case of that round reached the search, so its result does not change.
- "As good a start" compares short searches of 60,000 evaluations with one seed.

## Reproduce

~~~sh
python -m benchmarks.begin run --out third.json                                          # third round, current tool
python -m benchmarks.begin run --cases benchmarks/begin_cases/second --out second.json
python -m benchmarks.begin report benchmarks/begin_results/third.json                     # the official result
~~~

The official results were measured with the tool of commits `89d7bac`, `39a67a1` and `96caaa6`. `first_claims_*.json` are the claims before the correction, in the folders where it changed something. SciPy is needed for the search with rules.
