# How many bits can be read back from one qubit

**Question.** Four bits are encoded in one qubit, and the receiver chooses which one to read. How often can the reading be right?

**Answer.** At most $\frac12+\frac{1+\sqrt3}{8\sqrt2}=0.741481456\ldots$, with a computer-assisted proof. This is the value of the code published by
[Ambainis, Leung, Mancinska and Ozols](https://arxiv.org/abs/0810.2937), who wrote in 2008 that they did not know whether it was optimal. Its measurements,
along $x$, $y$, $z$ and $z$ again, are the only optimal ones up to rotations, reflections, and the order and sign of the axes. Without quantum effects the best is 0.6875.

| Bits | Best code known | General upper bound | Proved here |
|---:|---:|---:|---|
| 2, 3 | 0.853553, 0.788675 | equal | already known |
| 4 | 0.741481 | 0.75 | the code is optimal |
| 5 | 0.713578 | 0.723607 | no |

The success criterion below is met. Two programs with different methods agree. The extra, five bits, was not reached.

## The proof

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

## The second proof

[check.rs](qubitbits/check.rs) uses neither the relation $w$ nor the certificates. It divides the five angles into cells, and discards a cell if a quadratic
bound puts $F$ below $F^*$, if the gradient cannot vanish in it, or if $(1,2)$ is not the most parallel pair. It needs 566,534 cells and none is left. It uses doubles with a
margin of $10^{-9}$ or more, and shares only the lemma with the first proof.

## Attempts to break it

- Removing one certificate or altering one number leaves boxes undecided. So does a target 0.001 below $F^*$, with 439 of the 947 boxes.
- Without the lemma, the second program leaves cells undecided, as it must.
- Its two bounds held at 2,000,000 random points of random cells.
- 4,000,000 random configurations drawn near the optimum never exceed $F^*$ where the lemma applies.
- A local search from 200 random starts reproduces the published values for 4 to 8 bits and finds nothing better.

## Reproduce

~~~sh
python -m benchmarks.qubitbits check benchmarks/qubitbits/certificates.json.gz   # exact, about 3 seconds, only Python
python -m benchmarks.qubitbits second                                            # needs rustc, about 2 seconds
python -m benchmarks.qubitbits search --out new.json.gz                          # needs NumPy
python -m benchmarks.qubitbits local                                             # needs NumPy
~~~

## What was known, and limits

- The code is not new. What is new, as far as we found, is the proof that no other is better. In 2026,
  [Tan and Jafar](https://arxiv.org/abs/2607.10414) listed the cases with a known exact optimum and four bits in one qubit is not among them, and
  [Kondo et al.](https://arxiv.org/abs/2604.21274) gave 0.74148 only as achievable. On 2026-12-26 we also searched
  [Akibue et al.](https://arxiv.org/abs/2606.12700) and [Liu](https://arxiv.org/abs/2607.15617) for this case, and went through the titles of the works that Semantic Scholar lists as
  citing the 2008 paper. We found no proof. We did not read all those works, so one could still exist.
- Using the relation $Gw=0$ is not our idea alone. [Nechita and Laurent](https://arxiv.org/abs/2612.36545) used it in December 2026 to find the most
  incompatible four qubit measurements, a different problem with a different optimum. We found their paper after finishing the proof.
- The formula for the success probability is taken from the 2008 paper. It assumes shared random numbers, and by its results the average and the worst
  case then coincide.
- This is a result about theory. It does not improve a device.
- One author, a Claude model, wrote both programs and the lemma. No person has reviewed them, and nothing is formalized in a proof assistant.
- Five bits need six numbers in step 1 instead of three. Sampling the search tree suggests about $10^{10}$ boxes with this version, a rough estimate, so it was not run.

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
