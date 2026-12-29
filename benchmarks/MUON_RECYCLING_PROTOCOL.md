# Muon recycling: rules fixed before the calculation (2026-12-29)

**Question.** The record is about 150 fusions for each muon. At 5 GeV for each muon and 20.4 MeV of heat for each fusion, 245 are needed to give back the energy of the beam. Can some arrangement reach 245, and what does it cost?

## Balance

Fusions per muon = 1 / (decay / cycle rate + atoms lost + initial sticking x part never recovered). Decay is 0.455 per microsecond.

- **Cycle rate:** 193 per microsecond, measured in solid fuel (SIN, density 1.45 of liquid hydrogen). It is not improved by assumption.
- **Initial sticking:** 0.857% (Kamimura and others, 2021).
- **Two branches for what plain fuel recovers:** *theory*, 0.557% left; *measured*, 0.45% left. A claim needs the *theory* branch, which is the hard one.

## Checks of the model, before any search

1. The stopping power of the ion agrees within 15% with the published table (52.9, 100.6 MeV/cm at 6 and 4 atomic units, density 1).
2. With one constant fitted to cold fuel, the model predicts the published recovery in hot electrons (100 to 1000 eV) within 0.10 at each point. The table is not used in the fit.
3. The plain fuel gives 110 to 130 fusions in the theory branch with the measured solid rate (124 ± 10 measured).

## Our idea

Thin sheets of frozen fuel in vacuum, parallel to a magnetic field, with a rotating electric field tuned to the ion. The ion that carries the stuck muon keeps crossing sheets without slowing until a collision frees the muon. Sheets with fields are already in a patent (EP4193372A1) and in the DT ribbons of Tajima, Eliezer and Kulsrud. What we add and test: muonic atoms can wander out of a thin sheet, and a **coat of pure tritium**, which scatters them strongly, may hold them in.

Limits accepted for the design: electric field up to 10 MV/m, magnetic field up to 10 T.

## What counts

- **Reached on paper:** at least 245 in the theory branch, and in at least 80% of draws of the uncertain inputs, with fresh random numbers.
- **Useful:** reached on paper, and the energy of the electric field and the heat of the sheets do not cancel the gain.
- Anything else is reported as not reached.

## Rivals that must be tried and reported

Denser fuel, faster cycles, hot electrons, foils of beryllium or carbon that free the muon, traces of a heavier element, and X-rays.

## Muon price, separately

Geant4 must first reproduce the published 0.77 negative pions for each deuteron of 3.61 GeV on a tungsten rod (652 mm by 5.1 mm) within 20%. Then beam, energy, material and radius are searched, and the best one is measured again with new random numbers. Only the energy of the beam is counted.

## Second round, written after the first (2026-12-29)

The first round of 234 sheet designs failed: the best gave about 160, with a field beyond the limit, and the tritium coat did not help. An upper limit with a perfect field then showed why: ions that leave a sheet at a grazing angle stop in it, so no sheet passes 223. The same limit gives 259 for **wires** and 277 for **beads**, because they have no long way out. The second round therefore tests beads and wires. The target, the branch, the limits of the fields and the 80% of draws do not change. This round is exploratory: its idea came from the first one.

Uncertain inputs, drawn at random: cycle rate 193 ± 10%; initial sticking 0.857% ± 7%; part recovered in plain fuel between the two branches; scattering lengths of the muonic atoms from half to double; energy of the warm atoms 5 to 20 eV; stopping power ± 10%.

## Third and last round, written before its calculation (2026-12-29)

A separate accelerator beside the beads. Two questions, each able to close the idea:

1. **Energy.** The part of the 3.5 MeV of each helium nucleus that stays in frozen fuel must be pumped out from a low temperature. The least work is heat x (300 K / T - 1); real plants reach about 30% of that. If this work, plus the energy given to the ions, is more than the 20.4 MeV of a fusion, the design cannot give energy, whatever the number of fusions. No loss in the walls of the cavity is counted, which favours the idea.
2. **Muons.** The chain is: leave the zone of the beads, be captured and accelerated, lose the muon in a thin foil, get the muon out of the foil, and come back to stop in a bead. It must recover 94% with realistic data. Each step is first given its ideal value.

If either fails with realistic data, the idea is **closed** and no other variant of frozen fuel in vacuum is opened.
