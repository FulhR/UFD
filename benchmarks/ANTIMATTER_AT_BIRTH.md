# Using antimatter the moment it is made

**Question.** Can the energy of antimatter be used as it is created, so that none is wasted, and does any way of making it give more than it costs?

**Answer.** Using it at once avoids the losses of storing it, but it cannot give a gain. Making a pair costs at least what burning it returns, so the best possible machine only breaks even. Of the 12 routes calculated, the closest to a profit among those shown in a laboratory uses **muons at birth to fuse hydrogen: 61% comes back**. The only one with a net gain on paper is a tiny black hole, which burns ordinary matter and needs no antimatter.

[Program](antimatteratbirth/balance.py) · [Numbers](antimatteratbirth/balance.json)

## What it is

- **Antimatter** is matter with its charges reversed. A positron weighs the same as an electron. An antiproton is made of three antiquarks and the field that binds them. Antihydrogen is one positron around one antiproton.
- **When it meets matter**, a positron and an electron usually become two rays of 0.511 MeV. A proton and an antiproton become about five pions, and part of that energy leaves as neutrinos.
- **Who makes it.** Any process with enough energy concentrated in one place, always in pairs with matter, and some radioactive nuclei, which pay for the positron with their own mass.

## Routes, energy back for each unit spent

| Route | Back | Note |
|---|---|---|
| Ideal machine, pair burnt at once | 1 | A limit of nature |
| Antiproton at the least possible energy, still target | 0.33 | The rest is not lost: it leaves as movement |
| **Muons used at birth for fusion** | **0.61** | 150 fusions for each muon, 5 GeV each. It needs about 245 fusions, or muons at 3 GeV |
| Positrons from 1 GeV electrons on tungsten | 0.0028 | |
| Antiproton that sets off fissions in uranium | 0.0008 | 93% of that energy comes from the uranium, not from the antimatter |
| Sodium-22, which makes positrons by itself | 0.0001 | 93 W per gram, 36% from antimatter |
| Positrons with the Omega EP laser | 0.00007 | |
| Antiproton, best design found | 0.00006 | |

The first two are limits of physics. The others count only the energy of the beam or of the design, not all the electricity.

**The heat is not wasted.** If the whole target is used as a boiler, almost all the energy of the beam comes back as heat. But then the machine is an electric heater, and the antimatter adds nothing.

## Our own hypotheses, tested by arithmetic

| Hypothesis | Verdict |
|---|---|
| Antimatter falls upwards and gravity gives energy for free | **Rejected.** The ALPHA experiment measured a fall of 0.75 ± 0.21 g downwards, 8 standard errors from falling up |
| Gravity can pull pairs out of empty space | Only in theory, next to a very small black hole. One of 6.7 million tonnes would shine 1.1e15 W by burning 12 grams of any matter each second. Making it takes 6e26 J, about a million years of the energy used by the world, inside 1e-17 m |
| Gravity can burn matter without antimatter | **True in nature.** Matter that falls into a black hole gives 6% to 42% of its mass, against 0.7% for hydrogen fusion |
| A strong field can make pairs from nothing | It needs 1.3e18 V/m, and the field loses exactly what the pairs gain |
| Element 115 is a natural source of antimatter | **No.** At most 2 of each 100 decays give a positron in this calculation, 8e-8 of the mass. Its alpha decay gives 500 times more |
| An object could turn protons into energy without antimatter | Proposed (Q-balls, about 1 GeV per proton). None has ever been seen |

## Attraction and repulsion

Electric force: equal charges repel, opposite ones attract. Between a proton and an electron it is 2e39 times stronger than gravity. Gravity is not a push between things. In general relativity, mass and energy bend space and time, and everything falls along the bend, antimatter included. Why it is so weak, and how it fits with quantum physics, is not known.

## What is worth pursuing

Not antimatter as a fuel, but as a **match**: something short-lived that sets off a larger reaction. Muons are the best case. The two numbers to beat are the 0.5% of muons that stay stuck to the helium and the 5 GeV that each one costs. A [later study](MUON_RECYCLING.md) tried both and did not reach break-even.

## Limits

This is a balance of energies, not a design. The 150 fusions, the 5 GeV, the 16 neutrons for each antiproton and the cost of antiprotons are published values. The factor of 20 in uranium is assumed. The text and the program were written by the same model, and no person has reviewed them.

## Sources

[Fall of antihydrogen](https://cern-courier.web.cern.ch/?p=109604) · [muons and fusion](https://arxiv.org/pdf/2607.10989) · [antiproton production design](https://arxiv.org/pdf/physics/0507125) · [neutrons for each antiproton](https://www.osti.gov/biblio/919468) · [positrons by laser](https://arxiv.org/pdf/1504.07148) · [sodium-22](https://arxiv.org/html/2403.10200v1) · [small black holes](https://arxiv.org/pdf/0908.1803) · [Q-balls](https://arxiv.org/pdf/hep-ph/9707423)

~~~
python -m benchmarks.antimatteratbirth.balance
~~~
