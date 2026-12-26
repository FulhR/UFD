# How many bits can be read back from one qubit

**Question.** Several bits are encoded in one qubit, and the receiver chooses which one to read. How often can the reading be right?

**Answer.** For four, five and six bits, not more often than with the codes published by
[Ambainis, Leung, Mancinska and Ozols](https://arxiv.org/abs/0810.2937). They wrote in 2008 that they did not know whether the one for four bits was optimal. The proofs are
computer-assisted. In each case the optimal measurement axes are unique up to rotations, reflections, and the order and sign of the axes.

| Bits | Largest probability | Exact value | Optimal axes | General upper bound |
|---:|---:|---|---|---:|
| 2, 3 | 0.853553, 0.788675 | already known | orthogonal | equal |
| 4 | 0.741481 | $\frac12+\frac{1+\sqrt3}{8\sqrt2}$ | $x$, $y$, $z$ and $z$ again | 0.75 |
| 5 | 0.713578 | $\frac12+\frac1{20}\sqrt{2(5+\sqrt{17})}$ | $x$, $y$, $z$ and the two diagonals of $y,z$ | 0.723607 |
| 6 | 0.694046 | $\frac12+\frac{2+\sqrt3+\sqrt{15}}{16\sqrt6}$ | the six edge directions of a regular tetrahedron | 0.704124 |

The success criteria below are met. Each case is confirmed by two programs. Without quantum effects the best for four bits is 0.6875.

## The proof for four bits

Write $F(v)$ for the mean of $\|\sum_i s_iv_i\|$ over the 8 sign vectors with $s_1=1$, and $F^*=(\sqrt2+\sqrt6)/2$. The success probability is
$\frac12+F/8$, so the claim is $F\le F^*$ for four unit vectors in space.

**1. Look at the relation between the vectors, not at the vectors.** Four vectors in space satisfy $\sum w_iv_i=0$ for some $w\ne0$.
$F$ does not change with the order or the signs of the $v_i$, so we can take $w=(1,a,b,c)$ with $1\ge a\ge b\ge c\ge0$. For such vectors to exist,
$a+b+c\ge1$. Five unknown angles become three numbers.

**2. For a fixed relation the problem is concave.** Let $G_{ij}=v_i\cdot v_j$. Then $\|\sum s_iv_i\|=\sqrt{s^TGs}$ is concave in $G$, and $Gw=0$ is
linear. Without step 1 the condition is that $G$ has rank 3, which is not convex.

**3. A certificate for a whole box.** For numbers $e_s>0$, $\sqrt{x}\le(e_sx+1/e_s)/2$. So for any $\lambda_i$, any $\nu\ge0$ and any vector $y$, if

$$B=\mathrm{diag}(\lambda)-\tfrac1{16}\sum_se_s\,ss^T-\nu\,uu^T+wy^T+yw^T\succeq0,\qquad u=(1,1,0,0),$$

then $F\le\sum\lambda_i+\frac1{16}\sum_s1/e_s-0.06\,\nu$ for all vectors with relation $w$ and $\|v_1+v_2\|^2\ge0.06$, because $\mathrm{tr}(BG)\ge0$ and $Gw=0$.
Let $\lambda,e,\nu$ be affine functions of $(a,b,c)$ and $y$ constant. Then $B$ is affine and the bound is convex, so **checking the eight corners
proves the whole box**. The affine terms cancel the error of first order in the size of the box, which is why few boxes are enough.

**4. The rest, by hand.** If $\|v_1+v_2\|^2<0.06$, the lemma below gives $F\le F^*$.

[certificates.json.gz](qubitbits/certificates.json.gz) holds 947 certificates with integers in units of $2^{-20}$. The checker walks the whole tree of boxes and tests
every corner with fractions. All bounds are strictly below $F^*$, so equality only happens in the lemma.

### Lemma

Let $t=\|v_1+v_2\|^2\le0.06$. Then $F\le F^*$, with equality only if $v_1=-v_2$ and $v_1,v_3,v_4$ are orthogonal.

Let $\delta=v_1+v_2$ and $p=v_1-v_2$. They are orthogonal and $\|p\|^2=4-t$. Let $e=v_3\cdot v_4$, and let $q$ be the sum of the squared components of $v_3$ and $v_4$ along $p/\|p\|$.
The signed sums are $\delta\pm v_3\pm v_4$ and $p\pm v_3\pm v_4$, up to sign, so $2F$ is the sum of the means of their lengths.

For $T\ge-m$, $\sqrt{m+T}\le\sqrt m+\frac{T}{2\sqrt m}-\frac{T^2}{8m^{3/2}}+\frac{T^3}{16m^{5/2}}$, as the next Taylor term is negative. The deviations of the squared lengths from
their mean are $T=2(s_3\alpha+s_4\beta+s_3s_4e)$, with means $0$ for $T$, $4(\alpha^2+\beta^2+e^2)$ for $T^2$ and $48\alpha\beta e$ for $T^3$. Here $\alpha,\beta$ are the products of $v_3,v_4$ with $\delta$ or $p$.

- *Second group.* $m'=6-t$ and $\alpha^2+\beta^2=(4-t)q$. As $|\alpha\beta|\le(\alpha^2+\beta^2)/2$ and $|e|\le1$, the mean is at most
  $\sqrt{m'}-\frac{e^2}{2m'^{3/2}}-\frac{(4-t)q}{m'^{3/2}}\left(\frac12-\frac{3}{2m'}\right)$.
- *First group.* $m=2+t$. Let $S=\alpha^2+\beta^2$ and $k=\frac3{2m}\le\frac34$. The mean is at most $\sqrt m-\frac{e^2}{2m^{3/2}}-\frac{S}{m^{3/2}}(\frac12-k|e|)$. As $\delta\perp p$, the Gram matrix of
  the parts of $v_3,v_4$ perpendicular to $p$ gives $t(1-q-|e|)\le S\le t(1+|e|)$. Whatever the sign of $\frac12-k|e|$, this implies
  $S(\frac12-k|e|)\ge t\left(\frac12-\frac q2-(\frac12+k)|e|\right)$.

Add both and use $\sqrt{2+t}-\sqrt2\le\frac t{2\sqrt2}$, $\sqrt{6-t}-\sqrt6\le-\frac t{2\sqrt6}$ and $m^{-3/2}\ge2^{-3/2}(1-\frac34t)$:

$$2(F-F^*)\le-0.02734\,t+0.13259\,t^2+0.44195\,t|e|-0.2031\,e^2-(0.0663-0.0107)\,q.$$

Maximizing over $e$ leaves at most $(-0.02734+0.3731\,t)\,t$, which is negative for $0<t\le0.06$. The program checks these last inequalities with fractions.

## The second proof for four bits

[check.rs](qubitbits/check.rs) uses neither the relation $w$ nor the certificates. It divides the five angles into cells, and discards a cell if a quadratic
bound puts $F$ below $F^*$, if the gradient cannot vanish in it, or if $(1,2)$ is not the most parallel pair. It needs 566,534 cells and none is left. It uses doubles with a
margin of $10^{-9}$ or more, and shares only the lemma with the first proof.

## Five and six bits

The method of the second proof extends to $n$ bits. $F$ is now the mean over $2^{n-1}$ sign vectors, and the success probability is $\frac12+F/(2n)$.

**1. A bound that is exact to first order.** Take unit vectors $c_i$, let $S_s=\sum s_ic_i$ and $m_s=\|S_s\|$. For other unit vectors $v_i=c_i+d_i$,
$\sqrt x\le\frac12(x/m+m)$ with $x=\|\sum s_iv_i\|^2$ bounds $F$ by a quadratic polynomial of the $d_i$. As $c_i\cdot d_i=-\|d_i\|^2/2$, most of its positive curvature cancels. This is why cells
can be large, and why few are needed.

**2. A local lemma.** Let $v^*$ be the best known axes and let $\sum\|d_i\|^2\le\rho^2$ with $v_i=v_i^*+d_i$. Then $F(v)<F(v^*)$ unless $v$ is a rotation of $v^*$. Here $\rho=0.05$ for five bits and
$0.04$ for six.

- *Critical point.* For each axis, the set of axes has two mirror planes through it. By symmetry, the gradient $g_i$ of $F$ at $v^*$ lies in both, so $g_i=\alpha_iv_i^*$.
- *Upper bound.* Let $u_s=S_s/m_s$ at $v^*$, $\Delta_s=\sum s_id_i$, $\alpha_s=u_s\cdot\Delta_s$ and $\beta_s$ the length of the part $P_s\Delta_s$ perpendicular to $u_s$. Then $|\alpha_s|\le R=\sqrt n\,\rho$.
  From $\sqrt{A^2+b^2}\le A+b^2/(2A)$ and $\frac1{m+\alpha}\le\frac1m-\frac\alpha{m^2}+\frac{R^2}{m^2(m-R)}$,
$$F(v)-F(v^*)\le\sum_i\alpha_i\,v_i^*\cdot d_i+\mathop{\mathrm{mean}}_s\left[\frac{\beta_s^2}2\left(\frac1{m_s}+\frac{R^2}{m_s^2(m_s-R)}\right)-\frac{\alpha_s\beta_s^2}{2m_s^2}\right],\qquad v_i^*\cdot d_i=-\tfrac12\|d_i\|^2.$$
- *An almost flat direction.* With six bits, $F$ hardly changes along one direction $e$. It leads from the best code to a second local maximum with probability 0.694042, only $5\cdot10^{-6}$ lower.
  A plain estimate of the cubic term $\alpha_s\beta_s^2$ would hide the small curvature there. Write $d=ce+d'$ with $d'\perp e$. The program checks with integers that the mean of the
  part in $c^3$ is zero, and that the part in $c^2$ only sees $v_i^*\cdot d_i'=-\frac12\|d_i\|^2$. Every other part has two factors $d'$, and is bounded by $\rho$ times a quadratic form in $d'$.
- *Rotations.* Rotate $v$ to minimize $\sum\|d_i\|^2$. Then $\sum v_i^*\times d_i=0$.
- *One matrix.* Adding $\frac\gamma2\left(\frac{\|d_i\|^4}4-(v_i^*\cdot d_i)^2\right)=0$ and a multiple of $\|\sum v_i^*\times d_i\|^2=0$, and using $\|d_i\|\le\rho$, the bound is at most a quadratic form in $d$. The program
  checks with fractions that it is negative definite.

**3. Two searches.** Every configuration is in a cell where the bound is below the best known value, or within $\rho$ of the best known code, or in another order.

| | [cells.rs](qubitbits/cells.rs) | [lines.c](qubitbits/lines.c) |
|---|---|---|
| Coordinates | angles | points on the faces of a cube |
| Arithmetic | doubles with a margin of $10^{-9}$ | integers in units of $2^{-28}$ with a margin of 512 units, or 64 in step 4 |
| Cells, five bits | 41,984,512 | 62,513,570 |
| Cells, six bits | 5,547,743,956 | 7,204,341,956 |
| Cells left | 0 | 0 |

Both use the bounds of steps 1 and 4 and the lemma of step 2, each with its own code.

**4. A sharper bound for small cells.** Step 1 drops the negative curvature of $F$, which matters near the flat direction. In cells smaller than 0.1, the programs keep it. They use the
quadratic bound of the lemma, without the cubic term, around the centre of the cell. If $g\cdot d-\frac12d^TMd$ is that bound and $\sum\|d_i\|^2\le\sigma^2$, then for every $\tau$ with $M+\tau I\succ0$ it is
at most $\frac12g^T(M+\tau I)^{-1}g+\frac12\tau\sigma^2$. In the second program, doubles only propose a triangular factor and a point, and integers check that both are good enough.

**Stopping rule.** Six bits took 2 hours and 21 minutes from the first test to the last cell, within the three hours. The second search was started again twice, because it was too slow near the flat direction:
once to add step 4, and once to share the work among cores and use a smaller margin. The searches above are complete runs of the final versions, in 32 and 16 parts.

## Attempts to break it

- Removing one certificate or altering one number leaves boxes undecided. So does a target 0.001 below $F^*$, with 439 of the 947 boxes.
- Without the lemma, the second program leaves cells undecided, as it must.
- Its two bounds held at 2,000,000 random points of random cells.
- 4,000,000 random configurations drawn near the optimum never exceed $F^*$ where the lemma applies.
- Five bits: without the local lemma the first search leaves 157,929 cells. With twice the radius (five bits) or a radius of 0.055 (six), the lemma
  no longer holds. For six it also fails if the flat direction is replaced by zero or by a wrong one.
- With cells that stop at 1/64, the second search reports 6,467 cells left for five bits, so it does count what it cannot close.
- The two bounds of the first search held at 300,000 random points, in the test that `cells` runs first. The sharper bound of the second search held at 173,835.
- Of a million random configurations near each code for five and six bits, none exceeds the best value.
- A local search from 200 random starts reproduces the published values for 4 to 8 bits and finds nothing better.

## Reproduce

~~~sh
python -m benchmarks.qubitbits check benchmarks/qubitbits/certificates.json.gz   # exact, about 3 seconds, only Python
python -m benchmarks.qubitbits second                                            # needs rustc, about 2 seconds
python -m benchmarks.qubitbits cells 5                                           # needs rustc and gcc, under a minute on 4 cores
python -m benchmarks.qubitbits cells 6                                           # the same, about 80 minutes
python -m benchmarks.qubitbits search --out new.json.gz                          # needs NumPy
python -m benchmarks.qubitbits local                                             # needs NumPy
~~~

## What was known, and limits

- The codes are not new. What is new, as far as we found, is the proof that no others are better. In 2026,
  [Tan and Jafar](https://arxiv.org/abs/2607.10414) listed the cases with a known exact optimum and four or more bits in one qubit are not among them, and
  [Kondo et al.](https://arxiv.org/abs/2604.21274) gave 0.74148, 0.71358 and 0.69405 only as achievable. On 2026-12-26 we also searched
  [Akibue et al.](https://arxiv.org/abs/2606.12700) and [Liu](https://arxiv.org/abs/2607.15617) for this case, and went through the titles of the works that Semantic Scholar lists as
  citing the 2008 paper. We found no proof. We did not read all those works, so one could still exist.
- Using the relation $Gw=0$ is not our idea alone. [Nechita and Laurent](https://arxiv.org/abs/2612.36545) used it in December 2026 to find the most
  incompatible four qubit measurements, a different problem with a different optimum. We found their paper after finishing the proof.
- The formula for the success probability is taken from the 2008 paper. It assumes shared random numbers, and by its results the average and the worst
  case then coincide.
- This is a result about theory. It does not improve a device.
- One author, a Claude model, wrote all the programs and lemmas. No person has reviewed them, and nothing is formalized in a proof assistant.
- The method for four bits would need about $10^{10}$ boxes for five, a rough estimate. The other method made five and six possible. Before step 4 and the flat direction, six was out of reach
  too: the first version filled the valley around the best code with tiny cells.
- Seven bits were not tried. The sixth bit multiplied the cells by more than 100.

## Protocol

This section was committed before any proof was attempted. A local search had already reproduced the published values for 4 to 8 bits.

**Question.** $n$ bits are encoded in one qubit. The receiver chooses one bit and measures. Sender and receiver may share
random numbers. What is the largest probability $p_n$ of reading the chosen bit correctly? By
[Ambainis, Leung, Mancinska and Ozols](https://arxiv.org/abs/0810.2937),

$$p_n=\frac12+\frac1{2n}\max_{v_i\in S^2}\;\mathop{\mathrm{mean}}_{s\in\{\pm1\}^n}\Big\|\sum_i s_iv_i\Big\|.$$

**Baseline.** The same paper proves $p_n\le\frac12+\frac1{2\sqrt n}$, which is reached for $n=2,3$. For $n=4$ this gives 0.75, and the best known
code gives $\frac12+\frac{1+\sqrt3}{8\sqrt2}=0.741481\ldots$. The authors write that they do not know whether it is optimal. For $n=5$ the best known value is
$\frac12+\frac1{20}\sqrt{2(5+\sqrt{17})}=0.713578\ldots$.

**Success.** A complete proof of the maximum for $n=4$: every configuration is covered, all inequalities are checked in exact
or outward-rounded arithmetic, and a second program with a different arithmetic confirms it.

**Extra.** The same for $n=5$. **Failure.** Any region of $n=4$ left undecided.

**Prediction.** The known code is optimal for $n=4$. The proof is feasible for $n=4$ and doubtful for $n=5$.

**Null hypothesis.** The known codes are already optimal, so a proof gives certainty and not a better code.

## Protocol for five and six bits

Committed on 2026-12-26 before the full search, after a small test.

**Change of method.** The direct search of the second proof, extended to five bits, needs far fewer cells than the estimate above. With targets 0.04, 0.02, 0.01, 0.005, 0.0025 and
0.001 above the best known $F$, it closed everything with 0.8, 2.5, 5.5, 12, 20 and 30 million cells, in 3 seconds or less. At the best known value itself, 50 million cells left
only small ones undecided. So the proof should be possible with a local argument around the best code. The estimate of $10^{10}$ boxes was right for the other method only.

**Success for five bits.** Every cell is discarded or lies in the neighbourhood covered by a local lemma checked with fractions, and a second program with integer
arithmetic and other coordinates confirms it. **Failure.** Any cell left undecided, or programs that disagree.

**Six bits.** The same search at 0.06 above the best known value needs 24 million cells, and 5 bits needed about 150 times more to go from there to the end. This suggests
$10^9$ to $10^{11}$ cells. A second local maximum only $6\cdot10^{-5}$ below the best one can make it worse. It is attempted only after five bits.

**Stopping rule.** Five bits: stop after one hour of computing on 4 cores. Six bits: stop after three hours in total. If the rule stops a search, the best upper bound proved until
then is reported.

**Prediction.** The known code is optimal for five bits. For six, the search is doubtful.
