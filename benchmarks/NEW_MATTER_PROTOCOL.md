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
