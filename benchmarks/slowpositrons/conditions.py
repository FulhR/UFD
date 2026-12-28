"""Staircase and rival optimized again, each for every condition, and measured with particles that the search did not use.

    python -m benchmarks.slowpositrons.conditions [evaluations per search]     Writes conditions.json.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from .design import HERE, RIVAL, STAIRCASE
from .redteam_case import BOUNDS, design, score, vector

CONDITIONS = {"nominal": {}, "reflection 0": dict(R=0.), "reflection 0.3": dict(R=.3), "reflection 0.8": dict(R=.8),
              "0.05 V between foils": dict(offset=.05), "0.1 V between foils": dict(offset=.1), "strips off by 0.1 V rms": dict(patches=.1), "stray field 0.2 mT": dict(across=2e-4)}
SEEDS = 8


def search(job):
    """Differential evolution from the nominal design; the best three are measured again."""
    name, stagger, budget, seed = job
    condition, r = CONDITIONS[name], np.random.default_rng(seed)
    low, high = np.array(BOUNDS).T
    start = np.array(vector(STAIRCASE if stagger else RIVAL))
    people = np.clip(np.vstack([start, start * r.uniform(.8, 1.2, (7, 5)), low + (high - low) * r.random((8, 5))]), low, high)
    value = np.array([score(v, stagger, **condition) for v in people])
    for _ in range(budget // len(people) - 1):
        for i in range(len(people)):
            a, b = people[r.integers(len(people), size=2)]
            trial = people[i] + .6 * (people[value.argmax()] - people[i]) + .6 * (a - b)
            trial = np.where((trial < low) | (trial > high) | (r.random(5) > .9), people[i], trial)
            v = score(trial, stagger, **condition)
            if v > value[i]:
                people[i], value[i] = trial, v
    finalists = [start, *people[np.argsort(-value)[:3]]]
    pick = max(finalists, key=lambda v: np.mean([score(v, stagger, **{**condition, "seed": 300 + s}) for s in range(4)]))
    final = np.array([score(pick, stagger, **{**condition, "seed": 400 + s}) for s in range(SEEDS)])
    return dict(per_million=final.mean(), error=final.std(ddof=1) / SEEDS**.5, design={k: round(float(v), 4) for k, v in design(pick, stagger).items()})


if __name__ == "__main__":
    budget = int(sys.argv[1]) if len(sys.argv) > 1 else 640
    jobs = [(c, s, budget, seed) for c in CONDITIONS for s in (.5, 0.) for seed in (1, 2)]
    out = {}
    with ProcessPoolExecutor() as pool:
        found = list(pool.map(search, jobs))
    for i, name in enumerate(CONDITIONS):
        ours, rival = (max(found[4 * i + 2 * k:4 * i + 2 * k + 2], key=lambda d: d["per_million"]) for k in (0, 1))
        ratio = ours["per_million"] / rival["per_million"]
        error = ratio * np.hypot(ours["error"] / ours["per_million"], rival["error"] / rival["per_million"])
        for d in (ours, rival):
            d.update(per_million=round(float(d["per_million"]), 3), error=round(float(d["error"]), 3))
        out[name] = dict(over_rival=round(float(ratio), 3), ratio_error=round(float(error), 3), staircase=ours, rival=rival)
        print(f"{name:26} x{ratio:.2f} +- {error:.2f}", ours, rival, flush=True)
    (HERE / "conditions.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
