"""Every design under other conditions: python -m benchmarks.slowpositrons.sensitivity [samples]. Writes sensitivity.json."""
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from .design import HERE, MAGNETIC, RIVAL, STAIRCASE, STAIRCASE_30, slow_yield

DESIGNS = {"staircase, 21 um": STAIRCASE, "staircase, 30 um": STAIRCASE_30, "magnetic, 42 um": MAGNETIC, "best rival": RIVAL}
CASES = {"nominal": {}, "gap -5 %": dict(gap=.95), "gap +5 %": dict(gap=1.05), "voltage -2 %": dict(V=980.), "voltage +2 %": dict(V=1020.),
         "magnetic field -2 %": dict(B=.98), "magnetic field +2 %": dict(B=1.02), "reflection 0": dict(R=0.), "reflection 0.3": dict(R=.3), "reflection 0.8": dict(R=.8),
         "diffusion length 135 nm": dict(L=135.), "emission 2.5 to 2.9 eV": dict(energies=(2.5, 2.7, 2.9)), "emission 3.1 to 3.5 eV": dict(energies=(3.1, 3.3, 3.5)),
         "metal at 300 K": dict(T=300.), "metal at 1500 K": dict(T=1500.), "strips off by 0.1 V rms": dict(patches=.1), "strips off by 0.2 V rms": dict(patches=.2),
         "0.05 V between foils": dict(offset=.05), "0.1 V between foils": dict(offset=.1), "0.3 V between foils": dict(offset=.3),
         "stray field 0.2 mT": dict(across=2e-4), "stray field 1 mT": dict(across=1e-3)}


def one(job):
    name, case, seed = job
    d, c = dict(DESIGNS[name]), dict(CASES[case])
    if "gap" in c:                                             # the foils keep their thickness: only the channel changes
        c["gap"] = d["gap"] * c["gap"]
    if "B" in c:
        c["B"] = d.get("B", 0.) * c["B"]
    return slow_yield(d, seed=seed, **c)


if __name__ == "__main__":
    m = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    jobs = [(d, c, 100 + s) for c in CASES for d in DESIGNS for s in range(m)]
    with ProcessPoolExecutor() as pool:
        values = np.array(list(pool.map(one, jobs, chunksize=4))).reshape(len(CASES), len(DESIGNS), m)
    out = {}
    for case, row in zip(CASES, values):
        mean, err = row.mean(1), row.std(1, ddof=1) / math.sqrt(m)
        ratio = mean / mean[-1]
        rerr = ratio * np.hypot(err / mean, err[-1] / mean[-1])
        out[case] = {d: dict(per_million=round(a * 1e6, 3), error=round(e * 1e6, 3), over_rival=round(r, 3), ratio_error=round(q, 3)) for d, a, e, r, q in zip(DESIGNS, mean, err, ratio, rerr)}
        print(f"{case:26}", *(f"{a * 1e6:6.2f} (x{r:4.2f})" for a, r in zip(mean, ratio)), flush=True)
    (HERE / "sensitivity.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
