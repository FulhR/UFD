"""Cross-check exact certificates against SciPy HiGHS with unrestricted variables."""
from collections import Counter
from fractions import Fraction
import json
import platform
from random import Random

import scipy
from scipy.optimize import linprog

from tools.ufd_certificate import check
from tools.ufd_linear import solve


def run(seed=123):
    rng = Random(seed)
    counts = Counter()
    errors, undecided = [], []
    for index in range(1000):
        n, m = rng.randint(1, 4), rng.randint(1, 13)
        A = [[Fraction(rng.randint(-5, 5), rng.randint(1, 5)) for _ in range(n)]
             for _ in range(m)]
        b = [Fraction(rng.randint(-5, 5), rng.randint(1, 5)) for _ in range(m)]
        proof = solve(A, b)
        audit = check(A, b, proof)
        ref = linprog([0.0]*n, A_ub=[[float(a) for a in row] for row in A],
                      b_ub=list(map(float, b)), bounds=(None, None), method="highs")
        counts[proof["status"]] += 1
        if not audit["checked"]:
            undecided.append(index)
        elif ref.status != {"feasible": 0, "infeasible": 2}[proof["status"]]:
            errors.append(dict(index=index, ufd=proof["status"], scipy_status=ref.status))
    return dict(seed=seed, cases=1000, python=platform.python_version(), scipy=scipy.__version__,
                outcomes=dict(counts), inconclusive_indices=undecided, disagreements=errors)


if __name__ == "__main__":
    import sys
    report = run(int(sys.argv[1]) if len(sys.argv) > 1 else 123)
    print(json.dumps(report, indent=2))
    if report["disagreements"]:
        raise SystemExit(1)
