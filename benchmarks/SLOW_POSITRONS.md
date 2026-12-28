# More slow positrons from the same electron beam

**Question.** Is there a structure that turns the 9 MeV electron beam of the GBAR experiment at CERN into at least twice as many slow positrons, the ones that a trap can hold, as the best known kind of structure?

**Answer.** In part. A stack of thin tungsten foils cut in strips, displaced by half a strip from foil to foil, gives **about 2.6 times** as many as the best rival we found, with the published properties of tungsten. The goal fixed in advance was **not fully met**: against a rival tuned to walls that reflect 80%, the gain is 1.92. It also needs foils that differ by less than about 0.05 V, and a better cooled target than the present one. Everything is calculated. Nothing has been built or measured.

[Protocol](SLOW_POSITRONS_PROTOCOL.md) · [Programs and data](slowpositrons)

## Where the positrons are lost

The search started from the losses, not from an existing design. Of 10,000 electrons of 9 MeV, a tungsten disc of 1 mm creates about 100 positrons and lets about 17 out. GBAR [measured](https://arxiv.org/abs/2006.05966) 0.0003 slow ones. Nearly everything is lost between the inside of the metal and the exit, so a better material for creating them would change little. With the 6 GeV beam of a collider the published target already gives about half of what ideal foils could.

A slow positron must stop within some 55 nm of a surface, leave the metal, and then reach the exit without touching a wall too often.

## The design

A stack of thin tungsten foils stands behind the target, normal to the beam. Each foil is cut into strips whose voltage falls step by step towards the exit, 1 kV in all. **Neighbouring foils are displaced by half a strip.** The small sideways fields then alternate along the channel. They take away the velocity with which the positron leaves the metal, so it runs down the middle instead of bouncing between the walls.

The displacement was found by a search with free voltages on both walls and a free magnetic field. It ended at half a strip without being told.

| | Staggered staircase | Best rival found: aligned strips |
|---|---|---|
| Height towards the exit | 7 mm | 3 mm |
| Foil / gap | 5.3 / 21.2 um | 11.2 / 44.7 um |
| Strips | 52.6 um, 9% of it empty | 71.2 um, 7% empty |
| Foils in 17 mm, 10 mm wide | about 640 | about 300 |
| Positrons that stop in the stack, per electron | 0.0081 | 0.0037 |
| Escape from the channel | 16% | 26% |
| Slow positrons per million electrons, before calibration | 6.92 ± 0.04 | 2.70 ± 0.02 |

Each channel of the staircase loses more positrons than one of the rival. It wins because it still works when it is narrow and deep: the stack catches more than twice as many positrons, in foils half as thick, and about 4.5 times as many reach the channels.

The rival is an ideal version of the plain foils with an extraction field that others have proposed. Its height, foils, gap and strips were optimized under the same limits.

## Does the advantage hold?

Staircase over rival. The middle column keeps both designs fixed. The last one optimizes both again for each condition and measures them with new particles.

| Condition | Same designs | Both optimized again |
|---|---|---|
| Published properties of tungsten | 2.56 | 2.64 ± 0.04 |
| Walls that reflect nothing | 4.20 | 3.65 ± 0.05 |
| Walls that reflect 30% | 3.33 | 3.33 ± 0.04 |
| Walls that reflect 80% | 2.06 | 1.92 ± 0.03 |
| Diffusion length of 135 nm | 2.56 |  |
| Emission at 2.5 to 2.9 eV | 2.30 |  |
| Emission at 3.1 to 3.5 eV | 2.67 |  |
| Metal at 1500 K | 2.46 |  |
| Gaps 5% smaller / larger | 2.59 / 2.68 |  |
| Voltage 2% lower / higher | 2.55 / 2.56 |  |
| Strips off by 0.1 V rms | 2.23 | 2.15 ± 0.06 |
| Strips off by 0.2 V rms | 1.74 |  |
| 0.05 V between foils | 1.88 | 1.94 ± 0.03 |
| 0.1 V between foils | 1.48 | 1.51 ± 0.02 |
| 0.3 V between foils | 0.81 |  |
| Stray magnetic field of 0.2 mT | 2.16 | 2.34 ± 0.03 |
| Stray magnetic field of 1 mT | 1.48 |  |

- **Clean surfaces decide.** The staircase works with differences of a few volts, so it stays above 2 only if its foils agree within less than 0.05 V. Work functions of metals often differ by more than that between samples. The rival does not mind.
- **Magnetic shielding.** The stray field must stay near 0.2 mT or below.
- **A second design does not care.** Strips of 12.6 um with a magnetic field of 0.18 T along the exit give about 1.5 times the rival with all these defects. But they fall below it if the walls reflect nothing, and their gaps between strips are under 1 um with 5.6 kV/mm, over the limit of the protocol.

| Rule fixed in advance | Result |
|---|---|
| 1. Twice the best rival | met with the published reflection, 0.56 |
| 2. The same with reflection from 0 to 0.8 and both diffusion lengths | **not met**: 1.92 ± 0.03 with 80% against a rival tuned to it, and 2.06 against the fixed one. Met for 0 and 30%, and for both lengths |
| 3. Metal below 1500 K | met by the stack. **Not met** by the target in front of it with cooling only at its rim |
| 4. Foils of 1 um, 5 kV/mm | met: 5.3 um and 1.6 kV/mm |
| 5. Errors of 5% in gaps and 2% in voltages | met |

## Heat

- **Inside the beam a stack melts.** The first designs were there and gained thousands of degrees, so the converter-moderator foils of the third kind of rival were excluded too.
- **Behind the target.** A disc of 2 mm of tungsten stops most of the power. The stack receives about 46 W, and its hottest strip rises about 320 K over its supports, counting only conduction along the strip.
- **The target needs better cooling than the present one.** It takes about 1.9 kW and would rise about 1,800 to 2,000 K if cooled at its rim. GBAR says that its cooling can absorb the power of 1 mm, not 2. A rotating target would solve it, and is not designed here. The rival uses the same target, so the comparison does not change.

## Against GBAR as it is

The same model gives about 35 times the slow positrons per electron of the published GBAR arrangement, counting half because of the energy spread. Treat this as weak evidence: the model may underestimate GBAR by up to about three times, which would leave about 12. Most of it is not ours. The rival alone gives about 13, from the known idea of a deep stack with an extraction field.

## Checks

- **Published results, partial.** The model gives 1.8 times the yield measured by GBAR, or 4.5 times with a diffusion length of 135 nm. It reproduces the flat yield between 9 and 12 meshes, but saturates earlier than the paper says. With a 22Na source it gives 8.7 times fewer than the usual 1e-3 with 55 nm, outside the accepted factor of 5, and 3.5 times fewer with 135 nm. So **the absolute numbers are uncertain by several times** and only comparisons between designs are used.
- **Second program.** Trajectories with another integrator and another solution of the field, which shares no code.

| Escape | Main program | Second program |
|---|---|---|
| Staircase | 0.1630 | 0.1624 ± 0.0035 |
| Best rival | 0.2549 | 0.2612 ± 0.0038 |
| Magnetic design | 0.3806 | 0.3967 ± 0.0042 |

  The second one takes the channel as endless, which may explain the 4% of the magnetic design. It also exposed a mistake in the main program, which emitted positrons at slightly wrong places along the strips. All figures here are later than the correction.
- **Real foils in Geant4.** The search used tungsten of reduced density. With real foils, nearly the same as in the table, and 4 million electrons for each design, every stop weighted by its own depth, the staircase gives 2.63 ± 0.15 times the rival, and 2.62 ± 0.09 with 135 nm. Both designs gain a factor of 1.4 to 1.8 over the assumption of uniform depth. This may come from how Geant4 ends its last step, about 0.5 um, so it is one more reason not to trust absolute numbers.
- **[Red team](../universal-form-discovery/tools/ufd_redteam.py).** It optimized the rival again and left the staircase 2.5 times above it. With a finer grid it is 2.7 times, and with eight new sets of particles 2.6. Its verdict on "at least 2 times" is **overstated**, because with 0.1 V between foils only 1.6 times is left. It did not try other kinds of rival.
- **A mistake found late.** In a first version the edges of the strips moved with the grid of the calculation, and the search profited from it: most of the best pitches of the staircase were multiples of 2.5 um, with up to 20% too much yield. The potential is now averaged over each cell, the grid is finer, and all the tables were made again.

## Limits

- The rivals of the first kind, meshes, were not optimized one by one. Rows of wires with voltages, a freer version of them, were tried and gave less than foils.
- Not modelled: the charge of the beam and of the electrons knocked out of the foils, damage, dirt on the surfaces, the transport after the exit, and the loss of yield of the hottest strips.
- **Hard to build.** About 640 foils of 5 um with 130 strips each, a gap of 21 um, and errors of about 1 um. A strip that heats 320 K grows about 10 um. If it is held rigidly it bends by about 0.2 mm, ten times the gap, so every strip needs a spring that keeps it tight.
- **Not claimed as new.** Extraction by crossed fields is in a [patent](https://patents.justia.com/patent/20140184061), and converter-moderator foils in [2011](https://arxiv.org/abs/1103.0513). We found no staircase of displaced strips for positrons in what we read, but nobody has reviewed it.

**A cheap test first.** One pair of foils with a few displaced strips and a 22Na source would measure what decides the design: whether the escape survives real contact voltages.

## Reproduce

From the root, with NumPy, SciPy and Numba:

```sh
python -m benchmarks.slowpositrons.sensitivity
python -m benchmarks.slowpositrons.conditions
python -m benchmarks.slowpositrons.independent 96
(cd universal-form-discovery && python tools/ufd_redteam.py ../benchmarks/slowpositrons/redteam_case.py --budget 600)
```

`stops.json` holds the stops from Geant4. To make them again, `slowpositrons/shower.py` needs geant4_pybind 0.1.4 and the Geant4 data packages of conda-forge. `slowpositrons/heat.py` gives the temperatures.
