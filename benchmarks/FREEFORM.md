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

## Results

| Criterion | Outcome |
|---|---|
| 1. Search | **Met.** Never more than 0.0007 below the best of the others, and above the previous version in 7 of 8 cases |
| 2. Coils | **Not met.** The gain over the best pair of coils is 9.8 %, not 25 %. It holds in the two unseen cases, with 8.1 % and 8.0 % |
| 3. Proof | **Met.** The exact program proves the bound of every ideal field |

**1. Search.** Median score of three seeds.

| Modes | $a$ | New | Previous UFD | CMA-ES | SLSQP |
|---|---:|---:|---:|---:|---:|
| 9 rings | 1.07 | 0.8712 | 0.7052 | 0.8711 | 0.8711 |
| 9 rings | 1.17 | 0.7442 | 0.6137 | 0.7442 | 0.7442 |
| 9 rings | 1.33 | 0.6111 | 0.6083 | 0.6111 | 0.6111 |
| 9 rings | 1.6 | 0.4763 | 0.4763 | 0.4763 | 0.4763 |
| 21 free | 1.07 | 0.7304 | 0.5123 | 0.7283 | 0.7282 |
| 21 free | 1.17 | 0.6488 | 0.4790 | 0.5334 | 0.6481 |
| 21 free | 1.33 | 0.5445 | 0.5402 | 0.5452 | 0.5419 |
| 21 free | 1.6 | 0.4299 | 0.4296 | 0.4303 | 0.4299 |

The new search is better than the previous UFD. It **ties with SLSQP**, a standard method, so its value is not the optimizer. It is the path around it: choosing the
family, dropping what does not pay, distrusting the mesh, designing the coils and explaining it. The first attempt at this comparison was stopped without output and started again.

**2. Coils.** Score of the free form against the best pair of opposite coils, from SciPy or from the tool, whichever is better.

| Conductor | Free form | Best pair | Gain | Best ideal field found | Ceiling $1/a$ |
|---|---:|---:|---:|---:|---:|
| 1.1 to 1.6 | 0.7767 | 0.7071 | 9.8 % | 0.8278 | 0.9091 |
| 1.15 to 1.75, unseen | 0.7269 | 0.6726 | 8.1 % | 0.7660 | 0.8696 |
| 1.3 to 1.9, unseen | 0.6133 | 0.5680 | 8.0 % | 0.6317 | 0.7692 |
| 1.1 to 1.6, finer blocks | 0.7980 | 0.7071 | 12.9 % | 0.8278 | 0.9091 |

The last row uses three layers and 24 rows. It was tried after seeing the others, so it is outside the protocol.

- **Why the 25 % was wrong.** The threshold came from a rival that could only use the blocks of the grid. It scored 0.6209, and the free form was 25.1 % above it. With its dimensions free the same
  classical trap reaches 0.7071. The tool now always optimizes the rival. Even the ceiling is only 28.6 % above it.
- **Against the textbook field**, the pure quadrupole, the ideal field gains 82 % at $a=1.1$ (0.8259 proved, against 0.4545). That number is not a fair measure of progress.
- **Mesh.** The first version reported 0.8031 for coils that really scored 0.7384, because the peaks of the field fell between the points of the mesh. The tool now adds the worst points of a finer mesh and checks on a third.
- The program with circular loops agrees on the unit sphere to four decimals. The largest field that it finds at the magnets is between 0.991 and 1.004 of the limit.

**The path.** The tool kept rings and abandoned the families without that symmetry, up to degree 4. It abandoned every odd degree. From this it inferred that the coils come in mirrored pairs with opposite
currents. `python universal-form-discovery/tools/ufd_freeform.py explain benchmarks/freeform/cage-a.json` prints it all, with the building plan.

**In real units.** With 5 T at the magnet and a cage of 5 cm radius, the finer design holds ground-state antihydrogen up to about 2.7 K. This is a calculation, not a measurement. It is not comparable with an experiment such as ALPHA,
whose trap is long, keeps a strong field at the centre and must also hold the charged particles that form the atoms.

## Attempts to break it

- An altered score or certificate is rejected, also with a new digest. See `tests/test_freeform.py`.
- Every current was changed at random by up to 1 % in 50 trials. The score stays above 0.772 in the first case.
- A separate search in all shapes up to degree 6, with 45 modes, at $a$ = 1.1 and 1.25, found nothing better than rings of the same degree.

## What was known, and limits

- Traps with higher multipoles are not new. ALPHA uses an octupole ([design](https://arxiv.org/abs/0704.3320)). [Performance bounds of magnetic traps](https://arxiv.org/abs/2208.13192) gives limits of curvature for a given power in 2022 and names the depth
  without computing it. We found no optimum of the depth for a given peak field, but the search was short. One related record, [a Schwarz constant for source-free fields](https://zenodo.org/records/25243058), could not be opened.
- The ceiling $1/a$ is a short argument, given in the [reference](../universal-form-discovery/references/FREE_FORM_DESIGN.md#two-facts-behind-the-numbers). It may be known. It is not reached, and no design here is proved optimal.
- The field is zero at the centre. Atoms can flip their spin there and escape, a known loss of these traps. A first exploration of cages without that hole did not reach a clear result.
- The peak field is not the only limit of a superconductor. Heat, a magnetic pressure of about 10 MPa, quenches, supports and the entrance of the atoms are not modelled. The free form also needs more current: 1.28 million ampere-turns in the finer design.
- One author, a Claude model, wrote all the programs. No person has reviewed them.

## Reproduce

~~~sh
python -m benchmarks.freeform check benchmarks/freeform              # exact proof, about 4 seconds, only Python
python -m benchmarks.freeform loops benchmarks/freeform              # needs NumPy, about 2 minutes
python -m benchmarks.freeform rival benchmarks/freeform              # needs SciPy, about 2 minutes
python -m benchmarks.freeform search --out new.json                  # needs NumPy, SciPy and cma, about 5 minutes
~~~
