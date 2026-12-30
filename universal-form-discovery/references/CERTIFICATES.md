# Exact solution and verification of constraints

From the Arjé root, with Python 3.10 or later, run

~~~sh
python tools/ufd_certify.py --out results.json
python tools/ufd_certify.py --verify results.json
~~~

For another model, copy the template and pass its path as the first argument in both commands. Use a new file for each output. The verifier takes the original problem as its reference, compiles its rows again and checks the evidence without running the elimination. It shares the translation from model to inequalities with the solver. Review separately that those equations describe the intended situation.

~~~sh
python tools/ufd_certify.py my-model.json --out my-report.json
python tools/ufd_certify.py my-model.json --verify my-report.json
~~~

Fields accept integers, decimals or fractions such as "1/3". The reader preserves JSON decimals as text. In the Python API use strings to keep every digit. Input numbers must fit in 80 characters, with a reduced numerator and denominator of up to 64 digits. Decimal exponents allow two digits. The template allows up to 100 cases. Each system allows up to 128 inequalities and 10 unknowns.

Models with sensors, a limit on the rate of change or torque are in [exact control](EXACT_CONTROL.md).

## How to check a result

Exact fractions are used for $Ax\le b$.

- **Feasible.** The report includes a vector $x$ and the slacks $b-Ax$. All must be nonnegative.
- **Infeasible.** The multipliers $y\ge0$ satisfy $y^TA=0$ and $y^Tb<0$. If an admissible point existed, the weighted sum would imply $0\le y^Tb<0$. Row indices start at zero.
- **Inconclusive.** Elimination stopped at its limits of 512 retained rows, 8192 pairs or 1536 bits per rational component. The program returns code 1 for an incomplete batch. An input or verification error returns 2. Only a fully certified batch returns 0.

The Fourier–Motzkin method eliminates each variable by combining its upper and lower bounds. The cost can grow quickly. The proofs cover nonstrict inequalities over real variables with rational coefficients.

## 1. A common input for several models

In shared_control, each matrix $B_i$ and target $t_i$ represent a scenario. We look for a single vector $u$ within the declared bounds with $|B_i u-t_i|\le\epsilon$ componentwise for all scenarios.

For $x,y\in[-1,1]$, require $|x|,|y|,|x+y-1|\le\epsilon$. Each pair of requirements admits zero error separately. Together, adding $x\le\epsilon$, $y\le\epsilon$ and $-x-y\le\epsilon-1$ gives $0\le3\epsilon-1$. The exact minimum is $1/3$, attained at $x=y=1/3$. Rounding down can change the decision.

## 2. A complete interval of gains

gain_interval allows $0<a\le k\le b$, $|t|\le T$, $T>0$, $|u(t)|\le U$. The control may depend on the target $t$ but must work for every unknown $k$. The worst absolute error of $ku(t)-t$ is minimized.

**Result.** Even if arbitrary controls are allowed, there is a linear, differentiable optimum

$$
u(t)=s t,\qquad s=\min\{U/T,2/(a+b)\},\qquad
E_*=\max\{T-aU,T(b-a)/(a+b)\}.
$$

**Necessity.** At $t=T$, $T-a u(T)\le E$ implies $E\ge T-aU$. Moreover, multiplying that inequality by $b$ and $b u(T)-T\le E$ by $a$, the sum eliminates $u(T)$ and gives $(b-a)T\le(a+b)E$.

**Sufficiency.** The proposed control respects the bound. The error is $|ks-1||t|$, largest at $|t|=T$ and, by convexity in $k$, at an endpoint of the interval. Since $s\le 2/(a+b)$, $1-as\ge bs-1$. The maximum error is $T(1-as)=E_*$. Two scenarios at $T$ are therefore enough to decide existence over the whole continuum. The report checks the formula and also returns the slope induced by the solver's witness.

With $a=1,b=3,T=2,U=1/2$ the result is $u(t)=t/4$ and $E_*=3/2$. A pointwise optimum with saturation can have a corner. That alone does not exclude a differentiable selector with uniform tolerance.

This result is for a static scalar gain. It does not include delayed fields, learning, stimulus distributions or energy conditions along trajectories.

## 3. Balance of ideal outgoing beams

In beam_balance, each beam of power $p_i\ge0$ has a unit outgoing direction $(x_i,z_i)$ in the plane, with the vertical axis positive upward. In flat vacuum, without other momentum sources and with stored momentum stationary on average, the model requires

$$
\sum x_i p_i=0,\qquad -\sum z_i p_i=Mgc,\qquad \sum p_i\le P_{\max}.
$$

Let $L=Mgc$. With directions $(3/5,-4/5)$ and $(-4/5,-3/5)$, the equations give $p_1=4L/5$ and $p_2=3L/5$. This needs $7L/5$, 40% more than the minimum of an ideal vertical beam. For $M=1$ kg and $g=1$ m/s² the threshold is 419,709,441.2 W. A single oblique beam does not compensate its lateral reaction. The comparison does not guarantee stability, absence of torque, realizability of the source or validity in curved geometries.

[Basis of radiation momentum](https://openstax.org/books/university-physics-volume-2/pages/16-4-momentum-and-radiation-pressure) · [SI value of c](https://physics.nist.gov/cuu/Constants/Value/c.html)
