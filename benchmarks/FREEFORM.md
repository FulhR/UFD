# Free-form design, tested on a magnetic cage for antimatter

## Protocol, fixed before the measurements

**Question.** Does `ufd_freeform` find better shapes than the earlier UFD search and than standard methods, starting from nothing but the physical law?

**Problem.** A static magnetic field is zero at the centre of a ball of radius 1 and its magnets are outside radius $a$. The score is the smallest
field on the unit sphere divided by the largest field at the magnets. It is the depth of the trap for neutral atoms that seek weak fields, for the same peak field.

**1. Search.** Same modes, same mesh and 10 seconds of one core per run. The score is measured on a mesh four times finer.

- Fields: 9 ring modes (degrees 2 to 10) and 21 modes without symmetry (degrees 2 to 4), for $a$ = 1.07, 1.17, 1.33 and 1.6, with seeds 1, 2 and 3.
- Methods: the new search, the hybrid search of the previous version (commit 1f58da4), CMA-ES, and SciPy's SLSQP on the form that maximizes $t$ with $|F|\ge t$ and $|F|\le1$, restarted at random.
- Success: the median of the new search is not below the best of the others by more than 0.002 in any of the 8 cases, and it is above the previous version in at least 6.

**2. Coils.** The rival is the classical trap, two equal coils with opposite currents, with its four dimensions free and optimized by differential evolution on the fine mesh.

- Cases: conductor from 1.1 to 1.6 (already seen while writing the tool), and two that were not: from 1.15 to 1.75 and from 1.3 to 1.9. Peak field 5 T, wall radius 5 cm, at most 600 A/mm².
- Success: at least 25 % above the rival in the seen case and above it in the other two.
- A second program computes the field of the coils from circular loops with elliptic integrals. It must agree within 1 % on the unit sphere and find no field above the limit by more than 1 %.

**3. Proof.** A second program checks the certified bound of the ideal field with exact fractions.

Known before writing this: at $a$ = 1.1 and 1.25 the ideal field beats the pure quadrupole by a wide margin, and by much less a good pair of thick coils.
