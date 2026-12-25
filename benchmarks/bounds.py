"""Does combining constraints give the decision engine stronger bounds on unseen problems?

Protocol, fixed before the measured run:
- Same generator and families as benchmarks.solve. Seeds 3 and 4 were not used before. Seed 1 was used for development.
- The earlier engine is read from git at the revision EARLIER. It runs with the same budget, 1024, and with 4096,
  because one box now costs more time. CPU time of each run is recorded.
- Every artifact of the new engine must pass the separate audit, and no two engines may contradict each other.
- Predictions: the new engine decides more problems than the earlier one with the same budget,
  and at least as many as the earlier one with four times the budget.

  python -m benchmarks.bounds 3 4 --out new.json      # from the repository root
"""
import argparse
import hashlib
import importlib.util
import json
import math
import subprocess
import tempfile
import time
from multiprocessing import Pool
from pathlib import Path

from . import SKILL
from .solve import FAMILIES, problem
from tools import ufd_audit, ufd_solve

EARLIER = "95965bc"
METHODS = {"new": 1024, "earlier": 1024, "earlier x4": 4096}
_loaded = None


def earlier():
    """Load the old solver beside the current helpers, which it uses unchanged."""
    global _loaded
    if _loaded is None:
        source = subprocess.run(["git", "show", EARLIER + ":universal-form-discovery/tools/ufd_solve.py"],
                                cwd=SKILL.parent, capture_output=True, check=True).stdout
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "earlier.py"
            path.write_bytes(source)
            spec = importlib.util.spec_from_file_location("tools.ufd_solve_earlier", path)
            _loaded = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(_loaded)
    return _loaded


def measure(task):
    family, index, seed, method = task
    engine = ufd_solve if method == "new" else earlier()
    raw = dict(problem(family, index, seed), budget=METHODS[method])
    start = time.process_time()
    artifact = engine.solve(raw)
    seconds = time.process_time() - start
    if method == "new":
        ufd_audit.audit(artifact, raw)
    used = artifact["evaluations"]
    return [family, seed, index, method, artifact["status"], used["search"] + used["proof"], round(seconds, 3)]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("seeds", type=int, nargs="+")
    parser.add_argument("--count", type=int, default=50, help="problems per family and seed")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    tasks = [(f, i, s, m) for s in args.seeds for f in FAMILIES for i in range(args.count) for m in METHODS]
    with Pool() as pool:
        rows = pool.map(measure, tasks, chunksize=3)
    answers = {}
    for family, seed, index, method, status, *_ in rows:
        answers.setdefault((family, seed, index), {})[method] = status
    clash = [k for k, a in answers.items() if "infeasible" in a.values() and {"feasible", "optimal"} & set(a.values())]
    if clash:
        raise ArithmeticError(f"engines contradict each other: {clash}")
    summary = {m: {"decided": sum(a[m] != "undecided" for a in answers.values()),
                   "by_family": {f: sum(a[m] != "undecided" for k, a in answers.items() if k[0] == f) for f in FAMILIES},
                   "evaluations": sum(r[5] for r in rows if r[3] == m),
                   "cpu_seconds": round(sum(r[6] for r in rows if r[3] == m), 1)} for m in METHODS}
    paired = {}
    for other in ("earlier", "earlier x4"):
        gained = sum(a["new"] != "undecided" and a[other] == "undecided" for a in answers.values())
        lost = sum(a["new"] == "undecided" and a[other] != "undecided" for a in answers.values())
        n = gained + lost
        tail = sum(math.comb(n, k) for k in range(max(gained, lost), n + 1)) / 2**n
        paired[other] = {"only_new": gained, "only_earlier": lost, "sign_test_p": min(1.0, 2 * tail)}
    print(json.dumps({"problems": len(answers), "summary": summary, "paired": paired}, indent=1))
    report = {"seeds": args.seeds, "earlier_revision": EARLIER, "budgets": METHODS,
              "solver_sha256": hashlib.sha256(Path(ufd_solve.__file__).read_bytes()).hexdigest(),
              "summary": summary, "paired": paired,
              "columns": ["family", "seed", "index", "method", "status", "evaluations", "cpu_seconds"], "rows": rows}
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
