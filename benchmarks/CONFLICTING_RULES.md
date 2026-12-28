# Rules that conflict: does showing them to UFD help?

**Answer.** The goal was **not met**. With the rules as constraints UFD is right in **17 of 18** new cases, above the 15 required, but without them it is right in **18 of 18**. The new problems were too easy to show a difference in the conclusions.

**Correction, 2026-12-28.** A [later version](TWO_KINDS.md) found a stronger rival in `antenna 0`: the gain is 2.4%, not 4.2%. With it these figures would be 16 and 17 of 18. The later version is right in the 18, which it had already seen ([rows](conflicting_results/again.json)).

[Protocol](CONFLICTING_RULES_PROTOCOL.md), fixed before the problems were written · [Program](conflicting.py) · [All rows](conflicting_results/first.json)

## Results

| | With `terms` | Without |
|---|---:|---:|
| Correct conclusions, of 18 | **17** | **18** |
| Cases where design and rival both equal the best known | 16 | 7 |
| Worst design, against the best known | 100% | 99.1% |
| Worst rival, against the best known | 99.0% | 99.9% |

The last three rows were not in the protocol and leave out the case that failed. With `terms` the answers are more exact, and take about 1.7 times as long.

- **The failure is a crash.** In one case of doses, SciPy 1.18.1 closed Python. We repeated it with a single call of its SLSQP: it reads outside its memory when the set of active rules becomes empty. It happens in 1.16.3, 1.17.1 and 1.18.1 and not in 1.15.3. The development version of SciPy already contains the correction. The case counts as wrong.
- **What we did about it, after the test.** With the affected versions each trip now runs in a copy of the process, so a crash loses one trip and not the investigation. Where the system cannot copy a process, as in Windows, use SciPy 1.15. The case that failed now ends well: 8.6% with a rival of 0.8093, better than any other found.
- **Where the change does matter.** On [levitation](LEVITATION.md#how-ufd-did-alone), with more numbers and more rules met at once, the same engine reaches 12.3 to 18.2 mm without `terms` and 19.8 to 20.8 mm with them. That case was used to develop the change, so it does not prove that it helps in general.

## Limits

- One Claude model wrote the engine, the problems and the referee.
- In most cases the referee found a weaker rival than UFD, so it adds little: the best known values come mostly from the two versions being compared.
- A fair test of the benefit needs new problems as hard as levitation, where the version without `terms` fails. It was not done.

~~~sh
pip install numpy scipy
export OMP_NUM_THREADS=1
python -m benchmarks.conflicting check
python -m benchmarks.conflicting report benchmarks/conflicting_results/first.json
python -m benchmarks.conflicting run --out new.json    # about an hour with four cores
~~~
