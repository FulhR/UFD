# Problems that cancel errors

**Question.** Why did UFD fail with coils when it investigated alone, and does the correction work on other problems?

**Answer.** Goal met. In 18 reserved cases of six new fields the new version is right in **17** and the published one in **6**. The new version needs the signed error of each point. Without it, it is right in 8.

**Correction, 2026-12-28.** The [final engine](TWO_KINDS.md) found a stronger rival in `springs 2`: the gain is 53.7%, not 84.0%. With it the count of the new version falls from 18 to 17. The table below keeps the figures as first judged. The final engine is also right in 17, with `springs 0` wrong ([rows](cancellation_results/again.json)).

[Protocol](CANCELLATION_PROTOCOL.md) · [Program](cancellation.py) · [How to use it](../universal-form-discovery/references/AUTONOMY.md)

## Why coils failed

1. **Narrow valleys.** The score only told the largest error of the field, not where it was. For four coils of one radius the old search needed about 150,000 evaluations to reach the best arrangement. With the signed errors a few hundred are enough.
2. **A coarse mesh that is fooled.** Six coils can pass exactly through 12 points and fail between them.
3. **Pairs that were never repeated.** Going from one mirrored pair to two needed several changes at once.
4. **A conclusion without support.** UFD said "no advantage" although its searches from nothing did not even reach the best simple rival.

## What changed

- A problem can give `errors`. Each step solves a damped least-squares problem, and then the largest errors get more weight. It uses the methods of Levenberg, Marquardt and Lawson, which are not new. Standard library only.
- If a design scores differently on the next mesh, the search moves to that mesh.
- A group of parts that share numbers can be repeated with its own ties.
- In the fourth case the conclusion is "undecided".

## Result

| Version | Correct | Wrong verdict | Mean time |
|---|---|---|---|
| New, with `errors` | **18 of 18** | 0 | 89 s |
| New, only the score | 8 of 18 | 0 | 53 s |
| Published, only the score | 6 of 18 | 1 | 36 s |
| Published, the errors as `terms` | 7 of 18 | 1 | 143 s |

The goal was at least 15, and at least 4 more than the published version with the score.
The published version with `terms` received the same information, so most of the difference comes from the method. The wrong answers of the other versions are mostly wrong sizes: they find an advantage and measure it badly.

In 6 of the 18 cases, one of each field, a design has two parts at most. In five of them nothing is to be won, and all versions are right there.

**Coils, already seen.** With `errors`, the six catalogues of the [earlier test](AUTONOMY.md) give six right verdicts, five of them also with the right size. Before, the six verdicts were "no advantage" and all were wrong.

**Other subjects.** With only the score, 16 other subjects of the earlier test keep their conclusion, one catalogue each. The simple warning of point 4 appeared only with coils. Later it also appeared, wrongly, in four problems with `terms` where nothing is to be won. The search from nothing was then [made stronger for them](TWO_KINDS.md).

## Corrections to earlier figures

The referee of the [earlier test](AUTONOMY.md) was weak with coils too. In the first question the best design known had 6.19 digits of uniformity. SciPy with the signed errors reaches 8.80, against 6.29 for the best simple rival.
Two coil conclusions that counted as right were wrong. The rounds are 30, 27 and 33 of 36, and not 31, 28 and 33. Later all the other subjects were [judged again too](AUTONOMY.md) with a stricter referee, and the rounds are 27, 26 and 32.

## What it does not show

- **More information.** The author of the problem must write the errors with their signs. With only a score, these problems remain hard.
- **Chosen fields.** All six cancel an error over a range, where the change should help most.
- **One author.** The same Claude model wrote the engine, the fields and the referee. The referee shares no code with the engine.
- **Best known, not proved.** The truth is the best design and the best rival that any search found.
- **No discovery.** Nothing here is a new design for its field.
- **Not separated.** This version also has the changes for [opposite parts](TWO_KINDS_PROTOCOL.md), measured apart.

## Reproduce

~~~sh
pip install scipy
python -m benchmarks.cancellation check
python -m benchmarks.cancellation run --engine . --form errors --out again.json        # about 8 minutes with 4 cores
python -m benchmarks.cancellation report benchmarks/cancellation_results/referee.json benchmarks/cancellation_results/errors.json benchmarks/cancellation_results/published.json benchmarks/cancellation_results/published-terms.json benchmarks/cancellation_results/score.json
~~~

SciPy 1.18.1 and Python 3.13 were used. The published version is commit cf575a7. The engine measured is commit dfba222.
