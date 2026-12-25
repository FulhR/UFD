"""Exact enclosures for five classical engineering design problems.

Papers on heuristic search compare their best values on these problems. Here the
decision engine encloses the optimum with a certificate, and the separate audit checks it.

A case can have two versions of its constraints. "outer" replaces an irrational
constant so that no design is lost, and gives the lower bound. "inner" replaces it
so that no wrong design is admitted, and gives the upper bound.

  python -m benchmarks.engineering run OUTDIR [CASE ...]   # from the repository root
  python -m benchmarks.engineering check OUTDIR            # audit only, no solving
"""
import argparse
import gzip
import json
import time
from fractions import Fraction as Q
from multiprocessing import Pool
from pathlib import Path

from . import SKILL  # noqa: F401 (makes the tools importable)
from tools import ufd_audit, ufd_solve

PI = ("3.14159265358979", "3.1415926535898")  # below and above pi
ROOT = ("0.790569415042", "0.790569415043")  # below and above sqrt(30/48)


def spec(name, variables, objective, constraints, tolerance, budget=40000):
    return {"question": name, "domain": "engineering design", "variables": variables, "minimize": objective,
            "constraints": constraints, "tolerance": tolerance, "budget": budget}


def spring():
    """Unknowns c = D/d and d. The number of coils N is eliminated.

    The objective (N+2)*D*d**2 grows with N and the first constraint is N >= 71785*d/c**3.
    So this problem bounds the original from below, and rebuild() returns a design of the original.
    """
    return spec("spring", {"d": ["0.05", "2"], "c": ["0.125", "26"]}, "71785*d**4/c**2 + 2*c*d**3", [
        "(4*c**2 - c)/(12566*(c - 1)) + 1/5108 <= d**2", "71785*d**2 <= 140.45*c",
        "d*(1 + c) <= 1.5", "c*d >= 0.25", "c*d <= 1.3"], "0.00000002")


SPRING = spec("spring as published", {"d": ["0.05", "2"], "D": ["0.25", "1.3"], "N": [2, 15]}, "(N + 2)*D*d**2", [
    "71785*d**4 <= D**3*N", "(4*D**2 - d*D)/(12566*(D*d**3 - d**4)) + 1/(5108*d**2) <= 1",
    "D**2*N <= 140.45*d", "D + d <= 1.5"], "0.00000002")


def rebuild(point):
    c, d = point  # The engine sorts variables by name.
    return [c * d, 71785 * d / c**3, d]  # D, N, d


def vessel(pi, longest, shell=("0.0625", "6.1875"), head=("0.0625", "6.1875"), **changes):
    return dict(spec("pressure vessel", {"a": list(shell), "b": list(head), "R": [10, 200], "L": [10, longest]},
                     "0.6224*a*R*L + 1.7781*b*R**2 + 3.1661*a**2*L + 19.84*a**2*R",
                     ["0.0193*R <= a", "0.00954*R <= b", f"{pi}*R**2*L + 4*{pi}*R**3/3 >= 1296000"], "0.01"), **changes)


def beam(root, inertia):
    """Welded beam. The squared shear stress is rational, so no square root is needed."""
    k = f"(x2**2/{inertia} + ((x1 + x3)/2)**2)"
    shear = (f"18000000/(x1*x2)**2 + 9000000*(14 + x2/2)*x2/((x1*x2)**2*{k})"
             f" + (6000*(14 + x2/2))**2*(x2**2/4 + ((x1 + x3)/2)**2)/(8*(x1*x2*{k})**2) <= 184960000")
    return spec("welded beam", {"x1": ["0.1", 2], "x2": ["0.1", 10], "x3": ["0.1", 10], "x4": ["0.1", 2]},
                "1.10471*x1**2*x2 + 0.04811*x3*x4*(14 + x2)", [
                    shear, "504000 <= 30000*x4*x3**2", "x1 <= x4", "1.10471*x1**2 + 0.04811*x3*x4*(14 + x2) <= 5",
                    "x1 >= 0.125", "2.1952 <= 0.25*x3**3*x4",
                    f"6000 <= 4.013*30000000/1176*x3*x4**3*(1 - {root}*x3/28)"], "0.001")


def reducer(shortest):
    return spec("speed reducer", {"x1": ["2.6", "3.6"], "x2": ["0.7", "0.8"], "x3": [17, 28], "x4": ["7.3", "8.3"],
                                  "x5": [shortest, "8.3"], "x6": ["2.9", "3.9"], "x7": [5, "5.5"]},
                "0.7854*x1*x2**2*(3.3333*x3**2 + 14.9334*x3 - 43.0934) - 1.508*x1*(x6**2 + x7**2)"
                " + 7.4777*(x6**3 + x7**3) + 0.7854*(x4*x6**2 + x5*x7**2)", [
                    "27 <= x1*x2**2*x3", "397.5 <= x1*x2**2*x3**2", "1.93*x4**3 <= x2*x3*x6**4",
                    "1.93*x5**3 <= x2*x3*x7**4", "(745*x4/(x2*x3))**2 + 16900000 <= (110*x6**3)**2",
                    "(745*x5/(x2*x3))**2 + 157500000 <= (85*x7**3)**2", "x2*x3 <= 40", "5*x2 <= x1", "x1 <= 12*x2",
                    "1.5*x6 + 1.9 <= x4", "1.1*x7 + 1.9 <= x5"], "0.01")


def himmelblau(coefficient):
    first = f"85.334407 + 0.0056858*x2*x5 + {coefficient}*x1*x4 - 0.0022053*x3*x5"
    second = "80.51249 + 0.0071317*x2*x5 + 0.0029955*x1*x2 + 0.0021813*x3**2"
    third = "9.300961 + 0.0047026*x3*x5 + 0.0012547*x1*x3 + 0.0019085*x3*x4"
    return spec("Himmelblau", {"x1": [78, 102], "x2": [33, 45], "x3": [27, 45], "x4": [27, 45], "x5": [27, 45]},
                "5.3578547*x3**2 + 0.8356891*x1*x5 + 37.293239*x1 - 40792.141",
                [f"{first} >= 0", f"{first} <= 92", f"{second} >= 90", f"{second} <= 110",
                 f"{third} >= 20", f"{third} <= 25"], "0.01")


CASES = {
    "spring": [spring()],
    "vessel-continuous-200": [vessel(PI[1], 200), vessel(PI[0], 200)],
    "vessel-continuous-240": [vessel(PI[1], 240), vessel(PI[0], 240)],
    "beam-inertia-4": [beam(ROOT[0], 4), beam(ROOT[1], 4)],
    "beam-inertia-12": [beam(ROOT[0], 12), beam(ROOT[1], 12)],
    "reducer-x5-from-7.3": [reducer("7.3")],
    "reducer-x5-from-7.8": [reducer("7.8")],
    "himmelblau-0.0006262": [himmelblau("0.0006262")],
    "himmelblau-0.00026": [himmelblau("0.00026")],
}
# Plate thicknesses must be multiples of 1/16. No such design costs this target or less.
DISCRETE = {"vessel-discrete-200": (200, "6059.7143"), "vessel-discrete-240": (240, "5850.383")}


def solve(raw):
    start = time.process_time()
    artifact = ufd_solve.solve(raw)
    ufd_audit.audit(artifact, raw)
    return artifact, time.process_time() - start


def cells(name):
    """Return one refutation problem per range of the radius.

    The cost grows with both thicknesses, so each radius needs only the smallest
    multiples of 1/16 that satisfy its two constraints. They change at the
    breakpoints below and are constant between consecutive ones. A breakpoint
    belongs to the range on its left, and the closed range on its right only adds points.
    """
    longest, target = DISCRETE[name]
    slopes = (16 * Q("0.0193"), 16 * Q("0.00954"))
    ends = sorted({Q(10), Q(200)} | {k / s for s in slopes for k in range(1, 100) if 10 < k / s < 200})
    problems = []
    for low, high in zip(ends, ends[1:]):
        shell, head = (-(-(low + high) / 2 * s // 1) for s in slopes)
        a, b = f"({shell}/16)", f"({head}/16)"
        problems.append({
            "question": f"{name} with thicknesses {shell}/16 and {head}/16", "domain": "engineering design",
            "variables": {"R": [str(low), str(high)], "L": [10, longest]}, "budget": 20000, "constraints": [
                f"{PI[1]}*R**2*L + 4*{PI[1]}*R**3/3 >= 1296000",
                f"0.6224*{a}*R*L + 1.7781*{b}*R**2 + 3.1661*{a}**2*L + 19.84*{a}**2*R <= {target}"]})
    return problems


def best_pair(name):
    longest, _ = DISCRETE[name]
    shell, head = (13, 7) if longest == 200 else (12, 6)
    return vessel(PI[0], longest, [f"{shell}/16"] * 2, [f"{head}/16"] * 2, tolerance="0.0001")


def run(task):
    name, folder = task
    if name in DISCRETE:
        solved = [solve(raw) for raw in cells(name) + [best_pair(name)]]
        data = {"artifacts": [a for a, _ in solved]}
    else:
        solved = [solve(raw) for raw in CASES[name]]
        data = {"artifacts": [a for a, _ in solved]}
    seconds = sum(s for _, s in solved)
    payload = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    with (folder / (name + ".json.gz")).open("xb") as stream:
        with gzip.GzipFile(fileobj=stream, mode="wb", mtime=0, filename="") as packed:
            packed.write(payload)
    return name, check(name, data), round(seconds, 1)


def check(name, data):
    """Audit every certificate against the problems written above and return the enclosure."""
    problems = cells(name) + [best_pair(name)] if name in DISCRETE else CASES[name]
    artifacts = data["artifacts"]
    if len(artifacts) != len(problems):
        raise ValueError("missing artifact")
    for artifact, raw in zip(artifacts, problems):
        ufd_audit.audit(artifact, raw)
    outer, inner = artifacts[0], artifacts[-1]
    if name in DISCRETE:
        if any(a["status"] != "infeasible" for a in artifacts[:-1]):
            raise ValueError("a range of the radius is not refuted")
        return DISCRETE[name][1], inner["objective_bounds"][1], inner["certificate"]["witness"], inner["variables"]
    low, high = outer["objective_bounds"][0], inner["objective_bounds"][1]
    point, names = inner["certificate"]["witness"], inner["variables"]
    if name == "spring":
        claim = ufd_audit.Claim(SPRING)
        design = rebuild([Q(v) for v in point])
        if not claim.accepts(design) or ufd_audit.at(claim.goal, design) != Q(high):
            raise ValueError("the design does not solve the published problem")
        point, names = [str(v) for v in design], claim.names
    return low, high, point, names


def show(name, result, seconds=None):
    low, high, point, names = result
    # Round the bounds outward so that the printed interval stays true.
    digits = 10**10 if name == "spring" else 10**6
    down = Q(low) * digits // 1 / Q(digits)
    up = -(-Q(high) * digits // 1) / Q(digits)
    print(json.dumps({"case": name, "low": float(down), "high": float(up),
                      "design": {n: round(float(Q(v)), 6) for n, v in zip(names, point)}, "cpu_seconds": seconds}))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("run", "check"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("cases", nargs="*", help="all by default")
    args = parser.parse_args()
    names = args.cases or [*CASES, *DISCRETE]
    if args.command == "run":
        args.folder.mkdir(parents=True, exist_ok=True)
        with Pool() as pool:
            for name, result, seconds in pool.imap_unordered(run, [(n, args.folder) for n in names]):
                show(name, result, seconds)
        return
    for name in names:
        with gzip.open(args.folder / (name + ".json.gz"), "rt", encoding="ascii") as stream:
            show(name, check(name, json.load(stream)))


if __name__ == "__main__":
    main()
