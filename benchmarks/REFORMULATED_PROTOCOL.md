# Reformulating before searching, protocol fixed before measuring

This file, the runner and the problems are committed before any method is run on them. Local design, without independent audit.

**Question.** Does UFD's reformulation help by itself? The solver is Ipopt in both cases. Only the formulation changes.

## What is already known

- Solving the variables that enter as least squares separately is variable projection
  ([Golub and Pereyra](https://www.doi.org/10.1088/0266-5611/19/2/201), introduced in 1973), with
  [public software](https://www.cs.umd.edu/users/oleary/software/varpro.pdf). A [recent preprint](https://arxiv.org/pdf/2511.01234)
  studies why it can lead to better minima.
- Separating independent parts is done by [SCIP's components presolver](https://www.scipopt.org/doc-3.2.0/html_devel/presol__components_8c.php).
- Eliminating variables from equations before Ipopt was [compared recently](https://arxiv.org/html/2502.13869v3). It
  improved reliability on average, and time only in some models.

So neither **split** nor **project** is a new idea. What UFD adds is detecting both from a plain formula and handling the
box. This review was a short search, not a systematic one.

## Design

**Problems.** 341 curve fits to 159 real datasets of the R packages drc, nlme and datasets (rdatasets 0.2.10). No choice
is made by hand: a fixed rule takes the columns and curves, and a hash takes one of eight usual growth, decay and dose-response models.
Many datasets do not suit their model, which is part of the test. Three kinds: one curve (159), several curves with their
own parameters (91, separable) and several curves with a shared shape (91). Every model has linear coefficients, so
**project** applies to all. This favors the reformulation. The rules were tried only on the MASS package.

**Arms.** Ipopt with random restarts (CasADi 3.8.2) and one thread, on: the original; split and project; only split; only project.
Eliminated variables are solved symbolically without their bounds, and each restart ends with Ipopt on the full part, so
bounds are respected. UFD `solve` runs too. 3 seeds and 1 second of processor time, which includes analyzing and
reformulating.

**Measure.** Expected time to a solution: total time over successful runs. Success is reaching the best value found by
any run within 1e-6 * max(1, |value|). Ratios to the original are kept within 10 to 1, and the logarithms averaged per dataset.

**Criteria.** One-sided sign tests over datasets with Holm correction at 5%:

1. split and project against the original, all problems. **This one answers the question.**
2. split against the original, on curves with their own parameters.
3. UFD `solve` against Ipopt on the original, on curves with their own parameters.

**Predictions**, from CUTEst problems already seen and from MASS: 1 fails, because Ipopt with exact second derivatives
solves the original quickly and the reduced formula is more expensive. 2 fails on time, although split solves more
problems. 3 fails, close to a tie.

**Stop rule.** If 1 fails, the result is published and no other variant is tried.

```sh
pip install casadi scipy
python -m benchmarks.reformulated run benchmarks/curves-problems.json.gz new.json 1 3
```

## Result

[Data](curves.json), code and problems in commit 7041e4d. Nothing was adjusted after the run.

| Arm | Runs solved | Never solved, of 341 | Speed against the original (mean) | Datasets faster / equal / slower | One-sided p |
|---|---:|---:|---:|---:|---:|
| Ipopt, original | 98.2% | 3 | 1 | | |
| Ipopt, split and project | 94.4% | 11 | 0.58 | 12 / 0 / 147 | > 0.99 |
| Ipopt, only split | 99.1% | 1 | 0.94 | 40 / 0 / 119 | > 0.99 |
| Ipopt, only project | 96.0% | | 0.59 | 13 / 0 / 146 | > 0.99 |
| UFD `solve` | 99.6% | 0 | 0.96 | 71 / 0 / 88 | 0.92 |

On curves with their own parameters:

| Arm | Runs solved | Speed (mean) | Datasets faster / equal / slower | One-sided p |
|---|---:|---:|---:|---:|
| Ipopt, original | 95.2% | 1 | | |
| Ipopt, only split | 98.5% | 0.80 | 17 / 0 / 74 | > 0.99 |
| UFD `solve` | 99.6% | 1.27 | 52 / 0 / 39 | 0.104 |

**Verdict.** The three criteria fail, as predicted. **UFD's reformulation does not help Ipopt.** It makes it slower in 147 of
159 datasets and solves fewer runs. By the stop rule, no other variant is tried.

**Reading.** Ipopt with exact second derivatives already handles variables that enter as least squares, and the reduced
formula is more expensive to analyze and differentiate. Reformulating did help UFD's own search, which is weaker at that. So the gains
reported for **solve** are improvements over UFD, not evidence of a method better than current tools.

**Descriptive only.** UFD solved the most runs here and was the only one to solve every problem, in pure Python. The
difference with Ipopt is small, was not a criterion, and in time there is no confirmed lead.

**Limits.** These fits are small and fast, a few hundredths of a second, so the cost of preparing the formula weighs. The elimination
is a direct implementation in CasADi, and a specialized variable-projection code could do better. The result does not say
that variable projection is useless in general.
