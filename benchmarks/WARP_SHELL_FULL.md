# Does the lightest warp shell survive in full gravity?

## Protocol, fixed before the search

**Question.** To leading order in gravity, a shell with matter spread unevenly needs [35.9 % less mass](WARP_SHELL.md) than one with spherical density. Does a lead of at least 25 % remain with Einstein's equations in full?

**Model.** A stationary metric, symmetric around the direction of motion and with a mirror plane. It is exactly flat in the cabin and exactly a static vacuum outside (Weyl's family with even multipoles, or Schwarzschild for the rival). Between them, smooth functions describe the metric.
The matter follows from the full Einstein tensor, so conservation holds by construction. No thin layers are allowed: they become thin regions with finite density.

**What is held equal, in terms that do not depend on coordinates.**

- The cabin is a flat ball 10 m in proper radius.
- The outer face has the area of a sphere 20 m in radius.
- The shift is 0.02. It is $\tfrac32$ of the speed that the cabin has in the time coordinate that satisfies the wave equation and tends to the time of a distant observer. This is the measure of the earlier study, now exact.
- Mass is the one seen from far away.

**Filter.** Null, weak, strong and dominant energy conditions at every point, for the exact matter.

**Rival.** The lightest shell of the class used in the literature: lapse and spatial metric that depend only on the radius, and a shift along one axis with any radial profile. Here it may have any stress that this class allows, so it is stronger than the earlier rival. It is optimized with the same program.

**Already seen.** With a shift of 0.0002, where gravity is weak, a coarse search gives 0.374 for the free shape and 0.555 for the rival, both scaled to 0.02. The earlier study gave 0.366 and, without stress, 0.571. Nothing has been run at 0.02.

**Success.** At least 25 % less mass than the rival at a shift of 0.02, with all four conditions checked by a second program on a finer set of points. The search is local, because the exact problem is not convex. So it gives a shell that works and not a lower bound.

## Result

> **Correction, 2026-12-26.** The proof below was attempted on the first published shell and failed. That shell broke the conditions in a strip less than 0.1 degrees wide around the axis, where no random place had fallen. It was repaired with a little more density there. Mass, shift and size are the same to five figures. The stored shell is the repaired one, and it is the one proved.

**The target was met: the lead remains in full gravity.** For the same shift, cabin and outer size, the free shape needs 33.6 % less mass than the best shell of the usual spherical class.

| Shift of 2 % of the speed of light, cabin 10 m in radius, outer area of a sphere of 20 m | Mass (m) | Mass (kg) | Jupiter masses |
|---|---:|---:|---:|
| Rival: spherical metric, optimized, any stress | 0.538 | 7.24 × 10²⁶ | 0.382 |
| **Free shape** | **0.357** | **4.81 × 10²⁶** | **0.253** |

![Density in a section through the axis, for the free shape and the rival](warpshell/full.png)

- The mass is still a quarter of Jupiter, with densities that no known matter has. It gives no propulsion and no travel faster than light.
- The [earlier study](WARP_SHELL.md) gave 0.366 and 0.571 to leading order. Its rival had no stress. With stress, as here, the leading-order rival is 0.554 and the lead 34 %, not 35.9 %. Full gravity changes that lead very little.
- For scale, the published shell of 2024 has 2.37 Jupiter masses and the unreviewed repository of 2026 has 0.54. They were not made for exactly the same sizes and measure, so the fair comparison is the one with the rival above.

## How the answer was reached

1. **Write the metric and not the matter.** The matter follows from Einstein's equations, so it is conserved without approximation.
2. **Solve a chain of convex problems.** Each one replaces the equations by their slope at the last metric. Starting from empty space, the first problem is the leading-order one. The mass settles after about six.
3. **Distrust the points.** The first shells satisfied the conditions at the points used by the search, but the second program found failures between them, at up to a quarter of the places tested. They were discarded. The search now uses more points, and a last step adds a little matter where the conditions fail until 200,000 random places pass twice. Even so, only the proof found the strip at the axis. The stored shell went through several versions of the search and then this step. A repeat from empty space with the final program reaches the same mass, 0.3571, before the last step.
4. **Repeat with a finer description.** A finer grid, 26 by 16 cells instead of 20 by 14, gave 0.3527, or 34 % less. It still failed at a few of 40,000 places, so it is not the result.

## Mathematics

$$ds^2=-N^2(dt+w\,dr)^2+X\,dr^2+2E\sin\alpha\,r\,dr\,d\alpha+r^2(A+D\sin^2\alpha)\,d\alpha^2+r^2\sin^2\!\alpha\,A\,d\phi^2$$

**Fields.** Each of $N,X,A,D,E$ is a smooth blend of the flat cabin and the vacuum outside, plus cubic splines in radius $r$ and angle $\alpha$ that vanish at both faces with their slope. So the metric and its slope are continuous and there are no hidden layers.
The field $w$ vanishes at the faces. It is the only one that shifts the cabin. A shift $\beta f(r)$ along the axis is the case $w=\beta r f'(r)\cos\alpha$, after a change of the origin of time.

**Outside.** With $U=-\sum a_lP_l(\cos\alpha)/x^{l+1}$, $x=r-\text{offset}$, Weyl's metric is an exact vacuum, and $a_0$ is the mass.

**Shift.** Find $\psi$, with $\psi\to0$ far away, so that $t+\psi$ satisfies the wave equation: $\nabla\cdot(N(w\,dr+\nabla\psi))=0$. In the cabin $\psi$ has a uniform slope at the centre. The shift is $\tfrac32N\partial_z\psi$ there.

**Conditions.** With $\rho$, $q$ and $S$ measured by an observer at rest, they are the same convex conditions as in the earlier study, for the exact matter.

## Proof that the conditions hold everywhere

`warpshell_proof.py` proves by computer that both shells satisfy the null, weak, strong and dominant conditions at every point.

1. **Outside and in the cabin** the metric is an exact vacuum and exactly flat, so there is no matter. At the faces the metric and its slope are continuous by construction, so there are no layers.
2. **In the shell**, each cell of the grid is divided into rectangles. On each one, every function is replaced by a polynomial of degree 7 and a bound of its error, which includes rounding. Einstein's tensor is calculated with these. The factors that vanish on the axis are cancelled by hand first, so the axis is included.
3. **Dominant energy** says that the flow of energy $V$ seen by any observer $(1,v)$ is not faster than light. It holds if, for some number $m\ge0$,
   $(\rho-q\cdot v)^2-|q-Sv|^2-m(1-v^2)>0$ for all $v$. That is a positive matrix. It includes the null and weak conditions.
4. **Strong energy** holds in the same way if $\begin{pmatrix}\rho-x&-q\\-q&S+x\end{pmatrix}$ is positive and $2x+\operatorname{tr}S\ge\rho$ for some $x$.
5. On each rectangle the program tries a linear $m$ and $x$, and bounds the matrices from below. If that fails, it divides the rectangle in four.

It needed 113,281 rectangles for the free shape and 210,315 for the rival, and none was left. It agrees with the first program at random points, within its own error bounds. It rejects the free shape with 1 % more shift or 1 % less mass, and it rejected the first published shell.

The proof trusts NumPy's sine, exponential and eigenvalues within a few units of the last digit, and the program itself. No person has reviewed it, and it is not a formal proof in a proof assistant.

## Is the lower limit of the earlier study proved?

- **Now it is a proof by computer, in that model only.** `warpshell.py prove` checks every triangle with exact fractions, without rounding. No shell needs less than 0.3425 to leading order in gravity.
- The argument that turns those inequalities into a bound was written by Claude, and no person has reviewed it.
- It says nothing about full gravity. There, no lower limit is known here, and the search is local.

## Has someone published a similar shape?

A search on 2026-12-26 found no calculated shell with non-spherical matter that satisfies all the conditions. The idea is not new:

- [Bobrick and Martire (2021)](https://arxiv.org/abs/2102.06824) leave positive energy without spherical symmetry as an open question, and conjecture that flat shapes need less energy.
- The [repository of 2026](https://github.com/IJai-code/warp-shell-minmass) says that a non-spherical density could go lower, and does not calculate one.
- [Procaccia (2026)](https://doi.org/10.6084/m9.figshare.34895781) checks a shell whose shift profile was optimized with a spherical metric and fixed mass. Only summaries of that work could be read.
- A text at Academia.edu describes a ["toroidal shell"](https://www.academia.edu/145403845/The_Meyler_Fuchs_Hybrid_Warp_Drive_A_Positive_Energy_Toroidal_Shell_Design_with_Hyperbolic_Shift_Dynamics). It could not be opened, so what it calculates is unknown.

So this may be the first calculated shell of its kind, but a short search cannot establish that.

## Checks

- A second program without shared code builds the metric in Cartesian coordinates and differentiates it numerically. With at least 4,000 random observers or rays at each of 2,500 random places, plus a search for the worst ones, the four conditions hold in both shells. The smallest margin is 0.13 % of the local size of the matter.
- It also finds the same mass, area and shift, continuous slopes at the faces and vacuum outside.
- With a shift of 0.0002 the first version of the program gave 0.374 on a coarse grid, near the 0.366 of the earlier study.
- **Another measure.** Light that crosses the cabin along the axis gains time over light that goes around. For the same gain, these two shells differ by 27.7 %. Neither was optimized for that measure.

## Limits

- The proof covers the energy conditions. Shift and mass comparisons are ordinary calculations by two programs.
- The search was not stopped at the lightest shell possible: small margins were kept so that the conditions hold.
- "The same shift" has no unique meaning in full gravity. The measure was fixed before the search, and the other one above gives a smaller lead for these shells.
- The rival is the best one found in its class. A chain of convex problems does not prove that it is the best.
- Stability, formation, quantum effects, steering and a material with these stresses are not studied. Only one ratio of sizes and one shift were studied.
- Both programs were written by Claude, and no person has checked this work.

## Reproduce

~~~sh
python -m benchmarks.warpshell_proof                         # proof for the free shape, about 5 minutes
python -m benchmarks.warpshell_proof full_rival.json.gz      # proof for the rival, about 5 minutes
python -m benchmarks.warpshell_full_check                    # second program, less than a minute
python -m benchmarks.warpshell prove                         # lower limit to leading order, seconds
python -m benchmarks.warpshell_full rival rival.gz           # search again, needs clarabel and jax, about 2 minutes
python -m benchmarks.warpshell_full free free.gz 20 14       # about 30 minutes
~~~
