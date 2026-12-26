# How little mass can a warp shell have?

## Protocol, fixed before the search

**Question.** A [published shell of matter](https://arxiv.org/abs/2405.02709) shifts the space inside it with respect to the outside, slower than light and without negative energy. It needs 2.4 Jupiter
masses for a cabin 10 m in radius. An [unreviewed repository](https://github.com/IJai-code/warp-shell-minmass) by another author reduces this to 0.54 with a spherical density. How low can any distribution of matter go?

**Model.** Einstein's equations to leading order in gravity, which is where the lightest shells are: mass over radius is about 0.03. Units have G = c = 1, so mass is in metres. The matter is stationary, symmetric around the direction of motion, and
lies between radii 10 and 20. Its unknowns are the energy density $\rho$, the momentum density $q$ and the full stress $S$. Momentum and stress are conserved, and no force acts on the free surfaces.

**Measure.** In a shell with shift $\beta f(r)$ along $x$, with $f=1$ inside and 0 outside, the shift at the centre in harmonic coordinates is $\tfrac23\beta$ for every $f$. So for any matter, $\beta=\tfrac32\cdot4\int q_x/r\,dV$. All results use $\beta=0.02$. The mass is
proportional to $\beta$ in this model.

**Filter.** The null, weak, strong and dominant energy conditions hold for every observer at every point, including the edges, where thin layers count in full.

**Rival.** The lightest shell with spherical density and no stress, optimized in this same model.

**Already seen.** Spherical rival: 0.571. Momentum alone, with any shape, needs at least 0.214, and 0.427 without stress. That is 25.1 % below the rival. The search with stress has not been run.

**Success.** At least 25 % less mass than the rival, with all the conditions checked by a second program on a finer set of points and observers, and a lower bound for every shape in this model.

**What it would not mean.** The shell does not propel itself, does not exceed light and still has the mass of a planet. This is about theory and not about something that can be built.

## Result

> **Later work.** [The lead remains in full gravity](WARP_SHELL_FULL.md), against a stronger rival. That rival may have stress. In this model it needs 0.554 instead of 0.571, and the lead is 34 % instead of 35.9 %. The lower bound is now checked with exact fractions.

**The target was met in this model, to leading order in gravity.** A shell with matter spread unevenly and with internal stresses needs 35.9 % less mass than the rival. No other shape can need 40.1 % less, so there is little left to gain here.
Whether the lead survives in full gravity was not calculated. For that reason the [reality filter](../universal-form-discovery/references/FREE_FORM_DESIGN.md#reality-filter) would call it **undecided**.

| For a shift of 2 % of the speed of light and a cabin 10 m in radius | Mass (m) | Mass (kg) | Jupiter masses |
|---|---:|---:|---:|
| Published shell, 2024, full gravity | 3.33 | 4.49 × 10²⁷ | 2.37 |
| Repository of 2026, full gravity, unreviewed | 0.759 | 1.02 × 10²⁷ | 0.54 |
| Rival: spherical density, no stress, leading order | 0.571 | 7.68 × 10²⁶ | 0.405 |
| **This shell, leading order** | **0.366** | **4.92 × 10²⁶** | **0.259** |
| Lower bound for every shape, leading order | 0.342 | 4.60 × 10²⁶ | 0.243 |

The first two rows were calculated with full gravity, with margins and smooth edges. They must not be compared directly with the rest.

![Section of the shell through its axis](warpshell/shell.png)

## How the answer was reached

1. **Choosing the problem.** Three gaps were reviewed. For light traps and brain stimulation, published methods already optimize [the whole beam](https://arxiv.org/abs/2304.12848) and [the coil](https://www.biorxiv.org/content/10.1101/300616v1). For warp shells, the published design was not optimized.
2. **The best existing shell** came from the repository above, which also gives a lower limit of 2.72 × 10²⁶ kg for spherical shells. Its program counts the thin layers at the two faces by half. With its radii, counting them by half here gives 0.1996 m, close to its 0.2017 m. Counting them in full gives 0.267 m,
   so its limit is too low for the shells it describes. Both numbers use momentum alone.
3. **A cheap estimate.** Momentum alone, without stress, already allowed 25 % less mass than the rival.
4. **The full problem is convex.** Energy conditions form a convex cone, and conservation and shift are linear. A local optimum is then a global one, and every solution comes with a dual problem that bounds all shapes.
5. **The shell** is written with three smooth functions that satisfy conservation exactly. Directions in which dominant energy failed were added until none mattered. The density is then the least one allowed at each point.
6. **The bound** uses a function and a vector field on 13,200 triangles, checked on whole triangles and not only at points.

## Mathematics

**Shell.** With $s$ the distance to the axis, $q=\frac1{2\pi s}\nabla\times(s^2a)$, $S_{zz}=\frac1s\partial_s(s^2b)$, $S_{sz}=-s\,\partial_zb$, $S_{ss}=c$ and $S_{\phi\phi}=\partial_s(sc)-s^2\partial_z^2b$. These are conserved for any $a$, $b$ and $c$. On both faces $a=c=0$ and
$b$ has a double zero, so nothing pushes on the vacuum.

**Density.** Dominant energy, which includes null and weak, needs $\rho\ge\max_{|n|=1}\,(q\cdot n+|q-Sn|)$. Strong energy needs a number $x$ with $S+x\ge0$ and $x+q^T(S+x)^{-1}q\le\rho\le2x+\operatorname{tr}S$, or more density.

**Bound.** Take any $\varphi$ and $u$, and $\mu>0$, such that $\rho-6\mu\,q_z/r-q\cdot\nabla\varphi-S:\nabla u\ge0$ for all matter that satisfies the null, weak and strong conditions. Integrate over the shell. Conservation removes the terms with $\varphi$ and $u$, so the mass is at
least $\mu\beta$. Layers on the faces are included, because the inequality holds there too. Averaging any matter around the axis, and with its mirror image and reversed motion, changes neither its mass nor its shift and respects the conditions. So the bound also covers shapes without symmetry.

## The distribution of matter

For a cabin 10 m in radius and an outer face at 20 m:

- 21 % of the mass is in the first 25 cm and 12 % in the last 25 cm. Another 47 % is spread between 11 and 19 m.
- 62 % is within 30 degrees of the plane perpendicular to the motion, and only 5 % within 30 degrees of the axis.
- Momentum flows forward along the inner face, crosses outwards at the front, returns along the outer face and crosses inwards at the back.

The coefficients are in `warpshell/shell.json.gz`. This is not a building plan. The typical density is $10^{22}$ kg/m³ and thin layers exceed $10^{25}$, far above the $10^{17}$ or so of an atomic nucleus. No known matter does this.

## Checks

- A second program builds the fields from finite differences. They agree to $10^{-5}$, and the divergence in three dimensions is $10^{-10}$ of the slopes.
- 10,000 random pairs of observers at each of 1,500 points find no violation of the four conditions.
- Mass with three sets of points: 0.36557, 0.36556 and 0.36555 m.
- The test functions of the bound, applied to the shell, give $4\times10^{-5}$ of its mass instead of zero. This tests conservation up to the faces.
- The bound has a margin of $2.5\times10^{-5}$ in floating-point arithmetic. `warpshell.py prove` checks it again with exact fractions and gives at least 0.3425 m.
- The bound at 20,000 random places and 300 directions of light stays positive.

## Limits

- **Leading order in gravity.** The neglected terms are of the order of mass over radius, about 4 % at the cabin. They could change the mass by a similar amount, but this was not calculated.
- It does not say how to start, steer or stop the shell. Its shift is a one-way difference in the travel time of light through the cabin. It gives no propulsion and no travel faster than light.
- Stability, quantum effects and the existence of a material with these stresses are not studied.
- Only one ratio between the radii was studied, 2 to 1.
- The bibliography review was short. Both programs were written by Claude, and no person has checked this work.

## Reproduce

~~~sh
python -m benchmarks.warpshell check           # table above, about 20 seconds
python -m benchmarks.warpshell_check           # second program, about 2 minutes
python -m benchmarks.warpshell design new.gz   # search again, needs clarabel, about 6 minutes
python -m benchmarks.warpshell bound new.gz    # bound again, needs clarabel, about 1 minute
~~~
