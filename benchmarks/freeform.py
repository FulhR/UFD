"""Free-form design against other methods. See FREEFORM.md.

python -m benchmarks.freeform check benchmarks/freeform     exact proof of the ideal fields, standard library only
python -m benchmarks.freeform loops benchmarks/freeform     coils computed again from circular loops, needs NumPy
python -m benchmarks.freeform search --out FILE             comparison of searches, needs NumPy, SciPy and cma
python -m benchmarks.freeform rival benchmarks/freeform     best classical pair of coils, needs SciPy
"""
import argparse
import json
import math
import random
import statistics
import sys
import time
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "universal-form-discovery" / "tools"))
import ufd_freeform as free  # noqa: E402
import ufd_hybrid as hybrid  # noqa: E402

SECONDS = 10
RATIOS = (1.07, 1.17, 1.33, 1.6)
PROBLEMS = {"rings": ("rings", range(2, 11)), "free": ("free", range(2, 5))}
METHODS = ("new", "previous", "cmaes", "slsqp")


# ---------------------------------------------------------------- 1. searches

def _sizes(goal):
    rows = goal.limits[0][0]
    return [math.sqrt(sum(row[k] ** 2 for row in rows) / len(rows)) for k in range(goal.size)]


def _new(goal, seed, end):
    rng, best = random.Random(seed), (0.0, None)
    while time.process_time() < end:
        best = max(best, free.fit(goal, 1, rng), key=lambda r: r[0])
    return best[1]


def _previous(goal, seed, end):
    sizes = _sizes(goal)

    def point(x):
        return [(2 * v - 1) / s for v, s in zip(x, sizes)]
    state = hybrid.HybridState(goal.size, seed, lambda x: -goal.score(point(x)))
    while time.process_time() < end:
        state.advance(20)
    return point(state.best_vector)


def _arrays(goal):
    import numpy as np
    sizes = np.array(_sizes(goal))
    return [(np.array(rows) / sizes).reshape(-1, size, goal.size) for rows, size in (goal.strong, goal.limits[0])], sizes


def _cmaes(goal, seed, end):
    import cma
    import numpy as np
    (strong, limit), sizes = _arrays(goal)

    def cost(x):
        return -math.sqrt(((strong @ x) ** 2).sum(1).min() / ((limit @ x) ** 2).sum(1).max())
    best, k = (0.0, None), 0
    while time.process_time() < end:
        start = np.random.default_rng([seed, k]).normal(size=goal.size)
        run = cma.CMAEvolutionStrategy(start, 0.5, {"seed": 1000 * seed + k + 1, "verbose": -9})
        while not run.stop() and time.process_time() < end:
            points = run.ask()
            run.tell(points, [cost(x) for x in points])
        best, k = min(best, (run.result.fbest, run.result.xbest), key=lambda r: r[0]), k + 1
    return list(best[1] / sizes)


def _slsqp(goal, seed, end):
    import numpy as np
    from scipy.optimize import minimize
    (strong, limit), sizes = _arrays(goal)
    rng, best = np.random.default_rng(seed), (0.0, None)

    class Late(Exception):
        pass

    def values(z):
        if time.process_time() > end:
            raise Late
        return np.concatenate([((strong @ z[:-1]) ** 2).sum(1) - z[-1], 1 - ((limit @ z[:-1]) ** 2).sum(1)])

    def slopes(z):
        a = 2 * np.einsum("pci,pc->pi", strong, strong @ z[:-1])
        b = -2 * np.einsum("pci,pc->pi", limit, limit @ z[:-1])
        return np.block([[a, -np.ones((len(a), 1))], [b, np.zeros((len(b), 1))]])
    down = np.zeros(goal.size + 1)
    down[-1] = -1
    while time.process_time() < end:
        x = rng.normal(size=goal.size)
        x /= math.sqrt(((limit @ x) ** 2).sum(1).max())
        last = [x]
        try:
            r = minimize(lambda z: -z[-1], np.append(x, ((strong @ x) ** 2).sum(1).min()), jac=lambda z: down, method="SLSQP",
                         constraints={"type": "ineq", "fun": values, "jac": slopes}, options={"maxiter": 300},
                         callback=lambda z: last.append(z[:-1].copy()))
            last.append(r.x[:-1])
        except Late:
            pass
        for c in last[-1:]:
            score = goal.score(list(c / sizes))
            if score > best[0]:
                best = score, list(c / sizes)
    return best[1]


def _race(job):
    name, ratio, method, seed = job
    family, degrees = PROBLEMS[name]
    modes = [m for degree in degrees for m in free.vacuum_modes(family, degree)]
    goal = free.vacuum_goal(modes, 1.0, ratio)
    count = len(goal.strong[0]) // goal.strong[1]
    fine = free.vacuum_goal(modes, 1.0, ratio, 4 * count)
    start = time.process_time()
    c = {"new": _new, "previous": _previous, "cmaes": _cmaes, "slsqp": _slsqp}[method](goal, seed, start + SECONDS)
    used = time.process_time() - start
    return {"problem": name, "source": ratio, "method": method, "seed": seed, "seconds": round(used, 2),
            "score": fine.score(c) if c else 0.0}


def search(out, seeds, workers):
    jobs = [(p, a, m, s) for p in PROBLEMS for a in RATIOS for m in METHODS for s in seeds]
    with Pool(workers) as pool:
        rows = []
        for row in pool.imap(_race, jobs):
            rows.append(row)
            print(json.dumps(row), file=sys.stderr, flush=True)
    Path(out).write_text(json.dumps({"seconds": SECONDS, "rows": rows}, indent=1) + "\n", encoding="utf-8")
    print("problem  source " + "".join(f"{m:>10}" for m in METHODS))
    for p in PROBLEMS:
        for a in RATIOS:
            medians = [statistics.median(r["score"] for r in rows if (r["problem"], r["source"], r["method"]) == (p, a, m))
                       for m in METHODS]
            print(f"{p:8} {a:5}  " + "".join(f"{v:10.4f}" for v in medians))


# ---------------------------------------------------------------- 2. coils

def designs(folder):
    for path in sorted(Path(folder).glob("cage-*.json")):
        yield path, json.loads(path.read_text(encoding="utf-8"))


def _pair_goal(build, x, top, fine):
    a, b = sorted(build["inner"] + (build["outer"] - build["inner"]) * v for v in x[:2])
    low = math.radians(build["opening_degrees"])
    t, u = sorted(low + (math.pi / 2 - low) * v for v in x[2:])
    if b - a < 0.02 or u - t < 0.02:
        return None, 0.0
    goal = free.coil_goal([(a, b, t, u)], build | {"current_limit": None}, 1.0, True, top, fine)
    field = math.sqrt(max(goal.squares(*goal.limits[0], [1.0])[1]))
    weakest = math.sqrt(min(goal.squares(*goal.strong, [1.0])[1]))
    return (a, b, math.degrees(t), math.degrees(u)), weakest / max(field, 1 / build["current_limit"])


def _pair_cost(x, build):
    return -_pair_goal(build, x, 60, 1)[1]


def _rival(job):
    from scipy.optimize import differential_evolution
    build, seed = job
    r = differential_evolution(_pair_cost, [(0, 1)] * 4, args=(build,), seed=seed, popsize=8, maxiter=25, tol=1e-6, polish=False)
    best = max((_pair_goal(build, x, 240, 3) for x in r.population), key=lambda v: v[1])
    return best[1], best[0]


def rival(folder, workers):
    for path, artifact in designs(folder):
        build = artifact["spec"]["build"]
        with Pool(workers) as pool:
            runs = sorted(pool.map(_rival, [(build, s) for s in range(1, 5)]), reverse=True)
        ours = artifact["design"]["coils"]["score"]
        print(f"{path.name}: free form {ours:.4f}, best pair {runs[0][0]:.4f} ({ours / runs[0][0] - 1:+.1%}), "
              f"four seeds {[round(r[0], 4) for r in runs]}, shape {[round(v, 3) for v in runs[0][1]]}", flush=True)


def _loops(np, blocks, points, cells):
    """Field in units of mu0 * current density * length, adding circular loops placed on a grid in every block."""
    rho, z = points[:, 0], points[:, 1]
    br, bz = np.zeros(len(rho)), np.zeros(len(rho))
    for e in blocks:
        (a, b), (t, u) = e["radius"], np.radians(e["angle_degrees"])
        n, m = max(4, round((b - a) / cells)), max(4, round((u - t) * (a + b) / 2 / cells))
        r = a + (b - a) * (np.arange(n) + 0.5) / n
        s = t + (u - t) * (np.arange(m) + 0.5) / m
        r, s = (g.ravel() for g in np.meshgrid(r, s))
        current = e["current"] * r * (b - a) / n * (u - t) / m
        big, height = r * np.sin(s), r * np.cos(s)
        for i in range(0, len(rho), 200):
            p, d = rho[i:i + 200, None], z[i:i + 200, None] - height
            far, near = (big + p) ** 2 + d ** 2, (big - p) ** 2 + d ** 2
            near = np.maximum(near, (b - a) / n * (u - t) * (a + b) / 2 / m / math.pi)  # a loop is a wire, not a line
            # Complete elliptic integrals by the arithmetic-geometric mean.
            x, y, total, power = np.ones_like(far), np.sqrt(near / far), (4 * big * p / far) / 2, 1.0
            for _ in range(9):
                total = total + power * ((x - y) / 2) ** 2
                x, y, power = (x + y) / 2, np.sqrt(x * y), 2 * power
            k = math.pi / (2 * x)
            e2 = k * (1 - total)
            scale = current / (2 * math.pi * np.sqrt(far))
            bz[i:i + 200] += (scale * (k + (big ** 2 - p ** 2 - d ** 2) / near * e2)).sum(1)
            br[i:i + 200] += (scale * d / p * (-k + (big ** 2 + p ** 2 + d ** 2) / near * e2)).sum(1)
    return np.hypot(br, bz)


def loops(folder):
    import numpy as np
    good = True
    for path, artifact in designs(folder):
        spec, coils = artifact["spec"], artifact["design"]["coils"]
        build, blocks = spec["build"], coils["blocks"]
        t = np.linspace(1e-3, math.pi - 1e-3, 361)
        wall = _loops(np, blocks, np.stack([np.sin(t), np.cos(t)], 1), 0.01).min()
        rng = np.random.default_rng(7)
        r = rng.uniform(build["inner"], build["outer"], 600)
        # Half of the points crowd the corners and faces of the blocks, where the field peaks.
        edges = [(x, math.radians(a)) for e in blocks for x in e["radius"] for a in e["angle_degrees"]]
        at = np.array([edges[i] for i in rng.integers(len(edges), size=900)]) + rng.normal(0, 0.01, (900, 2))
        r = np.concatenate([r, np.maximum(at[:, 0], build["inner"])])
        s = np.concatenate([rng.uniform(1e-3, math.pi - 1e-3, 600), at[:, 1]])
        coarse, fine = (_loops(np, blocks, np.stack([r * np.sin(s), r * np.cos(s)], 1), h) for h in (0.012, 0.006))
        top = fine.max()
        ok = abs(wall / coils["score"] - 1) < 0.01 and top < 1.01
        good &= ok
        print(f"{path.name}: weakest on the wall {wall:.4f} (tool {coils['score']:.4f}), largest at the magnet {top:.4f} "
              f"(with a coarser grid {coarse.max():.4f}), depth {wall / max(top, 1):.4f}: {'agrees' if ok else 'DISAGREES'}", flush=True)
    return 0 if good else 1


# ---------------------------------------------------------------- 3. exact proof for fields made of rings

def _times(p, q):
    out = [Fraction(0)] * (len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            out[i + j] += a * b
    return out


def _plus(p, q):
    n = max(len(p), len(q))
    return [a + b for a, b in zip(p + [Fraction(0)] * (n - len(p)), q + [Fraction(0)] * (n - len(q)))]


def strength_squared(degrees, c, radius):
    """|grad phi|^2 on a sphere as a polynomial in t = cos(angle), with phi = sum c_l r^l P_l(t)."""
    legendre = [[Fraction(1)], [Fraction(0), Fraction(1)]]
    for k in range(2, max(degrees) + 1):
        legendre.append(_plus([Fraction(2 * k - 1, k) * a for a in [Fraction(0)] + legendre[-1]],
                              [-Fraction(k - 1, k) * a for a in legendre[-2]]))
    radial, slope = [Fraction(0)], [Fraction(0)]
    for l, v in zip(degrees, c):
        scale = v * radius ** (l - 1)
        radial = _plus(radial, [scale * l * a for a in legendre[l]])
        slope = _plus(slope, [scale * i * a for i, a in enumerate(legendre[l])][1:])
    return _plus(_times(radial, radial), _times([Fraction(1), Fraction(0), Fraction(-1)], _times(slope, slope)))


def positive(p, depth=40):
    """Prove p > 0 on [-1, 1]: on each piece all Bernstein coefficients must be positive."""
    n = len(p) - 1
    shifted = [Fraction(0)]  # p(2x - 1) on [0, 1]
    for a in reversed(p):
        shifted = _plus(_times(shifted, [Fraction(-1), Fraction(2)]), [a])
    shifted = (shifted + [Fraction(0)] * (n + 1))[:n + 1]
    first = [sum(Fraction(math.comb(i, j), math.comb(n, j)) * shifted[j] for j in range(i + 1)) for i in range(n + 1)]
    stack, pieces = [(first, 0)], 0
    while stack:
        b, level = stack.pop()
        pieces += 1
        if min(b) > 0:
            continue
        if b[0] <= 0 or b[-1] <= 0 or level == depth:
            return False, pieces
        left, right = [b[0]], [b[-1]]
        while len(b) > 1:
            b = [(x + y) / 2 for x, y in zip(b, b[1:])]
            left.append(b[0])
            right.append(b[-1])
        stack += [(left, level + 1), (right[::-1], level + 1)]
    return True, pieces


def check(folder):
    good = True
    for path, artifact in designs(folder):
        design, spec = artifact["design"], artifact["spec"]
        c = [Fraction(repr(v)) for v in design["coefficients"]]
        degrees = [m[0] for m in design["modes"]]
        wall, source = Fraction(repr(spec["wall"])), Fraction(repr(spec["source"]))
        proof = design["certificate"]
        # Slightly weaker decimal bounds than the tool claims. Their quotient is what is proved.
        low = Fraction(math.floor(proof["strong_at_least"] * 10 ** 6), 10 ** 6)
        high = Fraction(math.ceil(proof["limit_at_most"] * 10 ** 6), 10 ** 6)
        a, n = positive(_plus(strength_squared(degrees, c, wall), [-low ** 2]))
        b, m = positive(_plus([-v for v in strength_squared(degrees, c, source)], [high ** 2]))
        ceiling = wall / source
        ok = a and b and all(m[1] == 0 for m in design["modes"]) and min(degrees) >= 2 and low / high < ceiling
        good &= ok and not free.verify(artifact)
        print(f"{path.name}: {'proved' if ok else 'NOT PROVED'} score > {math.floor(low / high * 10 ** 5) / 10 ** 5} ({n + m} pieces), "
              f"ceiling {float(ceiling):.4f}, pure quadrupole {float(ceiling / 2):.4f}")
    return 0 if good else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "loops", "rival"):
        commands.add_parser(name).add_argument("folder")
    go = commands.add_parser("search")
    go.add_argument("--out", required=True)
    go.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)
    if args.command == "search":
        return search(args.out, args.seeds, args.workers)
    if args.command == "rival":
        return rival(args.folder, args.workers)
    return {"check": check, "loops": loops}[args.command](args.folder)


if __name__ == "__main__":
    raise SystemExit(main())
