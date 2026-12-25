"""Time a whole scalar search with the interpreted and with the compiled objective.

python -m benchmarks.speed      # one process, development functions only
"""
import json
import statistics
import time
from pathlib import Path

from benchmarks.external import load
from tools import ufd_search as S


def search(problem, evaluator, budget):
    # The search works on the unit box and the wrapper is the same in both cases.
    box = problem["bounds"]
    state = S.SearchState(dict(objective="sphere", dimension=len(box), bounds=[0.0, 1.0], budget=budget,
                               algorithm="differential_evolution", seed=1, population_size=16),
                          evaluator=lambda z: evaluator([lo+(hi-lo)*t for (lo, hi), t in zip(box, z)]))
    start = time.perf_counter()
    state.advance(budget)
    return time.perf_counter()-start, state.best_score


def main(budget=2000):
    ratios, shares = [], []
    for p in load("development"):
        expression, n = p["expression"], p["dimension"]
        compiled = S.compile_expression(expression, n)
        slow = [search(p, lambda x: S.evaluate_expression(expression, x), budget) for _ in range(3)]
        fast = [search(p, compiled, budget) for _ in range(3)]
        idle = min(search(p, lambda x: x[0], budget)[0] for _ in range(3))
        if slow[0][1] != fast[0][1]:
            raise SystemExit("different result in " + p["name"])
        ratios.append(min(t for t, _ in slow)/min(t for t, _ in fast))
        shares.append(max(0.0, 1-idle/min(t for t, _ in fast)))
    print(json.dumps(dict(problems=len(ratios), budget=budget, speedup_median=statistics.median(ratios),
                          speedup_min=min(ratios), speedup_max=max(ratios),
                          objective_share_after_compiling_median=statistics.median(shares)), indent=1))


if __name__ == "__main__":
    main()
