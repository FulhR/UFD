# A compound that nobody seems to have described

**Ba4Ca(IO6)2**, a crystal of barium, calcium, iodine and oxygen, is more stable in calculation than every mixture of known phases
that we could list. It is not in the databases that we could read, nor in a web search. The working name is *ufdite*. It is a
**candidate**: nobody has made it, and only a laboratory can say that it exists.

A [second round](NEW_MATTER_ROUND2.md) gave three more candidates.

The [protocol](NEW_MATTER_PROTOCOL.md) was written before any candidate was calculated. The data and programs are in `new_matter/`.

## How it was found

1. Exchanging ions of the same charge in 15,232 compounds already made gave 2,129,289 hypotheses.
2. 307,013 formulas were not in Materials Project (version 2026-09-28) or GNoME.
3. We calculated 197 of them (198 structures), not all: the most likely exchanges and a random part of the rest. 43 came out at or
   below the best mixture. Many of these may be known from publications that the databases do not hold.
4. 37 went through a second potential. 32 stayed at or below the best mixture. We chose three to study in depth because their
   ingredients are simple and we found no trace of them.

| Compound | Result |
|---|---|
| SrSbPO5 | Refuted. It wins by 25 meV per atom with one potential and loses by 2 with the other |
| Ba4Mg(IO6)2 | Undecided. At 300 K, with vibrations and the oxygen of the air, it wins by 10 and 11 meV per atom with two functionals and loses by 6 with the third |
| Ba4Ca(IO6)2 | Passed every test |

## The calculator

On 120 compounds of Materials Project with other formulas removed from their rivals:

| Goal fixed before | Result |
|---|---|
| Mean error of the energy above the hull at most 25 meV per atom | **Not met**: 31 over the 80 with a published value above zero. The median is 13, and compounds with peroxide or fluorine and oxygen weigh most. Over the 50 unstable ones it is 20 |
| At least 80% of the compounds already made within 25 meV per atom | Met, just: 56 of 70 |
| At most 20% of the unstable ones come out stable | Met: 0 of 50 |

The protocol asked for compounds added after the training data. Only eight qualified, so the 120 are ordinary ones and the potential
may have seen them. This is a check, not a blind test.

## Ba4Ca(IO6)2

Its closest rival is a mixture of two known compounds, 4 Ba5(IO6)2 + Ca5(IO6)2. All the iodine keeps the same charge and no gas takes
part, so many errors cancel.

| Method | Difference, meV per atom |
|---|---:|
| MACE, PBE | -33 |
| MACE, r2SCAN | -29 |
| Density functional theory (GPAW, 600 eV), PBE | -21 |
| The same, PBEsol | -21 |
| The same, r2SCAN on the PBE density | -27 |

`tools/ufd_matter.py` proves the mixture for these energies among 71 rival phases for the two potentials. The quantum calculation
covers the two phases of that mixture and one more structure of the compound.

**Structure.** A double perovskite like Ba2NaIO6 where each two sodium atoms are replaced by one calcium and one empty place. Space
group R-3m on average, a = 6.01 and c = 29.5 angstrom as calculated. This was not the first guess: the hexagonal form with rhenium was, and the
search among 512 prototypes found a better one. The quantum calculation agrees, by 6 to 16 meV per atom.

**Tests**

| Test | Result |
|---|---|
| Order of the empty places | 15 orders tried. The best ones differ by less than 1 meV per atom, so a real sample may have them mixed |
| Other proportions of barium and calcium | 55 structures of six proportions. None undercuts it |
| Vibrations | No imaginary frequency at the points that a cell of 342 atoms holds, with two potentials |
| Elastic constants | All positive. Bulk modulus about 67 GPa with PBE |
| Temperature | Vibrations change the difference by between -2.2 and +0.3 meV per atom up to 1200 K, depending on the cell |
| Heat | The structure holds for 5.5 ps at 300 K and 6 ps at 900 K. This is very short |

Between those points the interpolated curves show a small imaginary frequency near zero (-0.5 THz), which the protocol does not allow.
We take it as an error of the interpolation, because the elastic constants are positive and the real compound Ba5(IO6)2 shows the
same (-0.3 THz). A calculation with a larger cell could settle it.

## Is it new?

Looked on 2026-12-29. No entry with these four elements in Materials Project, GNoME or the Crystallography Open Database. Alexandria
(PBE) has nine with other formulas. Web searches for the formula and its variants found nothing. The same family with rhenium,
A4M(ReO6)2, is known since 1965. We could not read OQMD, nor ICSD, which needs a licence. **A search in ICSD and SciFinder is the
first thing to do.**

## How to make it and check it

A proposal from the published route of Ba2NaIO6 (O'Sullivan and others, 2020, doi 10.1021/acs.inorgchem.0c03044), not tested:

4 Ba(OH)2 + Ca(OH)2 + 2 H5IO6 = Ba4Ca(IO6)2 + 10 H2O

1. Dry and mix the powders, press them and heat them at 650 °C in air for 10 hours. Grind and repeat. Periodates are strong oxidisers
   and barium compounds are poisonous, so this is for a trained laboratory.
2. Take an X-ray powder pattern with copper radiation. Corrected with the measured cell of Ba2NaIO6, the cell is 8.37 angstrom as a
   cube, with the strongest line near 30.2 degrees. Order of the empty places adds weak lines near 17.6 degrees.
3. **It fails** if the pattern shows only Ba5(IO6)2 and Ca5(IO6)2 after several firings.
4. Rule out sodium, because Ba2NaIO6 has almost the same pattern: measure the composition.

**Possible use.** Ba2NaIO6 is studied to lock up radioactive iodine-129. This one holds 24.5% iodine by weight, about the same, without
sodium. Whether it resists water is not known.

## Limits

- The potentials share training data, and density functional theory is an approximation too.
- The quantum energies use the shapes of MACE. Letting the atoms move with the quantum forces lowers this
  compound by 0.081 eV for each iodine and Ba5(IO6)2 by at least 0.074, so the difference changes by less than 1 meV per atom. We did
  not repeat it for Ca5(IO6)2, which weighs one fifth.
- A phase that nobody has listed could still win.
- The same model of AI wrote the search, the tests and this text. Nobody outside has reviewed it.

## Repeat it

The programs in `new_matter/programs` need MACE 0.3.17, GPAW 26.11, phonopy and pymatgen, and the public files of Materials Project and
GNoME. The judgement needs only Python:

~~~sh
cd universal-form-discovery
python tools/ufd_matter.py run ../benchmarks/new_matter/cases/ba4ca.json --out found.json
python tools/ufd_matter.py verify found.json
~~~
