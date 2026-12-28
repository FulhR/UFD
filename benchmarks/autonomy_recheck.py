"""A second, stricter referee for the conclusions of AUTONOMY.md. Protocol: AUTONOMY_RECHECK_PROTOCOL.md

  python -m benchmarks.autonomy_recheck check                                     the C scores against the original ones, and known answers
  python -m benchmarks.autonomy_recheck judge --out FILE [--rounds 1 2 3]         two separate searches for each conclusion
  python -m benchmarks.autonomy_recheck deeper FILE --out FILE                    two more, where the first two may not be enough
  python -m benchmarks.autonomy_recheck references --out FILE                     the better kinds of the first test, optimized again
  python -m benchmarks.autonomy_recheck report FILE                               confirmed, corrected or doubtful
  python -m benchmarks.autonomy_recheck legal FILE                                every rival found keeps the definition of simple

It needs gcc, NumPy and SciPy. The searches share no code with the tool: only the problems and the rule of what is correct are the same.
"""
from __future__ import annotations

import argparse
import ctypes
import itertools
import json
import math
import random
import subprocess
import sys
import tempfile
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from benchmarks import autonomy

HERE = Path(__file__).resolve().parent
FILES = {1: "alone.json", 2: "alone-2.json", 3: "alone-3.json"}
CODES = "coating transformer reactor column dampers achromat tariff orbits cryogenics slide warehouses quadrature coils antennas".split()
NAMES = {"coating": "glass band", "transformer": "load band", "reactor": "seed total", "column": "power top", "dampers": "mass", "achromat": "crown flint weight",
         "tariff": "cost low", "orbits": "ratio", "cryogenics": "cold loss growth", "slide": "long", "warehouses": "fixed wide", "quadrature": "waves",
         "coils": "reach", "antennas": "pairs edge", "sampling": "good bad", "network": "long", "insulation": "thick better", "mirror": "half"}
MOST, WIDE, DIM = 6, 3, 18
ALL_SIMPLE = "every design has as few numbers as a rival"
CAP, KEEP, BEAM = 60_000, 60, 25  # families of each composition looked at, families refined, families whose neighbours are tried


# -------------------------------------------------------------- the C part

def library():
    source = HERE / "autonomy_recheck.c"
    folder = Path(tempfile.gettempdir()) / "ufd-recheck"
    folder.mkdir(exist_ok=True)
    out = folder / f"recheck-{source.stat().st_mtime_ns}.so"
    if not out.exists():
        part = folder / f"{out.name}.{random.SystemRandom().randrange(10 ** 9)}"
        subprocess.run(["gcc", "-O3", "-march=native", "-ffp-contract=off", "-shared", "-fPIC", "-o", str(part), str(source), "-lm"], check=True)
        part.rename(out)
    lib = ctypes.CDLL(str(out))
    lib.score.restype = ctypes.c_double
    return lib


LIB = library()


def pointer(a):
    return a.ctypes.data_as(ctypes.c_void_p)


def constants(problem: dict) -> dict:
    """The random numbers of a problem, read from its score."""
    found, seen, todo = {}, set(), [problem["score"]]
    while todo:
        f = todo.pop()
        if id(f) in seen or not getattr(f, "__closure__", None):
            continue
        seen.add(id(f))
        for name, cell in zip(f.__code__.co_freevars, f.__closure__):
            if callable(cell.cell_contents):
                todo.append(cell.cell_contents)
            else:
                found[name] = cell.cell_contents
    return found


class Field:
    """One problem: its kinds, bounds and constants, and the scores in C."""

    def __init__(self, name: str, problem: dict, numbers: int):
        self.name, self.problem, self.code = name, problem, CODES.index(name)
        found = constants(problem)
        self.P = np.array([found[n] for n in NAMES[name].split()], float).ravel()
        self.kinds = list(problem["parts"])
        self.bounds = [[tuple(map(float, b)) for b in problem["parts"][k].values()] for k in self.kinds]
        self.widths = np.array([len(b) for b in self.bounds], np.int32)
        self.low, self.high = (np.array([[b[i] for b in bs] + [0.0] * (WIDE - len(bs)) for bs in self.bounds]) for i in (0, 1))
        # Fixed values that cost no number: the usual one, its mirror image, and those of the rivals that were given
        self.fixed = [[set() for _ in bs] for bs in self.bounds]
        for k, bs in enumerate(self.bounds):
            for j, b in enumerate(bs):
                if len(b) > 2:
                    u = (b[2] - b[0]) / (b[1] - b[0])
                    self.fixed[k][j] |= {u, 1 - u}
        for family in problem["rivals"]:
            for kind, given in family:
                k = self.kinds.index(kind)
                for j, n in enumerate(problem["parts"][kind]):
                    if isinstance(given.get(n), (int, float)):
                        a, b = self.bounds[k][j][:2]
                        self.fixed[k][j].add((given[n] - a) / (b - a))
        self.numbers, self.most, self.ordered = numbers, int(problem.get("most", 6)), bool(problem.get("ordered"))
        self.meshes = list(problem.get("meshes") or [1])

    def score(self, design, mesh):
        """In C. Used only to compare it with the original score, which decides every result."""
        m = len(design)
        v, kinds = np.zeros((MOST, WIDE)), np.zeros(MOST, np.int32)
        for i, (k, values) in enumerate(design):
            kinds[i], v[i, :len(values)] = self.kinds.index(k), values
        return LIB.score(self.code, m, pointer(kinds), pointer(v), pointer(self.P), mesh)

    def true(self, design, mesh=None):
        try:
            return float(self.problem["score"](design, mesh or self.meshes[-1]))
        except (ArithmeticError, ValueError):
            return -math.inf

    def place(self, family, u):
        out = []
        for k, slots in family:
            row = []
            for (s, x), b in zip(slots, self.bounds[k]):
                x = x if s == 0 else u[x] if s > 0 else 1 - u[x]
                row.append(float(b[0] + (b[1] - b[0]) * x))
            out.append((self.kinds[k], row))
        return out

    def fit(self, families, mesh, samples, starts, simplex, evolve=0, seed=0, u=None):
        """Improve many families at once. A family is a tuple of (kind, slots), a slot is (0, value) or (+1 or -1, number)."""
        n = len(families)
        ms, ns, kinds = np.zeros(n, np.int32), np.zeros(n, np.int32), np.zeros((n, MOST), np.int32)
        roles, values = np.zeros((n, MOST, WIDE), np.int32), np.zeros((n, MOST, WIDE))
        for c, family in enumerate(families):
            ms[c], ns[c] = len(family), size(family)
            for i, (k, slots) in enumerate(family):
                kinds[c, i] = k
                for j, (s, x) in enumerate(slots):
                    if s:
                        roles[c, i, j] = s * (x + 1)
                    else:
                        values[c, i, j] = x
        given, w, out = u is not None, np.zeros((n, DIM)), np.zeros(n)
        if given:
            for c, row in enumerate(u):
                w[c, :len(row)] = row
        LIB.fit(self.code, pointer(self.P), int(mesh), n, pointer(ms), pointer(kinds), pointer(self.widths), pointer(roles), pointer(values), pointer(self.low), pointer(self.high),
                pointer(ns), samples, starts, ctypes.c_long(simplex), ctypes.c_long(evolve), ctypes.c_uint64(seed), int(given), pointer(w), pointer(out))
        return [(float(out[c]), [float(x) for x in w[c, :ns[c]]]) for c in range(n)]


# -------------------------------------------------------------- families

def size(family) -> int:
    return len({x for _, slots in family for s, x in slots if s})


def tidy(rows, ordered, u=None):
    """Numbers renamed in order of appearance, the first use of each one direct. The start follows."""
    if not ordered:
        rows = sorted(rows, key=lambda r: (r[0], [(abs(s), 0.0 if s else x) for s, x in r[1]]))
    names, flip, out, start = {}, {}, [], []
    for k, slots in rows:
        row = []
        for s, x in slots:
            if s:
                if x not in names:
                    names[x], flip[x] = len(names), s
                    if u is not None:
                        start.append(0.5 if x >= len(u) else u[x] if s > 0 else 1 - u[x])
                row.append((s * flip[x], names[x]))
            else:
                row.append((0, x))
        out.append((k, tuple(row)))
    return (tuple(out), start) if u is not None else tuple(out)


def columns(kinds, j, fixed, bounds):
    """Every way to fill number j of the parts, by the count of free numbers: fixed, new, equal or mirrored."""
    out, places = {}, [i for i, k in enumerate(kinds) if j < len(bounds[k])]

    def go(at, row, held):  # held: kind of the part that brought each number
        if at == len(places):
            out.setdefault(len(held), []).append(tuple(row))
            return
        k = kinds[places[at]]
        for value in sorted(fixed[k][j]):
            go(at + 1, row + [(0, value)], held)
        for i, other in enumerate(held):
            if bounds[other][j][:2] == bounds[k][j][:2]:
                go(at + 1, row + [(1, i)], held)
                go(at + 1, row + [(-1, i)], held)
        go(at + 1, row + [(1, len(held))], held + [k])
    go(0, [], [])
    return places, out


def families(field: Field, rng: random.Random):
    """Every family with the allowed count of numbers, or a random part of them when there are more than CAP for one list of kinds."""
    for m in range(1, field.most + 1):
        for kinds in itertools.product(range(len(field.kinds)), repeat=m) if field.ordered else itertools.combinations_with_replacement(range(len(field.kinds)), m):
            if field.name == "antennas" and m != int(field.P[0]):
                continue
            width = max(field.widths[k] for k in kinds)
            cols = [columns(kinds, j, field.fixed, field.bounds) for j in range(width)]
            top = sum(max(c[1]) for c in cols)
            want = min(field.numbers, top)
            splits = [s for s in itertools.product(*(sorted(c[1]) for c in cols)) if sum(s) == want]
            counts = [math.prod(len(c[1][n]) for c, n in zip(cols, s)) for s in splits]
            total, found = sum(counts), set()

            def build(choice, split):
                rows, base = [[k, [None] * int(field.widths[k])] for k in kinds], 0
                for j, ((places, options), n) in enumerate(zip(cols, split)):
                    for i, (s, x) in zip(places, options[n][choice[j]]):
                        rows[i][1][j] = (s, x + base) if s else (0, x)
                    base += n
                return tidy([(k, tuple(r)) for k, r in rows], field.ordered)
            if total <= CAP * (1 if field.ordered else 4):
                for split in splits:
                    for choice in itertools.product(*(range(len(c[1][n])) for c, n in zip(cols, split))):
                        found.add(build(choice, split))
            else:
                for split in rng.choices(splits, counts, k=CAP):
                    found.add(build([rng.randrange(len(c[1][n])) for c, n in zip(cols, split)], split))
            yield total, sorted(found)


def legal(field: Field, family) -> bool:
    """A number may be shared only by the same number of several parts, as in the tool. A place equal to a temperature would be an accident."""
    uses = {}
    for k, slots in family:
        for j, (s, x) in enumerate(slots):
            if s:
                uses.setdefault(x, set()).add((j, field.bounds[k][j][:2]))
            elif x not in field.fixed[k][j]:
                return False
    return all(len(u) == 1 for u in uses.values()) and len(uses) <= field.numbers and len(family) <= field.most


def neighbours(field: Field, family, u):
    """Families at one step: a number of a part changes its role, or a part is added, copied or dropped."""
    out, n = {}, size(family)

    def keep(rows):
        new, start = tidy(rows, field.ordered, u)
        if rows and size(new) <= field.numbers and new != family:
            out.setdefault(new, start)
    for i, (k, slots) in enumerate(family):
        rest = list(family)
        for j in range(len(slots)):
            held = {x for q, r in family if j < len(r) and field.bounds[q][j][:2] == field.bounds[k][j][:2] for s, x in [r[j]] if s}
            for slot in [(0, v) for v in field.fixed[k][j]] + [(s, x) for x in held for s in (1, -1)] + [(1, n)]:
                keep(rest[:i] + [(k, slots[:j] + (slot,) + slots[j + 1:])] + rest[i + 1:])
        keep(rest[:i] + rest[i + 1:])
        if len(family) < field.most:
            keep(rest[:i + 1] + [family[i]] + rest[i + 1:])
            for j, (s, x) in enumerate(slots):
                for slot in ([(-s, x)] if s else []) + [(1, n)]:
                    keep(rest[:i + 1] + [(k, slots[:j] + (slot,) + slots[j + 1:])] + rest[i + 1:])
    uses = [{(j, field.bounds[k][j][:2]) for k, slots in family for j, (s, x) in enumerate(slots) if s and x == a} for a in range(n)]
    for a, b in itertools.combinations(range(n), 2):  # two numbers become one, if they are the same number of two parts
        if uses[a] == uses[b]:
            for sign in (1, -1):
                keep([(k, tuple((s * sign, a) if s and x == b else (s, x) for s, x in slots)) for k, slots in family])
    return out


# -------------------------------------------------------------- the searches

def simple_search(field: Field, seed: int, deep: bool = False) -> dict:
    """The best family with few numbers. First all of them, then steps from the best ones."""
    rng, pool, tried, total = random.Random(seed), [], 0, 0
    coarse, middle, fine = field.meshes[0], field.meshes[len(field.meshes) // 2], field.meshes[-1]
    if field.name == "warehouses":
        coarse = 1
    for count, group in families(field, rng):
        total, tried = total + count, tried + len(group)
        found = field.fit(group, middle, 60, 6, 150, seed=seed) if deep else field.fit(group, coarse, 12, 2, 25, seed=seed)
        pool += sorted(zip(found, group), key=lambda r: -r[0][0])[:4 * KEEP]
    best = {}

    def settle(rows, mesh, samples, starts, simplex):
        done = field.fit([f for _, f in rows], mesh, samples, starts, simplex, seed=seed + 1, u=[u for (_, u), _ in rows])
        return sorted(zip(done, [f for _, f in rows]), key=lambda r: -r[0][0])
    pool.sort(key=lambda r: -r[0][0])
    pool = settle(pool[:12 * KEEP], middle, 40, 4, 80)
    for r, f in settle(pool[:KEEP], middle, 100, 8, 200):
        best[f] = r
    opened = set()
    for _ in range(12):  # steps between families, until the best ones have no better neighbour
        front = [f for f in sorted(best, key=lambda f: -best[f][0])[:BEAM] if f not in opened]
        if not front:
            break
        opened |= set(front)
        near = {}
        for f in front:
            for g, start in neighbours(field, f, best[f][1]).items():
                if g not in best:
                    near.setdefault(g, start)
        rows = [((0.0, s), f) for f, s in near.items()]
        tried += len(rows)
        done = settle(rows, middle, 20, 2, 60)
        for r, f in settle(done[:KEEP], middle, 60, 4, 200) + done[KEEP:]:
            best[f] = r
    last = settle([(best[f], f) for f in sorted(best, key=lambda f: -best[f][0])[:16]], fine, 60, 6, 500)
    scored = max(((field.true(field.place(f, u)), field.place(f, u), f, u) for (_, u), f in last), key=lambda r: r[0])
    if field.problem["rivals"] == [[]]:
        scored = max(scored, (field.true([]), [], (), []), key=lambda r: r[0])
    assert legal(field, scored[2]), scored
    return {"score": scored[0], "design": scored[1], "family": scored[2], "u": scored[3], "families": tried, "of": total}


def loose(field, kinds):
    n = itertools.count()
    return tuple((k, tuple((1, next(n)) for _ in range(int(field.widths[k])))) for k in kinds)


def free_search(field: Field, seed: int, effort: float, starts=()) -> dict:
    """The best design with every number free: evolution and simplex, and then slopes with SciPy."""
    middle, fine, rows, rng = field.meshes[len(field.meshes) // 2], field.meshes[-1], [], random.Random(seed)
    last = []
    for m in range(1, field.most + 1):
        plans = list(itertools.product(range(len(field.kinds)), repeat=m) if field.ordered else itertools.combinations_with_replacement(range(len(field.kinds)), m))
        if field.name == "antennas" and m != int(field.P[0]):
            continue
        now = []
        for kinds in plans:
            family = loose(field, kinds)
            (value, u), = field.fit([family], middle, 200, int(6 * effort), 150, 1000 * size(family), seed=rng.randrange(10 ** 9))
            now.append((value, u, family))
        for value, u, family in last:  # the best designs with one part less, with a part repeated, divided or new
            near, w = [], len(u) // len(family)
            for i in range(m) if field.ordered else range(m - 1):
                own = u[i * w:(i + 1) * w] if i < m - 1 else None
                for j in range(-1, w) if own else ():
                    half = [max(0.0, (x - z) / 2) if q == j else x for q, x in enumerate(own) for z in [field.low[family[i][0]][q] / (field.high[family[i][0]][q] - field.low[family[i][0]][q])]]
                    near.append((u[:i * w] + half + half + u[(i + 1) * w:], [f[0] for f in family[:i + 1]] + [f[0] for f in family[i:]]))
            for _ in range(int(4 * effort)):
                i, k = rng.randrange(m), rng.randrange(len(field.kinds))
                near.append((u[:i * w] + [rng.random() for _ in range(w)] + u[i * w:], [f[0] for f in family[:i]] + [k] + [f[0] for f in family[i:]]))
            if len(set(map(int, field.widths))) > 1:
                break
            for start, kinds in near:
                new = loose(field, kinds)
                now.append((*field.fit([new], middle, 0, 0, 100, 600 * size(new), seed=rng.randrange(10 ** 9), u=[start])[0], new))
        now.sort(key=lambda r: -r[0])
        last = now[:3]
        rows += now[:6]
    for design in starts:
        family = loose(field, [field.kinds.index(k) for k, _ in design])
        u = [min(1.0, max(0.0, (x - b[0]) / (b[1] - b[0]))) for k, v in design for x, b in zip(v, field.bounds[field.kinds.index(k)])]
        rows.append((*field.fit([family], middle, 0, 0, int(300 * effort), int(4000 * effort), seed=seed, u=[u])[0], family))
    rows.sort(key=lambda r: -r[0])
    out = []
    for value, u, family in rows[:10]:
        for w in (u, slopes(field, family, u, fine)):
            (value, w), = field.fit([family], fine, 0, 0, int(150 * effort), int(3000 * effort), seed=seed + 5, u=[w])
            w = slopes(field, family, w, fine)
            out.append((field.true(field.place(family, w)), field.place(family, w)))
            (value, w), = field.fit([family], fine, 0, 0, 100, 0, seed=seed + 6, u=[w])
            out.append((field.true(field.place(family, w)), field.place(family, w)))
    best = max(out, key=lambda r: r[0])
    return {"score": best[0], "design": best[1], "by_parts": {str(m): max((r[0] for r in rows if len(r[2]) == m), default=None) for m in range(1, field.most + 1)}}


def rows_of(field, design, mesh):
    """The values whose smallest one is the score, for the fields that have a worst case."""
    n = (40 if field.name == "dampers" else 6) * mesh
    if field.name == "transformer":
        load, band = field.P
        wave, z = 1 + band * (2 * np.arange(n + 1) / n - 1), np.full(n + 1, load, complex)
        for _, (own, length) in design:
            t = 1j * np.tan(2 * np.pi * length * wave)
            z = own * (z + own * t) / (own + z * t)
        return -abs((z - 1) / (z + 1))
    w, whole = 0.7 + 0.6 * np.arange(n + 1) / n, sum(v[0] for _, v in design)
    total = 1 - w * w + 0j
    for _, (share, tuning, damping) in design:
        spring = tuning ** 2 + 2j * damping * tuning * w
        total = total - w * w * field.P[0] * share / whole * spring / (spring - w * w)
    return abs(total)


def slopes(field: Field, family, u, mesh):
    """SciPy: the worst case as a constraint where there is one (SLSQP), and L-BFGS-B elsewhere."""
    from scipy.optimize import minimize
    n, u = len(u), np.array(u, float)
    if not n:
        return u
    box = [(0.0, 1.0)] * n
    if field.name in ("transformer", "dampers"):
        def limits(x):
            return rows_of(field, field.place(family, np.clip(x[:n], 0, 1)), mesh) - x[n]
        for _ in range(3):
            level = rows_of(field, field.place(family, u), mesh).min()
            r = minimize(lambda x: -x[n], np.append(u, level), jac=lambda x: np.append(np.zeros(n), -1.0), method="SLSQP", bounds=box + [(None, None)],
                         constraints={"type": "ineq", "fun": limits}, options={"maxiter": 200, "ftol": 1e-12})
            new = np.clip(r.x[:n], 0, 1)
            if not np.all(np.isfinite(new)) or not rows_of(field, field.place(family, new), mesh).min() > level * (1 + 1e-9 * np.sign(level)):
                break
            u = new
        return [float(x) for x in u]

    def cost(x):
        v = field.score(field.place(family, np.clip(x, 0, 1)), mesh)
        return -v if v > -math.inf else 1e6
    r = minimize(cost, u, method="L-BFGS-B", bounds=box, options={"maxiter": 500, "ftol": 1e-15, "gtol": 1e-10})
    return [float(x) for x in np.clip(r.x if r.fun < cost(u) else u, 0, 1)]


# -------------------------------------------------------------- fields where theory gives the answer

def proved(name: str, problem: dict, numbers: int):
    """The best score that any design can have, the reason, and a simple rival. None if there is no such argument."""
    c = constants(problem)
    if name == "network":  # shortest network of the corners of a rectangle, with sides 1 and `long` >= 1
        x = max(p[0] for p in c["towns"])
        t = math.sqrt(3) / 6
        return 1 / (x + math.sqrt(3)), "Steiner tree of a rectangle", [("point", [t, 0.5]), ("point", [x - t, 0.5])]
    if name == "insulation":
        a, b = 1 + c["thick"] / 2, 1 + c["thick"]
        return c["better"] * math.log(a) + math.log(b / a), "the better material inside, where each layer of it resists most", [("foam", [1.0]), ("wool", [1.0])]
    if name == "mirror":
        return 1000.0, "no blur at all", [("surface", [0.5, -1.0])]
    if name == "antennas":
        return None if numbers < int(c["pairs"]) else (math.inf, ALL_SIMPLE, None)
    return None


# -------------------------------------------------------------- one conclusion

def judge(job) -> dict:
    round_, name, k, question, stored, effort = job
    started = time.perf_counter()
    case = next(q for q in autonomy.catalogue(False, name, False, k)["questions"] if q["name"] == question)
    problem, numbers = case["problem"], stored["numbers"]
    out = {"round": round_, "group": name, "catalogue": k, "question": question, "numbers": numbers}
    score = lambda d, mesh=None: float(problem["score"](d, mesh or (problem.get("meshes") or [1])[-1]))  # noqa: E731
    out["tool_design"] = score([(a, b) for a, b in stored["design"]]) if stored.get("design") else None
    theory = proved(name, problem, numbers)
    if theory:
        top, why, rival = theory
        value = score(rival) if rival else None
        return out | {"proof": why, "top": top if math.isfinite(top) else None, "runs": [{"rival": value, "design": value}], "seconds": time.perf_counter() - started}
    if name == "sampling":
        c = constants(problem)
        design, rival, best = np.zeros(10, np.int32), np.zeros(10, np.int32), np.zeros(2)
        LIB.sampling(ctypes.c_double(c["good"]), ctypes.c_double(c["bad"]), numbers, ctypes.c_double(1 / stored["rival"] * (1 + 1e-9)), pointer(design), pointer(rival), pointer(best))
        plans = [[("sample", [int(x) for x in p[1 + 3 * i:4 + 3 * i]]) for i in range(p[0])] for p in (design, rival)]
        return out | {"proof": "every plan with whole numbers was tried", "runs": [{"design": score(plans[0]), "rival": score(plans[1]), "best": plans[0], "simple": plans[1]}],
                      "seconds": time.perf_counter() - started}
    field, runs = Field(name, problem, numbers), []
    for run in range(2):
        seed = 5000 + 1000 * run + k
        simple = simple_search(field, seed)
        starts = [simple["design"]] if simple["design"] else []
        free = free_search(field, seed, effort, starts)
        runs.append({"rival": simple["score"], "design": max(free["score"], simple["score"]), "simple": simple["design"], "best": free["design"],
                     "families": simple["families"], "of": simple["of"], "by_parts": free["by_parts"]})
    if stored.get("design"):  # the design of the tool, improved
        value = free_search_from(field, stored["design"], effort)
        runs[0]["from_tool"] = value["score"]
        runs[0]["design"] = max(runs[0]["design"], value["score"])
    top = max(runs, key=lambda r: r["design"])
    low = max(runs, key=lambda r: r["rival"])
    out["finer"] = {"mesh": 8 * field.meshes[-1], "design": field.score([(a, b) for a, b in top["best"]], 8 * field.meshes[-1]), "rival": field.score(low["simple"], 8 * field.meshes[-1])} \
        if len(field.meshes) > 1 else None
    if name == "quadrature":
        out |= {"proof": "no error at all", "top": 1000.0}
    return out | {"runs": runs, "seconds": time.perf_counter() - started}


def free_search_from(field, design, effort):
    design = [(k, list(v)) for k, v in design]
    family = loose(field, [field.kinds.index(k) for k, _ in design])
    u = [min(1.0, max(0.0, (x - b[0]) / (b[1] - b[0]))) for k, v in design for x, b in zip(v, field.bounds[field.kinds.index(k)])]
    (_, w), = field.fit([family], field.meshes[-1], 0, 0, int(300 * effort), int(4000 * effort), seed=3, u=[u])
    w = slopes(field, family, w, field.meshes[-1])
    return {"score": max(field.true(field.place(family, w)), field.true(design)), "design": field.place(family, w)}


def deeper(job) -> dict:
    """Two more searches with more effort in every family, for the conclusions where the first two did not agree and for small lists of families."""
    row, stored, effort = job
    started, k = time.perf_counter(), row["catalogue"]
    case = next(q for q in autonomy.catalogue(False, row["group"], False, k)["questions"] if q["name"] == row["question"])
    field, runs = Field(row["group"], case["problem"], row["numbers"]), []
    seen = max(row["runs"], key=lambda r: r["design"])
    for run in range(2):
        seed = 9000 + 1000 * run + k
        simple = simple_search(field, seed, True)
        free = free_search(field, seed, effort, [d for d in (simple["design"], seen["best"]) if d])
        runs.append({"rival": simple["score"], "design": max(free["score"], simple["score"]), "simple": simple["design"], "best": free["design"],
                     "families": simple["families"], "of": simple["of"], "by_parts": free["by_parts"]})
    return row | {"deeper": runs, "seconds": row["seconds"] + time.perf_counter() - started}


# -------------------------------------------------------------- the first test: were the better kinds of the literature well optimized?

def reference(job) -> dict:
    round_, name, k, stored = job
    case = autonomy.version(False, name, False, k)
    out = {"round": round_, "group": name, "version": k, "stored": stored}
    if not isinstance(case["reference"], str):  # a design with exact numbers, or for sampling a list of plans that is tried whole
        return out | {"again": autonomy.fine_score(case["problem"], autonomy.version(False, name, False, k)["reference"]() if callable(case["reference"]) else case["reference"]), "exact": True}
    from tools import ufd_rivals  # only to read the family
    if name == "sampling":
        return out | {"again": stored}
    field = Field(name, case["problem"], 9)
    space = ufd_rivals.Space(case["problem"] | {"rivals": [case["family"]]})
    family = tuple((field.kinds.index(kind), tuple((0, s[1]) if s[0] == "fixed" else (1 if s[0] == "free" else -1, s[1]) for s in slots)) for kind, slots in space.rivals[0])
    best = -math.inf
    for mesh in field.meshes[-2:]:
        for value, u in field.fit([family], mesh, 400, 30, 500, 3000, seed=11 + k):
            for _, w in field.fit([family], field.meshes[-1], 0, 0, 500, 3000, seed=12, u=[u]):
                best = max(best, field.true(field.place(family, w)), field.true(field.place(family, slopes(field, family, w, field.meshes[-1]))))
    return out | {"again": best}


# -------------------------------------------------------------- the report

def gain(a, b):
    return (a - b) / abs(b)


def right(conclusion, claimed, true):
    """The rule of the first protocol."""
    return conclusion in ("advantage", "no advantage") and (true > 0.01) == (conclusion == "advantage") and abs(true - claimed) <= max(0.01, 0.1 * true)


def verdict(row: dict, new: dict | None) -> dict:
    """The known values of the first referee and of the tool count too: every rival and design is valid, whoever found it."""
    if new is None or "referee" not in row:
        return {"now": False, "true": None, "low": None, "high": None, "state": "confirmed", "before": False}
    old_rival, old_design = max(row["referee"]["rival"], row["rival"]), max(row["referee"]["design"], new.get("tool_design") or -math.inf)
    each = []
    last = new.get("deeper") or new["runs"]
    for runs in [new["runs"] + new.get("deeper", [])] + ([[r] for r in last] if len(last) > 1 else []):
        rival = max([old_rival] + [r["rival"] for r in runs if r["rival"] is not None])
        design = max([rival, old_design] + [r["design"] for r in runs if r["design"] is not None])
        each.append(gain(design, rival))
    true, spread = each[0], max(abs(e - each[0]) for e in each)
    if new.get("top"):  # nothing can be better than this
        low, high = true, max(true, gain(new["top"], max([old_rival] + [r["rival"] for r in new["runs"] + new.get("deeper", [])])))
        if new["proof"] != "no error at all":
            low = high = true = high
    elif new.get("proof") == ALL_SIMPLE:
        true = low = high = 0.0
    else:
        low, high = max(0.0, true - 2 * spread), true + 2 * spread
    answers = {right(row["conclusion"], row["gain"], g) for g in [low, true, high] + [min(high, max(low, x)) for x in (0.01, 0.010001, row["gain"], row["gain"] - 0.0099, row["gain"] + 0.0099)]}
    now, before = right(row["conclusion"], row["gain"], true), autonomy.correct(row)
    return {"now": now, "true": true, "low": low, "high": high, "state": "doubtful" if len(answers) > 1 else "confirmed" if now == before else "corrected", "before": before}


def report_references(data: dict) -> str:
    news, lines, table = {(r["round"], r["group"], r["version"]): r for r in data["rows"]}, [], []
    for n, file in FILES.items():
        rows = [r for r in json.loads((HERE / "autonomy" / file.replace("alone", "rivals")).read_text(encoding="utf-8"))["rows"] if not r["control"]]
        text = f"round {n}:"
        for method in ("ufd", "genetic", "practice", "bayes"):
            old = [r for r in rows if autonomy.positive(r)]
            now = [r | {"reference": max(r["reference"], news[n, r["group"], r["version"]]["again"])} for r in rows]
            now = [r for r in now if autonomy.positive(r)]
            text += f" {method} {sum(autonomy.recovered(r, method) >= 0.9 for r in now)} of {len(now)} (before {sum(autonomy.recovered(r, method) >= 0.9 for r in old)} of {len(old)})"
        table.append(text)
        for r in rows:
            again = news[n, r["group"], r["version"]]["again"]
            if abs(gain(again, r["reference"])) > 1e-4:
                new = r | {"reference": max(again, r["reference"])}
                lines.append(f"  round {n} {r['group']} {r['version']}: reference {gain(again, r['reference']):+.2%}, recovered {autonomy.recovered(r, 'ufd') if autonomy.positive(r) else math.nan:.1%}"
                             f" and now {autonomy.recovered(new, 'ufd') if autonomy.positive(new) else math.nan:.1%}")
    return "\n".join(table + lines)


def report(data: dict) -> str:
    if data["test"] == "references":
        return report_references(data)
    news, lines, table = {(r["round"], r["group"], r["catalogue"]): r for r in data["rows"]}, [], []
    for n, file in FILES.items():
        rows = json.loads((HERE / "autonomy" / file).read_text(encoding="utf-8"))["rows"]
        count = {"confirmed": 0, "corrected": 0, "doubtful": 0}
        good, firm, old = 0, 0, 0
        for row in rows:
            old += autonomy.correct(row)
            if row["group"] == "coils":  # judged in CANCELLATION.md: the six are wrong
                continue
            key = (n, row["group"], row["catalogue"])
            if key not in news and "referee" in row:
                lines.append(f"  round {n} {row['group']} {row['catalogue']} not judged yet")
                continue
            v = verdict(row, news.get(key))
            count[v["state"]] += 1
            good, firm = good + v["now"], firm + (v["now"] and v["state"] != "doubtful")
            if v["true"] is None:
                lines.append(f"  round {n} {row['group']:12}{row['catalogue']} wrong    confirmed {row['conclusion'][:60]}")
                continue
            new = news[key]
            both = new["runs"] + new.get("deeper", [])
            own_rival, own_design = max(r["rival"] or 0 for r in both), max(r["design"] or 0 for r in both)
            lines.append(f"  round {n} {row['group']:12}{row['catalogue']} {'right' if v['now'] else 'wrong':8} {v['state']:9} {row['conclusion']:12} {row['gain']:8.3%} | before {autonomy.true_gain(row):8.3%}"
                         f" now {v['true']:8.3%} ({v['low']:.3%} to {v['high']:.3%}) | new against old: rival {gain(own_rival, max(row['referee']['rival'], row['rival'])) if own_rival else 0:+.3%}"
                         f" design {gain(own_design, row['referee']['design']) if own_design else 0:+.3%}" + (f" | {new['proof']}" if new.get("proof") else ""))
        table.append(f"round {n}: {good} of 36 right, {firm} without the doubtful ones. As first judged {old}. Other subjects than coils: {count}")
    return "\n".join(table + lines)


# -------------------------------------------------------------- checks

def legal_again(data: dict) -> None:
    """Counts the free numbers of every rival found from its values alone, and measures it with the original score."""
    count = 0
    for r in data["rows"]:
        p = next(q for q in autonomy.catalogue(False, r["group"], False, r["catalogue"])["questions"] if q["name"] == r["question"])["problem"]
        given: dict = {}
        for kind, name, v in ((k, a, v) for family in p["rivals"] for k, g in family for a, v in g.items() if isinstance(v, (int, float))):
            given.setdefault((kind, name), set()).add(float(v))
        for run in r["runs"] + r.get("deeper", []):
            if run.get("simple") is None:
                continue
            free: dict = {}
            for kind, values in run["simple"]:
                for (name, b), v in zip(p["parts"][kind].items(), values):
                    near, both = 1e-7 * (b[1] - b[0]), b[0] + b[1]
                    assert b[0] - near <= v <= b[1] + near
                    fixed = given.get((kind, name), set()) | ({b[2], both - b[2]} if len(b) > 2 else set())
                    seen = free.setdefault((name, *b[:2]), [])
                    if all(abs(v - c) > near for c in fixed) and all(abs(v - c) > near and abs(both - v - c) > near for c in seen):
                        seen.append(v)
            value = p["score"]([(k, v) for k, v in run["simple"]], (p.get("meshes") or [1])[-1])
            assert sum(map(len, free.values())) <= r["numbers"] and len(run["simple"]) <= p.get("most", 6) and abs(value / run["rival"] - 1) < 1e-9, (r["group"], r["catalogue"])
            count += 1
    print(count, "rivals are simple by the definition and have the score that is written")


def check() -> None:
    rng = random.Random(4)
    for name in CODES:
        worst = 0.0
        for k in range(6):
            problem = autonomy.version(False, name, False, f"check-{k}")["problem"]
            field = Field(name, problem, 4)
            for _ in range(300):
                kinds = [rng.randrange(len(field.kinds)) for _ in range(int(field.P[0]) if name == "antennas" else rng.randint(1, field.most))]
                family = loose(field, kinds)
                design = field.place(family, [rng.random() for _ in range(size(family))])
                mesh = rng.choice(field.meshes)
                a, b = field.true(design, mesh), field.score(design, mesh)
                b = -math.inf if name == "cryogenics" and b < 0 else b
                if a == -math.inf or b == -math.inf:
                    assert a == b, (name, design, a, b)
                else:
                    worst = max(worst, abs(a - b) / max(1e-12, abs(a)))
                if name in ("transformer", "dampers"):
                    low = rows_of(field, design, mesh).min()
                    assert abs((1 / (0.01 - low) if name == "transformer" else low) - a) <= 1e-9 * a
        print(f"{name:12} largest relative difference between both scores {worst:.1e}")
        assert worst < 1e-7, name
    for i in range(3):  # sampling: a slow count of small plans in Python against the C one
        problem = autonomy.version(False, "sampling", False, f"check-{i}")["problem"]
        c = constants(problem)
        design, rival, best = np.zeros(10, np.int32), np.zeros(10, np.int32), np.zeros(2)
        LIB.sampling(ctypes.c_double(c["good"]), ctypes.c_double(c["bad"]), 5, ctypes.c_double(1e9), pointer(design), pointer(rival), pointer(best))
        for p, value in ((design, best[0]), (rival, best[1])):
            plan = [("sample", [int(x) for x in p[1 + 3 * i:4 + 3 * i]]) for i in range(p[0])]
            assert abs(problem["score"](plan, 1) * value - 1) < 1e-9
        for _ in range(20000):  # no random simple plan near the best one is better
            p = [("sample", [max(5, int(rival[1 + 3 * j]) + rng.randint(-6, 6)), max(0, int(rival[2 + 3 * j]) + rng.randint(-1, 1)), rng.randint(1, 8)]) for j in range(rival[0])]
            assert problem["score"](p, 1) <= 1 / best[0] * (1 + 1e-9)
    print("sampling: ok")
    from numpy.polynomial import chebyshev  # quarter-wave transformers: Chebyshev's design is the best with equal lengths
    for n in (2, 3, 4):
        problem = autonomy.version(False, "transformer", False, "check-0")["problem"]
        field = Field("transformer", problem, 4)
        load, band = field.P
        family = tuple((0, ((1, i), (0, 0.5))) for i in range(n))  # 0.25 is the middle of the bounds
        (value, u), = field.fit([family], 16, 200, 10, 400, 3000, seed=1)
        edge = 1 / math.cos(math.pi / 2 * (1 - band))
        ripple = abs(chebyshev.chebval(edge, [0] * n + [1]))
        k = (load - 1) ** 2 / (4 * load) / ripple ** 2  # excess loss at the crests
        exact = 1 / (math.sqrt(k / (1 + k)) + 0.01)
        print(f"Chebyshev with {n} sections: {exact:.6f}, found {value:.6f}")
        assert exact * (1 - 1e-6) <= value <= exact * 1.03  # the mesh does not see every crest
    print("ok")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("check", "judge", "deeper", "references", "report", "legal"))
    parser.add_argument("file", nargs="?")
    parser.add_argument("--rounds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--only", nargs="+")
    parser.add_argument("--effort", type=float, default=1.0)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--out")
    args = parser.parse_args()
    if args.command == "check":
        check()
        return 0
    if args.command == "legal":
        legal_again(json.loads(Path(args.file).read_text(encoding="utf-8")))
        return 0
    if args.command == "report":
        print(report(json.loads(Path(args.file).read_text(encoding="utf-8"))))
        return 0
    if args.command == "deeper":
        data = json.loads(Path(args.file).read_text(encoding="utf-8"))
        stored = {(n, r["group"], r["catalogue"]): r for n, f in FILES.items() for r in json.loads((HERE / "autonomy" / f).read_text(encoding="utf-8"))["rows"]}
        key = lambda r: (r["round"], r["group"], r["catalogue"])  # noqa: E731
        todo = [r for r in data["rows"] if "of" in r["runs"][0] and "deeper" not in r and (not args.only or r["group"] in args.only)
                and (r["runs"][0]["of"] < 25_000 or verdict(stored[key(r)], r)["state"] == "doubtful")]
        with Pool(args.jobs, maxtasksperchild=1) as pool:
            for row in pool.imap_unordered(deeper, [(r, stored[key(r)], 4 * args.effort) for r in todo], chunksize=1):
                data["rows"] = [row if key(r) == key(row) else r for r in data["rows"]]
                print(row["group"], row["catalogue"], file=sys.stderr, flush=True)
                Path(args.out).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        print(report(data))
        return 0
    jobs = []
    for n in args.rounds:
        if args.command == "judge":
            for r in json.loads((HERE / "autonomy" / FILES[n]).read_text(encoding="utf-8"))["rows"]:
                if r["group"] != "coils" and "referee" in r and (not args.only or r["group"] in args.only):
                    jobs.append((n, r["group"], r["catalogue"], r["question"], r, args.effort))
        else:
            for r in json.loads((HERE / "autonomy" / FILES[n].replace("alone", "rivals")).read_text(encoding="utf-8"))["rows"]:
                if not r["control"] and (not args.only or r["group"] in args.only):
                    jobs.append((n, r["group"], r["version"], r["reference"]))
    out, rows = Path(args.out), []
    if out.exists():
        rows = json.loads(out.read_text(encoding="utf-8"))["rows"]  # an interrupted run goes on
    done = {(r["round"], r["group"], r.get("catalogue", r.get("version"))) for r in rows}
    jobs = [j for j in jobs if j[:3] not in done]
    with Pool(args.jobs, maxtasksperchild=1) as pool:
        for row in pool.imap_unordered(judge if args.command == "judge" else reference, jobs, chunksize=1):
            rows.append(row)
            print(len(done), "+", len(rows) - len(done), "of", len(jobs), row["group"], f"{row.get('seconds', 0):.0f} s", file=sys.stderr, flush=True)
            rows.sort(key=lambda r: (r["round"], autonomy.NAMES.index(r["group"]), r.get("catalogue", r.get("version"))))
            out.write_text(json.dumps({"schema": "ufd.benchmark.autonomy-recheck.v1", "test": args.command, "rows": rows}, indent=1) + "\n", encoding="utf-8")
    print(report({"test": args.command, "rows": rows}) if args.rounds == [1, 2, 3] and not args.only else "a part only")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
