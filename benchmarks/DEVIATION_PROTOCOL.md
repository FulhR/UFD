# Hidden deviations: protocol

Written and committed before running any method on the hidden panel. The development panel (four other laws, seed 1) was seen.

**Question.** Given measurements and the accepted theory, does `tools/ufd_deviation.py` find the behaviour that the theory
misses, and does it stay silent when the cause is noise, an instrument or a drift?

**Panel.** `benchmarks/deviation/cases.py`, seed 20261229. 40 laws of physics in which an older theory misses a term, one case
each, and 60 traps where the theory is true: 15 plain, 7 with rare large errors, 8 with understated errors, 12 with an offset or
gain of an instrument, 9 with one bent instrument and 9 with a drift. 35 to 120 rows. The noise is set so that an expert who knows
the complete law would gain 40 to 200 in twice the log-likelihood.

**Rivals.** Cubic splines with an F test, PySR 2.7.3 (200 iterations) and Operon 0.6.2 (one million evaluations). All receive the
offsets, gains and drift, and refuse a deviation whose size differs between instruments. The two formula searches propose with
half of the rows and are tested on the other half at 1%. Splines are tested at 1%.

**Targets, fixed now.**

1. UFD answers `candidate` in at least 32 of the 40 deviations (80%).
2. UFD answers `candidate` in at most 3 of the 60 traps (5%).
3. UFD gives more right answers of 100 than each rival, with p < 0.05 in a two-sided sign test on the cases where they differ.

**Also reported, without a target.** The error of the law against the error of the old theory, inside the range and beyond it.
Any other answer of UFD (`undecided`, `instrument_effect`...) counts as a miss in a deviation and as right in a trap.

**Limits known now.** The same model wrote the tool, the laws and the traps, after writing the grammar. Several laws have a term
that the grammar contains. The noise is relative to the size of the signal in all the cases.

One run. If the code is corrected afterwards, a new seed is used and both results are reported. The laws would then be seen.

## Second round

Written after the first round of UFD and splines, and before running this one. The first use on real supernovae showed that a
correction could rest on very few rows. Two safeguards were added: a correction must live in at least five rows, and it must
survive without the three rows that support it most. Seed 20261230 draws new rows, noise, instruments and traps. The 40 laws are
the same, so this round only checks that the correction did no harm: targets 1 and 2 again, with splines beside it. PySR and
Operon are not repeated.
