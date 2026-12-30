# Analyzing mathematical problems with Arjé

The command runs models declared in JSON with Python 3.10 or later. It needs no external services. The checks are independent of each other. Arjé does not interpret a PDF automatically or certify general theorems.

~~~sh
python tools/ufd_inquiry.py
python tools/ufd_inquiry.py templates/inquiry.example.json --out report.json
python tools/ufd_inquiry.py --verify report.json
~~~

For another problem, copy the template, keep the relevant cases, change the parameters and record what justifies each hypothesis. Use a new output name. Verification recomputes the report and also compares the source files. An identical replay does not authenticate the origin of the hypotheses.

| Module | What can be checked | What remains open |
|---|---|---|
| regularity | Applicability of the initial-jump argument and arithmetic of an example | That the concrete system satisfies each hypothesis |
| spectral | Capacity bounds per use of independent Gaussian channels | The relation between those channels and a nonlinear dynamics |
| momentum | Axial momentum budget of outgoing radiation in vacuum | Additional exchanges with other fields and general geometry |
| stability | Exact inertia of a symmetric rational matrix of up to 8 dimensions | Validity of the averaged potential and the full dynamics |

## 1. Obstruction when uniform regularity is required

**Conditional proposition.** Let $\Omega$ be a smooth bounded domain of dimension $d$, with $s>d/2$ an integer. In a family of delayed equations

$$
\tau_i \partial_t u_i=-u_i+\sum_j\int_\Omega W_{ij}(x,y)
\sigma_j(u_j(y,t-\delta_{ij}(x,y)))\,dy + f_i(x,t),
$$

assume constants $\tau_i>0$, bounded continuous activations, nonnegative measurable delays bounded by $D$, Hilbert–Schmidt kernels and a common history $\phi \in C([-D,0];H^s)$ compatible at zero. The activation of one excitatory column is strictly positive on the range of the history. The same additive term $f$ applies to all kernels for a fixed stimulus. It is enough for the equations to hold in $L^2$ at almost every time.

If all small positive step perturbations in that column are allowed around an admissible kernel, the solutions cannot all belong to $C^1([0,T];H^s)$.

**Argument.** Choose an interior ball $A$ whose complement has nonempty interior. Change a single entry through $W'_{i1}=W_{i1}+\varepsilon\mathbf1_A(x)$. The $L^2$ distance is $\varepsilon\sqrt{|A||\Omega|}$. It can be made smaller than any radius, and it keeps the sign if the column is excitatory. The argument also holds for a neighborhood relative to the sign cone that admits this perturbation.

Suppose both solutions have the requested regularity. Subtract their equations at common times of validity that tend to zero from the right. The forcing cancels before the limit, so it need not be evaluated at zero. Both trajectories extended by the history are continuous in time with values in $H^s$. The Sobolev embedding into continuous functions and uniform continuity on the compact interval ensure uniform convergence of the delayed arguments to the corresponding history. Continuity of each activation on that range and Cauchy–Schwarz for the common kernel allow passing to the limit in $L^2$. This gives

$$
\tau_i(\dot u'_i(0,x)-\dot u_i(0,x)) =
\varepsilon\mathbf1_A(x)
\int_\Omega \sigma_1(\phi_1(y,-\delta_{i1}(x,y)))\,dy.
$$

The integrand has a positive minimum over the compact range of the history. The function on the right is zero outside $A$ and bounded away from zero inside $A$, except on null sets. No continuous representative can satisfy both conditions when approaching the interior boundary from both sides. The left side belongs to $H^s$ and therefore has a continuous representative. Contradiction.

In the example with unit volume, half ball, zero history, $\sigma(0)=1/2$ and $\tau=1$, it is enough to choose $\varepsilon=\eta/2$. The squared distance is $\eta^2/8$ and the jump is $\eta/4$. The program checks those quantities with exact fractions. The proof above is a written argument subject to review.

**Scope.** The same obstruction does not follow if the kernels are restricted in a stronger norm that excludes the step, if a different input is allowed per kernel, or if regularity up to zero is replaced by another condition. No universal information bound and no bifurcation has been proved either.

## 2. Why an exponent is not enough

With power $P>0$, noise variance $v>0$ and singular values $\mu_k=A k^{-\alpha}$, $\alpha>1/2$, the first real channel alone admits $\tfrac12\log_2(1+A^2P/v)$ bits per use. For any finite target $R\ge0$, the choice $A^2>v(2^{2R}-1)/P$ exceeds that target in the model. The exponent alone does not fix a common upper bound. Holding the prefactor, the operator norm or the channel fixed can change the conclusion.

The analyzer returns bounds of the optimal capacity through a feasible allocation and a tangent plane of the concave function. The tail field declares an envelope for all omitted modes. Without it, a finite-dimensional model is studied. The exact fractions are recovered by dividing allocation_ticks by ticks_per_budget. Speaking of bits per second requires a temporal law, a random source and a justification of the effective channel.

## 3. Conservation of momentum and units

With outgoing radiation as the only support and zero mean derivative of the stored momentum, the vertical reaction is $F_z=-\int\cos(\theta)\,dP/c$. A downward beam produces a positive reaction. From $|\cos(\theta)|\le1$ it follows that $P\ge Mgc$ for steady support. A mass of 1,000 kg with $g=9.80665$ m/s² requires at least 2.9399597082457 TW in that regime. Equality would be perfect collimation, with no guarantee of realizability or stability.

In SI, $GM^2g/c^3$ has units kg·m/s, whereas a power has kg·m²/s³. A correction of that form requires clarifying the dimensional scales. In general geometry it remains to be shown which fluxes enter the balance. Arjé returns inconclusive.

## 4. Stability and flat directions

For $\ddot x+d\dot x+4x^3=0$ with $d>0$, the energy $\dot x^2/2+x^4$ has derivative $-d\dot x^2$. Its sublevel sets are compact and the only invariant set in the region of zero derivative is the origin. By LaSalle's invariance principle, the origin is asymptotically stable even though $V''(0)=0$. Five independent damped quadratic coordinates can be added. This questions the general necessity of a positive definite Hessian. If the problem definition explicitly requires that matrix, the requirement still stands.

## Supporting references

- [Sobolev embeddings and Morrey's inequality, University of Pennsylvania](https://www2.math.upenn.edu/~qze/notes/ELLIPTIC%20PDE/ellipticIII.pdf)
- [Radiation momentum, OpenStax University Physics II, 16.4](https://openstax.org/books/university-physics-volume-2/pages/16-4-momentum-and-radiation-pressure)
- [Speed of light in vacuum, NIST](https://physics.nist.gov/cuu/Constants/Value/c.html)
