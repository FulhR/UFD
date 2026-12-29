# More fusions for each muon

**Question.** Each muon has reached about 150 fusions. At 5 GeV for each muon, 245 give back the energy of the beam. Can that be reached by saving the muons that stay stuck to the helium?

**Answer: not reached.** Our best design, wires of frozen fuel in a rotating electric field, gives **143** fusions in calculation, against **126** for a solid block in the same model. With the more favourable sticking it gives 162 against 146. In 60 draws of the uncertain inputs it never reaches 245. It beats the block in 92% of them, by about 10%.

**The idea is closed.** With a perfect field, thin sheets cannot pass about 223 to 234, wires 259 and beads 276. A last round put an accelerator beside beads of 0.3 mm. Two things stop it, and the first one is decisive: **keeping the fuel frozen costs more than the fusion gives**, even with a perfect refrigerator.

[Rules fixed before](MUON_RECYCLING_PROTOCOL.md) · [Programs](muonrecycling) · [Numbers](muonrecycling/results/answer.json) · [Last round](muonrecycling/results/separate.json)

## Why faster cycles are not enough

A muon is lost by decay or by staying stuck to the helium it has just made. If the cycles were infinitely fast, sticking alone would allow 180 fusions, or 222 with the lowest usual measurement (0.45%). To reach 245 the sticking has to fall below 0.41%, and at the speed measured in solid fuel, to 0.17%.

| Way | Fusions, sticking of theory (0.557%) | Fusions, sticking measured (0.45%) |
|---|---:|---:|
| Solid block | 126 | 146 |
| Fuel at twice the density of liquid hydrogen, published cycle rate | 142 | 168 |
| Foils of beryllium, forgiving other losses | 143 | 166 |
| Foils of carbon, forgiving other losses | 160 | 188 |
| **Our wires, real field** | **143** | **162** |
| Infinitely fast cycles | 180 | 222 |

The foils are flattered: muons that stop in them after an ordinary fusion are lost, and that is not counted. Published values for X-rays give 157 in the best case, with an enormous amount of light. Electrons at 10 million degrees would give 172 at the solid rate, but it was not checked whether the muons can still form molecules there.

## Our idea and how it fails

The helium carries the muon away at 13,000 km/s, and a collision may free it before it stops. In thin pieces of fuel in vacuum, a field can push the ion so that it never stops. Fuel sheets with fields [are in a patent](https://patents.google.com/patent/EP4193372A1/en). We calculated what limits them:

1. **Atoms escape.** The muonic atom walks a few micrometres in each cycle, and near a surface it is lost. A sheet of 80 micrometres loses about 0.13% in each cycle. That alone uses most of the 0.17% allowed.
2. **A coat of tritium does not help.** It holds the atoms in, but too many stay in the coat. With 80 micrometres and a perfect field, a coat of 3 lowers 265 fusions to 214.
3. **The field catches many ions too late.** Those born against the field slow down first. In the best wires 40% of all the ions stop: 11% in the wire where they were born and 29% later.

234 sheets gave at most 141 within the accepted fields, and 160 with three times the electric field. 253 designs of wires and beads gave 161 in the search, which falls to 143 to 149 with new random numbers.

## Last round: an accelerator beside the beads

**Cold.** Each fusion leaves about 2.8 MeV of heat in a bead of 0.3 mm. That heat has to be pumped out from the temperature of the fuel. A fusion gives 20.4 MeV.

| Temperature of the fuel | Least work allowed by nature | At 30% of that ideal, assumed for a good plant |
|---|---:|---:|
| 8 K, for a good vacuum | 103 MeV | 343 MeV |
| 19.8 K, where the fuel melts | **40 MeV** | **133 MeV** |

At the melting point the least work is already twice the energy of the fusion. The fuel would have to be above about 36 K with a perfect refrigerator, or 95 K with a real one, and then it is no longer frozen. Making more fusions for each muon does not change this, because the cost is paid in every fusion. Evaporating the beads and freezing them again does not avoid it, since that needs at least the same work.

**Muons.** Counting the way out of the zone of the beads and the way back, the accelerator has to catch **97%** of the ions, not 94%. With every machine perfect the result is 256 fusions, barely above 245.

| Chain | Fusions |
|---|---:|
| Perfect capture, a ring that passes the ion many times through a thin foil, perfect return | 256 |
| Perfect capture, one carbon foil at 150 MeV (frees 68%) | 166 |
| The ring, but catching the 30% of a [published simulation](https://arxiv.org/pdf/2211.02252) | 119 |

That 30% was for ions made in gas, so it is a reference and not a prediction for beads. The ions leave in all directions, with 1.3 to 3.3 MeV, and at any moment. We found no published machine that catches 97% of such ions.

**The rotating field of the wires** has the same problem. At 9 MV/m and 34 MHz, with a cavity of quality 20,000 (assumed), its walls lose about 8 MW for each cubic metre. Fusions that pay for it would melt the wires in about 10 milliseconds by our rough estimate.

## Price of the muon

If muons were cheaper, fewer fusions would be needed: 147 at 3 GeV. We ran 635 simulations of beams on rods with Geant4 in two nuclear models.

| Beam and rod | GeV for each negative pion or muon, model 1 (Bertini) | Model 2 (INCL) |
|---|---:|---:|
| Published design: deuterons of 3.61 GeV, tungsten (4.70 published) | 4.3 | 8.9 |
| Tritons of 7.42 GeV, tungsten | 4.1 | 6.9 |
| **Deuterons of 7.31 GeV, beryllium rod of 155 cm by 4.3 cm** | **5.3** | **5.3** |

The two models differ by a factor of two on tungsten, so a price below 5 GeV there depends on the model. On beryllium they agree. No case comes near 3 GeV. These count what leaves the rod, not what reaches the fuel, and only the energy of the beam.

## Checks

- Stopping of the ion: within 1% of the published table at three speeds. **Met.**
- Plain fuel: 126 from the formula, 128 ± 3 from the full simulation, 124 ± 10 measured. **Met.** The cycle rate comes from the same experiment, so this tests the sticking and the program, not the rate.
- Published pions for the tungsten rod: 0.84 against 0.77 with model 1, **met**; 0.41 with model 2, **not met**.
- Recovery with hot electrons: **not met**. At 100 eV we get 0.49 against 0.42 published, and at 1000 eV 1.00 against 0.62. We therefore use the published values for hot electrons, and not our model.

## Limits

- 245 only gives back the energy of the beam as heat. With real accelerators and turbines, making electricity needs several hundred fusions.
- How to stop the first muons in such thin fuel was not calculated. It makes the result worse.
- The cost of the cold closes frozen fuel as a source of energy, not as an experiment. It does not apply to hot, dense fuel under pressure, which has no surfaces but where a field cannot act on the ions.
- The scattering lengths of the muonic atoms are partly our estimate. They were varied from half to double.
- The second round, with wires and beads, was decided after the first failed. No person has reviewed this work, and the same model wrote the text and the programs.

## Sources

[Break-even and measured yields](https://arxiv.org/pdf/2607.10989) · [initial sticking](https://arxiv.org/pdf/2112.08399) · [hot electrons](https://www.actaphys.uj.edu.pl/R/40/2/319/pdf) · [stopping table](https://open.uct.ac.za/bitstreams/d189d2fb-6364-480d-a2b1-f6606a5a0760/download) · [cycle rates in dense fuel](https://arxiv.org/pdf/2612.09866) · [X-rays](https://arxiv.org/html/2606.07077) · [muonic atom scattering](https://arxiv.org/pdf/0801.0138) · [price of muons](https://ora.ox.ac.uk/objects/uuid:1931d933-7f30-41f7-91d9-b20bad97e65a/files/rsn009z223) · [accelerating the ion](https://arxiv.org/pdf/2211.02252)

~~~
python -m benchmarks.muonrecycling.ion
python -m benchmarks.muonrecycling.sheets
python -m benchmarks.muonrecycling.beads 1 100 /tmp/beads.jsonl
python -m benchmarks.muonrecycling.answer 60
python -m benchmarks.muonrecycling.separate
~~~
