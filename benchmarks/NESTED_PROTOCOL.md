# Protocol: nested formulas

Written and committed before the runs it describes. Results are added in a later commit without changing this text.

A first version was committed a few minutes earlier. Its run was stopped before any result was written, because the unit
tests found that small budgets skipped some changes of variable and that equal forms were not told apart. Both were
corrected, and the runs start again from this version. The laws, seeds, criterion and predictions did not change.

- **Change under test.** Quotients of sums, sums and differences of two variables in place of a variable, two more changes
  of variable (sine and exponential of the target), a larger ordered search and five terms instead of four.
- **Development.** Only the 12 development laws of the first study and its panel of 30, which is now spent. On two new
  seeds of that panel the changed tool recovered 44 of 60 runs. That number is not a result, because the tool was tuned on it.
- **Panel `feynman`, 35 laws.** The remaining equations of the usual Feynman list that are not a single product of powers,
  recalled from memory, so some may be missing. Equations equal in form to one already used were left out. Several are
  close relatives of laws seen in development, such as those with a relativistic root.
- **Panel `other`, 18 laws.** Nested formulas from chemistry, biology, engineering and astronomy, written for this test.
- **Methods.** `evolve` is the changed tool and `previous` the tool before the change, both with 3,000 candidates.
  `previous_long` gets 9,000 candidates, because the changed tool needed about three times as long per law.
  gplearn 0.4.3 gets 20,000.
- **Data, seeds and criterion** as in EVOLVE_PROTOCOL.md: 80 rows, seeds 101 to 105, error below 1e-6 inside the range and
  in ranges 1.5 times wider.
- **Comparison.** Laws recovered in most seeds, on both panels together. A two-sided sign test over laws, on the number of
  seeds recovered, compares `evolve` with `previous_long`.
- **Noise.** `evolve` and `previous` on both panels with 1% noise. Squared error against the true law, compared by law.

Predictions: `evolve` recovers at least 24 of 35 and 8 of 18 laws in most seeds. `previous_long` recovers at most 14 and 3.
The sign test gives p below 0.01. With noise, the changed tool is not worse in the median law.
