"""Compare how ufd_solve divides one budget between searching and proving.

Every method gets the same generated problems and the same budget. The seed
fixes the panel. Seed 1 was used for development and seed 2 is held out.
"""
import argparse
import hashlib
import json
import random
from multiprocessing import Pool
from pathlib import Path

from tools import ufd_solve

POLICIES = ("adaptive", "even", "proof", "search")
FAMILIES = ("ball_plane", "quartic", "product", "ratio")


def problem(family, index, seed):
    rng = random.Random(f"{seed}/{family}/{index}")
    n = rng.choice((2, 3, 4)) if family != "ratio" else 2
    names = [f"x{i}" for i in range(n)]

    def number(lo, hi):
        return f"{rng.uniform(lo, hi):.2f}"

    spec = {"question": f"{family} {index}", "domain": "benchmark", "budget": 1024, "seed": index,
            "variables": {v: [-2, 2] for v in names}}
    ball = " + ".join(f"(x{i} - ({number(-1, 1)}))**2" for i in range(n))
    plane = " + ".join(f"({number(-1, 1)})*{v}" for v in names)
    if family == "ball_plane":
        spec["constraints"] = [f"{ball} <= {number(0.2, 1)}", f"{plane} >= {number(0, 2)}"]
    elif family == "quartic":
        wells = " + ".join(f"({v}**2 - {number(0.2, 2)})**2" for v in names)
        spec.update(minimize=f"{wells} + {plane}", tolerance=0.1)
    elif family == "product":
        spec.update(constraints=[f"{'*'.join(names)} >= {number(0.1, 1)}", f"{ball} <= {number(1, 3)}"],
                    minimize=plane, tolerance=0.1)
    else:
        spec["constraints"] = [f"({plane}) / (1 + x0**2) >= {number(0.2, 2)}", f"x0*x1 == {number(0, 1)}"]
    return spec


def measure(task):
    family, index, seed, policy = task
    artifact = ufd_solve.solve(problem(family, index, seed), policy=policy)
    ufd_solve.verify(artifact)
    used = artifact["evaluations"]
    return [family, index, policy, artifact["status"], used["search"] + used["proof"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=int)
    parser.add_argument("--count", type=int, default=50, help="problems per family")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    tasks = [(f, i, args.seed, p) for f in FAMILIES for i in range(args.count) for p in POLICIES]
    with Pool() as pool:
        rows = pool.map(measure, tasks, chunksize=4)
    summary = {}
    for policy in POLICIES:
        summary[policy] = {
            family: {"decided": sum(r[3] != "undecided" for r in rows if r[0] == family and r[2] == policy),
                     "evaluations": sum(r[4] for r in rows if r[0] == family and r[2] == policy)}
            for family in FAMILIES}
        print(policy, sum(v["decided"] for v in summary[policy].values()), "of",
              args.count * len(FAMILIES), summary[policy])
    statuses = {}
    for family, index, _, status, _ in rows:
        statuses.setdefault((family, index), set()).add(status)
    clash = [k for k, s in statuses.items() if "infeasible" in s and s & {"feasible", "optimal"}]
    if clash:
        raise ArithmeticError(f"policies contradict each other: {clash}")
    if args.out:
        source = hashlib.sha256(Path(ufd_solve.__file__).read_bytes()).hexdigest()
        report = {"seed": args.seed, "problems_per_family": args.count, "budget": 1024,
                  "solver_sha256": source, "summary": summary,
                  "columns": ["family", "index", "policy", "status", "evaluations"], "rows": rows}
        with args.out.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(report, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
