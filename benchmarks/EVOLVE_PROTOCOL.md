# Protocol: explainable evolution

Written and committed before the runs it describes. Results are added in a later commit without changing this text.

## Laws

- **Material.** The 30 formulas in `benchmarks/laws.py`: 29 taken from the Feynman Lectures equations that symbolic
  regression studies commonly use, plus the pendulum. The list was written knowing the grammar of the tool, and it
  includes formulas that the grammar cannot express. None of them was run during development, which used 12 other
  laws. The magnitude of a constant field, a product and an inverse-square law are close relatives of development laws.
- **Data.** 80 rows per law, of which the evolver fits 60. Five seeds (101 to 105) that change both rows and search.
- **Methods.** `evolve` (complete), `screen` (only its ordered simplest-first candidates), `breed` (only random founders
  and their children), `ufd_gp` (the genetic programming already in this repository) and gplearn 0.4.3. The first four
  get 3,000 candidates. gplearn gets 20,000.
- **Fairness limits.** Guided children and closed-form pair screening do work that the candidate count does not show,
  so seconds are reported too. `ufd_gp` receives a list of ten constants; the evolver solves its constants.
- **Recovered** means a largest error below 1e-6 of the spread of the true values on 300 fresh rows, and again on 300
  rows from ranges 1.5 times wider (ranges that end at 1 or less are not widened).
- **Second test.** The same with 1% multiplicative noise, judged by squared error against the true, noise-free values.

Predictions: `evolve` recovers at least 12 of 30 laws in most seeds. `ufd_gp` recovers at most 5. `screen` alone recovers
at least 80% of what `evolve` recovers, which would mean that the ordered search matters more than the breeding.

## Loading

- **Material.** The 700 loads of classes BR1 to BR7 (Bischoff and Ratcliff), one 5.87 x 2.33 x 2.20 m container each.
- **Constraints.** Allowed orientations, quantities, and every base completely supported. Every plan passes `check_plan`.
- **Rules.** Bred on 42 generated loads and chosen on 84 other generated loads. Development looked at some public cases
  (indices 0 to 31 of BR1, BR2, BR4 and BR7) to choose the search settings, so a mean without indices 0 to 31 is reported.
- **Methods.** Hand-written rule, first bred rule, and bred plan with 3,000 plans per load.
- **Reference.** Published means for BR1 to BR7 with stability enforced, as collected in the comparative review by Zhao,
  Bennell, Bektas and Dowsland (University of Southampton eprint 364226). The best one there is 94.74%.

Predictions: the bred rule beats the hand rule by at least 1 point. The bred plan reaches 92% to 93.5%. It does not
reach the best published mean.
