# Transformation selector, protocol fixed before measuring

Fixed in commit 61e51d0, before the measurement. That commit holds the original Spanish text. This is a translation
with the same design, criteria and predictions. Local exploratory design, with no external registration or independent
audit.

**Development.** Seeds 20261, 20262 and 20263, four cases per family. In the first, variable elimination failed on all
four partly linear regressions because it only accepted variables with no products between them. It was replaced by
joint minimization of coupled groups. Requiring two consecutive losses before abandoning a form was also tried. It
made selection more expensive without improving decisions, so it was discarded.

**Measurement.** Seed 730219, ten cases per family, 70 in total. Nothing is adjusted after seeing it.
Four families have usable structure (separable, partly_linear, wide_scale, composite). Three are controls where no
advantage is expected (no_structure, inert_warp, harmful_warp).

**Budget.** 512 equivalent evaluations per run. Cost is counted in visited expression nodes. Each elimination pays for
every evaluation it needs. All forms use the same differential evolution (F=0.5, CR=0.9) and the same population rule.

**Audit.** Ten seeds that take no part in the race or the confirmation. Medians are compared, with relative tolerance
1e-9, against the original form at the same budget, the original with the whole selection cost added, the form with the
most transformations, a random form, the best form in the audit (oracle) and SciPy DE on the original problem.

**Criteria.**

1. At most 1 of the 30 controls receives a recommendation other than the original.
2. At least 95% of the recommended changes improve the audit median.
3. At least 32 of the 40 cases with structure improve on the original median.

**Predictions.** Separable and composite win even when paying for selection. partly_linear will be the weakest.
In the controls selection is a wasted cost, and SciPy DE beats the original form in most of them.
Everything is reported, whether or not the criteria are met.

```sh
python -m benchmarks.transforms 730219 10 new.json
```
