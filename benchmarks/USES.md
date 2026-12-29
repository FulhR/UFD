# New uses of known phenomena

[Protocol](USES_PROTOCOL.md) · tool `tools/ufd_uses.py` · data [five.json](uses/five.json) and [ordinary-steel.json](uses/ordinary-steel.json)

**In short:** none of the five uses passed. One of them, repeated in a case chosen after seeing the result, does pass in calculation.
It is a hypothesis with an experiment that can refute it. Nothing was built.

| Use | It gives | Best rival | Gain | Draws with 2 times or more (target 90%) |
|---|---:|---:|---:|---:|
| Clocks through two walls of stainless steel with a vacuum gap | error of 31 ps | 354 ps, two-way magnetic tone | 11 | 79% |
| Clocks through one steel wall that can be touched | 30 ps | 100 ps, two-way ultrasound | 3.3 | 62% |
| Desalinate with the push of ice | 8 kg per m2 and night | 1,080 kg, solar panel and reverse osmosis | 0.007 | 0% |
| Pump clean air at night without electricity | 1.2 m3 per m2 and night | 6,480 m3, solar panel and fan | 0.0002 | 0% |
| Concentrate oxygen with a magnet | 0.6 Pa | 150,000 Pa, molecular sieve | 0.000004 | 0% |
| **Second round:** clocks through two walls of ordinary steel with a vacuum gap | 31 ps | 623 ps, cosmic muons | 20 | **97%** |

## Setting clocks with antimatter

When a positron meets an electron, two photons of 511 keV leave at the same instant in opposite directions, and part of them cross steel.
Two small crystals, one inside a closed box and one outside, see them. The difference between the two lists of arrival times is the error
between the clocks, apart from a fixed delay. No cable, hole or window is needed, and the devices need not touch the wall.
The lists still have to be compared, so a slow channel, such as a magnetic one, must cross too.

- **Rate.** With sodium-22 of 1 MBq, which is the [total activity exempt in the EU](https://legislation.gov.uk/eudr/2013/59/annex/VII/data.htm),
  crystals of 1 cm and two walls of 1 cm of steel, the simulation gives 456 pairs per second. Cosmic muons, which need no source, cross both
  crystals about once an hour. The simulation gives the attenuation of iron 2.3% below [NIST](https://pml.nist.gov/PhysRefData/XrayMassCoef/ElemTab/z26.html); the target was 3%.
- **Scattering** in the steel affects 46% of the pairs and adds a spread of only 18 ps.
- **What limits it.** Delays of the electronics that change with temperature, taken as 30 ps, from 10 to 100. The result depends on that and on the quality of the clock.
- **Where it does not pay.** If the wall can be touched, ultrasound may be as good. If a hole or a cable is allowed, use it: networks reach about 100 ps or better.
  With large detectors, muons may be enough: [4.3 ns with 1 m2](https://pmc.ncbi.nlm.nih.gov/articles/PMC10097806).

**How to refute it.** Put two crystals with independent clocks at both sides of two steel plates, with the source beside the outer one, and a cable
used only to know the truth. The idea fails if fewer than 150 pairs per second are seen, or if the error is above 180 ps after one hour.

**Is it new?** The search found clocks set by muons and by pairs of optical photons, and sodium-22 used to calibrate PET scanners and to test
[network clocks](https://arxiv.org/pdf/1908.08009). It found nobody who sets separate clocks through a closed wall with annihilation photons. Calibrating a scanner
with such a source is close to the same idea, so the step may look obvious to an expert. Two patents that could be close, US9632187 and
US20210270993, could not be opened and have to be read before calling it new.

## Limits

- Many data are assumptions, marked in the files: the stability of the clocks, of the magnetic tone and of the ultrasound were not taken from measurements.
- The published timing, 85 to 137 ps, is for crystals of 2 to 3 mm. For 1 cm this work assumes 200 ps before the scattering.
- Only one collision in each crystal is simulated, and the steel plates are flat.
- The second round was chosen after seeing the first, and the same model wrote the idea, the rivals and the check.
