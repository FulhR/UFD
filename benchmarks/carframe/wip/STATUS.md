# Paused on 2026-12-29. Work in progress: nothing here is a result for the car

**Works.** `tools/ufd_topology.py`: layout (bars and panels, several loads, lower bound) and density (SIMP).
- Density against Andreassen et al. (2011), MBB beam: sensitivity filter 216.76 / 219.62 / 222.22 (printed 216.81 / 219.52 / 222.29); density filter 233.71 / 235.74 (printed 233.71 / 235.73). The sixth, 300 x 100 with the density filter (printed 238.31), never finished. Radii 2.4, 6 and 12 cells; a reading of the paper gave 16 for the finest mesh, so check it.
- Layout: +0.47% over pi F L / s and +1.4% over (4/3 + pi/2) w L^2 / s with a 16 x 16 grid (`wip/mich.py`).
- The small example with half of each load and any one bar gone settled in 7 s, before the latest changes to `solve`. With the full load it did not settle in 100 s.

**Not done.** Tests, documentation, entry in ufd.py and the changelog, `ufd_check`, a pull request. The damage example must be run again after the latest changes.

**The car.** `model.py` has the free space, the nodes, the panels, 15 loads and five materials (values from memory, sources still to be found). Every load can be carried on its own, but no structure for all of them has been accepted.
- The HiGHS program for all the loads at once was too slow (47,913 unknowns, more than 60 s without an answer).
- `wip/fast.py` solves it by weighted least squares, 2 s for 8 steps. On the small example it stops 2.3% above the exact mass and its bound is weak (17% below), and above p = 12 it diverges. Fix that first (damping, or stop at p = 8).
- Its first figure for carbon tubes on the coarse nodes is 77 kg plus 13.9 kg of cores, glue and sheets, with a bound of 43.7. Stresses share out freely there, and stiffness, buckling of the whole and damage were not checked. **Do not quote it as a result.**

**Next.** 1) Fix `fast.py` and move it into the tool. 2) Finer nodes (`Car(.15)`). 3) Elastic calculation with beams and sandwich shells, sizes, torsional stiffness, buckling and one part gone. 4) The same for the hand-drawn tube frame and the monocoque. 5) Five materials.

`wip/` scripts keep absolute paths of the machine where they ran. `vox.py` needs the drawing of the car (body.py, skin.py).
