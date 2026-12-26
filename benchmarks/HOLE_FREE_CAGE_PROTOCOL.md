# Magnetic cage without a hole: protocol, fixed before the final runs

**Question.** Atoms leave a magnetic trap where its field is zero. Can a free form keep the field above a floor in the whole cage and still be deeper than the best known traps of that kind?

**Problem.** The cage is a ball of radius 1. Conductors fill any part of the shell from $a$ to $b$, except within 15° of the $z$ axis. The peak field is 1 and the current density is at most $J$.
The depth is the smallest field on the unit sphere minus the smallest field inside. The smallest field inside must be at least the floor $\beta$ (0.95 $\beta$ is accepted, as numerical slack).

**Units.** Peak field 5 T, wall radius 5 cm, 600 A/mm², so $J=7.54$. A floor of 0.02 is 0.1 T.

| Case | $a$ | $b$ | $\beta$ | |
|---|---:|---:|---:|---|
| A | 1.1 | 1.6 | 0.02 | seen while the programs were written |
| B | 1.15 | 1.75 | 0.02 | not seen |
| C | 1.3 | 1.9 | 0.02 | not seen |
| D | 1.1 | 1.6 | 0.1 | not seen |

**Rivals.** Ioffe-Pritchard traps with 2, 3 and 4 pairs of bars, and the baseball coil. Each also has two pairs of ring coils with free currents, one of which can cancel the field at the centre. All dimensions are free: 15 or 16 numbers.
CMA-ES, 6 seeds of 4000 evaluations per kind and case, then 2000 more from the best design of each kind on a denser mesh. The peak field of a rival is measured only at its own conductors. The peak field of the free form is measured in the
whole shell, which is stricter.

**Free form.** Two layers, each with its own current function (cubic splines in the polar angle, Fourier series around the axis). Families with one mirror plane (orders 0 to 6) and two-fold (orders 0, 2, 4, 6, 8). 4 seeds of 6 starts per family and case.

**Success, all needed.**

1. Case A: at least 10 % deeper than the best rival. Cases B, C and D: deeper than the best rival.
2. A second program without spherical harmonics integrates the current of each winner directly. It agrees within 1 % of the peak field at the wall and inside.
3. The field in the shell satisfies div B = 0 and curl B = J at random points, and is continuous across the layers. A mesh at least three times denser finds no peak more than 1 % above the limit.
4. The lowest field inside is searched with local descent from many points, not only sampled. The number of turns of the field direction over the unit sphere (its degree) is 0, as it must be if there is no zero inside.

**Model check, done before.** A Biot-Savart program with the published dimensions of the ALPHA design of 2006 ([Bertsche et al.](https://physics.berkeley.edu/sites/default/files/bulk/MagneticTrapforHbar.pdf)) gives a depth of 1.14 T, a lowest field of 1.07 T and a lowest saddle of 2.21 T.
The paper gives 1.16, 1.09 and 2.25 T.

**Known before writing this**, in case A: free forms of about 0.69 with one mirror plane and 0.66 with two-fold symmetry, and a baseball coil of about 0.55.

**Amendment, before the final runs.** The second program found an error in the first: fields with an order above zero were twice too strong, in the free forms and in the rivals. The first final run was stopped after 10 of 32 free
forms, whose wrong values had been seen for all four cases, and no rival of cases B, C and D. The error was corrected, both programs now agree within 0.13 % on random free forms, a baseball coil and an Ioffe trap, and everything is run again.
Nothing else in this protocol changed. After the correction, in case A: 0.69 with one mirror plane and 0.65 with two-fold symmetry. The baseball coil has not been measured again.
