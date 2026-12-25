# Constant-weight codes: a test of discovery, not won

**Question.** Can UFD find a binary constant-weight code larger than the best published one, with
a certificate anyone can check?

**Answer.** No. Three approaches were tried on 2026-12-25. None produced a code above a published
value. One classical construction reproduces three values that a 2026 paper reported as new.

## Target and baseline

$A(n,d,w)$ is the largest number of $w$-subsets of $n$ points in which any two share at most
$w-d/2$ points. Andries Brouwer keeps the reference table. In late 2026 at least five preprints
improved it with automated search, including
[arXiv:2608.13906](https://arxiv.org/abs/2608.13906) (124 cells, table visited 2026-07-29),
[arXiv:2610.24025](https://arxiv.org/abs/2610.24025) and
[arXiv:2611.24958](https://arxiv.org/abs/2611.24958). We compared against the values printed in
those papers. We did not read the live table, so a code that beat them would still have needed that
check before any claim.

## Predictions, written before the runs

Success meant an explicit code larger than the literature value, accepted by the exact checker.
We predicted that structured seeds would reproduce recent values and that local search would add
at most one or two words and probably not beat them. Both held.

## Results

| Attempt | Cells | Best found | Literature value |
|---|---|---:|---:|
| Cyclic automorphism, exhaustive search over orbits | $A(34,10,7)$ | 71 | 85 |
| | $A(36,10,7)$ | 85 | 116 |
| | $A(37,10,7)$ | 78 | 134 |
| | $A(38,10,7)$ | 114 | 152 |
| Min-conflict tabu search from random words, 60 s | $A(34,10,7)$ | below 70 | 85 |
| Inversive plane with deleted points | $A(57,12,8)$ | 374 | 374 |
| | $A(58,12,8)$ | 401 | 401 |
| | $A(59,12,8)$ | 425 | 425 |
| | $A(62,12,8)$ | 495 | 497 |
| | $A(56,12,8)$ | 346 | 371 |
| The same codes plus tabu search, 20 minutes each, one more word | 57, 58, 59, 62 | none | |

The cyclic search was complete for one cycle of length $n-1$ or $n$ with fixed points: no code
with that symmetry beats the values in the table. With two or three cycles the node limit was hit,
so those rows are lower bounds of the method.

**What the construction shows.** The Miquelian inversive plane $S(3,9,65)$ has 520 blocks of 9
points, any two sharing at most 2. Deleting $65-n$ points and keeping the blocks with at least 8
points left gives $A(n,12,8)$ codes. For $n=57,58,59$ this gives exactly the values 374, 401 and
425 that arXiv:2608.13906 lists as improvements, from 367, 384 and 419. Those values therefore
follow from a classical construction. Reproducing them is not a new result. For
$n=60,61,63,64$ it gives 450, 474, 511 and 520. Those cells are not in the papers we read, and
we do not know the table values for them.

## Reproduce

~~~sh
python -m benchmarks.cwcodes plane 8 plane65.txt
python -m benchmarks.cwcodes derive plane65.txt 65 59 8 code59.txt
python -m benchmarks.cwcodes check 59 12 8 code59.txt
gcc -O3 -o tabu benchmarks/cwcodes/tabu.c
./tabu 59 8 3 426 1200 7 out.txt code59.txt
~~~

The checker compares every pair of words in exact integer arithmetic and does not use the search.
`orbits.c` is the cyclic search: `./orbits n w t c m -NODES seed out`, with $t=w-d/2+1$.

## Limits and lessons

- Specialised tabu searches with more compute already cover these cells. Our searches were weaker:
  from random words the tabu search did not reach the old value at $n=34$.
- The first tabu version always moved one random word and destroyed the seed. Choosing the best
  move among all conflicting words fixed that; it then re-added four deleted words in six seconds.
- Measuring discovery against an actively contested table needs the live table and far more
  compute than one session. A next attempt should start from the published codes, not from scratch.
