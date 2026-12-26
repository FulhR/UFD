# Target and magnet of a positron source

**Nothing found here beats the published design.** A positron source fires electrons at a tungsten target, and a strong magnet gathers the positrons that come out, so that an accelerator can take them. UFD searched for the
shape of the target and of the magnet. The free targets do not beat the published cone. A magnet with a weak reversed coil looked 13 % better than the one in use, but an independent simulator shows it is 2.9 % worse.

The [rules of the last test](POSITRON_SOURCE_PROTOCOL.md) were published before its particles were made. The searches themselves were run earlier, outside this repository, with written rules.

## Setup

- **Source.** Electrons of 6 GeV with a spot of 0.5 mm, as studied for the FCC-ee collider. The [published cone](https://arxiv.org/abs/2502.10565) is 25 mm long and narrows from 1.8 to 0.6 mm in radius.
- **Magnet.** The five superconducting coils [designed at PSI](https://inspirehep.net/files/61b9479f2f4031b64d1b948c88711dd3), with 15.2 T at their centre. The [FCC project](https://indico.cern.ch/event/1408515/contributions/6526703/attachments/3072012/5434949/PositronProduction_FCCweek2025.pdf) places the exit of the target 40 mm after the peak field.
- **Measure.** Positrons per electron that arrive within 3.8 % of 1.54 GeV and within 16.7 mm. The accelerator works at 2 GHz and 13.3 MV/m with an aperture of 30 mm in radius.
- **Showers.** Geant4 11, in the true field of each magnet. At the exit of the target it gives 14.0 positrons for the published disk and 26.1 for the cone. The published values are 13.8 and 25.9.
- **Two trackers.** The quick one in `positronsource.py`, and CERN's [RF-Track](https://pypi.org/project/RF-Track/) 2.8.0 with the radial fields of the accelerating structures. The published studies cited here also use RF-Track.

## Magnet

4000 new electrons per magnet. All magnets use no more conductor, peak field or stress than the published one.

| Magnet | Quick tracker | RF-Track | Reversed coil, in RF-Track |
|---|---:|---:|---:|
| Published coils, target at 30 mm | 13.22 ± 0.08 | 15.75 ± 0.09 | −1.0 % (1.2 sigma) |
| **Published coils, target at 40 mm** | 13.72 ± 0.10 | **16.07 ± 0.10** | −2.9 % (3.4 sigma) |
| Published coils, target at 76 mm | 13.77 ± 0.05 | 14.74 ± 0.05 | +5.8 % |
| Best plain solenoid of the search | 14.10 ± 0.05 | 15.34 ± 0.06 | +1.7 % (2.4 sigma) |
| Main coil and weak reversed coil | **14.40 ± 0.07** | 15.60 ± 0.09 | |

**Decision by the rules: partly confirmed**, because the reversed coil wins by more than 3 sigma against every rival in the quick tracker only. RF-Track has the better physics and the design in use wins there, so the
reversed coil is not proposed as an improvement. The original goal, 5 % over every rival, is not met in either tracker.

## Why the first result was wrong

The first search placed the target 76 mm after the centre of the magnet. A [2022 study](https://epaper.kek.jp/ipac2022/papers/wepopt062.pdf) had found 41 mm. The published coils were moved to several positions:

| Target and conditions | Tracker | 30 mm | 41 mm | 50 mm | 60 mm | 76 mm | 105 mm |
|---|---|---:|---:|---:|---:|---:|---:|
| Disk, 2022 conditions | RF-Track | 5.77 | **5.91** | 5.82 | | 4.86 | 3.86 |
| Cone | RF-Track | 14.95 | **15.82** | 15.58 | | 15.02 | 12.45 |
| Cone | Quick, first version | 12.46 | 12.88 | 13.36 | 13.44 | **13.56** | 11.15 |
| Cone | Quick, corrected | 13.16 | 13.62 | **13.92** | 13.78 | 13.32 | 10.64 |

These runs have 750 electrons, so differences of 1 or 2 % mean little. The first version let the positrons fall behind the wave all the way to 1.54 GeV. The published studies freeze their phase after the first 200 MeV.
That slip punishes strong fields at the target and pushed the best position from about 50 to 76 mm. Every magnet of the search was tuned with that version. The rest of the difference between the trackers was not explained.

A [2023 study](https://proceedings.jacow.org/ipac2023/pdf/MOPL096.pdf) for another collider, with a wider beam and other coils, did find 83 and 92 mm, so the best position depends on the source.

## Target

4000 new electrons per target, with the published coils at 40 mm:

| Target | Quick tracker | RF-Track |
|---|---:|---:|
| **Published cone** | **13.72 ± 0.10** | **16.07 ± 0.10** |
| Cone optimized again: 25.1 mm, from 1.9 to 0.5 mm | 13.58 ± 0.09 | 15.89 ± 0.11 |
| Best free target: six pieces, partly hollow | 13.08 ± 0.06 | 15.24 ± 0.07 |

The free target gathers 5.2 % fewer positrons than the published cone in RF-Track (6.8 sigma) and 4.7 % fewer in the quick tracker. The two cones cannot be told apart.


The first test used 8000 electrons, a uniform field in the target and an earlier capture model at 20 MV/m: published cone 9.70 ± 0.02, cone optimized again 9.77 ± 0.05, best free target 9.56 ± 0.04. The search tried 640 free
targets and 640 cones, and 300 more that started from the best cone.

## Limits

- Both trackers use the same Geant4 showers. The more detailed Geant4 option 4 was planned and stopped, because it was too slow.
- The magnets were searched with the first version of the quick tracker. A search with RF-Track inside was not run, so a better coil may exist. Nothing here proves the published design optimal.
- The rest of the acceleration, up to 1.54 GeV, is a formula. Damping ring, heating, radiation, quenches and tolerances of construction are not modelled. The free target was not checked for heating.
- The coils of the reversed design push each other apart with about 258 kN.
- The peak field on the published conductor is 21.9 T in this model and 21.0 T in its paper.
- Only shapes with symmetry around the axis. The programs were written by Claude, and no person has checked this work.

## Reproduce

~~~sh
pip install numpy scipy numba geant4_pybind RF_Track   # RF-Track has its own CERN licence
export G4PK=/path/to/geant4-data                       # unpacked geant4-data-* packages of conda-forge
python -m benchmarks.positronsource limits
python -m benchmarks.positronsource shower baseline 900 4 && python -m benchmarks.positronsource shower baseline 0 16
python -m benchmarks.positronsource quick baseline 16      # minutes
python -m benchmarks.positronsource rftrack baseline 16    # about 10 minutes on 4 cores
python -m benchmarks.positronsource position cone 41
python -m benchmarks.positronsource report
~~~

`limits` and `report` need only NumPy and SciPy. The stored counts are in `positronsource/results.json`.
