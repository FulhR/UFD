# Red team

`tools/ufd_redteam.py` attacks a claimed advantage before you report it. It strengthens the rival by itself and looks for the usual mistakes.

~~~sh
python tools/ufd_redteam.py templates/redteam.example.py --out report.json
~~~

The case is your own Python file, and the tool runs it. Never run a case that you did not write or read. It defines a dictionary `case` with the design, the rival, their scores and whatever else you can supply.
The example claims a beam 26% stiffer than its rival, and the tool finds that the rival was never optimized.

| Check | You supply | It attacks |
|---|---|---|
| `claim` | The claimed gain and both scores | A number that the program does not give |
| `rival` | Bounds for every number of the rival | A rival that was not optimized |
| `mesh` | Finer meshes | An advantage of the coarse mesh |
| `simulator` | Known results, the place of a known optimum, a second method | A wrong program |
| `gaps` | Limits as functions of a point | A limit broken between the tested points |
| `build` | What a design needs in order to be made, and its score once repaired | A shape that cannot be made |
| `rules` | The scores without a rule that you chose | A rule that hurts only the rival |
| `runs` | Scores with other seeds | One lucky run |
| `families` | What a rival can be made of, and its score | A kind of rival that nobody proposed |
| `samples` | Both scores with new particles, scenarios or measurements: better a function that gives as many as needed than a list | A design adjusted to its own data |

## Verdicts

| Verdict | Meaning |
|---|---|
| `stands` | All the checks were made and none found an error |
| `incomplete` | No error, but some checks had no data |
| `overstated` | Part of the advantage is lost |
| `refuted` | The advantage disappears, a limit is broken or the simulator is wrong |

The command returns 0 only for `stands`. Read `not checked` as a gap in the evidence, never as a pass. Report the gain that is left, not the claimed one.

## Good practice

- Fill in `families`. Without it the tool only strengthens the numbers of the rival that you gave. With it, [other kinds](AUTONOMY.md) are tried too, among the parts that you declare.
- If the report says that a number of the rival ends at the edge of its bounds, widen them and run it again.
- Give `samples` as a function when new data can be generated: `samples(k)` returns sample number k, with its own random seed. The tool asks for more until it can decide, up to `samples_budget`. With a fixed list it often has to say that it cannot decide, and how many samples would be needed.
- Each sample must be independent of the others and of the data used by the search. The tool cannot check that.
- If the second method is slow, set `second_budget`. The tool announces long searches, and with `--out` it saves each check in `REPORT.partial`.
- Write the case before the final search, so the checks do not depend on the result.
- Give the rival all its freedom: sizes, positions and orientation. An unchanged textbook design is not a rival.
- The second method must share no code with the first. The same program with another mesh does not count.
- Supply the place of a known optimum and not only its value. A wrong simulator of ours gave the right values and the wrong place.
- Stay away from points where the formulas themselves lose precision, and say how far.

`tools/ufd_reality.py` complements it: it labels an advantage from scores under several physical models.

[Results](https://github.com/FulhR/UFD/blob/main/benchmarks/REDTEAM.md) before `families` was added: all 152 planted mistakes of seven kinds were flagged by the right check in the third round, and 150 of 152 in the second, with no false alarm in 48 clean cases each. The `samples` check flagged all 67 designs adjusted to their own data and none of 57 clean ones when it could ask for new data. With a fixed list of 24 scenarios it flagged 57 and could not decide in 10. It cannot notice an effect that nobody wrote down, and passing it is not a proof.
