# Would element 115 be stable? Protocol

Written on 2026-12-29, before any result of the nuclear model was seen.

**Question.** Is there any isotope of element 115 (moscovium) that lasts long enough to be the fuel that Bob Lazar described (223 g used for 20 to 30 years), or that is stable?

## Method

1. A nucleus is calculated from its protons and neutrons, with no input about element 115: spherical Skyrme Hartree-Fock with BCS pairing, for several published forces, and a second family, a liquid drop with shell corrections from a Woods-Saxon potential. The two families place the next proton shell in different places, so their spread shows what theory does not know.
2. Alpha decay: the Viola-Seaborg formula with the published coefficients of Sobiczewski, Patyk and Cwiok. Beta decay and electron capture: allowed transitions with log ft = 4.7, as in Karpov and others (2012). Spontaneous fission can only shorten a life. It is estimated apart, and the main answer is an upper limit without it.
3. Each model gets one constant correction for the energy of alpha decay, from measured nuclei with at least 170 neutrons.
4. Decay is then drawn atom by atom.

## Tests, in this order

| Test | Passes if |
|---|---|
| A. The solver | The energy of lead-208 is within 0.1% of the published value for the same force, and a finer mesh changes alpha energies by less than 0.02 MeV |
| B. The formula for alpha decay, with measured energies | At least 80% of the 44 measured nuclei are within a factor of 10 |
| C. The energies, each nucleus left out of its own correction | Root mean square error at most 0.5 MeV for each model that is kept |
| D. The whole path for the measured isotopes 287 to 290 of element 115 | Each half-life within a factor of 100 |

A model that fails C is reported and left out of the main figure.

## Answer

The half-life of each isotope is drawn many times with the error of the energies, the spread between models and the error of the formula. **Lasting 20 years** is rejected if fewer than 5% of the draws reach it for every isotope. **Stable** would need an alpha energy below zero or beyond any observable life.

No simulation can prove or disprove what a person saw. It can only say whether the account fits known nuclear physics.

## Changes made after the first results were seen

1. **The single correction was not enough.** Test C was fixed on nuclei with 170 to 177 neutrons. With the first force it gave a constant 2.25 MeV, and the reason is that those nuclei are slightly deformed while the model is spherical. Near 184 neutrons that reason disappears, so the correction could make element 115 look less stable than it is. A second correction was added: the error of the same models, with nothing adjusted, on the measured nuclei with exactly 126 neutrons just above lead, which are the closest known analogue of 184 neutrons (polonium-210, astatine-211, radon-212). Every draw takes a point between both corrections. The case with no correction at all is reported too.
2. The forces other than SLy4 are calculated only for the nuclei that the answer uses, to save time.
