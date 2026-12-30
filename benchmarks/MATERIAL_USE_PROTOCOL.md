# What a material is for: protocol (written 2026-12-30, before any of the test values below was computed)

Two calculated properties, each tested on materials that laboratories have measured, before it is used on a compound nobody has made.
While timing the programs, one energy gap of Cs2Li2TiS4 (about 3.0 eV) was seen before this text. No barrier was seen.

## Light: the energy gap

- Program: GPAW, plane waves, with three descriptions: PBE, TB09 (modified Becke-Johnson) and GLLB-SC with its discontinuity.
- Measured values: the public set of 4,604 measured gaps (Zhuo and others, 2018, as served by DeepChem). A formula enters if all its
  values agree within 0.4 eV, the gap is from 1 to 9 eV, its lowest crystal of Materials Project was made in a laboratory and has 14 atoms or fewer,
  and it has no magnetic or radioactive element. NbSe2 and TaN are left out beforehand: the first is a metal, and the value of the second belongs to no known form.
- The order is a hash fixed in `pick.py`. Development set: 10, to choose among TB09, GLLB-SC and their mean. Test set: 29 others, used once.
- Goals on the test set: **G1** mean error of 0.5 eV or less. **G2** the right side of 3.1 eV (does it absorb visible light?) in 85% or more.
  Baseline: PBE, the usual choice.
- The table has mistakes of its own. Every miss over 1 eV is looked up afterwards, and the figure with all of them stays the main one.

## Movement of lithium: the barrier

- Program: `tools/ufd_material_ions.py`, every distinct jump into an empty site with MACE-OMAT-0 (medium).
- **G3**, against quantum calculations: literature paths with their two ends (Devi and others, 2025), GGA without U, 30 to 130 atoms, no magnetic
  elements, at most three of each compound. Mean error of 0.15 eV or less. Published for this kind of potential without extra training: 0.24 to 0.35.
- **G4**, against measurements: the activation energies collected by Laskowski and others (2023), for ordered crystals with the same space group in Materials Project
  and 44 atoms or fewer: 37. The measured energy also contains what it costs to make an empty site, so the calculated barrier should be a floor:
  at most 0.15 eV above the measured value in 85% or more.
- **G5**: rank correlation with the measured energies of 0.5 or more.

### Change of 2026-12-30, 07:35 UTC, before any barrier was seen

The settings above would take days on the machines available. Now: 3 images instead of 5, forces under 0.1 eV per angstrom instead of 0.05, and copies of the empty site at
8 angstrom or more instead of 9.5. For G4 and G5 only the crystals that cross in three directions with at most 700 atoms added over their jumps (`"kept": true` in
`ions_measured.json`): 23 instead of 37. The goals stay.

## Then, and only if the tests allow it

The four candidates of NEW_MATTER get a gap, and the ones with lithium or another small ion a barrier. A use is written down only with its rival, the best material used today,
and with what would refute it. A goal that is not met is reported, and the use that rests on it is not claimed.
