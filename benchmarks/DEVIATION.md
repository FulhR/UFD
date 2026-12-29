# Hidden deviations and real data

`tools/ufd_deviation.py` compares measurements with the accepted theory and looks for behaviour that it does not explain.
[Protocol](DEVIATION_PROTOCOL.md), committed before the runs. [Guide](../universal-form-discovery/references/DEVIATION.md).

**In short:** targets 1 and 2 were met and target 3 was not. An ordinary spline test detects deviations as well as this tool. The law
that the tool gives is closer to the truth than the one of any rival. On real data it found known effects by itself, and **nothing new**.

## Hidden test

40 laws with a missing term and 60 traps where the theory is true.

| Method | Found (target 32) | False alarms (target 3) | Right of 100 | Only UFD right / only the rival | p | Median seconds |
|---|---:|---:|---:|---:|---:|---:|
| **UFD** | **35** | **2** | **93** | | | 0.7 |
| Splines | 36 | 2 | 94 | 3 / 4 | 1 | 0.005 |
| PySR 2.7.3 | 27 | 1 | 86 | 11 / 4 | 0.12 | 42 |
| Operon 0.6.2 | 20 | 1 | 79 | 16 / 2 | 0.001 | 4.8 |

Target 3 asked for p < 0.05 against each rival, and only Operon falls. PySR and Operon had to keep half of the rows to test their
formula, because they do not calculate how often chance does as well.

**Quality of the law.** Error of the law divided by the error of the old theory, in the cases that both methods found. This
comparison of pairs was not in the protocol.

| Rival | Cases | Inside the range, UFD / rival | UFD closer | Beyond the range, UFD / rival | UFD closer |
|---|---:|---:|---:|---:|---:|
| Splines | 32 | 0.22 / 0.30 | 26 (p = 0.0005) | 0.29 / 1.12 | 25 (p = 0.002) |
| PySR | 25 | 0.21 / 0.31 | 19 (p = 0.015) | 0.28 / 0.38 | 17 (p = 0.11) |
| Operon | 20 | 0.24 / 0.79 | 19 (p < 0.001) | 0.32 / 0.77 | 15 (p = 0.04) |

**Second round**, after protecting the search from single rows, with new data and the same laws: UFD finds 35 of 40 with no false
alarm in 60, and splines 38 of 40 with one.

## Speed

| Search of pairs of terms | Pairs per second |
|---|---:|
| `ufd_evolve.py`, with its table ready | 8 million |
| `ufd_deviation.py`, one thread | 560 million (about 70 times) |
| `ufd_deviation.py`, four cores | 1,900 million (about 240 times) |

The fast search uses single precision. In 244,650 pairs the share explained differs from double precision by at most 0.000008. The best
forms are always fitted again in double precision. The comparison is only of this step: `ufd_evolve.py` itself is not faster. Run it with
`python -m benchmarks.deviation.speed`.

## Real data

`python -m benchmarks.deviation.real` reads the public files. Each search tried up to 8 million hypotheses, each repeated on 400
shuffled copies.

| Data | Theory given | What it found | Known? |
|---|---|---|---|
| 1,580 supernovae, Pantheon+ | A universe with matter only | It is not enough. The missing term dims distant supernovae | Yes: the accelerated expansion |
| The same | Matter and a cosmological constant | It is enough, with 33.2% of matter (published: 33.4 +- 1.8%) | Yes |
| The same, with the galaxy, the light curve or the direction in the sky | The same | Undecided: chance 0.5% and 1%, but 3% and 2.5% once each survey has its own offset | |
| 1,498 supernovae, DES-Dovekie | The same | Those in galaxies above 10^10.71 solar masses are 0.042 +- 0.009 mag brighter than expected | In part, see below |
| 2,403 measured nuclei, AME2020 | A liquid drop | In eight rounds of two terms, peaks at 123.5, 50.6, 81.0, 29.9 and 14.6 neutrons and at 50.1 and 28.4 protons, among other terms. The typical error falls from 3.06 to 0.90 MeV | Yes: close to the magic numbers 126, 50, 82, 28 and, for the protons, 50 and 28 |

**The candidate in DES was not confirmed.** With the form fixed, 1,377 supernovae of Pantheon+ outside DES give -0.005 +- 0.010 mag.
The brightness of supernovae is known to depend on the mass of their galaxy, and the published correction uses a step at 10^10.
[A study of September 2026](https://arxiv.org/pdf/2609.05321) already notes that the step may lie slightly higher. So it is most likely
a correction that needs adjustment and not new physics.

The nuclear terms describe the measured nuclei. They are not a theory, and some of them make no sense far from the data.

## Limits

- The same model wrote the tool, the laws, the traps and the rivals' settings. Several laws have a term that the grammar contains.
- `chance` covers one run. Here seven real searches were made, so a single 1% would mean little.
- With one instrument, its error cannot be told from a discovery, and the tool says so.
- Errors in `x`, results with several outputs and theories in the form of differential equations are not covered, unless the user solves them.

Sources: [Pantheon+ data](https://github.com/PantheonPlusSH0ES/DataRelease) · [Pantheon+ constraints](https://arxiv.org/abs/2202.04077) ·
[DES-Dovekie](https://github.com/des-science/DES-SN5YR) · [AME2020](https://www.anl.gov/phy/atomic-mass-data-resources), read from
[periodictable](https://pypi.org/project/periodictable/) · [PySR](https://github.com/MilesCranmer/PySR) · [Operon](https://github.com/heal-research/pyoperon)
