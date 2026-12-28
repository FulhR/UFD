# Missing rivals and whole investigations

**Questions.** Can UFD notice that a whole kind of rival is missing? Can it go from a list of questions to a correct conclusion with no human correction?

**Answers.** To the first, yes: it passed in three rounds. To the second, only at the third attempt: 86.1%, 77.8% and then 91.7% correct, with 90% required. The third round is one pass after two failures, on subjects already seen, so it needs confirmation on new subjects.

[Protocol of the three rounds](AUTONOMY_PROTOCOL.md) · [How to use both tools](../universal-form-discovery/references/AUTONOMY.md)

**Correction, 2026-12-28.** The referee was weak with coils. Two coil conclusions that counted as right were wrong, so the rounds are 30, 27 and 33 of 36. The tables below keep the figures as they were judged. The cause is corrected for problems that give their errors: [17 of 18 in six new fields](CANCELLATION.md), after a later correction.

## Rivals that are missing

18 subjects written after the tool was frozen, from coils to doses and prices. The tool receives a simple family of designs, such as one beam of constant height. It does not receive the better kind that the literature knows. A kind counts as found if it recovers at least 90% of the known improvement with the same count of free numbers.

| Round | UFD | Genetic algorithm (pymoo) | Adding whole parts | Optuna, same time | False alarms of UFD |
|---|---|---|---|---|---|
| 1, unseen subjects | **51 of 52** | 42 | 36 | 29 | 0 of 27 |
| 2, new numbers | **50 of 52** | 43 | 35 | 31 | 0 of 27 |
| 3, new numbers, final tool | **52 of 53** | 47 | 36 | 28 | 0 of 27 |

The criterion was 90% found, at most 10% false alarms and more found than the genetic algorithm. It is met in the three rounds. The genetic algorithm and the practice of adding parts had the same number of evaluations.
Against the genetic algorithm in round 3, the strongest rival found is better in 23 versions, equal in 30 and worse in none. In rounds 1 and 2 it is worse in two and one.
All the misses are pairs of coils that should become four. Five versions were discarded because the known kind gained less than 1%, as the protocol says.

**In development** the genetic algorithm tied, 24 of 24. It already uses the description of families written for this tool, with equal, mirrored and usual numbers.

## Whole investigations

Two catalogues of eight questions for each of the 18 subjects. The tool chooses a question, looks for rivals, freezes the rules, searches, audits and concludes. A referee then attacks the conclusion with more evaluations, other seeds, SciPy and pymoo. A conclusion is correct if the referee agrees and the size of the gain is right.

| Round | Correct | Right verdict, whatever the size | Correct when an advantage exists | Correct when none exists |
|---|---|---|---|---|
| 1, unseen subjects | 31 of 36 (86.1%), **fails** | 32 | 9 of 13 | 22 of 23 |
| 2, new numbers | 28 of 36 (77.8%), **fails** | 32 | 8 of 13 | 20 of 20 |
| 3, new numbers, final tool | 33 of 36 (91.7%), **passes** | 34 | 13 of 16 | 20 of 20 |

The last two columns of round 2 leave out three crashes. In that round four sizes were also wrong.

- **How firm the pass is.** The 95% interval of 33 of 36 goes from 78% to 98%, so a true rate below 90% is not excluded.
- **How hard the test is.** In round 3, always answering "no advantage" would be right in 20 of 36. When an advantage exists the tool is right in 81%, not 90%.
- **Errors of round 3.** Two advantages of coils missed (12.3% and 2.6%) and one size too large (sampling, 7.2% against 5.3%). None of the 14 advantages it announced was false. Round 1 had one false advantage in 11, of 7.3%.
- **Choice of question.** In round 3 the chosen question has more room than the average of its catalogue in 18 cases, less in 3 and the same in 15.
- **Time.** 53 seconds per investigation on average in round 3, 176 at most. The scores are simple formulas.

Between rounds the tools were changed because of the failures. The main causes were weakly optimized rivals and a change that was never tried: giving a number of one part the value that another part already has. The referee was corrected after round 1 and made stronger before round 3.

## A real mistake

Our [nozzle for an antimatter engine](ANTIMATTER_NOZZLE.md) once had one cone as its rival, and a cone in two parts was better. An earlier version of the tool, with 8,000 to 12,000 evaluations of that slow program, found a better kind by itself in cases A and C and in one of the seeds of case B.
In case C its rival, 0.8906, beats the one made by hand, 0.8876. In case B it found nothing better in the other seeds. With a slow program too few families fit, and the tool says so. This case was already known when the tool was written.

## What it does not show

- **No discovery.** The tool rediscovers known kinds of rival. Nothing here is new to its field.
- **One author.** The same Claude model wrote the tools, the subjects and the referee, and it knows the history of these subjects. The referee shares part of the search code, although it adds other optimizers.
- **Subjects seen twice.** Only round 1 used unseen subjects. Rounds 2 and 3 have new numbers, and the tool was improved with the earlier failures.
- **The author still decides a lot.** The questions, the score and the kinds of part are given. A kind that nobody declares stays invisible.
- **Coils remain weak.** They fail in all rounds of the second test and are the only misses of the first.

## Reproduce

~~~sh
pip install scipy pymoo optuna
python -m benchmarks.autonomy report benchmarks/autonomy/alone-3.json            # any stored result
python -m benchmarks.autonomy rivals --first 6 --out rivals-again.json
python -m benchmarks.autonomy alone --first 4 --out alone-again.json             # more than an hour with 4 cores
~~~

Optuna depends on the speed of the machine. Rounds 1 and 2 used earlier versions of the tools, which are in the history of the repository.
All data: `benchmarks/autonomy/`, with `rivals.json`, `rivals-2.json` and `rivals-3.json` for the first test and `alone.json`, `alone-2.json` and `alone-3.json` for the second.
