"""Six fields where a few parts cancel an error over a range. Protocol: CANCELLATION_PROTOCOL.md

  python -m benchmarks.cancellation check                                   # exact cases, and that the three forms of each problem agree
  python -m benchmarks.cancellation run --engine FOLDER --form score|terms|errors --cases 100 101 --out FILE
  python -m benchmarks.cancellation referee --cases 100 101 --out FILE    # a separate search. Needs SciPy
  python -m benchmarks.cancellation report REFEREE FILE...
"""
from __future__ import annotations

import argparse
import importlib
import itertools
import json
import math
import random
import sys
import time
import warnings
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUDGET, FLOOR, MESHES = 2_000_000, 1e-9, [1, 4, 16]


def problem(name, parts, errors, first, numbers, most):
    def score(d, mesh):  # correct digits
        return -math.log10(max(map(abs, errors(d, mesh))) + FLOOR)

    def terms(d, mesh):
        return [-math.log10(abs(e) + FLOOR) for e in errors(d, mesh)], []
    return {"name": name, "parts": parts, "score": score, "terms": terms, "errors": errors, "rivals": first, "numbers": numbers, "most": most, "meshes": MESHES}


def spread(low, high, n):
    return [low + (high - low) * i / n for i in range(n + 1)]


# -------------------------------------------------------------- the six fields

def decay(rng):
    """Exponentials that add up to a power law, as in the relaxation of a polymer. Relative error over a range of times."""
    power, last = rng.uniform(0.3, 0.8), rng.uniform(5, 30)

    def errors(d, mesh):
        times = [last ** x for x in spread(0, 1, 8 * mesh)]
        return [sum(w * math.exp(-t * 10 ** rate) for _, (w, rate) in d) * t ** power - 1 for t in times]
    return problem("decay", {"mode": {"weight": [0.01, 3], "rate": [-3, 1]}}, errors, [[["mode", {}]]], 4, 5)


def lamps(rng):
    """Lamps over a long table. Relative difference with the light at the centre."""
    half = rng.uniform(0.8, 1.6)

    def errors(d, mesh):
        def light(x):
            return sum(p * h / (h * h + (x - at) ** 2) ** 1.5 for _, (at, h, p) in d)
        middle, n = light(0.0), 5 * mesh
        return [light(side * half * i / n) / middle - 1 for side in (1, -1) for i in range(1, n + 1)]
    return problem("lamps", {"lamp": {"place": [-2, 2], "height": [0.4, 1.5], "power": [0.05, 1, 1]}}, errors,
                   [[["lamp", {"power": 1}], ["lamp", {"place": "~1", "height": "=1", "power": 1}]]], 4, 6)


def filter_(rng):
    """Copies of a signal, earlier and later by the same time, that let low frequencies pass and stop high ones."""
    edge, stop = rng.uniform(0.15, 0.3), rng.uniform(0.55, 0.7)

    def errors(d, mesh):
        def pass_(f):
            return sum(w * math.cos(2 * math.pi * f * late) for _, (late, w) in d)
        return [pass_(f) - 1 for f in spread(0, edge, 4 * mesh)] + [pass_(f) for f in spread(stop, 1, 5 * mesh)]
    return problem("filter", {"copy": {"late": [0, 2.5], "weight": [-1, 1]}}, errors, [[["copy", {}], ["copy", {}]]], 5, 6)


def delay(rng):
    """All-pass sections that make the delay of a channel even. The channel delays the edges of the band more."""
    bend, tilt = rng.uniform(0.5, 1.5), rng.uniform(-0.3, 0.3)

    def errors(d, mesh):
        band = spread(-1, 1, 10 * mesh)
        total = [bend * x * x + tilt * x + sum(2 * w / (w * w + (x - at) ** 2) for _, (at, w) in d) for x in band]
        mean = sum(total) / len(total)
        return [t / mean - 1 for t in total]
    return problem("delay", {"section": {"centre": [-1.5, 1.5], "width": [0.2, 2]}}, errors, [[["section", {}]]], 3, 5)


def images(rng):
    """Point charges that imitate a charged rod, seen from a parallel line. Error relative to the largest potential."""
    far, reach = rng.uniform(0.4, 0.8), rng.uniform(1.0, 2.0)

    def errors(d, mesh):
        def rod(x):
            return math.asinh((x + 1) / far) - math.asinh((x - 1) / far)
        top, n = rod(0.0), 6 * mesh
        return [(sum(q / math.hypot(x - at, far) for _, (at, q) in d) - rod(x)) / top for x in spread(-reach, reach, 2 * n)]
    return problem("images", {"charge": {"place": [-1.2, 1.2], "amount": [0.02, 2.5]}}, errors, [[["charge", {}], ["charge", {"place": "~1", "amount": "=1"}]]], 4, 6)


def springs(rng):
    """Springs from a slider to fixed points, that must push with the same force along the whole stroke."""
    stroke, force = rng.uniform(0.5, 0.9), rng.uniform(0.6, 1.2)

    def errors(d, mesh):
        out = []
        for x in spread(0, stroke, 10 * mesh):
            push = 0.0
            for _, (at, stiff, rest) in d:  # the fixed point is at a height of 1 over the rail
                long = math.hypot(at - x, 1.0)
                push += stiff * (long - rest) * (at - x) / long
            out.append(push / force - 1)
        return out
    return problem("springs", {"spring": {"place": [-2, 2], "stiffness": [0.05, 3], "rest": [0.3, 2, 1]}}, errors, [[["spring", {}]]], 4, 4)


FIELDS = {"decay": decay, "lamps": lamps, "filter": filter_, "delay": delay, "images": images, "springs": springs}


def case(name, k):
    p = FIELDS[name](random.Random(f"{name}-{k}"))
    return p | {"most": 2} if k % 100 == 1 else p  # with two parts at most, a simple rival can do as well or nearly


def check():
    close = lambda a, b: abs(a - b) < 1e-9  # noqa: E731
    rng = random.Random(1)
    e = decay(random.Random(0))["errors"]([("mode", [1.0, 0.0])], 1)
    assert close(e[0], math.exp(-1) - 1)
    # one lamp: the light falls with the cube of the cosine
    e = lamps(random.Random(0))["errors"]([("lamp", [0.0, 1.0, 1.0])], 1)
    half = random.Random(0).uniform(0.8, 1.6)
    assert close(e[4], math.cos(math.atan(half)) ** 3 - 1) and close(e[4], e[9])
    e = filter_(random.Random(0))["errors"]([("copy", [0.0, 0.5]), ("copy", [0.5, 0.5])], 1)
    assert close(e[0], 0) and close(e[-1], 0)  # cos^2(pi f / 2) is 1 at 0 and 0 at 1
    # the potential of a rod is the limit of many charges
    p = images(random.Random(0))
    assert max(map(abs, p["errors"]([("charge", [(i + 0.5) / 1000 - 1, 0.001]) for i in range(2000)], 1))) < 1e-6
    # a section turns the phase by 2 pi over all frequencies, so the integral of its delay is 2 pi
    assert abs(sum(2 * 0.7 / (0.49 + x * x) * 0.01 for x in spread(-3000, 3000, 600000)) - 2 * math.pi) < 1e-3
    # the force is the slope of the energy
    p, d = springs(random.Random(0)), [("spring", [0.7, 1.3, 0.6])]
    r = random.Random(0)
    stroke, force = r.uniform(0.5, 0.9), r.uniform(0.6, 1.2)
    energy = lambda x: 0.65 * (math.hypot(0.7 - x, 1) - 0.6) ** 2  # noqa: E731
    assert abs((p["errors"](d, 1)[10] + 1) * force + (energy(stroke + 1e-5) - energy(stroke - 1e-5)) / 2e-5) < 1e-7
    for name in FIELDS:
        p = case(name, 100)
        (kind, bounds), = p["parts"].items()
        for m in range(1, p["most"] + 1):
            d = [(kind, [rng.uniform(b[0], b[1]) for b in bounds.values()]) for _ in range(m)]
            assert close(min(p["terms"](d, 4)[0]), p["score"](d, 4)) and len(p["errors"](d, 4)) == len(p["errors"](d[:1], 4))
    print("exact cases: ok")


# -------------------------------------------------------------- the versions of the tool

def one(job):
    engine, form, name, k = job
    sys.path.insert(0, str(Path(engine) / "universal-form-discovery"))
    tool = importlib.import_module("tools.ufd_investigate")
    drop = {"score": ("terms", "errors"), "terms": ("errors",), "errors": ("terms",)}[form]
    p = {key: v for key, v in case(name, k).items() if key not in drop}
    row, started = {"field": name, "case": k}, time.perf_counter()
    try:
        r = tool.investigate({"name": name, "questions": [{"name": f"{name} {k}", "problem": p, "samples": [], "rules": []}]}, BUDGET, 40 + k)
    except Exception as error:  # noqa: BLE001  a crash counts as a wrong answer
        return row | {"conclusion": f"crash: {type(error).__name__}: {error}", "seconds": time.perf_counter() - started}
    fine = [p["score"](d, MESHES[-1]) for d in (r["design"], r["rival"]["design"])]
    return row | {"conclusion": r["conclusion"], "why": r["why"], "gain": r["gain"], "design": max(fine), "rival": fine[1], "family": r["rival"]["family"],
                  "parts": r["design"], "simple": r["rival"]["design"], "seconds": time.perf_counter() - started}


# -------------------------------------------------------------- the referee, which shares no code with the tool

class Referee:
    """A family is a list of rows of (sign, id): the value of each number is x[id] or its mirror image 1 - x[id], in units of the bounds."""

    def __init__(self, p, seed):
        import numpy as np
        self.np, self.p, self.rng = np, p, np.random.default_rng(seed)
        (self.kind, bounds), = p["parts"].items()
        self.low, self.high = np.array([b[0] for b in bounds.values()], float), np.array([b[1] for b in bounds.values()], float)
        self.usual = [None if len(b) < 3 else (b[2] - b[0]) / (b[1] - b[0]) for b in bounds.values()]
        self.width = len(self.low)

    def design(self, family, x):
        out = []
        for row in family:
            u = self.np.array([i if s == 0 else x[i] if s > 0 else 1 - x[i] for s, i in row])  # sign 0 is a fixed value
            out.append((self.kind, [float(v) for v in self.low + (self.high - self.low) * u]))
        return out

    def errors(self, family, x, mesh):
        try:
            return self.np.array(self.p["errors"](self.design(family, self.np.clip(x, 0, 1)), mesh))
        except (ArithmeticError, ValueError):
            return self.np.full(200, 10.0)

    def local(self, family, x, mesh=4, rounds=6):
        """Least squares first, then the smallest largest error, with the scale renewed in each round."""
        from scipy.optimize import least_squares, minimize
        np = self.np
        n = len(x)
        x = least_squares(lambda v: self.errors(family, v, mesh), np.clip(x, 1e-6, 1 - 1e-6), bounds=(0, 1), x_scale="jac", max_nfev=60, xtol=1e-14, ftol=1e-14, gtol=1e-14).x
        for _ in range(rounds):
            size = max(1e-12, abs(self.errors(family, x, mesh)).max())

            def limits(v):
                e = self.errors(family, v[:n], mesh) / size
                return np.concatenate([v[n] - e, v[n] + e])
            r = minimize(lambda v: v[n], np.append(x, 1.0), jac=lambda v: np.append(np.zeros(n), 1.0), method="SLSQP", bounds=[(0, 1)] * n + [(None, None)],
                         constraints={"type": "ineq", "fun": limits}, options={"maxiter": 100, "ftol": 1e-9})
            y = np.clip(r.x[:n], 0, 1)
            if not np.all(np.isfinite(y)) or not abs(self.errors(family, y, mesh)).max() < 0.999 * size:
                break
            x = y
        return self.value(family, x), x

    def value(self, family, x):
        return self.p["score"](self.design(family, self.np.clip(x, 0, 1)), MESHES[-1])

    def many(self, family, seconds, start=None):
        n = 1 + max((i for row in family for s, i in row if s), default=-1)
        best, end = (-math.inf, start), time.perf_counter() + seconds
        first = start is not None
        while first or time.perf_counter() < end:
            if start is not None and (first or self.rng.random() < 0.3):
                x = best[1] + (0 if first else self.rng.normal(0, 0.05, n))
            else:
                x = self.rng.random(n)
            first = False
            found = self.local(family, x)
            if found[0] > best[0]:
                best = found
        return best

    def free(self, m):
        return [[(1, i * self.width + j) for j in range(self.width)] for i in range(m)]

    def simple(self, numbers):
        """A random family with few numbers: parts in mirrored pairs or alone, with numbers that are new, shared or usual."""
        rows, count = [], 0
        style = self.rng.choice(["pairs", "any"])
        while len(rows) < self.p["most"]:
            row = []
            for j in range(self.width):
                role = self.rng.random()
                held = [r[j] for r in rows if r[j][0]]
                if held and role < 0.45:
                    s, i = held[self.rng.integers(len(held))]
                    row.append((s if self.rng.random() < 0.7 else -s, i))
                elif self.usual[j] is not None and role < 0.65:
                    row.append((0, self.usual[j]))
                else:
                    row.append((1, count))
                    count += 1
            rows.append(row)
            if style == "pairs" and len(rows) < self.p["most"]:  # the mirror image of the first number, the rest equal
                rows.append([(-row[0][0], row[0][1])] + row[1:])
            if self.rng.random() < 0.3:
                break
        ids = {}
        rows = [[(s, ids.setdefault(i, len(ids))) if s else (s, i) for s, i in row] for row in rows]
        return rows if 1 <= len(ids) <= numbers else None


def referee(job):
    name, k, seconds = job
    warnings.simplefilter("ignore")
    p = case(name, k)
    r, most, end = Referee(p, 700 + k), p["most"], time.perf_counter() + 0.5 * seconds
    free = {m: r.many(r.free(m), seconds * 0.4 / most) for m in range(1, most + 1)}
    m = max(free, key=lambda m: free[m][0])
    simple = max((free[m][0] for m in free if m * r.width <= p["numbers"]), default=-math.inf)
    pool = {}
    end = time.perf_counter() + 0.35 * seconds
    while time.perf_counter() < end:
        family = r.simple(p["numbers"])
        if family and str(family) not in pool:
            n = 1 + max(i for row in family for s, i in row if s)
            pool[str(family)] = (*max((r.local(family, r.rng.random(n), 1, 1) for _ in range(3)), key=lambda b: b[0]), family)
    best = sorted(pool.values(), key=lambda b: -b[0])[:12]
    best = [(*r.many(f, seconds * 0.01, x), f) for _, x, f in best]
    simple = max([simple] + [b[0] for b in best])
    pairs = -math.inf  # the best design made of mirrored pairs, which has half of the numbers
    for m in range(1, most // 2 + 1):
        family = [row for i in range(m) for row in ([(1, i * r.width + j) for j in range(r.width)], [(-1 if j == 0 else 1, i * r.width + j) for j in range(r.width)])]
        found = r.many(family, seconds * 0.12 / (most // 2))
        x = [v for i in range(m) for side in (0, 1) for j, v in enumerate(found[1][i * r.width:(i + 1) * r.width]) for v in [1 - v if side and j == 0 else v]]
        pairs = max(pairs, found[0], r.local(r.free(2 * m), r.np.array(x))[0])
    return {"field": name, "case": k, "design": max(pairs, simple, *(f[0] for f in free.values())), "rival": simple, "families": len(pool),
            "free": {m: f[0] for m, f in free.items()}}


# -------------------------------------------------------------- the report

def gain(a, b):
    return (a - b) / abs(b) if b else math.inf


def report(judge, files):
    def key(r):
        return r["field"], r["case"]
    judged, tools = {key(r): r for r in judge["rows"]}, [(f["engine"], {key(r): r for r in f["rows"]}) for f in files]
    lines, right, false = [], {n: 0 for n, _ in tools}, {n: 0 for n, _ in tools}
    for name, k in sorted(judged, key=lambda q: (list(FIELDS).index(q[0]), q[1])):
        known = [judged[name, k]] + [rows[name, k] for _, rows in tools if "rival" in rows.get((name, k), {})]
        rival = max(r["rival"] for r in known)
        design = max(rival, *(r["design"] for r in known))
        true, text = gain(design, rival), ""
        for tool, rows in tools:
            r = rows[name, k]
            sure = r["conclusion"] in ("advantage", "no advantage")
            verdict = sure and (true > 0.01) == (r["conclusion"] == "advantage")
            good = verdict and abs(true - r["gain"]) <= max(0.01, 0.1 * true)
            right[tool] += good
            false[tool] += sure and not verdict
            text += f" | {'ok   ' if good else 'WRONG'} {r['conclusion'][:12]:12}" + (f" {r['gain']:7.2%} design {r['design'] / design:7.2%} rival {r['rival'] / rival:7.2%} {r['seconds']:4.0f} s" if "rival" in r else "")
        lines.append(f"{name:8} {k:3} gain {true:7.2%}{text} | referee design {judged[name, k]['design'] / design:7.2%} rival {judged[name, k]['rival'] / rival:7.2%}")
    return "\n".join([f"{t}: {n} of {len(judged)} correct, {false[t]} with the wrong verdict" for t, n in right.items()] + lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("check", "run", "referee", "report"))
    parser.add_argument("files", nargs="*")
    parser.add_argument("--engine")
    parser.add_argument("--form", choices=("score", "terms", "errors"), default="errors")
    parser.add_argument("--label")
    parser.add_argument("--cases", type=int, nargs="+", default=[0, 1, 2])
    parser.add_argument("--fields", nargs="+", default=list(FIELDS))
    parser.add_argument("--seconds", type=float, default=240)
    parser.add_argument("--out")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.command == "check":
        return check()
    if args.command == "report":
        first, *rest = [json.loads(Path(f).read_text(encoding="utf-8")) for f in args.files]
        return print(report(first, rest))
    work = list(itertools.product(args.fields, args.cases))
    job, jobs = (one, [(args.engine, args.form, *w) for w in work]) if args.command == "run" else (referee, [(*w, args.seconds) for w in work])
    rows = []
    with Pool(args.jobs, maxtasksperchild=1) as pool:
        for row in pool.imap_unordered(job, jobs, chunksize=1):
            rows.append(row)
            print(len(rows), row["field"], row["case"], row.get("conclusion", ""), file=sys.stderr, flush=True)
            Path(args.out).write_text(json.dumps({"schema": "ufd.benchmark.cancellation.v1", "engine": args.label or args.command, "budget": BUDGET, "rows": rows}, indent=1, default=float) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
