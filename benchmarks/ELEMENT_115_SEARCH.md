# Searching for a stable element 115

**Question.** After [the first study](ELEMENT_115.md) found no stable isotope, is there any number of neutrons, shape, excited state or surrounding that makes element 115 last?

**Answer.**

- **In ordinary conditions, no.** A better model moves the longest-lived isotope, Mc-299, from 23 seconds to **about 8 hours** (90%: 1 minute to 4 years). The chance of 20 years is 2.7%, below the 5% that the protocol calls possible.
- **Under the pressure of the crust of a neutron star, possibly.** With 258 neutrons (Mc-373) and about 2e28 Pa, every decay that was checked is closed in the central calculation of four different models. At one pressure fixed in advance it holds in 31% to 42% of the draws, so by the protocol it is **possible, not shown**. If the pressure can be chosen afterwards, some pressure works in 82% to 99% of the draws. That second figure was added after seeing the first and does not count as a pass.

Nothing here can be made or held on Earth. Without the pressure, Mc-373 would last about 3 milliseconds. All of it is calculated.

[Protocol](ELEMENT_115_SEARCH_PROTOCOL.md) · [Programs and results](element115)

## What was tried

| Search | Cases | Best result |
|---|---|---|
| Neutrons and shapes | 54,783 pairs of nucleus and shape, element 115 from 166 to 260 neutrons | Mc-299, round, 8.4 hours |
| Other hollows of Mc-299 | 279 shapes | Two, 3.8 and 5.9 MeV higher. They would have more energy to decay with. Their lives were not calculated |
| Excited states | 53.6 million arrangements of nucleons, Mc-293 to 305 | The best lasts 0.03 s, less than its ground state |
| Pressure | 23,600 pairs of isotope and pressure | 86 pairs close every decay checked, all with 228 neutrons or more |

Beyond 196 neutrons only isotopes with odd mass were calculated, because they last longest.

## The better model

The first study failed with the liquid drop because the nuclei could only be round. Now each nucleus takes its best shape. With **no correction at all**, the alpha energies of 25 measured nuclei come out with a mean error of -0.02 MeV and 0.39 MeV of spread, so it passes the test of 0.5 MeV. The measured isotopes 287 to 290 come out 6 to 9 times too long, against up to 135 before.

It disagrees with the first family of models: 8 hours against 23 seconds for Mc-299. Both are inside the doubt of theory, and only a measurement can decide. Without any correction, the first family gave 1.8 days.

## Why pressure helps

- With 246 neutrons or more, taking out an alpha particle releases almost no energy, or costs some. That door closes by itself.
- What kills these isotopes is beta decay: a neutron turns into a proton and throws out an electron. In very dense matter all the low places for electrons are taken, so the electron has nowhere to go.
- Too much pressure pushes electrons into the nucleus instead. Between both there is a window. It is about 2 MeV wide for Mc-373, where 258 neutrons close a shell.
- The calculated barrier against fission is 10 MeV.

| Model for Mc-373 | Pressure, Pa | Alpha energy, MeV | Energy to take out two neutrons, MeV | At a fixed pressure | At some pressure |
|---|---|---|---|---|---|
| Drop with shells | 1.4e28 to 2.3e28 | -1.6 | 0.96 | 42% | 88% |
| SLy4 | 1.7e28 to 2.7e28 | -1.7 | 0.82 | 37% | 82% |
| SkM* | 0.7e28 to 1.2e28 | 0.0 | 2.6 | 41% | 99% |
| SkP | 1.4e28 to 1.9e28 | -1.3 | 1.3 | 31% | 94% |

The pressure at the centre of the Sun is about 2.5e16 Pa, some 700 thousand million times less. The density is 0.8 to 1.6e14 kg/m³.

## Is it new?

The idea is not. Bürvenich, Mishustin and Greiner showed in 2007 that a gas of electrons can stop alpha decay and moves beta stability towards neutron-rich nuclei. No published value for element 115 was found in a short search, which proves nothing.

## Limits

- Nuclei with 258 neutrons are 80 neutrons away from any measured one. The doubt given to the energies there (1.5 MeV) was set by hand.
- In dense matter this nucleus would not be the lowest state. Lighter nuclei would be. It would be trapped, not absolutely stable.
- Not calculated: breaking into two very unequal pieces, double beta processes, collisions with neighbours, and fission through lopsided or three-axis shapes, which can lower the barrier.
- The method for excited states failed its own test: without help it gives polonium-212 a life 50,000 times too short, and the limit was 1,000. A term was then fitted to that one case. Every other rule favours long lives and none came near, but this part is only indicative.
- Several numbers were copied from published pages through a text reader. The programs and this text were written by the same model, and no person has reviewed them.

## Sources

[Nuclei in a gas of electrons](https://arxiv.org/abs/0706.1450) · [isomer of polonium-212](https://www.nndc.bnl.gov/ensnds/208/Pb/a_decay_45.1_s.pdf) · [spin isomers of the heaviest nuclei](https://arxiv.org/pdf/1805.01732)

## Run it

~~~
python -m benchmarks.element115.shape_map       # resumes; about 25 minutes on 4 cores
python -m benchmarks.element115.surroundings
python -m benchmarks.element115.isomers
python -m benchmarks.element115.attack 246,252,256,258
~~~
