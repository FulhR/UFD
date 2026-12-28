"""Six fields where parts of two opposite kinds work together under rules that conflict. Protocol: TWO_KINDS_PROTOCOL.md

  python -m benchmarks.twokinds check                              # exact cases
  python -m benchmarks.twokinds run --engine FOLDER --cases 100 101 --out FILE    # one version of the tool
  python -m benchmarks.twokinds referee FILE... --cases 100 101 --out FILE         # a separate search, started from nothing
  python -m benchmarks.twokinds report REFEREE FILE...
"""
from __future__ import annotations

import argparse
import cmath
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
BUDGET = 2_000_000


def problem(name, parts, terms, first, numbers, most, ordered=False):
    def score(d, mesh):
        values, rules = terms(d, mesh)
        low, broken = min(values), 1 + 50 * sum(max(0.0, -r) for r in rules)
        return low / broken if low > 0 else low * broken
    return {"name": name, "parts": parts, "score": score, "terms": terms, "rivals": first, "numbers": numbers, "most": most, "ordered": ordered}


def pair(first, second, bounds):
    return {first: bounds, second: dict(bounds)}


# -------------------------------------------------------------- the six fields

def gradient(rng):
    """Coils with the current in one sense or the other. Smallest slope of the field in a zone, in units of mu0 / 2."""
    zone, even, stray, power = rng.uniform(0.25, 0.45), rng.uniform(0.02, 0.06), rng.uniform(0.02, 0.06), rng.uniform(3, 6)
    near, far = [zone * (k / 4 - 1) for k in range(9)], [-4.0, -3.0, 3.0, 4.0]

    def terms(d, mesh):
        coils = [(r * r, z, i if k == "plus" else -i) for k, (r, z, i) in d]
        slope = [sum(-3 * i * s * (x - z) * (s + (x - z) ** 2) ** -2.5 for s, z, i in coils) for x in near]
        field = [sum(i * s * (s + (x - z) ** 2) ** -1.5 for s, z, i in coils) for x in far + [0.0]]
        rules = [even - (v - slope[4]) / max(0.05, abs(slope[4])) for v in slope] + [even + (v - slope[4]) / max(0.05, abs(slope[4])) for v in slope]
        return slope, rules + [stray - v for v in field] + [stray + v for v in field] + [1 - sum(r * i * i for _, (r, _, i) in d) / power]
    return problem("gradient", pair("plus", "minus", {"radius": [0.5, 1.5], "place": [-2, 2], "current": [0.05, 3]}), terms, [[["plus", {}]], [["plus", {}], ["minus", {}]]], 4, 6)


def crane(rng):
    """A crane carries a hanging load and must stop with the load at rest. Distance travelled in a fixed time."""
    swing, sway, fast, energy = rng.uniform(1.5, 3), rng.uniform(0.25, 0.5), rng.uniform(0.35, 0.6), rng.uniform(0.35, 0.6)
    last = 2 * math.pi

    def terms(d, mesh):
        pushes = [(s * last, min(last, s * last + w * last), f if k == "push" else -f) for k, (s, w, f) in d]

        def speed(t):
            return sum(f * (min(t, b) - a) for a, b, f in pushes if t > a)

        def angle(t):  # of a pendulum pushed by the acceleration
            return sum(f * (math.cos(swing * (t - min(t, b))) - math.cos(swing * (t - a))) for a, b, f in pushes if t > a) / swing

        def rate(t):
            return sum(f * (math.sin(swing * (t - a)) - math.sin(swing * (t - min(t, b)))) for a, b, f in pushes if t > a)
        far = sum(f * ((b - a) ** 2 / 2 + (b - a) * (last - b)) for a, b, f in pushes)
        times = [last * k / 16 for k in range(1, 16)]
        ends = [speed(last), angle(last), rate(last)]
        rules = [0.02 - v for v in ends] + [0.02 + v for v in ends] + [sway - angle(t) for t in times] + [sway + angle(t) for t in times] + [fast - speed(t) for t in times]
        return [far], rules + [1 - sum(f * f * (b - a) for a, b, f in pushes) / energy]
    return problem("crane", pair("push", "brake", {"start": [0, 1], "length": [0.02, 0.5], "force": [0.02, 1]}), terms, [[["push", {}], ["brake", {}]]], 5, 6)


def sound(rng):
    """Bars that sound in phase or opposed, on a line. Pressure in a direction, with quiet in the others."""
    quiet, wide, total = rng.uniform(0.1, 0.2), rng.uniform(0.35, 0.5), rng.uniform(1.5, 2.5)
    beam, side = [0.0, wide / 4, wide / 2], [wide + (1 - wide) * k / 11 for k in range(12)]

    def terms(d, mesh):
        def far(u):
            out = 0j
            for k, (x, w, a) in d:
                t = math.pi * w * u
                out += (a if k == "same" else -a) * w * (math.sin(t) / t if t > 1e-9 else 1.0) * cmath.exp(2j * math.pi * x * u)
            return out
        main = [far(u) for u in beam]
        top = abs(main[0])
        rules = [quiet * max(top, 0.05) - abs(far(s * u)) for u in side for s in (1, -1)]
        bars = sorted((x - w / 2, x + w / 2) for _, (x, w, _) in d)
        gaps = [b[0] - a[1] for a, b in zip(bars, bars[1:])]
        return [abs(v) * f for v, f in zip(main, (1.0, 1.05, 1.4))], rules + gaps + [1 - sum(a * a * w for _, (_, w, a) in d) / total]
    return problem("sound", pair("same", "opposed", {"place": [-2.5, 2.5], "width": [0.05, 1.5], "strength": [0.05, 1.5]}), terms, [[["same", {}]], [["same", {}], ["opposed", {}]]], 5, 5)


def mirror(rng):
    """Layers of two glasses. Light sent back over a band, while another colour passes."""
    dense, light, passed = rng.uniform(2.0, 2.4), rng.uniform(1.38, 1.5), rng.uniform(0.7, 0.9)
    band, other = [0.92 + 0.02 * k for k in range(9)], [rng.uniform(0.6, 0.7), rng.uniform(1.4, 1.6)]
    thick = rng.uniform(1.0, 1.4)

    def terms(d, mesh):
        def back(w):
            b, c = 1.0 + 0j, 1.52 + 0j
            for k, (t,) in reversed(d):
                n = dense if k == "dense" else light
                p = 2 * math.pi * n * t / w
                cos, sin = math.cos(p), math.sin(p)
                b, c = b * cos + 1j * c * sin / n, 1j * n * b * sin + c * cos
            r = (b - c) / (b + c)
            return abs(r) ** 2
        return [back(w) for w in band], [1 - back(w) - passed for w in other] + [1 - sum(v[0] for _, v in d) / thick]
    return problem("mirror", pair("dense", "light", {"thickness": [0.02, 0.4]}), terms, [[["dense", {}]], [["dense", {}], ["light", {}], ["dense", {}]]], 4, 9, True)


def trap(rng):
    """Rings with positive or negative charge. Stiffness that they give to a charge along the axis, which must stay the same far from the centre."""
    zone, even, held, charge = rng.uniform(0.3, 0.5), rng.uniform(0.03, 0.08), rng.uniform(0.05, 0.15), rng.uniform(2.5, 5)
    near, far = [zone * (k / 4 - 1) for k in range(9)], [-3.0, 3.0]

    def terms(d, mesh):
        rings = [(r * r, z, q if k == "plus" else -q) for k, (r, z, q) in d]

        def curve(x):
            return sum(q * (2 * (x - z) ** 2 - s) * (s + (x - z) ** 2) ** -2.5 for s, z, q in rings)

        def pull(x):
            return sum(q * (x - z) * (s + (x - z) ** 2) ** -1.5 for s, z, q in rings)
        k = [curve(x) for x in near]
        base = max(0.05, abs(k[4]))
        rules = [even - (v - k[4]) / base for v in k] + [even + (v - k[4]) / base for v in k] + [s * pull(x) + held for x in far + [0.0] for s in (1, -1)]
        return k, rules + [1 - sum(q for _, (_, _, q) in d) / charge]
    return problem("trap", pair("plus", "minus", {"radius": [0.5, 2], "place": [-2, 2], "charge": [0.05, 3]}), terms, [[["plus", {}]], [["plus", {}], ["minus", {}]]], 4, 6)


def oven(rng):
    """Pulses that heat or cool the shell of a piece. Lowest temperature of its core during the second half, without burning the shell."""
    fast, slow, top, final, use = rng.uniform(3, 6), rng.uniform(0.8, 1.6), rng.uniform(1.0, 1.4), rng.uniform(0.3, 0.5), rng.uniform(1.0, 2.0)
    times = [k / 24 for k in range(1, 25)]

    def terms(d, mesh):
        pulses = [(s, min(1.0, s + w), p if k == "heat" else -p) for k, (s, w, p) in d]

        def after(t, rate):  # one exponential, pushed while a pulse lasts
            return sum(p * (math.exp(-rate * (t - min(t, b))) - math.exp(-rate * (t - a))) / rate for a, b, p in pulses if t > a)
        shell = [4 * after(t, fast) for t in times]
        core = [4 * slow * fast / (fast - slow) * (after(t, slow) - after(t, fast)) / fast * 2 for t in times]
        end = shell[-1]
        rules = [top - v for v in shell] + [0.2 + v for v in shell] + [final - end, 1 - sum(p * (b - a) for a, b, p in [(a, b, abs(p)) for a, b, p in pulses]) / use]
        return core[12:21], rules
    return problem("oven", pair("heat", "cool", {"start": [0, 1], "length": [0.02, 0.6], "power": [0.05, 4]}), terms, [[["heat", {}]], [["heat", {}], ["cool", {}]]], 4, 5)


FIELDS = {f.__name__: f for f in (gradient, crane, sound, mirror, trap, oven)}
RESERVED = {"gradient": 5, "crane": 5, "sound": 5, "trap": 5, "mirror": 2, "oven": 2}  # fewer where no advantage was found in the trials


def case(name, k):
    return FIELDS[name](random.Random(f"twokinds-{name}-{k}"))


def check():
    """Formulas against a direct calculation."""
    def near(a, b, tolerance=1e-6):
        assert abs(a - b) <= tolerance * max(1, abs(b)), (a, b)
    h = 1e-4
    d = [("plus", [1.0, 0.5, 1.0]), ("minus", [0.8, -0.5, 0.7])]
    field = lambda x: sum((i if k == "plus" else -i) * r * r * (r * r + (x - z) ** 2) ** -1.5 for k, (r, z, i) in d)
    near(gradient(random.Random(1))["terms"](d, 1)[0][4], (field(h) - field(-h)) / (2 * h))
    force = lambda x: sum((i if k == "plus" else -i) * (x - z) * (r * r + (x - z) ** 2) ** -1.5 for k, (r, z, i) in d)
    near(trap(random.Random(1))["terms"](d, 1)[0][4], -(force(h) - force(-h)) / (2 * h))
    rng = random.Random(1)
    swing, n = rng.uniform(1.5, 3), 40000
    d = [("push", [0.05, 0.2, 0.5]), ("brake", [0.6, 0.15, 0.7])]
    x = v = a = w = 0.0
    for k in range(n):  # the pendulum, step by step: a'' = push - swing^2 a, scaled by swing
        t, step = 2 * math.pi * (k + 0.5) / n, 2 * math.pi / n
        f = sum(p if kind == "push" else -p for kind, (s, l, p) in d if s * 2 * math.pi <= t < (s + l) * 2 * math.pi)
        x, v, w = x + step * (v + step * f / 2), v + step * f, w + step * (f * swing - swing ** 2 * a)
        a += step * w
    got = crane(random.Random(1))["terms"](d, 1)
    near(got[0][0], x, 1e-3)
    near(0.02 - got[1][0], v, 1e-3)
    near(0.02 - got[1][1], a, 2e-3)
    m = mirror(random.Random(1))["terms"]
    dense = random.Random(1).uniform(2.0, 2.4)
    near(m([("dense", [1.0 / 4 / dense])], 1)[0][4], ((1.52 - dense ** 2) / (1.52 + dense ** 2)) ** 2)  # a quarter wave
    near(m([("dense", [1.0 / 2 / dense])], 1)[0][4], (0.52 / 2.52) ** 2)  # a half wave changes nothing
    near(sound(random.Random(1))["terms"]([("same", [0.0, 1.0, 1.0]), ("opposed", [1.0, 0.5, 1.0])], 1)[0][0], 0.5)
    rng = random.Random(1)
    fast, slow = rng.uniform(3, 6), rng.uniform(0.8, 1.6)
    shell = core = 0.0
    for k in range(200000):
        t = (k + 0.5) / 200000
        shell += (4 * (1.0 if t < 0.5 else 0.0) - fast * shell) / 200000
        core += (2 * slow * shell - slow * core) / 200000
        if k == 100000 + 200000 // 24 - 1:
            break
    near(oven(random.Random(1))["terms"]([("heat", [0.0, 0.5, 1.0])], 1)[0][0], core, 1e-3)
    print("the formulas agree with a direct calculation")


# -------------------------------------------------------------- one version of the tool

def load(folder):
    sys.path.insert(0, str(Path(folder).resolve()))
    return importlib.import_module("tools.ufd_investigate")


def one(job):
    folder, name, k = job
    warnings.simplefilter("ignore")
    tool, p, started = load(folder), case(name, k), time.perf_counter()
    row = {"field": name, "case": k}
    try:
        r = tool.investigate({"name": name, "questions": [{"name": name, "problem": p}]}, BUDGET, 40 + k % 100)
        design = p["score"](r["design"], 1) if r.get("design") else -math.inf
        row |= {"conclusion": r["conclusion"], "why": r["why"], "gain": r.get("gain", 0.0), "design": max(design, r["rival"]["score"]), "rival": p["score"](r["rival"]["design"], 1),
                "family": r["rival"]["family"], "rival_parts": r["rival"]["design"], "parts": r.get("design")}
    except Exception as error:  # noqa: BLE001  a failure of the tool is counted
        row |= {"conclusion": f"crash: {type(error).__name__}: {error}"}
    return row | {"seconds": time.perf_counter() - started}


# -------------------------------------------------------------- the referee, apart from the tool

class Referee:
    """SLSQP from many starts. A family is a table: for each number of each part, which free number it takes, and whether mirrored."""

    def __init__(self, p, seed):
        self.p, self.rng = p, random.Random(seed)
        self.bounds = {k: list(v.values()) for k, v in p["parts"].items()}

    def place(self, family, u):
        return [(k, [a + (b - a) * (1 - u[i] if m else u[i]) for (i, m), (a, b) in zip(row, self.bounds[k])]) for k, row in family]

    def settle(self, family, u, steps=150):
        import numpy as np
        from scipy.optimize import minimize
        n = len(u)

        def both(x):
            values, rules = self.p["terms"](self.place(family, [min(1.0, max(0.0, float(v))) if v == v else 0.5 for v in x[:n]]), 1)
            return np.array([v - x[n] for v in values] + list(rules))
        down = np.zeros(n + 1)
        down[n] = -1
        x = np.array([*u, min(self.p["terms"](self.place(family, u), 1)[0])])
        for box in (0.1, 1.0):  # a short trip near the start, and a free one
            out = minimize(lambda x: -x[n], x, jac=lambda x: down, method="SLSQP", constraints={"type": "ineq", "fun": both}, options={"maxiter": steps, "ftol": 1e-10},
                           bounds=[(max(0.0, v - box), min(1.0, v + box)) for v in x[:n]] + [(None, None)])
            x = np.array([min(1.0, max(0.0, float(v))) if v == v else 0.5 for v in out.x[:n]] + [0.0])
            x[n] = min(self.p["terms"](self.place(family, list(x[:n])), 1)[0])
        u = [float(v) for v in x[:n]]
        return self.p["score"](self.place(family, u), 1), u

    def many(self, family, seconds, u=None):
        n, best, end = 1 + max(i for _, row in family for i, _ in row), (-math.inf, u), time.perf_counter() + seconds
        first = True
        while first or time.perf_counter() < end:
            start = u if first and u else [self.rng.random() for _ in range(n)] if best[1] is None or self.rng.random() < 0.5 else [min(1.0, max(0.0, v + self.rng.gauss(0, 0.05))) for v in best[1]]
            first = False
            try:
                best = max(best, self.settle(family, start), key=lambda b: b[0])
            except (ValueError, ArithmeticError):
                continue
        return best

    def tied(self, family, u, limit):
        """From a free design to `limit` numbers: many random orders of ties, drawn towards numbers that are already close, any two parts."""
        rows, values = [[k, list(row)] for k, row in family], list(u)
        while len({i for _, row in rows for i, _ in row}) > limit:
            options = []
            for (a, (_, one)), (b, (_, two)) in itertools.combinations(enumerate(rows), 2):
                for j, ((i, m), (h, w)) in enumerate(zip(one, two)):
                    if i != h:
                        for mirrored in (False, True):
                            flip = (m != w) != mirrored
                            options.append((abs(values[i] - (1 - values[h] if flip else values[h])) + self.rng.expovariate(8), i, h, flip))
            if not options:
                return None
            _, i, h, flip = min(options)
            values[i] = (values[i] + (1 - values[h] if flip else values[h])) / 2
            for _, row in rows:
                for j, (o, w) in enumerate(row):
                    if o == h:
                        row[j] = (i, w != flip)
        ids = {i: n for n, i in enumerate(sorted({i for _, row in rows for i, _ in row}))}
        return tuple((k, tuple((ids[i], m) for i, m in row)) for k, row in rows), [values[i] for i in ids]


def paired(rng, kinds, width, most, limit, ordered):
    """A random symmetric family: one to three groups of equal parts, each with a mirrored group of the same or of the other kind, or alone."""
    while True:
        near, far, count, groups = [], [], 0, []
        for _ in range(rng.randint(1, 3)):
            row = [(count + j, False) for j in range(width)]
            if groups:
                row = [rng.choice(groups)[j] if rng.random() < 0.6 else new for j, new in enumerate(row)]
            groups.append(row)
            count += width
            kind, copies, turned = rng.choice(kinds), rng.randint(1, 3), rng.randrange(-1, width)
            near += [(kind, tuple(row))] * copies
            if rng.random() < 0.75:
                far = [(rng.choice(kinds), tuple((i, m != (j == turned)) for j, (i, m) in enumerate(row)))] * copies + far
        if len(near + far) <= most:
            ids = {i: n for n, i in enumerate(sorted({i for _, row in near + far for i, _ in row}))}
            if len(ids) <= limit:
                family = [(k, tuple((ids[i], m) for i, m in row)) for k, row in near + far]
                return tuple(family if ordered else sorted(family))


def free(kinds, width):
    return tuple((k, tuple((width * at + j, False) for j in range(width))) for at, k in enumerate(kinds))


def referee(job):
    name, k, seconds = job
    warnings.simplefilter("ignore")
    p = case(name, k)
    r, kinds, width = Referee(p, 900 + k), list(p["parts"]), len(next(iter(p["parts"].values())))
    plans = [c for m in range(1, p["most"] + 1) for c in (itertools.product(kinds, repeat=m) if p["ordered"] else itertools.combinations_with_replacement(kinds, m))]
    if p["ordered"]:  # two equal layers together are one
        plans = [c for c in plans if all(a != b for a, b in zip(c, c[1:]))]
    found = {c: r.many(free(c, width), seconds * 0.25 / len(plans)) for c in plans}
    for c in sorted(found, key=lambda c: -found[c][0])[:4]:
        found[c] = max(found[c], r.many(free(c, width), seconds * 0.05, found[c][1]), key=lambda b: b[0])
    design = max(found.values(), key=lambda b: b[0])[0]
    simple = max((found[c][0] for c in plans if width * len(c) <= p["numbers"]), default=-math.inf)
    pool, end = {}, time.perf_counter() + seconds * 0.4
    ranked = sorted((c for c in plans if width * len(c) > p["numbers"] and found[c][1]), key=lambda c: -found[c][0])
    while time.perf_counter() < end:
        c = ranked[min(len(ranked) - 1, int(r.rng.expovariate(0.4)))]
        new = r.tied(free(c, width), found[c][1], p["numbers"])
        if new and new[0] not in pool:
            pool[new[0]] = r.many(new[0], 0.0, new[1])
    pairs, end = {}, time.perf_counter() + seconds * 0.35  # added for the second round
    while time.perf_counter() < end:
        f = paired(r.rng, kinds, width, p["most"], p["numbers"], p["ordered"])
        pairs[f] = max(pairs.get(f, (-math.inf, None)), r.many(f, 0.0), key=lambda b: b[0])
    ends = []
    for group in (pool, pairs):
        for f in sorted(group, key=lambda f: -group[f][0])[:10]:
            ends.append((*max(group[f], r.many(f, seconds * 0.015, group[f][1]), key=lambda b: b[0]), f))
    value, u, f = max(ends, key=lambda b: b[0])
    simple = max(simple, value)
    return {"field": name, "case": k, "design": max(design, simple), "rival": simple, "families": len(pool) + len(pairs), "rival_parts": r.place(f, u) if u else None}


# -------------------------------------------------------------- the report

def gain(a, b):
    return (a - b) / abs(b) if b else math.inf


def report(judge, files):
    key = lambda r: (r["field"], r["case"])
    judged, tools = {key(r): r for r in judge["rows"]}, [(f["engine"], {key(r): r for r in f["rows"]}) for f in files]
    lines, right = [], {name: 0 for name, _ in tools}
    for name, k in sorted(judged, key=lambda q: (list(FIELDS).index(q[0]), q[1])):
        known = [judged[name, k]] + [rows[name, k] for _, rows in tools if "rival" in rows[name, k]]
        rival = max(r["rival"] for r in known)
        design = max(rival, *(r["design"] for r in known))
        true, text = gain(design, rival), ""
        for tool, rows in tools:
            r = rows[name, k]
            good = r["conclusion"] in ("advantage", "no advantage") and (true > 0.01) == (r["conclusion"] == "advantage") and abs(true - r["gain"]) <= max(0.01, 0.1 * true)
            right[tool] += good
            text += f" | {'ok   ' if good else 'WRONG'} {r['conclusion'][:12]:12}" + (f" {r['gain']:7.2%} design {r['design'] / design:7.2%} rival {r['rival'] / rival:7.2%} {r['seconds']:4.0f} s" if "rival" in r else "")
        lines.append(f"{name:8} {k:3} gain {true:7.2%}{text} | referee design {judged[name, k]['design'] / design:7.2%} rival {judged[name, k]['rival'] / rival:7.2%}")
    return "\n".join([f"{t}: {n} of {len(judged)} correct" for t, n in right.items()] + lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("check", "run", "referee", "report"))
    parser.add_argument("files", nargs="*")
    parser.add_argument("--engine")
    parser.add_argument("--label")
    parser.add_argument("--cases", type=int, nargs="+", help="the reserved ones by default")
    parser.add_argument("--second", action="store_true", help="the reserved cases of the second round")
    parser.add_argument("--fields", nargs="+", default=list(FIELDS))
    parser.add_argument("--seconds", type=float, default=400)
    parser.add_argument("--out")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.command == "check":
        return check()
    if args.command == "report":
        first, *rest = [json.loads(Path(f).read_text()) for f in args.files]
        return print(report(first, rest))
    work = [(n, k) for k in args.cases or range(5) for n in args.fields if args.cases or k < RESERVED[n]]
    if args.second:
        work = [(n, RESERVED[n] + k) for n, k in work]
    job, jobs = (one, [(args.engine, *w) for w in work]) if args.command == "run" else (referee, [(*w, args.seconds) for w in work])
    rows = []
    with Pool(args.jobs, maxtasksperchild=1) as pool:
        for row in pool.imap_unordered(job, jobs, chunksize=1):
            rows.append(row)
            print(len(rows), row["field"], row["case"], row.get("conclusion", ""), file=sys.stderr, flush=True)
            Path(args.out).write_text(json.dumps({"schema": "ufd.benchmark.twokinds.v1", "engine": args.label or args.command, "budget": BUDGET, "rows": rows}, indent=1, default=float) + "\n")


if __name__ == "__main__":
    main()
