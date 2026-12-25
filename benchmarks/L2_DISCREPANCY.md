# Optimal point sets for the L2 star discrepancy

<!-- table -->
**Question.** How evenly can $n$ points be spread over a square? The $L_2$ star discrepancy $D$ measures the error of
estimating areas, and of numerical integration, by counting points.

**Answer.** The table gives the exact minimum for $n\le10$, with a computer-assisted proof, and one single optimal set up to
reflection in the diagonal. Two programs confirm $n\le9$. The case $n=8$ is one of 25 in the
[MinMax Arena](https://minmaxarena.com/en/problems/l2-star-discrepancy) table, which listed no optimality proof on 2026-12-25. Its record,
0.045764700207 after rounding up, is optimal: its $D^2$ exceeds the minimum by less than $10^{-19}$, the effect of its nine decimals.

| $n$ | Minimum $D^2$ | $D$ | Orders | Boxes, prove.c | Boxes, check.rs |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.06602613923637 | 0.2569555199570 | 1 | 1 | 1 |
| 2 | 0.02155966109126 | 0.1468320846792 | 2 | 14 | 30 |
| 3 | 0.01154224352502 | 0.1074348338530 | 5 | 83 | 324 |
| 4 | 0.00717402157200 | 0.0846995960557 | 17 | 661 | 3,460 |
| 5 | 0.00482658451579 | 0.0694736246052 | 73 | 5,391 | 33,904 |
| 6 | 0.00353800364223 | 0.0594811200485 | 398 | 53,708 | 436,426 |
| 7 | 0.00267498579475 | 0.0517202648364 | 2,636 | 621,118 | 6,209,328 |
| 8 | 0.00209440778498 | 0.0457647002064 | 20,542 | 8,232,138 | 99,538,410 |
| 9 | 0.00169238679289 | 0.0411386289622 | 182,750 | 125,445,306 | 1,781,494,164 |
| 10 | 0.00141078474654 | 0.0375604146216 | 1,819,148 | 2,178,645,948 | not run |

Digits are truncated, not rounded. The points, with 40 decimals, and what each program left are in [proofs.json](l2disc/proofs.json).
The success criterion below, a complete proof for $n=8$ with a second program, is met. The prediction that $n=8$ was doubtful was wrong.
<!-- end -->

## Why finitely many polynomials are enough

For points $p_k=(x_k,y_k)$, Warnock's formula gives

$$D^2=\frac19-\frac1{2n}\sum_k(1-x_k^2)(1-y_k^2)+\frac1{n^2}\sum_{i,j}(1-\max(x_i,x_j))(1-\max(y_i,y_j)).$$

**1. Fixing an order only overestimates.** Choose an order of the points for $x$ and one for $y$, and replace each maximum by
the coordinate of the later point. As $1-\max(a,b)\le 1-a$, the polynomial $F$ obtained satisfies $F\ge D^2$ on the whole
square, with equality where the orders are right.

**2. No optimal point touches the upper or right side.** A point with $x=1$ contributes nothing, whatever its $y$. Move it to
$(1-\varepsilon,y)$. $D^2$ changes by at most
$\varepsilon(1-y)\left[-\frac{(1+y)(1-\varepsilon/2)}{n}+\frac{2n-1}{n^2}\right]$, which is negative for $\varepsilon$ small and $y<1$ close to 1.

**3. The optimum is a critical point with distinct coordinates.** Let $P$ be optimal, with orders right for it. By step 1,
$P$ minimizes $F$ over the square. Here $\partial F/\partial x_k=x_k(1-y_k^2)/n-S_k/n^2$ with $S_k\ge1-y_k>0$, so $x_k=0$ is impossible, $x_k$
is interior and the derivative vanishes. If $x_i=x_j$, both orders of $i$ and $j$ are right, and their values of $S_i$ differ by
$2(1-\max(y_i,y_j))>0$. The derivative cannot vanish for both. The same holds for $y$.

**4. Two equations for each point.** Number the points by increasing $x$. Let $A_k$ be how many of the earlier points lie below point $k$. Then $\nabla F=0$ says

$$n\,x_k(1+y_k)=1+2A_k+2\sum_{j<k,\;y_j>y_k}\frac{1-y_j}{1-y_k},\qquad
n\,y_k(1+x_k)=1+2A_k+2\sum_{j>k,\;y_j<y_k}\frac{1-x_j}{1-x_k}.$$

Every quotient lies in $[0,1]$.

**5. The value.** Substituting the first equations gives $D^2=\frac19-\frac1{2n}\sum_k(1-x_k)^2(1-y_k^2)$ at such a point, and
the second ones give the same with $x$ and $y$ exchanged.

A minimum exists by compactness. So it is enough to list, for each of the $n!$ orders, the solutions of step 4 with
$D^2$ at most the value of a known set.

**A consequence.** If every other point lies below-left or above-right of point $k$, both sums are empty, so $x_k=y_k=t$ with
$t(1+t)=(2k-1)/n$. This gives the exact optima $(\sqrt5-1)/2$ for $n=1$, and $(\sqrt3-1)/2$ and $(\sqrt7-1)/2$ for $n=2$.

## How the search proves it

Each order starts with the box $[0,1]^{2n}$. The equations of step 4, solved for $x_k$ and for $y_k$ with interval bounds, shrink
it. A box is discarded if they become impossible, if the order is violated or if $D^2$ must exceed the known value.
Otherwise it is split in two. Boxes smaller than the resolution are reported.

| | [prove.c](l2disc/prove.c) | [check.rs](l2disc/check.rs) |
|---|---|---|
| Arithmetic | doubles, every bound widened | integers in units of $2^{-30}$, rounded outward |
| Orders | one of each reflected pair | all $n!$ |
| Bounds on $D^2$ | step 5, and a second-order bound | step 5 |

The second-order bound uses that $\nabla F=0$ at the solution $p$, so $F(c)-F(p)\le\frac12\sup d^THd$ for the centre $c$ of
the box, with $d=c-p$ and $H$ the Hessian over the box. It makes the search about six times faster for $n=8$.

[l2disc.py](l2disc.py) then works with fractions. Krawczyk's test shows that each reported region contains
exactly one solution, a second one encloses it within $2^{-150}$, and Warnock's formula gives the value.
The reported regions are the same configuration and its reflection.

## Attempts to break it

- A loose bound must keep every local minimum. Local searches from 1500 random starts for $n=4,5,6$ found 9, 25 and 27 local
  minima below the bound, counting reflections. Both programs kept all of them.
- A bound below the minimum must leave nothing. For $n=5$ both programs left nothing. For $n=6,7$ `prove.c` left nothing, and `check.rs` left boxes only
  where the bound was closer to the minimum than its resolution.
- For $n=8$ the first local search ended in the second-best set. The proof rejected it and pointed to the right one.
- A numerical integral of the definition on a $1000\times1000$ grid gives 0.0020944145 for the $n=8$ set, against 0.0020944078.

## Reproduce

Needs Python 3.10, gcc and rustc.

~~~sh
python -m benchmarks.l2disc check benchmarks/l2disc/proofs.json   # exact part, seconds
python -m benchmarks.l2disc prove 8                                # everything for n=8, under a minute on 4 cores
~~~

## What was known, and limits

- Optimal sets were known for one point ([Pillards, Vandewoestyne and Cools](https://portal.mardi4nfdi.de/wiki/Publication:2432729)) and two points
  ([Larcher and Pillichshammer](https://doi.org/10.1016/j.cam.2006.09.004)). [Clément's thesis](https://sites.math.washington.edu/~fclement/PhD_Thesis_1707.pdf) cites both. We read the abstract of the second, not its value. The periodic measure is settled for $n\le16$ and is a different one. The
  $L_\infty$ measure is also different and known up to [$n=21$](https://arxiv.org/abs/2311.17463).
- We found no proof for $n\ge3$ in the searches of 2026-12-25. This is not a guarantee that none exists.
- The point sets are not better than known ones. For $n=8$ the set was already in the public table. What is new is the proof that nothing beats it.
- The same author, a Claude model, wrote both programs, and they share steps 1 to 5. No person has reviewed the argument, and it is not
  formalized in a proof assistant. The result also relies on the compilers and on IEEE arithmetic in the case of `prove.c`.
- The number of boxes grows 13 to 17 times for each extra point, so $n=12$, the next case in the table, would take more than a
  day on 4 cores with this version. It was not run.

## Protocol

This section was committed before any search or proof was run.

**Question.** Place $n$ points in the unit square so that $D^2=\int_{[0,1]^2}(\#\{p_i\in[0,a)\times[0,b)\}/n-ab)^2\,da\,db$
is as small as possible. Can UFD prove what the minimum is?

**Baseline.** The [MinMax Arena](https://minmaxarena.com/en/problems/l2-star-discrepancy) table, read on 2026-12-25, lists 25 cases and
no optimality proof. Its record for two dimensions and $n=8$ is $D=0.045764700207$. The periodic version was settled
for $n\le16$ by [Hinrichs and Oettershagen](https://arxiv.org/abs/1409.5894). We found no such result for the star
version beyond very small $n$. That search was limited.

**Success.** A complete proof for $n=8$: an interval of relative width at most $10^{-6}$ that contains the minimum of
$D^2$ over all sets of 8 points, with every region of the search space excluded by outward-rounded arithmetic, and a
second program that confirms it. $n=2,\dots,7$ are intermediate steps.

**Partial result.** The same for some smaller $n$ only. **Failure.** No complete proof beyond $n=3$.

**Prediction.** The record for $n=8$ is optimal, and the proof is feasible for $n\le6$ and doubtful for $n=8$.

**Null hypothesis.** The known records are already optimal, so a proof gives certainty and not better points. A
better point set would be reported as such only after exact evaluation with Warnock's formula.
