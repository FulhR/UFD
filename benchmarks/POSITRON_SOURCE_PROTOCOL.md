# Test of the reversed coil: rules fixed before the run

Written on 2026-12-26, before any of the particles below existed. A search suggested that a weak coil with reversed current just after the target of a positron source helps to collect positrons. The idea
appeared in a second round, decided after seeing the first, and one simulator measured it. This test decides whether it is more than a hint.

**Known when these rules were written.** With 4000 electrons and an earlier version of the tracker: published coils 12.50, the same at 40 mm 12.96, moved 14.01, plain solenoid 14.17, reversed coil 14.68 accepted positrons
per electron. That tracker went on moving particles behind the wave up to 1.54 GeV. The present one, like the published studies, freezes the phase after the capture linac, near 200 MeV. The new value is known
only for the published coils on the 1000 tuning electrons: 13.18. RF-Track has been run on the published coils, to set it up, and on the same coils at five
positions (15.0 and 15.8 at 30 and 41 mm with 750 electrons, the others still running), to explain the best position. It has not been run on the plain or reversed magnets.

## Fixed

- **Magnets.** The five in `positronsource/magnets.json`: published, baseline, moved, plain and reversed. Coils and target do not change. All stay within the conductor, peak field and stress of the published coils.
- **Particles.** 16 new batches of 250 electrons of 6 GeV per magnet, numbered 0 to 15, with the shower made in the true field of that magnet. Four other batches, 900 to 903, are only for tuning.
- **Two trackers.** The quick one in `positronsource.py`, and CERN's RF-Track 2.8.0 with travelling-wave structures and their radial fields. Geant4 makes the showers for both, so the shower is not independently tested.
- **Same freedom.** In each tracker every magnet chooses the start of its linac among three positions 20 mm apart, on the tuning particles. The phase of the wave is chosen for every magnet by the same procedure.
- **Measure.** Positrons per electron within 3.8 % of 1.54 GeV and 16.7 mm. Error from the spread of the 16 batches.

## Decision

1. **Confirmed**: in both trackers the reversed coil beats each of the other four magnets by more than 3 sigma.
2. **Partly confirmed**: that holds in one tracker only, or not against every rival. The text will say which.
3. **Original goal**: at least 5 % over all rivals. It was missed before (3.6 % over the plain solenoid) and will be reported again whatever the result.

Reported but not used to decide: 20 MV/m, a window of 9.33 mm, steps of 2 mm, an aperture of 20 mm, and showers with the more detailed Geant4 option 4 for the plain and reversed magnets.

## Added after the result, before the runs named here

- The Geant4 option 4 showers were stopped: not one batch finished in about ten minutes. They were not part of the decision, and the reversed coil had already failed it.
- The three targets of the earlier target search are measured again in both trackers, with new particles and the baseline magnet. The rule of that search stays: the free target needs 5 % and 3 sigma over both cones.
