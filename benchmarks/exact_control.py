"""Check the exact balance, sensor and rate tools against HiGHS. Needs SciPy. See EXACT_CONTROL_PROTOCOL.md.

python -m benchmarks.exact_control new.json [SEED] [CASES]
"""
import json
import sys
from fractions import Fraction as Q
from itertools import combinations
from random import Random

from scipy.optimize import linprog

from tools import ufd_certify

UNIT = [("3/5", "-4/5"), ("-3/5", "-4/5"), ("0", "-1"), ("4/5", "-3/5"), ("-4/5", "-3/5")]
C = 299792458


def lp(cost, A, b, bounds, Ae=None, be=None):
    """Least cost, or None when there is no solution."""
    r = linprog(cost, A_ub=A or None, b_ub=b or None, A_eq=Ae, b_eq=be, bounds=bounds, method="highs")
    if r.status not in (0, 2):
        raise ArithmeticError(r.message)
    return r.fun if r.status == 0 else None


def beams(rng):
    rays = [(rng.randint(-3, 3), rng.randint(-2, 2), rng.choice(UNIT)) for _ in range(rng.randint(2, 6))]
    return dict(mass_kg=1, gravity_m_s2=1, power_cap_w=2*C,
                beams=[dict(position_m=[x, 0, z], direction=[d[0], 0, d[1]]) for x, z, d in rays])


def balance(spec, torque):
    rays = [(b["position_m"], [float(Q(v)) for v in b["direction"]]) for b in spec["beams"]]
    rows = [[-d[0] for _, d in rays], [-d[2] for _, d in rays]]
    if torque:
        rows.append([-(p[2]*d[0] - p[0]*d[2]) for p, d in rays])
    # Powers in units of c, so that the load is 1.
    return lp([0]*len(rays), [[1]*len(rays)], [2], [(0, None)]*len(rays), rows, [0, 1, 0][:len(rows)]) is not None


def scenes(rng, n, count):
    return [dict(matrix=[[rng.randint(-3, 3) for _ in range(n)] for _ in range(rng.randint(1, 2))]) for _ in range(count)]


def sensor(rng):
    n, count = rng.randint(1, 2), rng.randint(2, 5)
    s = scenes(rng, n, count)
    for c in s:
        c["target"] = [rng.randint(-4, 4) for _ in c["matrix"]]
    lows = [rng.randint(0, 8) for _ in s]
    return dict(bounds=[[-2, 2]]*n, scenarios=s, reading_intervals=[[a, a+rng.randint(0, 3)] for a in lows])


def group_error(spec, group):
    n, A, b = len(spec["bounds"]), [], []
    for i in group:
        for row, t in zip(spec["scenarios"][i]["matrix"], spec["scenarios"][i]["target"]):
            A += [[*row, -1], [*[-v for v in row], -1]]
            b += [t, -t]
    return lp([0]*n+[1], A, b, spec["bounds"]+[[0, None]])


def sensor_error(spec, points):
    """Worst reading among the points. Integer edges make halves enough to visit every active set."""
    active = {tuple(i for i, (a, b) in enumerate(spec["reading_intervals"]) if a <= x <= b) for x in points}
    return max(group_error(spec, g) for g in active if g)


def rate(rng):
    n = rng.randint(1, 2)
    count = rng.randint(3, 4 if n == 2 else 6)
    s = scenes(rng, n, count)
    for c in s:
        c["matrix"] = c["matrix"][:1]
        c["target"] = [rng.randint(-3, 3)]
    at = sorted(rng.sample(range(9), count))
    return dict(bounds=[[-3, 3]]*n, tolerance=str(Q(rng.randint(0, 2), 4)), scenarios=s, reading_intervals=[[x, x] for x in at])


def least_rate(spec, chosen):
    n, eps = len(spec["bounds"]), float(Q(spec["tolerance"]))
    size, A, b = n*len(chosen), [], []
    for k, i in enumerate(chosen):
        row, t = spec["scenarios"][i]["matrix"][0], spec["scenarios"][i]["target"][0]
        for sign in (1, -1):
            line = [0]*(size+1)
            line[k*n:k*n+n] = [sign*v for v in row]
            A.append(line)
            b.append(sign*t+eps)
            if k:
                gap = spec["reading_intervals"][i][0] - spec["reading_intervals"][chosen[k-1]][0]
                for j in range(n):
                    line = [0]*(size+1)
                    line[k*n+j], line[(k-1)*n+j], line[-1] = sign, -sign, -gap
                    A.append(line)
                    b.append(0)
    return lp([0]*size+[1], A, b, [(-3, 3)]*size+[(0, None)])


def same(exact, reference):
    if exact is None or reference is None:
        return exact is reference
    return abs(float(Q(exact))-reference) <= 1e-6*max(1, abs(reference))


def main(target, seed=20281228, cases=200):
    rng, report = Random(seed), dict(seed=seed, cases=cases)
    for tool, make in (("beam_wrench", beams), ("sensor_value", sensor), ("minimum_rate", rate)):
        wrong, undecided, simpler_wrong, impossible = [], 0, 0, 0
        for k in range(cases):
            spec = make(rng)
            batch = {"cases": [dict(id="case", tool=tool, input=spec)]}
            result = ufd_certify.analyze(batch)
            if not ufd_certify.verify(batch, result):
                undecided += 1
                continue
            row = result["results"]["case"]
            if tool == "beam_wrench":
                answer, truth = row["certificate"]["status"] == "feasible", balance(spec, True)
                flat = dict(id="flat", tool="beam_balance", input=dict(
                    directions=[b["direction"][::2] for b in spec["beams"]], **{f: spec[f] for f in ("mass_kg", "gravity_m_s2", "power_cap_w")}))
                old = ufd_certify.analyze({"cases": [flat]})["results"]["flat"]["certificate"]["status"] == "feasible"
                good, impossible = answer == truth, impossible + (not truth)
                simpler_wrong += old != truth
            elif tool == "sensor_value":
                supports, everyone = spec["reading_intervals"], range(len(spec["scenarios"]))
                truth = dict(common=group_error(spec, everyone), observed=sensor_error(spec, [x/2 for x in range(24)]),
                             individual=max(group_error(spec, [i]) for i in everyone))
                good = all(same(row["audit"]["least_error"][key], value) for key, value in truth.items())
                simpler_wrong += abs(sensor_error(spec, [(a+b)/2 for a, b in supports]) - truth["observed"]) > 1e-6
            else:
                everyone = range(len(spec["scenarios"]))
                truth = least_rate(spec, everyone)
                good, impossible = same(row["audit"]["minimum"], truth), impossible + (truth is None)
                pairs = [least_rate(spec, p) for p in combinations(everyone, 2)]
                pair = None if None in pairs else max(pairs)
                simpler_wrong += (pair is None) != (truth is None) or (pair is not None and abs(pair-truth) > 1e-6)
            if not good:
                wrong.append(dict(index=k, spec=spec))
        report[tool] = dict(disagreements=wrong, undecided=undecided, impossible=impossible, simpler_way_wrong=simpler_wrong)
    with open(target, "x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, indent=1)+"\n")
    print(json.dumps(report, indent=1)[:3000])


if __name__ == "__main__":
    main(sys.argv[1], *map(int, sys.argv[2:]))
