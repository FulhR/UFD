# New stable matter: protocol (written 2026-12-29 before any candidate energy was computed)

Hypotheses: charge-preserving ion swaps on experimentally known ordered structures (Materials Project 2026-09-28,
<=26 atoms per cell, 3 to 5 elements, closed-shell palette: no magnetic ions, no toxic Tl/Hg/Cd/As/Pb/Be, no radioactive).
A hypothesis is dropped if its formula exists in Materials Project 2026-09-28 or GNoME.

## Stage 0. Is the calculator good enough? (MACE-MPA-0, PBE)
Hold-out: formulas that entered Materials Project after 2022-10-28 (MACE's MP training set is 2022.9; its second
training set, sAlex, may still contain some, so this is only a partial hold-out).
- Goal A: mean absolute error of energy above hull <= 25 meV/atom against the MP value.
- Goal B: at least 80 % of experimentally made compounds come out <= 25 meV/atom above hull.
- Goal C: of theoretical compounds at DFT >= 50 meV/atom, at most 20 % come out <= 0.

## Stage 1. Screening
Relax, then energy against ALL competing phases (MP + GNoME, every subset of the elements). Keep <= 0 meV/atom.

## Stage 2. Refutation, all must pass
1. Rival structures of the same formula: every known prototype with the same anonymous formula and charge pattern.
2. A second, differently trained potential (r2SCAN) keeps it on the hull.
3. No imaginary phonons beyond -0.1 THz after relaxing in a supercell.
4. Keeps its structure in molecular dynamics at 300 K and higher.
5. Direct DFT (ABINIT, PseudoDojo, PBE) reaction energy against the best decomposition: negative beyond 5 meV/atom.
6. Free energy: harmonic vibrations do not reverse the sign at 300 K.

## Stage 3. Novelty
Databases named one by one, plus a literature search by formula, chemical system and structure family.

## Success
At least one candidate through every stage, with a synthesis route and a measurable fingerprint (powder X-ray pattern).
"New" = not found in the places listed. "Candidate" until a laboratory makes it.

## Round 2 (written 2026-12-29 18:25 UTC, before any of its energies was computed)

Scope: every swap of the ranked list with probability of at least 0.03 (1,672 structures, 1,547 formulas; at most two structures per
formula and six formulas per template), minus the ones calculated in round 1. The first round showed that low probabilities rarely win.

- Control: 160 swaps made in the same way whose formula IS in Materials Project, half already made and half theoretical and at least
  20 meV/atom above the hull. The known entry is removed and the swapped structure is relaxed, as for a hypothesis. Goal: at most 5 % of
  the theoretical ones come out at or below -20 meV/atom with both potentials.
- Shortlist: at or below -20 meV/atom with both potentials (not 0, because the mean error in round 1 was 31).
- Novelty before the expensive steps: Alexandria, COD and web search by formula, element system and family. Anything found is dropped.
- In depth, as many as time allows, in order of the worse of the two margins: rival prototypes, vibrations with both potentials (no
  imaginary frequency beyond -0.1 THz at commensurate points), direct DFT with PBE and r2SCAN at 600 eV: negative beyond 5 meV/atom in both.
- Metals and copper or silver compounds with a small gap are reported with that warning.
- Everything calculated is reported, also what fails.

## Round 3 (written 2026-12-30 05:30 UTC, before any of its energies was computed)

- Calculate the 349 structures of round 2 that the time limit left out, with the same shortlist, novelty search and steps.
- Study in depth the six compounds left: Cs2Ag2GeS4, K2Ag2SiS4, CsAgCO3, Cs4Na2TeO6, RbLu2Cu3S5 and RbSc2Cu3S5.
- New step, from what the borates taught: before the quantum calculation, build from prototypes the simpler members of the family that
  the databases lack, and add them as rivals. A compound at or above -5 meV/atom with either potential after that is dropped.
- To pass: below -5 meV/atom with both potentials and with density functional theory in PBE and r2SCAN, no imaginary frequency beyond
  -0.1 THz with both potentials, and still below zero at 300 K with vibrations.
