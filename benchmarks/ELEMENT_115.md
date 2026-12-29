# Would element 115 be stable?

**Question.** Does any isotope of element 115 (moscovium) last long enough to be the fuel that Bob Lazar described, 223 g used for 20 to 30 years, or is any of them stable?

**Answer.** Not in this calculation. The longest-lived isotope is Mc-299, with 184 neutrons. Its central half-life is about 23 seconds, and 90% of the draws lie between 0.1 seconds and 7.7 hours. The chance of 20 years is about 1 in 10,000. With the most favourable reading, where the models are not corrected by any measurement, it is 1.8 days and 3.4%. That is still under the 5% fixed in advance. Every isotope calculated releases energy when it emits an alpha particle, so none is stable.

This is a calculation, not evidence about what a person saw. It says that the account does not fit known nuclear physics.

**Later:** [a wider search](ELEMENT_115_SEARCH.md) with a better model puts Mc-299 at about 8 hours, still not stable.

[Protocol](ELEMENT_115_PROTOCOL.md) · [Programs and results](element115)

## What was calculated

Each nucleus is built from its protons and neutrons: every nucleon moves in the average field of all the others, and the field is recalculated until nothing changes (spherical Skyrme Hartree-Fock with pairing). Five published forces were used, and apart from them a liquid drop with shell corrections. Alpha decay, beta decay and electron capture follow from the energies. Spontaneous fission is left out of the main figure, because it can only shorten a life.

| Isotope | Alpha energy, MeV (90%) | Half-life, 5% | Middle | 95% | Chance of 20 years |
|---|---|---|---|---|---|
| Mc-291 | 8.7 to 10.3 | 0.22 s | 7.9 s | 3.8 min | 0 of 10,000 |
| Mc-295 | 8.7 to 10.4 | 0.30 s | 15 s | 8.4 min | 0 of 10,000 |
| Mc-298 | 8.8 to 10.7 | 0.29 s | 20 s | 15 min | 0 of 10,000 |
| **Mc-299** | 8.9 to 10.8 | 0.10 s | **23 s** | 7.7 h | 1 of 10,000 |
| Mc-300 | 10.5 to 12.8 | 6 µs | 3 ms | 1.8 s | 0 of 10,000 |

To last 20 years Mc-299 would need an alpha energy below 7.84 MeV. The middle value is 10.0, and the measured isotopes have 10.4 to 10.8. The liquid drop alone gives about 2 minutes for Mc-299.

## Tests

| Test | Result |
|---|---|
| A. The solver | **Passed.** Lead-208: -1635.56 MeV against -1635.70 published, 0.009%. A finer mesh moves the alpha energy by 0.003 MeV |
| B. Formula with measured energies | **Passed, just.** 36 of 44 nuclei within a factor of 10 (82%, limit 80%). It gives lives 3.5 times too long on average |
| C. Energies, each nucleus left out | **Passed by the five forces**, 0.19 to 0.40 MeV (limit 0.5). **The liquid drop fails**, 0.62, and is not in the main figure |
| D. Measured isotopes 287 to 290 | **Not met.** 16 of 20 cases are within a factor of 100. The worst is 135. Every error makes the isotope last longer than it does |

The errors of B and D favour a stable element, so they do not weaken the answer. The protocol was changed once after seeing results, and the change also favours a stable element. It is written in the protocol.

## Atom by atom

10,000 atoms of Mc-299 were followed one by one, with the middle energy ([atoms.json](element115/results/atoms.json)). Half had gone after 25 s and the last one after 6 minutes. Most pass through nihonium-295 and copernicium-291, which lasts days here and is the place where other authors put the centre of the island of stability. The later steps are much less certain than the first.

## Could it be made?

- **No pair of usable nuclei reaches it.** Among all pairs of nuclides that are stable or last about nine months or more, the best compound nucleus of element 115 has 176 neutrons, and at least one is lost. Mc-299 needs 184. Reactions that expel a proton are proposed for Mc-291 to 294, still five short. The table of nuclides was written from general knowledge.
- **The cost.** With the highest rate published (17.1 pb, calcium-48 on americium-243) and an assumed target of 0.5 mg/cm², each atom takes 1.8 MJ of beam. It gives back at most about 4e-11 J, even counting a final fission: some 5e16 times less. At one particle-microampere that is 11 atoms a day, and 223 g would take 1e20 years.
- **Nature.** A search with accelerator mass spectrometry found none in bismuth, the element whose chemistry is closest, with a limit of 5e-13 for masses in the range 288 to 300. Its authors practically exclude half-lives above some 150 million years.

## The story, by arithmetic

- 223 g annihilated with as much antimatter would give 4.0e16 J, 51 MW during 25 years. But decay and fission release only about 0.09% of the mass. No known decay of element 116 emits antiprotons, which need 1,877 MeV. Positrons can appear in beta decay, but they carry little energy.
- 223 g with a half-life of one day would give off 5 MW as heat from its first decay alone. It could not be held or stored.

## Limits

- The nuclei are round in the model. The known isotopes are slightly deformed, and a constant correction replaces that. Near 184 neutrons the round shape is expected.
- Theory disagrees about the next proton shell, 114, 120 or 126. The spread of the models includes part of that doubt, not all of it.
- The estimate of fission has an error of many powers of ten. For Mc-299 it gives thousands of years, so here it does not set the life.
- Long-lived excited states (isomers) were not calculated. They can last longer than the ground state, and this study does not say by how much here.
- The measured energies and the reference values were copied from published tables, through a text reader.
- The programs, the tests and this text were written by the same model, and no person has reviewed them.

## Sources

[Measured alpha energies and half-lives](https://csnsdoc.ihep.ac.cn/fileZGWLC/journal/article/zgwlc/2022/5/PDF/CPC-2021-0547.pdf) · [published energies with SLy4](https://arxiv.org/pdf/1405.1897) · [measured energies near lead](https://arxiv.org/pdf/2005.03836) · [parameters of the forces](https://arxiv.org/pdf/nucl-th/0501002) · [decay formulas and the island of stability, Karpov and others](https://scispace.com/pdf/decay-properties-and-stability-of-heaviest-elements-2j50beweix.pdf) · [production rate](https://link.aps.org/accepted/10.1103/PhysRevC.106.L031301) · [search in bismuth](https://researchportalplus.anu.edu.au/en/publications/ultrasensitive-search-for-long-lived-superheavy-nuclides-in-the-m/) · [proposed heavier isotopes](https://en.wikipedia.org/wiki/Moscovium) · [what Lazar said](https://otherhand.org/home-page/area-51-and-other-strange-places/bluefire-main/bluefire/the-bob-lazar-corner/the-word-of-bob/)

## Run it

~~~
python -m benchmarks.element115.check       # test A
python -m benchmarks.element115.near_lead   # the models near lead
python -m benchmarks.element115.survey      # energies of all nuclei; resumes, about 25 minutes from nothing on 4 cores
python -m benchmarks.element115.answer 10000
python -m benchmarks.element115.atoms
python -m benchmarks.element115.making
~~~
