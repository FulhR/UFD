# Continuous search evaluation, 2026-12-20

Base commit 23edde2164fbd1bd5024540d77f31dd95c0fd09e. Exploratory design fixed locally
before running the new suite. No external preregistration or independent audit.

1. Reproduce 4 native functions × 50 seed labels (0–49), 5D and native boxes.
   Compare the new scheduler with a replica of the previous restart policy,
   continuous DE and random search. This is a known regression panel.
2. Construct 100 shifted instances from ten functions in 2, 3, 5, 8 and 10
   dimensions. Use one training shift and one unseen test shift per pair.
   Train on seeds 0–4 and evaluate on 100–104. These are related instances,
   not a measure of generalization to unseen function families.
   Freeze one choice per family by minimum sum of within-run ranks on training
   scores among random, continuous, DE and DE with F=0.5. Resolve ties by that order.
   Reuse the chosen method's held-out observation as the policy score.
   Report training costs separately. No test observations enter selection.
3. Primary comparison on the 50 test instances: count lower, equal and higher
   median objective values over five seeds for continuous vs restart. Advance
   if lower on more than half of instances. Also report against DE, SciPy DE,
   and for the learned policy. Do not pool raw errors across tasks.
4. Use 640 calls per global search, 16 members, pilot and block 64, fixed
   UFD DE F=0.8 and CR=0.9 unless stated. SciPy DE uses best1bin, its default
   dithering and crossover, a supplied uniform population and no polishing.
   A common label does not imply identical streams. Report measured calls.
5. Fit all 14 NIST Misra1a observations by residual sum of squares (RSS).
   Use parameters in [0,500] × [0,0.002] via unit coordinates. Test 30 seed
   labels 200–229. Include a structured alternative that profiles out the linear
   parameter, and a bounded SciPy least-squares reference from the first NIST
   start. Report absolute RSS gap ≤ 1e-8 from 0.12455138894 as a numerical
   target. Count residual vector calls including numerical derivatives.
   This is parameter estimation, with no out-of-sample prediction claim.
   The structured solvers exploit model knowledge and have a 640-call cap,
   not a requirement to waste remaining calls. No wall-time claims.
