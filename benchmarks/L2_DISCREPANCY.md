# Optimal point sets for the L2 star discrepancy: protocol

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
