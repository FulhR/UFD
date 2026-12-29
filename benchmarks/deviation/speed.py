"""python -m benchmarks.deviation.speed    How many pairs of terms per second: the search of ufd_evolve, plain Python and ufd_deviation."""
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "universal-form-discovery" / "tools"))
import ufd_deviation as tool  # noqa: E402
import ufd_evolve as evolve  # noqa: E402

rng = np.random.default_rng(2)
x = {k: rng.uniform(1, 5, 80) for k in "abc"}
y = x["a"] * x["b"] / (1 + x["c"]) * (1 + 0.01 * rng.standard_normal(80))

old = evolve.LawProblem([[*map(float, r)] for r in zip(x["a"], x["b"], x["c"], y)], list("abc"), nested=False)
follow = [sum(p * q for p, q in zip(c, old._remaining("identity", []))) for _, c in old._simple_directions()]
start = time.perf_counter()
gram = old._products("identity")
middle = time.perf_counter()
_, pairs = old._best_pairs(follow, gram=gram)
end = time.perf_counter()
before = pairs / (end - middle)
print(f"ufd_evolve: {pairs} pairs, {before:,.0f} per second with the table ready, {pairs / (end - start):,.0f} with it")

case = tool.Case({"x": x, "y": y, "theory": "k*a*b", "parameters": {"k": [1, 0.01, 10]}})
f, r = case.predict(case.best[0]), case.best[1][0]
start = time.perf_counter()
library = tool.Library(case, tool.grammar(case), f, case.slopes(case.best[0]))
build = time.perf_counter() - start
size = library.singles * (library.singles - 1) // 2
library.scan(r)
start = time.perf_counter()
for _ in range(20):
    library.scan(r)
one = 20 * size / (time.perf_counter() - start)
start = time.perf_counter()
tool._parallel(lambda _: library.scan(r), range(100))
many = 100 * size / (time.perf_counter() - start)
print(f"ufd_deviation: {size} pairs, table built in {build:.2f} s, {one:,.0f} per second in one thread ({one / before:.0f} times), "
      f"{many:,.0f} with all the cores ({many / before:.0f} times)")

# The same answer as double precision, pair by pair, in plain Python.
unit = r / np.linalg.norm(r)
some = np.sort(rng.choice(library.singles, 700, replace=False))
columns, worst, best = library.columns[:, some], 0.0, (0.0, None)
c, g = columns.T @ unit, columns.T @ columns
for i in range(len(some)):
    for j in range(i):
        if abs(g[i, j]) < tool.PARALLEL:
            v = (c[i] ** 2 + c[j] ** 2 - 2 * c[i] * c[j] * g[i, j]) / (1 - g[i, j] ** 2)
            block = library.blocks[some[i] // tool.BLOCK]
            row = some[i] - block[0]
            a, b = np.float32(c[i]), np.float32(c[j])
            fast = (a * a + b * b - a * b * block[2][row, some[j]]) * block[3][row, some[j]]
            worst = max(worst, abs(float(fast) - v))
            best = max(best, (v, (i, j)))
print(f"largest difference with double precision in {len(some) * (len(some) - 1) // 2} pairs: {worst:.1e} of the leftover; best share {best[0]:.4f}")
print(f"in twice the log-likelihood, at the best pair: {library.free * worst / (1 - best[0]):.1e}" if best[0] < 1 else math.nan)
