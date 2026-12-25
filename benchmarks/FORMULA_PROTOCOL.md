# Tools that read the formula, protocol fixed before measuring

This file, the runner and the problems are committed before any method is run on them. The search is not adjusted
afterwards. Local design, without independent audit.

**Question.** Earlier comparisons gave UFD the formula while the other tools only saw values. Does UFD hold against tools
that read the formula too, with the same time?

**What changed in UFD.** `solve` now derives the formula exactly. All partial derivatives together cost about three
evaluations whatever the number of variables, where finite differences need one evaluation per variable. Reverse
accumulation and damped Newton steps are known methods. The change was tuned only on 212 SciPy cases and 129 CUTEst problems of
[earlier comparisons](CUTEST_PROTOCOL.md).

**Problems.** The remaining CUTEst problems in the S2MPJ translation of optiprofiler 2.1.0: real variables, no general
constraints, 2 to 100 variables. Problems listed earlier as also present in SciPy's suite or BBOB, or as variants of
those, stay out. No method was ever run on these 158 (45 have more than 20 variables). Each was rebuilt as a UFD expression and matches the original at random points
within 1e-9. Another 22 could not be rebuilt or checked in a minute; [the file](formula-problems.json.gz) gives each reason. Boxes follow the rule of
the CUTEst protocol. Many of the problems are relatives of ones already seen, such as other data for the same
regression, so this is new data more than new kinds of problem.

**Methods.** All receive the same expression and box, one thread, and 5 seconds of wall time that include reading the formula.

| Method | What it does | Runs |
|---|---|---:|
| UFD `solve` | split and project, search with exact derivatives, pure Python | 3 seeds |
| UFD before this change | the same with values only | 3 seeds |
| Ipopt through CasADi 3.8.2 | interior point with exact second derivatives, random restarts | 3 seeds |
| L-BFGS-B of SciPy 1.18.1 | gradients of CasADi, random restarts | 3 seeds |
| SCIP 10.0 (pyscipopt 6.3.0) | global search with proof | 1 |
| MAiNGO (maingopy 0.10.3) | global search with proof | 1 |

Default options apart from time, threads and output. The global solvers also use their time to prove optimality, which UFD and the
local tools do not do. That is not credited here.

**Success.** Every reported point is moved into the box and evaluated with the original expression. A run succeeds within
1e-6 * max(1, |reference|) of the reference, the best value of any run of any method. It is not a proven optimum. A tool
that fails or rejects a problem counts as not solving it, and its message is stored.

**Criterion.** One-sided sign test with Holm correction at 5% over the four outside tools. The unit is the family, problems
sharing five first letters (63), because relatives are not independent. The lead over a tool holds only if its test
passes. The comparison with UFD before the change, the results above 20 variables and the times are descriptive.

**Predictions.** The lead holds over SCIP and MAiNGO. It does not hold over Ipopt or L-BFGS-B, which tie or win, and
above 20 variables Ipopt is ahead because UFD runs in pure Python. Everything is reported either way.

```sh
pip install optiprofiler scipy casadi pyscipopt maingopy
python -m benchmarks.formula run benchmarks/formula-problems.json.gz new.json 5 3
```

## Result

[Data](formula-5.json), code and problems in commit 832cc5c. Nothing was adjusted after the run.

| Method | Solved, all 158 | Up to 20 variables (113) | 21 to 100 variables (45) | Families where UFD is better / equal / worse | One-sided p | Corrected |
|---|---:|---:|---:|---:|---:|---:|
| Ipopt through CasADi, random restarts | 90.7% | 98.5% | 71.1% | 3 / 45 / 15 | 0.999 | 0.999 |
| L-BFGS-B with exact gradients, random restarts | 84.0% | 92.6% | 62.2% | 8 / 49 / 6 | 0.395 | 0.791 |
| **UFD `solve`** | 83.8% | 95.3% | 54.8% | | | |
| UFD before this change | 79.1% | 95.3% | 38.5% | 6 / 57 / 0 | 0.016 | not a criterion |
| SCIP | 73.4% | 85.0% | 44.4% | 16 / 46 / 1 | 0.00014 | 0.00041 |
| MAiNGO | 46.8% | 55.8% | 24.4% | 35 / 26 / 2 | < 0.00001 | < 0.00001 |

**Verdict.** UFD does not beat the best tool. **Ipopt is better.** It wins in 15 families and loses in 3. That
direction was not a planned test, but the same sign test gives p = 0.004. UFD ties with L-BFGS-B. Its lead over SCIP and MAiNGO
holds for finding good points in five seconds. Both spend part of that time on a proof, which UFD does not offer. MAiNGO
rejected 19 problems. The predictions were right.

**What the exact derivatives bring.** From 38.5% to 54.8% above 20 variables, and nothing below. No family got worse.

**Where it fails.** UFD never reached the reference in 22 problems, Ipopt in 10. The gap is in badly scaled regressions
(NELSONLS, HAHN1LS, GAUSS2LS) and in large sparse systems (distillation models such as HYDC20LS). There Ipopt uses exact
second derivatives in compiled code, and UFD estimates curvature in pure Python. This run does not separate the two causes.

**Practical reading.** With a smooth formula and Ipopt available, use Ipopt with restarts. UFD needs no installation
and is close up to 20 variables.

**Limits.** One time limit, one machine. The reference is the best value found here, so the true optimum may be lower. These
problems have now been seen.
