# Magnetic nozzle for an antimatter engine: protocol, fixed before the final search

**Question.** Charged pions leave the annihilation point in all directions, and a magnet turns them backwards. Does a free coil shape waste less thrust than the best classical nozzle with the same stored energy? The mass of the structure that holds a magnet grows with that energy.

**Model.** One point source on the axis of circular coils. Pions follow the true field of the coils, with no cut-off. Their momenta come from phase space of annihilation at rest with 5 ± 1 pions. The thrust efficiency is the sum of the backward momenta over the sum of their sizes. A pion that touches a coil gives nothing.

**Same limits for every design.** Sheets of current 0.1 m thick, a peak field of 12 T, and no conductor closer to the source than the shield distance.

| Case | Stored energy | Shield distance |
|---|---:|---:|
| A | 80 MJ | 1 m |
| B | 150 MJ | 1 m |
| C | 360 MJ | 1 m |
| D | 150 MJ | 1.5 m |

**Rivals,** each with its measures and currents optimized from four starts: a cone with a linear or a quadratic current, a cone in two parts with different angle and current, a cylinder with a separate mirror coil, and three coils. The best of all counts.

**Free form.** A smooth curve in the half plane, with the current free along it, turned around the axis. From the best rival and from other starts, with the same number of particles.

**Success.** The free form loses at least 20 % less thrust, 1 − efficiency, than the best rival in the four cases, in a finer mesh with particles not used in the search.

**Also reported:** the energy that the best rival needs to match the free form, the solid angle that each magnet covers as seen from the source, because gamma rays heat it, and the sensitivity to a source of finite size and to other pion spectra.

**Checks.** The field against Biot-Savart, conservation of momentum in a second program that integrates the full three-dimensional motion, two finer meshes, and `ufd_redteam.py` with the numbers of the rival free.

**Known before writing this.** The [published nozzle](https://arxiv.org/abs/1205.2281) has 85 %, with a field set to zero outside the coil. Our program gives 75 to 78 % under that assumption and finds the published position of the source, 70 to 77 % of the length. With the true field of the same coils it gives 57 %. In case B a short search gave 0.805 for a cone and 0.863 for a free form.
