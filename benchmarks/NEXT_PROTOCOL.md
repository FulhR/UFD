# Choosing the next experiment: protocol (written 2026-12-30, before any run on the test set)

`tools/ufd_next.py` looks at the results so far and says which calculation or experiment to do next.

**The test.** Real campaigns whose settings were all measured by their authors, collected in
[matsci-bo-bench](https://github.com/PriorLabs/matsci-bo-bench) (NeurIPS 2026 workshop). A program sees two random results and picks the others one by one.
The repository gives every choice of 56 programs with the same starts, among them 35 Gaussian processes built with BoTorch and the trained network
TabPFN-3, the best of that study. Our program uses the same starts, so nothing of the rivals has to be run again.

- **Development**: the five materials campaigns of Liang and others (2021). Used freely to choose the method.
- **Test, once**: the ten chemistry campaigns of Olympus (2021), 100 seeds, from 5% to 50% of each pool measured. No result of ours on them has been seen.
- **Score**: that of the authors. The best value found, scaled in each campaign from the worst to the best of the 56 programs, averaged between 5% and 50%
  and over the ten campaigns.

**Goals.**

- **N1** The score is at least that of the best BoTorch program of the 35, chosen by the authors after seeing the results. A stricter rival than the default.
- **N2** Better than the default BoTorch choice (GP-ARD-EI) in at least 7 of the 10 campaigns.
- Reported without a goal: the distance to the best TabPFN.

**Use.** The second round of NEW_MATTER calculated 1,249 crystals in random order inside a list ranked by probability. We replay it: how many calculations
does the program need to find 80% of the ones at 20 meV per atom or more below the best mixture?

- **N3** At most half of what the ranking by probability needs, mean of 20 starts.

Development of N3 uses only the first round (197 crystals).
