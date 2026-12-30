# Landscapes with many trap solutions: protocol

Committed before any of the measured instances is run. `tools/ufd_traps.py` is new and changes nothing in the original search, `tools/ufd_hybrid.py`.

**Problems.** Written by others: BBOB of COCO. Functions 3, 4 and 15 to 24, all those with many local optima. Instances 501 to 510, in 5 and 10 dimensions: 240 cases. Budget 5000 calls per
variable, ten times that of `BBOB_PROTOCOL.md`, because almost nobody solves these with 500. A case is solved at 1e-6 * max(1, |optimum|).

**Development.** Instances 1 to 8 in 5 dimensions and 1 to 6 in 10, already seen before. There the new search solved 58 of 96 and 29 of 72.

**Methods.** The new search, the original, CMA-ES with BIPOP restarts (library cma) and dual annealing (SciPy), with the settings of the earlier protocols.

**Criteria.**

1. It solves more cases than the original, one-sided sign test on the paired cases at 5%.
2. Nothing lost elsewhere: on the other twelve functions, same instances, it does not solve fewer than the original with the opposite test at 5%.
3. It beats CMA-ES and dual annealing only if the same test passes with Holm correction at 5% over the two.

It is adopted if 1 and 2 hold. **Prediction:** all three hold in total, but functions 3 and 4 give much of the advantage over CMA-ES because there the variables do not depend on each other. The
count without them is reported too, and a tie is expected there.
