# CUTEst, protocol fixed before measuring

This file and the runner are committed before any method is run on the selected problems. The search is the one already in
main (commit c444ade) and is not adjusted with this collection, before or after. Local design, without independent audit.

**Question.** Does the lead of the hybrid search hold outside the 24 BBOB functions?

**Problems.** CUTEst, the usual collection for comparing optimizers, in the S2MPJ Python translation shipped with
optiprofiler 2.1.0. It mixes regressions with real data, physics and engineering models and academic functions. The rules
take the problems with real variables, without constraints or with bounds only, and 2 to 20 variables. They leave out:

- problems that take more than 5 ms per call, listed in the runner, and one with a single free variable
- problems that also appear in SciPy's suite or BBOB, or are variants of those, listed by hand from their names. Some
  overlap may remain.

One problem per family is kept, by hash, so that long series do not dominate. This leaves 134.

**Boxes.** Finite bounds are kept and fixed variables are not searched. An open side is placed at 8 to 12 times the scale
of CUTEst's starting point, at random. This makes many problems harder than CUTEst's own use, which starts close to a
solution. No method receives that point.

**Budget and success.** 500 evaluations per dimension and 5 seeds. A run succeeds within 1e-6 * max(1, |reference|) of
the reference, the best value of any run of any method. It is not a proven optimum. Results that are not finite count as
1e300 for every method.

**Methods.** The hybrid search and SciPy differential evolution, dual annealing, L-BFGS-B from random starts and CMA-ES
with BIPOP restarts, with library defaults, as in the [BBOB protocol](BBOB_PROTOCOL.md).

**Criterion.** One-sided sign test per problem at the full budget, with Holm correction at 5% over the four tools. The lead
over a tool holds only if its test passes. Results at 100 and 200 evaluations per dimension and times are descriptive.

**Predictions.** The hybrid passes against differential evolution, dual annealing and CMA-ES. Most of these problems are
smooth, so L-BFGS-B is the hardest rival and the test against it does not pass. Everything is reported either way.

```sh
pip install optiprofiler scipy cma
python -m benchmarks.cutest new.json 5
```
