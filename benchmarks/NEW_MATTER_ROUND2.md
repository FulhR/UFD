# Second round: three more candidates, and compounds found again without knowing

Continues [the first round](NEW_MATTER.md). The criteria were [fixed and committed](NEW_MATTER_PROTOCOL.md) before any energy of this
round was computed.

Three compounds passed every step: **Cs2Li2TiS4**, **RbGeON** and **KSiON**. They are **candidates**. We found no report of anyone making
them, and only a laboratory can say that they exist. Working names: *cesotite*, *rubigerite* and *kasilonite*.

## From 1,598 structures to three

| Step | Left |
|---|---:|
| Structures planned (probability of the swap at least 0.03, not calculated in round 1) | 1,598 |
| Calculated. The run reached the two-hour limit of the system, and the order was random, so the other 349 are a random part | 1,249 (1,182 formulas) |
| At least 20 meV per atom below the best mixture, PBE potential | 90 |
| The same with the r2SCAN potential, with those of round 1 | 73 formulas |
| Not in Alexandria (PBE) | 17 |
| Not in a publication or an earlier prediction that we found | 11 |
| Studied in depth | 5 |
| Passed | 3 |

The six not studied are Cs2Ag2GeS4, K2Ag2SiS4, CsAgCO3, Cs4Na2TeO6, RbLu2Cu3S5 and RbSc2Cu3S5. We say nothing about them. Two compounds, the
silver sulfides, had a larger margin than some that we did study, so the order of the protocol was not followed strictly. The
search of prototypes for them was left for later because of its cost.

## Is the filter any good?

**Control.** 159 swaps made in the same way whose formula is in Materials Project, with its own entry removed.

| | At least 20 below with both potentials | At or below zero with both |
|---|---:|---:|
| 79 theoretical, 20 or more above the hull | 1 (goal: at most 5%, **met**) | 6 |
| 80 already made | 23 | 49 |

So the filter seldom lets a bad one pass, and it loses most of the good ones.

**Compounds found again.** Five of the 73 are in neither Materials Project nor GNoME, but laboratories had already made them. The program did
not know it:

| Compound | Reported in |
|---|---|
| Zn4P6N12Se | A list of nitridophosphates, as Zn8P12N24Se2 |
| La2I(CN2)N | Dutczak and others, 2020, doi 10.1002/ejic.202000683 |
| Rb2ZnGe2O6 | Title of a paper of 2021, PubMed 34935373 |
| La3LiSiS7 | Family Ln3LiTS7, 2022, ScienceDirect S0925838822012464 |
| NaTaO2F2 | Zakary and others, 2024, ScienceDirect S0925838824040453 |

We read the abstract of the last two and only the title of the others. Cs2Al2O3F2 may be a sixth: a paper of 2023 covers that system, but
we could not read it. KLi6SbO6 had been predicted by others (arXiv 2203.15384). We did not search publications for the 56 that are in Alexandria.

This is the best sign so far that the method finds real matter, and also a warning: what the databases lack may be known already.

## Two that fell: a missing rival gives a false discovery

KRb2BO3 and CsRb2BO3 had the largest margins of those left, 120 and 108 meV per atom. Materials Project and GNoME have no K3BO3 or Rb3BO3. We
built both from prototypes, and against them the two compounds **lose** by 54 and 17. Before trusting any margin, calculate the simpler
members of the family even if no database has them. [The guide](../universal-form-discovery/references/MATTER.md) now says so.

The same check made the best rival of Cs2Li2TiS4 stronger (a better Cs2TiS3, among 345 prototypes) and cut its margin from 47 to 32.

## The three

Difference with the best mixture, meV per atom. Negative means that the compound wins.

| Method | Cs2Li2TiS4 | RbGeON | KSiON |
|---|---:|---:|---:|
| MACE, PBE | -32 | -31 | -39 |
| MACE, r2SCAN | -24 | -76 | -30 |
| Density functional theory (GPAW, 600 eV), PBE | -26 | -35 | -48 |
| The same, PBEsol | -35 | -56 | -49 |
| The same, r2SCAN on the PBE density | -36 | -59 | -52 |
| Phases in the comparison | 114 | 89 | 289 |
| Change by vibrations at 300 K (MACE, PBE) | +6.4 | +0.9 | +3.3 |

`tools/ufd_matter.py` proves the mixture for these energies. The quantum calculation covers the phases of the best mixtures, 3 to 7 for each
compound, not all of them. The change by vibrations for RbGeON is against Rb6Ge2O7 + RbGe2N3 + Ge3N4.

| | Cs2Li2TiS4 | RbGeON | KSiON |
|---|---|---|---|
| Structure | Layers, like Cs2TiAg2S4 with lithium for silver. P4_2/mcm | Like KGeON. Pca2_1 | The same |
| Calculated cell, angstrom | 6.105, 6.105, 13.806 | 5.379, 5.901, 8.451 | 5.072, 5.576, 7.917 |
| Prototypes tried | 174 | 43 | 43 |
| Vibrations, two potentials | No imaginary frequency on the whole mesh | The same | The same |
| Strongest X-ray lines, copper, degrees | 28.3, 21.6 | 30.9, 33.3 | 32.9, 35.4 |
| Best mixture | Cs2TiS3 + Li2S | Rb6Ge2O7, Ge3N4, RbN3 and Rb4Ge23 | K6Si2O7, KSi2N3 and Si3N4 |

**How surprising are they?** Not very. RbGeON and KSiON are close relatives of KGeON and LiSiNO, both already made, so somebody may
have made them too. Cs2Li2TiS4 is the least obvious: we found no compound at all with those four elements.

## How to check them

Proposals, not tested. All three need a trained laboratory.

- **Cs2Li2TiS4**: Cs2S + Li2S + TiS2 in a sealed tube without air or water. It will probably react with moist air and give off hydrogen
  sulfide, which is very poisonous.
- **RbGeON** and **KSiON**: the route published for KGeON, with rubidium or silicon. Oxynitrides lose nitrogen when hot, and this
  calculation does not include it.
- Compare the X-ray pattern with the CIF files in `new_matter/structures`. **It fails** if only the phases of the best mixture appear.

## Limits

- Novelty was checked on 2026-12-29 in Materials Project, GNoME, Alexandria (PBE), the Crystallography Open Database and web searches. ICSD,
  SciFinder and OQMD could not be read. **That search comes first.**
- Being stable in calculation does not say that there is a way to make it.
- The quantum energies use the shapes of MACE. There is no molecular dynamics in this round.
- The best Cs2TiS3 and Rb6Ge2O7 show a small imaginary frequency. Shaking them in doubled cells lowers them by less than 0.3 meV per atom.
- The rivals were relaxed only if they come within 30 meV per atom of the best mixture. Very large cells (over 110 atoms) are left out.
- A phase that nobody has listed could still win, as the borates show.
- The same model of AI wrote the search, the tests and this text. Nobody outside has reviewed it.

## Repeat it

Data: `screened_round2.json`, `control_round2.json`, `quantum_round2.jsonl` (the last line of each phase counts), `vibrations_round2.json`,
all in `new_matter/`. The judgement needs only Python:

~~~sh
cd universal-form-discovery
python tools/ufd_matter.py run ../benchmarks/new_matter/cases/cs2li2tis4.json --out found.json
python tools/ufd_matter.py verify found.json
~~~
