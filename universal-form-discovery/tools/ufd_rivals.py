#!/usr/bin/env python3
"""Find the kinds of rival that nobody proposed.

  ufd_rivals.py PROBLEM.py [--out REPORT] [--budget 200000] [--seed 0]

Every rival hides assumptions: how many parts it has, of which kind, which numbers were left at their usual value and which
are equal or mirrored. This tool drops them one at a time, optimizes each new family and keeps the best for each count of
free numbers. If there is a design, it also simplifies that design until it is as simple as a rival.

PROBLEM.py is your own Python file, and it is run. It defines `problem`, a dictionary. Higher scores are better.

  name             text
  parts            {kind: {number: [low, high] or [low, high, usual]}}: what a design can be made of
  score(d, mesh)   d is a list of (kind, [numbers]) with any count of parts. ValueError means that it is not allowed
  rivals           the families already considered, as lists of [kind, {number: value}]. A number that is not named is free.
                   "=1" ties it to the same number of part 1, and "~1" to its mirror image in the bounds
  numbers          free numbers that a simple rival may have. By default, two more than the largest rival
  most             parts that a design may have, 6 by default
  ordered          true if the order of the parts matters, as in layers or stages
  meshes           levels of detail, [1] by default. The search uses the first, and the last one confirms
  design           optional: the design whose rivals are wanted, as a list of (kind, [numbers])
  margin           smallest relative improvement that counts, 0.01 by default
  terms(d, mesh)   optional, for a score with rules that conflict. It returns two lists: values whose minimum is the score, and values that
                   must not be negative. Each list keeps its length and order for the same parts. The score must still be given, with a
                   steep penalty for each broken rule. Without this, a search stops where several rules are just met. Needs SciPy.
                   Versions 1.16 to 1.18 can close Python in rare cases: there each trip runs in a copy of the process where the system allows it
  errors(d, mesh)  optional, instead of terms, for a score that rises when many errors shrink, such as a uniform field, a flat filter or a
                   precise sum. It returns them with their signs, always as many and in the same order. The score still decides

Changes tried on a family
  add     a part of any kind, everywhere if the order matters
  copy    a part, equal, with one number mirrored or with one number free
  repeat  a group of parts that share numbers, as a mirrored pair, so that the copy keeps its own ties
  free    a number that was fixed, equal or mirrored
  drop    a part
  swap    a part for another kind
  tie     two numbers, or fix one at its usual value. Parts of two kinds can share a number with the same name and bounds
  reuse   give a number the value that another part already has
Random combinations of two or three changes and families drawn at random are tried too.

`closed` in the report means that every single change of the best families was tried. `conclusive` is false when nothing was found and
not even the changes of the best family of each size were completed: a larger budget is needed. None of this means that no better
family exists: some need two changes at once, and a search can miss an optimum. A kind of part that is not declared is never seen.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import pickle
import random
import runpy
import sys
import warnings
from pathlib import Path
from typing import Any, Callable, Iterator

try:
    from . import ufd_cancel, ufd_hybrid as hybrid
except ImportError:
    import ufd_cancel
    import ufd_hybrid as hybrid

SCHEMA = "ufd.rivals.v1"
FIELDS = {"name", "parts", "score", "rivals", "numbers", "most", "ordered", "meshes", "design", "margin", "terms", "errors"}
WIDTH = 3  # families of each size whose changes are tried
SCREEN, FIT = 20, 150  # evaluations per free number to compare families, and to settle the promising ones
SMALL = 8, 40  # the same with a small budget, so that slow programs also see several families
REUSE = True
SAME = 1e-4  # families with scores closer than this are not explored twice
SCATTER = 0.1  # part of the budget for families drawn at random
NEAR = 16  # changes that are settled at each step when a design with rules as constraints is simplified
FRESH = 0.7  # trips from random points when the errors are known: they have many separate minima
PRICE = 3.0  # of breaking a rule by one, in units of the score, while coming back from it
TRIP = 60  # evaluations for each free number when a new family is settled
OPEN = 0.7  # in the search of symmetric families, share of the trips that start from anywhere
FINAL = 5  # the best 2 ** FINAL symmetric families get more than one trip
CHAINS = 0.5  # part of that effort for whole chains of ties drawn at random
BEAM = 5  # families kept at each of those steps
LEAPS = 40  # random combinations of changes tried after each family

# A layout is a tuple of (kind, slots). A slot is ("free", id), ("mirror", id) or ("fixed", unit value).
Layout = tuple


def size(layout: Layout) -> int:
    return len({s[1] for _, slots in layout for s in slots if s[0] != "fixed"})


def canonical(layout: Layout, ordered: bool) -> Layout:
    """Rename the free numbers in order of appearance, so that equal families look equal."""
    if not ordered:
        uses: dict = {}
        for kind, slots in layout:
            for i, s in enumerate(slots):
                if s[0] != "fixed":
                    uses.setdefault(s[1], []).append((kind, i, s[0]))
        layout = tuple(sorted(layout, key=lambda p: (p[0], [(s[0], sorted(uses[s[1]])) if s[0] != "fixed" else s for s in p[1]].__repr__())))
    names: dict = {}
    flip: dict = {}
    out = []
    for kind, slots in layout:
        row = []
        for s in slots:
            if s[0] == "fixed":
                row.append(s)
                continue
            if s[1] not in names:
                names[s[1]], flip[s[1]] = len(names), s[0] == "mirror"
            row.append(("mirror" if (s[0] == "mirror") != flip[s[1]] else "free", names[s[1]]))
        out.append((kind, tuple(row)))
    return tuple(out)


class Crash(RuntimeError):
    """A compiled library closed the process that was running it."""


def guarded(version: str) -> bool:
    """Whether this SciPy can close Python inside SLSQP. The first C version, 1.16, reads outside its memory when the set of active rules becomes empty."""
    try:
        return (1, 16) <= tuple(int(v) for v in version.split(".")[:2]) < (1, 19) and hasattr(os, "fork")
    except ValueError:
        return hasattr(os, "fork")


def apart(work: Callable[[], Any]) -> Any:
    """Run in a copy of this process, so that a crash of a compiled library loses only this piece of work. What it raises is raised here."""
    sys.stdout.flush()
    sys.stderr.flush()
    read, write = os.pipe()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        child = os.fork()
    if child == 0:
        try:
            os.close(read)
            try:
                data = pickle.dumps((work(), None))
            except BaseException as error:  # noqa: BLE001  it is raised again in the first process
                try:
                    data = pickle.dumps((None, error))
                    pickle.loads(data)
                except Exception:  # noqa: BLE001
                    data = pickle.dumps((None, RuntimeError(f"{type(error).__name__}: {error}")))
            with os.fdopen(write, "wb") as pipe:
                pipe.write(data)
        finally:
            os._exit(0)
    os.close(write)
    with os.fdopen(read, "rb") as pipe:
        data = pipe.read()
    os.waitpid(child, 0)
    if not data:
        raise Crash("a compiled library closed the process")
    result, error = pickle.loads(data)
    if error is not None:
        raise error
    return result


class TermsError(ValueError):
    """The terms and the score of a problem do not agree. It is an error of the problem, not of a design."""


class Space:
    """The declared parts, the score and a memory of every family that was tried."""

    def __init__(self, raw: Any, seed: int = 0):
        if not isinstance(raw, dict) or set(raw) - FIELDS:
            raise ValueError("the problem accepts " + ", ".join(sorted(FIELDS)))
        missing = {"name", "parts", "score", "rivals"} - set(raw)
        if missing or not raw["parts"] or not raw["rivals"]:
            raise ValueError("the problem needs " + ", ".join(sorted(missing or {"parts", "rivals"})))
        self.name, self.function = raw["name"], raw["score"]
        self.names = {k: list(v) for k, v in raw["parts"].items()}
        self.bounds = {k: [(float(b[0]), float(b[1])) for b in v.values()] for k, v in raw["parts"].items()}
        self.usual = {k: [self._unit(b, b[2]) if len(b) > 2 else None for b in v.values()] for k, v in raw["parts"].items()}
        if any(not a < b for rows in self.bounds.values() for a, b in rows):
            raise ValueError("every number needs [low, high] with low < high")
        self.ordered, self.meshes = bool(raw.get("ordered")), list(raw.get("meshes") or [1])
        self.margin, self.most = float(raw.get("margin", 0.01)), int(raw.get("most", 6))
        self.rivals = [self.read(r) for r in raw["rivals"]]
        self.numbers = int(raw.get("numbers") or max(map(size, self.rivals)) + 2)
        self.design = [(k, [float(x) for x in v]) for k, v in raw["design"]] if raw.get("design") else None
        self.rng, self.seed, self.used, self.effort = random.Random(seed), seed, 0, 1000  # effort: evaluations to settle on the finest mesh
        self.screen, self.settling = SCREEN, FIT
        self.known: dict[Layout, dict] = {}
        self.errors = raw.get("errors")
        if self.errors and raw.get("terms"):
            raise ValueError("a problem has terms or errors, not both")
        self.terms = raw.get("terms") or self.errors  # both are searched with many short trips. Only `ridge` tells them apart
        self.guard, self.crashes = False, 0
        # Numbers of two kinds can be equal if they have the same name and the same bounds, as in magnets that point up and down
        self.twins = {(a, b): [next((k for k, other in enumerate(self.names[b]) if other == name and self.bounds[a][j] == self.bounds[b][k]), None)
                               for j, name in enumerate(self.names[a])] for a in self.names for b in self.names}
        if self.terms and not self.errors:
            try:
                import scipy
                from scipy.optimize import minimize
            except ImportError:
                raise ValueError("terms need SciPy: pip install scipy") from None
            self._minimize = minimize
            self.guard = guarded(scipy.__version__)

    @staticmethod
    def _unit(b, value: float) -> float:
        u = (value - b[0]) / (b[1] - b[0])
        if not -1e-12 <= u <= 1 + 1e-12:
            raise ValueError(f"{value} is outside {b[0]} to {b[1]}")
        return min(1.0, max(0.0, u))

    def read(self, family: list) -> Layout:
        rows, count = [], 0
        for kind, given in family:
            if kind not in self.names or set(given) - set(self.names[kind]):
                raise ValueError(f"unknown kind or number in {[kind, given]}")
            slots = []
            for i, name in enumerate(self.names[kind]):
                value = given.get(name)
                if value is None:
                    slots.append(("free", count))
                    count += 1
                elif isinstance(value, str):
                    other, theirs = rows[int(value[1:]) - 1] if value[:1] in ("=", "~") and value[1:].isdigit() and 1 <= int(value[1:]) <= len(rows) else (None, ())
                    if other is None or name not in self.names[other]:
                        raise ValueError(f"{value!r} must be = or ~ and the place of an earlier part with the same number")
                    slot = theirs[self.names[other].index(name)]
                    slots.append(reflect(slot) if value[0] == "~" else slot)
                else:
                    slots.append(("fixed", self._unit(self.bounds[kind][i], value)))
            rows.append((kind, tuple(slots)))
        return canonical(tuple(rows), self.ordered)

    def place(self, layout: Layout, u: list[float]) -> list:
        out = []
        for kind, slots in layout:
            values = []
            for s, (a, b) in zip(slots, self.bounds[kind]):
                v = s[1] if s[0] == "fixed" else u[s[1]] if s[0] == "free" else 1 - u[s[1]]
                values.append(a + (b - a) * v)
            out.append((kind, values))
        return out

    def score(self, design: list, mesh: Any = None) -> float:
        self.used += 1
        try:
            value = float(self.function(design, self.meshes[0] if mesh is None else mesh))
        except (ArithmeticError, ValueError):
            return -math.inf
        return value if math.isfinite(value) else -math.inf

    # ---------------------------------------------------------- rules as constraints

    def ridge(self, layout: Layout, u: list[float], budget: int, mesh: Any = None, rescue: bool = True) -> tuple[float, list[float]]:
        """Improve a point along the edge of the rules. The score is one more variable, and every rule a constraint."""
        n, mesh, end = len(u), self.meshes[0] if mesh is None else mesh, self.used + budget
        best = (self.score(self.place(layout, u), mesh), list(u))
        if self.errors:
            return self._cancel(layout, u, budget - 1, mesh, best)
        first = self._terms(layout, u, mesh)
        if first is None and best[0] > -math.inf:
            raise TermsError("terms fail for a design that the score accepts")
        if first is None or budget < 2 * n + 2:
            return best
        if min(first[1], default=0.0) >= 0 and abs(min(first[0]) - best[0]) > 1e-6 * max(1.0, abs(best[0])):
            raise TermsError(f"terms give {min(first[0]):.9g} for an allowed design, and the score gives {best[0]:.9g}")
        unit = max(1e-12, abs(min(first[0])), *(abs(v) for v in first[0]))
        if rescue and min(first[1], default=0.0) < -1e-6:  # SLSQP is seldom able to come back from a broken rule
            u = self.rescue(layout, u, first, unit, budget // 2, mesh)
            value = self.score(self.place(layout, u), mesh)
            best, first = max(best, (value, u), key=lambda b: b[0]), self._terms(layout, u, mesh)
            if first is None or end - self.used < 2 * n + 2:
                return best
        bad = [-1.0] * (len(first[0]) + len(first[1]))

        def limits(x):
            x = [min(1.0, max(0.0, float(v))) if v == v else 0.5 for v in x[:n]] + [float(x[n])]
            found = self._terms(layout, x[:n], mesh)
            if found is None or len(found[0]) + len(found[1]) != len(bad):
                return bad
            return [v / unit - x[n] for v in found[0]] + list(found[1])

        slope = [0.0] * n + [-1.0]
        last = list(u)

        def watch(x):
            last[:] = [min(1.0, max(0.0, float(v))) if v == v else 0.5 for v in x[:n]]
            if self.used >= end:
                raise StopIteration
        def travel():
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    out = self._minimize(lambda x: -x[n], list(u) + [min(first[0]) / unit], jac=lambda x: slope, method="SLSQP", bounds=[(0, 1)] * n + [(None, None)],
                                         constraints={"type": "ineq", "fun": limits}, callback=watch, options={"maxiter": max(1, (end - self.used) // (n + 2)), "ftol": 1e-9})
                return [min(1.0, max(0.0, float(v))) if v == v else 0.5 for v in out.x[:n]], self.used
            except StopIteration:
                return list(last), self.used
        if self.guard:
            try:
                final, self.used = apart(travel)
            except Crash:  # the evaluations spent are not known, so the whole budget is charged
                self.crashes, self.used = self.crashes + 1, end
                return best
        else:
            final, _ = travel()
        value = self.score(self.place(layout, final), mesh)
        return (value, final) if value > best[0] else best

    def _cancel(self, layout, u, budget, mesh, best):
        """Improve a point by making its errors small. The score chooses among the points of the trip."""
        end = self.used + budget

        def errors(x):
            self.used += 1
            try:
                return [float(v) for v in self.errors(self.place(layout, x), mesh)]
            except (ArithmeticError, ValueError):
                return None

        def see(x):
            nonlocal best
            value = self.score(self.place(layout, x), mesh)
            if value > best[0]:
                best = value, list(x)
        # looking at the score costs one evaluation for each step, which needs at least n + 1
        ufd_cancel.cancel(errors, list(u), (end - self.used) * (len(u) + 1) // (len(u) + 2), see)
        return best
    def rescue(self, layout: Layout, u: list[float], first: tuple, unit: float, budget: int, mesh: Any) -> list[float]:
        """Come back from broken rules while the score suffers least: linear programs inside a box that grows when they predict well. Breaking
        a rule has a price, so that there is always a step even if the rules cannot all be met at once."""
        import numpy as np
        from scipy.optimize import linprog

        def rows(found):
            return np.array(found[0]) / unit, np.array(found[1], dtype=float)

        def merit(found):
            return found[0].min() - PRICE * max(0.0, -found[1].min())
        n, end, box = len(u), self.used + budget, 0.05
        x, here, slopes = np.array(u, dtype=float), rows(first), None
        while self.used + (n if slopes is None else 0) < end and box > 1e-6:
            if slopes is None:
                slopes = np.zeros((len(here[0]), n)), np.zeros((len(here[1]), n))
                for i in range(n):
                    y, step = x.copy(), 1e-6 if x[i] < 0.5 else -1e-6
                    y[i] += step
                    found = self._terms(layout, [float(v) for v in y], mesh)
                    if found is not None:
                        for k, side in enumerate(rows(found)):
                            slopes[k][:, i] = (side - here[k]) / step
            table = np.block([[-slopes[0], np.ones((len(here[0]), 1)), np.zeros((len(here[0]), 1))], [-slopes[1], np.zeros((len(here[1]), 1)), -np.ones((len(here[1]), 1))]])
            plan = linprog([0.0] * n + [-1.0, PRICE], A_ub=table, b_ub=np.concatenate(here), bounds=[(max(-box, -v), min(box, 1 - v)) for v in x] + [(None, None), (0, None)], method="highs")
            if plan.x is None:
                break
            hope = plan.x[n] - PRICE * plan.x[n + 1] - merit(here)
            if not hope > 1e-9:
                break
            new = np.clip(x + plan.x[:n], 0.0, 1.0)
            found = self._terms(layout, [float(v) for v in new], mesh)
            gained = merit(rows(found)) - merit(here) if found is not None else -math.inf
            if gained > 0.1 * hope:
                box = min(0.5, 2 * box) if gained > 0.7 * hope else box
                x, here, slopes = new, rows(found), None
            else:
                box = min(box, float(np.abs(plan.x[:n]).max())) / 4
        return [float(v) for v in x]

    def _terms(self, layout, u, mesh):
        self.used += 1
        try:
            values, rules = self.terms(self.place(layout, u), mesh)
        except (ArithmeticError, ValueError):
            return None
        rows = [float(v) for v in values], [float(v) for v in rules]
        return rows if rows[0] and all(math.isfinite(v) for row in rows for v in row) else None

    def shake(self, u: list[float]) -> list[float]:
        """A push to some numbers of a point, small or large."""
        width, part = self.rng.choice((0.005, 0.02, 0.06, 0.15)), self.rng.choice((0.3, 1.0))
        return [min(1.0, max(0.0, v + self.rng.gauss(0, width))) if self.rng.random() < part else v for v in u]

    def patrol(self, layout: Layout, u: list[float] | None, budget: int, fresh: float = 0.4) -> tuple[float, list[float] | None]:
        """Many short trips along the edge of the rules, from pushes to the best point and from random points."""
        n, end, best = size(layout), self.used + budget, (-math.inf, u)
        fresh = max(fresh, FRESH) if self.errors else fresh
        if u is not None:
            best = self.ridge(layout, u, min(budget, 60 * (n + 2)))
        while end - self.used > 5 * (n + 2):
            new = best[1] is None or best[0] == -math.inf or self.rng.random() < fresh
            if new:  # the best of some random points
                trials = [[self.rng.random() for _ in range(n)] for _ in range(1 if self.errors else 8)]  # a good score says little about the errors
                start = max(trials, key=lambda v: self.score(self.place(layout, v)))
            else:
                start = self.shake(best[1])
            found = self.ridge(layout, start, min(end - self.used, (30 if self.errors else 60) * (n + 2)), rescue=False)  # many cheap trips do better here
            if found[0] > best[0]:
                best = found
        return best

    # ---------------------------------------------------------- optimizing one family

    def fit(self, layout: Layout, starts: list[list[float]], budget: int, wide: bool = True) -> dict:
        """Improve what is known of a family: from the given starts, then from anywhere."""
        n, row = size(layout), self.known.setdefault(layout, {"score": -math.inf, "u": None, "spent": 0, "opened": False})

        def cost(u):
            value = self.score(self.place(layout, u))
            row["spent"] += 1
            if value > row["score"]:
                row["score"], row["u"] = value, list(u)
            return -value if value > -math.inf else math.inf
        if n == 0:
            if row["u"] is None:
                cost([])
            return row
        end = row["spent"] + budget
        ranked = sorted(((cost(u), i) for i, u in enumerate(starts)), key=lambda p: p[0])
        if self.terms:
            def trip(found, before):
                row["spent"] += self.used - before
                if found[0] > row["score"]:
                    row["score"], row["u"] = found
            for value, i in ranked[:2]:
                if row["spent"] < end and (wide or i == ranked[0][1]):
                    before = self.used
                    trip(self.ridge(layout, starts[i], max(20 * (n + 2), min(budget // 3, end - row["spent"]))), before)
            if wide and end - row["spent"] > 10:
                before = self.used
                trip(self.patrol(layout, row["u"], end - row["spent"]), before)
            return row
        for value, i in ranked[:2]:
            if math.isfinite(value) and row["spent"] < end:
                climb(cost, starts[i], value, min(budget // 4, end - row["spent"]))
        if wide and end - row["spent"] > 10:
            hybrid.HybridState(n, self.rng.randrange(2 ** 31), cost).advance(end - row["spent"])
        return row

    def trail(self, layout: Layout, budget: int, fresh: float = 0.1) -> None:
        """Follow the valley of the best known point of a family."""
        row = self.known[layout]
        if self.terms:
            value, u = self.patrol(layout, row["u"], budget, fresh)
            if value > row["score"]:
                row["score"], row["u"] = value, u
            return

        def cost(u):
            value = self.score(self.place(layout, u))
            row["spent"] += 1
            return -value if value > -math.inf else math.inf
        value, u = follow(cost, row["u"], -row["score"], budget, self.rng.choice((0.02, 0.1, 0.2)), self.rng)
        if -value > row["score"]:
            row["score"], row["u"] = -value, u

    def settle(self, layout: Layout) -> dict:
        """Spend on a family until a further search stops helping."""
        n = max(1, size(layout))
        for _ in range(4):
            before = self.known[layout]["score"]
            row = self.fit(layout, [self.known[layout]["u"]] if self.known[layout]["u"] else [], self.settling * n)
            if row["score"] - before <= 1e-4 * abs(before) or not size(layout):
                break
        row["settled"] = True
        return row

    def starts(self, layout: Layout, parent: Layout, u: list[float], origin: dict, count: int) -> list[list[float]]:
        """The parent's values, with new numbers drawn at random or near those of the part they come from."""
        out = []
        for k in range(count):
            row = []
            for i in range(size(layout)):
                source = origin.get(i)
                if source is None:
                    row.append(self.rng.random())
                else:
                    v = u[source[1]] if source[0] == "free" else 1 - u[source[1]] if source[0] == "mirror" else source[1]
                    row.append(v if k == 0 else min(1.0, max(0.0, v + self.rng.gauss(0, 0.1))) if k % 3 else v)
            out.append(row)
        return out

    def polish(self, layout: Layout, u: list[float]) -> tuple[float, list[float]]:
        """Settle on the finest mesh, so that a family is not judged by the optimum of a coarse one."""
        fine = self.meshes[-1]
        value = self.score(self.place(layout, u), fine)
        if len(self.meshes) == 1 or not u or value == -math.inf:
            return value, u
        if self.terms:
            return self.ridge(layout, u, max(60 * len(u), min(self.effort, 200 * len(u))), fine)

        def cost(v):
            found = self.score(self.place(layout, v), fine)
            return -found if found > -math.inf else math.inf
        best = climb(cost, u, -value, min(self.effort, 60 * len(u)))
        return -best[0], best[1]

    # ---------------------------------------------------------- changing a family

    def changes(self, layout: Layout) -> Iterator[tuple[str, Layout]]:
        """Every single change. New numbers get ids from 1000 on, with the slot they come from in the id itself."""
        def new(source=None):
            self._fresh += 1
            return ("free", (self._fresh, source))
        self._fresh = 0
        parts = list(layout)
        if len(parts) < self.most:
            for kind in self.names:
                spots = range(len(parts) + 1) if self.ordered else [len(parts)]
                for spot in spots:
                    yield f"add {kind}", tuple(parts[:spot] + [(kind, tuple(new() for _ in self.names[kind]))] + parts[spot:])
                    if any(v is not None for v in self.usual[kind]):
                        plain = tuple(("fixed", v) if v is not None else new() for v in self.usual[kind])
                        yield f"add {kind}", tuple(parts[:spot] + [(kind, plain)] + parts[spot:])
            for i, (kind, slots) in enumerate(parts):
                yield f"copy {kind}", tuple(parts[:i + 1] + [parts[i]] + parts[i + 1:])
                yield f"split {kind}", tuple(parts[:i + 1] + [(kind, tuple(new(s) for s in slots))] + parts[i + 1:])
                for j in range(len(slots)):
                    for s in ((reflect(slots[j]), new(slots[j])) if slots[j][0] != "fixed" else (new(slots[j]),)):
                        twin = (kind, slots[:j] + (s,) + slots[j + 1:])
                        name = "mirror" if isinstance(s[1], int) else "copy with free"
                        yield f"{name} {self.names[kind][j]} of {kind}", tuple(parts[:i + 1] + [twin] + parts[i + 1:])
            for group in _groups(parts):
                if len(parts) + len(group) > self.most:
                    continue
                ids, at = sorted({s[1] for i in group for s in parts[i][1] if s[0] != "fixed"}), max(group) + 1
                loose = {(parts[i][0], j, s) for i in group for j, s in enumerate(parts[i][1]) if s[0] == "fixed"}
                for keep in [(), *((k,) for k in ids)] if len(ids) > 1 else [()]:  # everything new, or one number shared with the original
                    for opened in (False, True) if loose else (False,):  # what was fixed can become free, the same in the whole copy
                        fresh = {k: ("free", k) if k in keep else new(("free", k)) for k in ids}
                        freed = {f: new(f[2]) for f in sorted(loose)} if opened else {}
                        copies = [(kind, tuple(freed.get((kind, j, s), s) if s[0] == "fixed" else fresh[s[1]] if s[0] == "free" else reflect(fresh[s[1]])
                                               for j, s in enumerate(slots))) for kind, slots in (parts[i] for i in group)]
                        yield "repeat " + " and ".join(kind for kind, _ in copies), tuple(parts[:at] + copies + parts[at:])
        shared = [s[1] for _, slots in parts for s in slots if s[0] != "fixed"]
        for i, (kind, slots) in enumerate(parts):
            for j, s in enumerate(slots):
                if s[0] == "fixed" or shared.count(s[1]) > 1:
                    yield f"free {self.names[kind][j]} of {kind}", tuple(parts[:i] + [(kind, slots[:j] + (new(s),) + slots[j + 1:])] + parts[i + 1:])
                if REUSE:  # one number of one part takes the value that another part already has
                    held = {t[at] for k, (own, t) in enumerate(parts) if k != i and (at := self.twins[kind, own][j]) is not None and t[at][0] != "fixed"}
                    for t in sorted(held | {reflect(t) for t in held}):
                        if t != s:
                            yield f"reuse {self.names[kind][j]} of {kind}", tuple(parts[:i] + [(kind, slots[:j] + (t,) + slots[j + 1:])] + parts[i + 1:])
            for other in self.names:
                if other != kind:
                    keep = [next((s for n, s in zip(self.names[kind], slots) if n == name), None) for name in self.names[other]]
                    yield f"swap {kind} for {other}", tuple(parts[:i] + [(other, tuple(s or new() for s in keep))] + parts[i + 1:])
        yield from self.simpler(layout)

    def simpler(self, layout: Layout) -> Iterator[tuple[str, Layout]]:
        parts = list(layout)
        if len(parts) > 1:
            for i, (kind, _) in enumerate(parts):
                yield f"drop {kind}", tuple(parts[:i] + parts[i + 1:])

        def replace(old, slot):
            """Every use of a free number becomes the given slot."""
            def turn(s):
                if s[0] == "fixed" or s[1] != old:
                    return s
                return reflect(slot) if s[0] == "mirror" else slot
            return tuple((k, tuple(turn(s) for s in slots)) for k, slots in parts)
        for i, (kind, slots) in enumerate(parts):
            for j, s in enumerate(slots):
                if s[0] == "fixed":
                    continue
                if self.usual[kind][j] is not None:
                    value = ("fixed", self.usual[kind][j])
                    yield f"fix {self.names[kind][j]} of {kind}", replace(s[1], reflect(value) if s[0] == "mirror" else value)
                for k in range(i):
                    at = self.twins[kind, parts[k][0]][j]
                    t = parts[k][1][at] if at is not None else ("fixed", 0)
                    if t[0] != "fixed" and t[1] != s[1]:
                        same = t if s[0] == "free" else reflect(t)
                        yield f"tie {self.names[kind][j]} of {kind}", replace(s[1], same)
                        yield f"mirror {self.names[kind][j]} of {kind}", replace(s[1], reflect(same))

    def tidy(self, layout: Layout) -> tuple[Layout, dict]:
        """The canonical form, and where each of its numbers comes from: a slot of the parent, or nothing."""
        first = canonical(layout, self.ordered)
        origin: dict = {}
        # The same order of the parts is needed to follow each number, so it is matched by position after sorting.
        order = _order(layout, first, self.ordered)
        for (_, old), (_, now) in zip(order, first):
            for a, b in zip(old, now):
                if b[0] == "fixed" or b[1] in origin:
                    continue
                source = a[1][1] if isinstance(a[1], tuple) else ("free", a[1])
                origin[b[1]] = source if source is None or a[0] == b[0] else reflect(source)
        return first, origin

    # ---------------------------------------------------------- reporting

    def tell(self, layout: Layout) -> str:
        """A family in words."""
        letters, words = "abcdefghijklmnopqrstuvwxyz", []
        for kind, slots in layout:
            row = []
            for name, s, (a, b) in zip(self.names[kind], slots, self.bounds[kind]):
                row.append(f"{name}={a + (b - a) * s[1]:.4g}" if s[0] == "fixed" else f"{name}={'mirror of ' if s[0] == 'mirror' else ''}{letters[s[1] % 26]}")
            words.append(f"{kind}({', '.join(row)})")
        return " + ".join(words)


def _groups(parts: list) -> list[list[int]]:
    """Parts that share numbers with each other, directly or through others, also when one shared number is left aside: two pairs of the same
    radius are one group of four and two groups of two. Single parts are left out."""
    held = [{s[1] for s in slots if s[0] != "fixed"} for _, slots in parts]
    found = set()
    for aside in [None, *sorted(set().union(*held))]:
        groups: list[tuple[set, list[int]]] = []
        for i, ids in enumerate(held):
            ids, members = ids - {aside}, [i]
            for other in [g for g in groups if g[0] & ids]:
                groups.remove(other)
                ids, members = ids | other[0], other[1] + members
            groups.append((ids, members))
        found |= {tuple(sorted(members)) for _, members in groups if len(members) > 1}
    return [list(g) for g in sorted(found)]


def reflect(slot: tuple) -> tuple:
    return ("fixed", 1 - slot[1]) if slot[0] == "fixed" else ("mirror" if slot[0] == "free" else "free", slot[1])


def _order(layout, target, ordered):
    """The parts of the layout in the order that canonical gives them."""
    if ordered:
        return list(layout)
    uses: dict = {}
    for kind, slots in layout:
        for i, s in enumerate(slots):
            if s[0] != "fixed":
                uses.setdefault(s[1], []).append((kind, i, s[0]))
    return sorted(layout, key=lambda p: (p[0], [(s[0], sorted(uses[s[1]])) if s[0] != "fixed" else s for s in p[1]].__repr__()))


def climb(cost: Callable, u: list[float], value: float, budget: int) -> tuple[float, list[float]]:
    """Slopes first, then a pattern search, which does not need them."""
    best, used = (value, list(u)), 0
    steps = hybrid._refine(list(u), value, 40)
    try:
        trial = next(steps)
        while used < budget // 2:
            new = cost(trial)
            used += 1
            if new < best[0]:
                best = (new, list(trial))
            trial = steps.send(new)
    except StopIteration:
        pass
    step, u = 0.05, best[1]
    while used < budget and step > 1e-7:
        better = False
        for i in range(len(u)):
            for sign in (1, -1):
                v = u[:]
                v[i] = min(1.0, max(0.0, v[i] + sign * step))
                if v[i] == u[i] or used >= budget:
                    continue
                new = cost(v)
                used += 1
                if new < best[0]:
                    best, u, better = (new, v), v, True
                    break
        step = step * 1.5 if better else step / 3
    return best


def follow(cost: Callable, u: list[float], value: float, budget: int, width: float, rng: random.Random) -> tuple[float, list[float]]:
    """Evolution with covariance adaptation from a known point. It follows curved valleys with corners, where `climb` stops."""
    best, used = (value, list(u)), 0
    if len(u) < 2:
        return best
    steps = hybrid._adapt(list(u), width, max(8, 4 + int(3 * math.log(len(u)))), rng)
    try:
        trial = next(steps)
        while used < budget:
            new = cost(trial)
            used += 1
            if new < best[0]:
                best = (new, list(trial))
            trial = steps.send(new)
    except StopIteration:
        pass
    return best


# -------------------------------------------------------------- the hunt

def _expand(space: Space, layout: Layout, limit: int, deadline: int) -> None:
    """Try every change of a family: a short look at each, then more effort for the promising ones."""
    row = space.known[layout]
    row["opened"], fresh = True, []
    for name, changed in space.changes(layout):
        new, origin = space.tidy(changed)
        if size(new) > limit or new in space.known:
            if new in space.known and new != layout and row["u"] is not None:  # another way in may lead to a better optimum
                start = space.starts(new, layout, row["u"], origin, 1)
                space.fit(new, start, 1, wide=False)
            continue
        if space.used >= deadline:
            row["opened"] = False
            return
        n = max(1, size(new))
        space.fit(new, space.starts(new, layout, row["u"], origin, 12 if row["u"] else 0), 12 + space.screen * n)
        space.known[new].update(parent=layout, change=name)
        fresh.append(new)
    fresh.sort(key=lambda f: -space.known[f]["score"])
    for new in fresh[:max(WIDTH, len(fresh) // 4)]:
        if space.used < deadline:
            space.settle(new)


def _leap(space: Space, limit: int, deadline: int) -> None:
    """Two or three changes at once, at random, for the families that no single change makes better on the way."""
    pool, fresh = [f for n in range(limit + 1) for f in different(space, n, WIDTH)], []
    for _ in range(LEAPS):
        layout = space.rng.choice(pool)
        u, names = space.known[layout]["u"], []
        parent = layout
        for _ in range(space.rng.randint(2, 3)):
            options = [(name, c) for name, c in space.changes(layout)]
            if not options:  # one part, no usual values: there is nothing to change
                break
            name, changed = space.rng.choice(options)
            new, origin = space.tidy(changed)
            u, layout = space.starts(new, layout, u, origin, 1)[0], new
            names.append(name)
        if size(layout) > limit or layout in space.known or not layout:
            continue
        if space.used >= deadline:
            return
        space.fit(layout, [u] + [[space.rng.random() for _ in u] for _ in range(11)], 12 + space.screen * max(1, size(layout)))
        space.known[layout].update(parent=parent, change=", then ".join(names))
        fresh.append(layout)
    fresh.sort(key=lambda f: -space.known[f]["score"])
    for new in fresh[:WIDTH]:
        if space.used < deadline:
            space.settle(new)


def _scatter(space: Space, limit: int, budget: int) -> None:
    """Families drawn at random. They owe nothing to the rivals that somebody proposed."""
    end, fresh, kinds = space.used + budget * 2 // 3, [], list(space.names)
    for _ in range(budget):
        if space.used >= end:
            break
        rows, count = [], 0
        for _ in range(space.rng.randint(1, space.most)):
            kind, slots = space.rng.choice(kinds), []
            before = [r[1] for r in rows if r[0] == kind]
            twin = space.rng.choice(before) if before else None
            for j, usual in enumerate(space.usual[kind]):
                role = space.rng.random()
                if usual is not None and role < 0.5:
                    slots.append(("fixed", usual))
                elif twin and role < 0.85:
                    slots.append(twin[j] if role < 0.6 else reflect(twin[j]))
                else:
                    slots.append(("free", count))
                    count += 1
            rows.append((kind, tuple(slots)))
        layout = canonical(tuple(rows), space.ordered)
        n = size(layout)
        if n > limit or layout in space.known:
            space.used += 1  # so that a space with few families also ends
            continue
        space.fit(layout, [[space.rng.random() for _ in range(n)] for _ in range(12)], 12 + space.screen * max(1, n))
        space.known[layout]["change"] = "drawn at random"
        fresh.append(layout)
    fresh.sort(key=lambda f: -space.known[f]["score"])
    end += budget // 3
    for layout in fresh[:2 * WIDTH]:
        if space.used < end:
            space.settle(layout)


def simplify(space: Space, design: list, limit: int, deadline: int) -> list[tuple[int, float, Layout]]:
    """From a design with many numbers to one as simple as a rival, dropping at each step what costs least."""
    count, rows = 0, []
    for kind, values in design:
        rows.append((kind, tuple(("free", count + i) for i in range(len(values)))))
        count += len(values)
    layout, origin = space.tidy(tuple(rows))
    flat = [Space._unit(b, v) for kind, values in design for b, v in zip(space.bounds[kind], values)]
    u = [flat[origin[i][1]] for i in range(count)]
    space.fit(layout, [u], 1, wide=False)
    path = []
    if space.known[layout]["u"] is None:  # not allowed here: rounding, or a rule that depends on the mesh
        return path
    while space.used < deadline:
        row = space.known[layout]
        path.append((size(layout), row["score"], layout))
        if size(layout) <= 1:
            break
        trials = []
        for name, changed in space.simpler(layout):
            new, origin = space.tidy(changed)
            if size(new) < size(layout):
                start = space.starts(new, layout, row["u"], origin, 1)[0]
                trials.append((space.score(space.place(new, start)), len(trials), new, start, name))
        trials = [t for t in trials if t[0] > -math.inf]
        if not trials:
            break
        trials.sort(key=lambda t: (-t[0], t[1]))
        for _, _, new, start, name in trials[:4]:
            known = new in space.known
            space.fit(new, [start], 20 * max(1, size(new)) * 4, wide=False)
            if not known:
                space.known[new].update(parent=layout, change="simplify the design: " + name)
        following = max((t[2] for t in trials[:4]), key=lambda f: space.known[f]["score"])
        if size(following) <= limit:
            space.settle(following)
        layout = following
    return path


def fold(space: Space, design: list, limit: int, deadline: int) -> list[tuple[int, float, Layout]]:
    """The same as simplify along the edge of the rules, keeping several families at each step. The tie that costs least now can forbid the
    ones that would cost least together, so one chain of ties misses good rivals."""
    count, rows = 0, []
    for kind, values in design:
        rows.append((kind, tuple(("free", count + i) for i in range(len(values)))))
        count += len(values)
    layout, origin = space.tidy(tuple(rows))
    flat = [Space._unit(b, v) for kind, values in design for b, v in zip(space.bounds[kind], values)]
    space.fit(layout, [[flat[origin[i][1]] for i in range(count)]], 1, wide=False)
    if space.known[layout]["u"] is None:
        return []
    path, beam = [(count, space.known[layout]["score"], layout)], [layout]
    for now in range(count, limit, -1):
        # No tie can improve a family, so those that are already below a simple rival are not followed
        floor = max((r["score"] for f, r in space.known.items() if size(f) <= limit), default=-math.inf)
        beam = [f for f in beam if space.known[f]["score"] > floor]
        if not beam or space.used >= deadline:
            break
        share, trials = (deadline - space.used) // (2 * (now - limit) - 1), {}  # the last ties are the ones that cost
        for layout in beam:
            row = space.known[layout]
            here = space.place(layout, row["u"])
            for name, changed in space.simpler(layout):
                new, origin = space.tidy(changed)
                if size(new) == now - 1 and not name.startswith("drop"):  # designs with fewer parts are folded apart
                    start = _between(changed, layout, row["u"], origin, size(new))
                    trials.setdefault(layout, {}).setdefault(new, (_moved(here, space.place(new, start), space), start, name))
        trip = TRIP * (now + 2)
        room, chosen = max(2 * BEAM, share // 2 // trip), {}
        queues = [sorted(((v[0], i, new, v[1], v[2], parent) for i, (new, v) in enumerate(found.items())), key=lambda t: t[:2]) for parent, found in trials.items()]
        for k in range(2 * NEAR):  # each family of the beam sends its nearest changes in turn
            for rows in queues:
                if k < len(rows) and len(chosen) < room:
                    chosen.setdefault(rows[k][2], rows[k])
        for new, (_, _, _, start, name, parent) in chosen.items():
            fresh = new not in space.known
            space.fit(new, [start], trip, wide=False)
            if fresh:
                space.known[new].update(parent=parent, change="simplify the design: " + name)
        beam = _best(space, chosen, 2 * BEAM)
        for new in beam:  # a second look, because one trip often stops early
            space.trail(new, max(trip, share // 2 // (2 * BEAM)))
        beam = _best(space, beam, BEAM)
        path += [(now - 1, space.known[f]["score"], f) for f in beam[:1]]
    for f in beam if beam and size(beam[0]) <= limit else []:
        space.settle(f)
    return path


def _chain(space: Space, design: list, limit: int) -> tuple[Layout, list[float]]:
    """One random chain of ties, from a design in units of the bounds to a family with `limit` numbers and values for them."""
    rows, u = [], []
    for kind, values in design:
        rows.append((kind, [("free", len(u) + j) for j in range(len(values))]))
        u += values
    left = set(range(len(u)))
    while len(left) > limit:
        best = None
        for i, (kind, slots) in enumerate(rows):
            for j, s in enumerate(slots):
                if s[0] == "fixed":
                    continue
                value = u[s[1]] if s[0] == "free" else 1 - u[s[1]]
                usual = space.usual[kind][j]
                options = [] if usual is None else [(abs(value - usual), s, ("fixed", usual))]
                for other, row in rows[:i]:
                    at = space.twins[kind, other][j]
                    t = row[at] if at is not None else s
                    if t[0] != "fixed" and t[1] != s[1]:
                        there = u[t[1]] if t[0] == "free" else 1 - u[t[1]]
                        options += [(abs(value - there), s, t), (abs(1 - value - there), s, reflect(t))]
                for cost, old, new in options:
                    cost += space.rng.expovariate(8)
                    if best is None or cost < best[0]:
                        best = cost, old, new
        if best is None:
            break
        _, old, new = best
        if old[0] == "mirror":  # what the number itself becomes
            new = reflect(new)
        if new[0] != "fixed":
            u[new[1]] = (u[new[1]] + (u[old[1]] if new[0] == "free" else 1 - u[old[1]])) / 2
        for _, slots in rows:
            for j, s in enumerate(slots):
                if s[0] != "fixed" and s[1] == old[1]:
                    slots[j] = new if s[0] == "free" else reflect(new)
        left.discard(old[1])
    layout, origin = space.tidy(tuple((k, tuple(slots)) for k, slots in rows))
    return layout, [u[origin[i][1]] if origin[i][0] == "free" else 1 - u[origin[i][1]] for i in range(size(layout))]


def plunge(space: Space, designs: list, limit: int, deadline: int) -> None:
    """Whole chains of ties down to a simple family, drawn at random with preference for numbers that are already close, and settled only at
    the end. Cheap when many ties are needed, where fold follows few of the possible orders."""
    starts = [[(kind, [Space._unit(b, v) for b, v in zip(space.bounds[kind], values)]) for kind, values in design] for design in designs]
    begun, reached, idle = space.used, [], 0
    while space.used < begun + (deadline - begun) * 2 // 3 and idle < 500:
        design = list(starts[min(len(starts) - 1, int(space.rng.expovariate(0.7)))])
        if len(design) < space.most and space.rng.random() < 0.5:  # equal copies of a part cost no numbers
            for _ in range(space.rng.randint(1, space.most - len(design))):
                at = space.rng.randrange(len(design))
                design.insert(space.rng.randint(0, len(design)) if space.ordered else at, design[at])
        layout, u = _chain(space, design, limit)
        idle += 1
        if size(layout) <= limit and layout not in space.known:
            space.fit(layout, [u], TRIP * (size(layout) + 2), wide=False)
            space.known[layout].update(change="simplify the design: many ties at once")
            reached.append(layout)
            idle = 0
    ranked = _best(space, reached, 2 * BEAM)
    for layout in ranked:
        space.trail(layout, max(1, (deadline - space.used) // len(ranked)))


def _moved(here: list, there: list, space: Space) -> float:
    if [k for k, _ in here] != [k for k, _ in there]:
        return 0.0
    return sum(abs(x - y) / (b[1] - b[0]) for (k, v), (_, w) in zip(here, there) for x, y, b in zip(v, w, space.bounds[k]))


def _between(changed: Layout, parent: Layout, u: list[float], origin: dict, count: int) -> list[float]:
    """Numbers for a family with one more tie: numbers that become equal meet in the middle."""
    held: dict = {}
    for (_, now), (_, old) in zip(changed, parent):
        for a, b in zip(now, old):
            if a[0] != "fixed":
                value = b[1] if b[0] == "fixed" else u[b[1]] if b[0] == "free" else 1 - u[b[1]]
                held.setdefault(a[1], []).append(value if a[0] == "free" else 1 - value)
    mean = {k: sum(v) / len(v) for k, v in held.items()}
    return [mean[s[1]] if s[0] == "free" else 1 - mean[s[1]] for s in (origin[i] for i in range(count))]


def _best(space: Space, layouts: Any, count: int) -> list:
    """The best families without repeating a score."""
    out = []
    for f in sorted(layouts, key=lambda f: -space.known[f]["score"]):
        value = space.known[f]["score"]
        if value > -math.inf and all(abs(value - space.known[g]["score"]) > 1e-6 * abs(value) for g in out):
            out.append(f)
            if len(out) == count:
                break
    return out


def smaller(space: Space, design: list, limit: int, budget: int, chains: float = 0.0) -> list[tuple[int, float, Layout]]:
    """Simplify the design, and also the best designs with fewer parts. With conflicting rules, the best simple family often comes from one
    of these and not from the full design, whose parts work together."""
    ladder = [design]
    while len(ladder[-1]) > 1 and sum(len(v) for k, v in ladder[-1]) > limit:
        tried = []
        for i in range(len(ladder[-1])):
            rest = ladder[-1][:i] + ladder[-1][i + 1:]
            layout = space.read([[k, {}] for k, _ in rest])
            order, own = {}, list(range(len(rest)))  # the family may have its parts in another order
            for place, (kind, _) in enumerate(layout):
                order[place] = own.pop(next(j for j, o in enumerate(own) if rest[o][0] == kind))
            u = [0.5] * size(layout)
            for place, (kind, slots) in enumerate(layout):
                for s, v, b in zip(slots, rest[order[place]][1], space.bounds[kind]):
                    u[s[1]] = Space._unit(b, min(b[1], max(b[0], v)))
            value, u = space.patrol(layout, u, budget // (6 * len(design) * len(ladder[-1])), 0.2)
            tried.append((value, -i, layout, u))
        value, _, layout, u = max(tried, key=lambda t: t[:2])
        if value == -math.inf:
            break
        value, u = space.patrol(layout, u, budget // (6 * len(design)), 0.3)
        ladder.append(space.place(layout, u))
    path, end = [], space.used + budget * 2 // 3
    ladder.reverse()  # the smallest first: they are the quickest. One that is no better than a smaller one adds nothing
    values = [space.score(one) for one in ladder]
    useful = [one for k, one in enumerate(ladder) if values[k] > max(values[:k], default=-math.inf) + SAME * abs(values[k])]
    if chains and useful:
        plunge(space, useful[::-1], limit, space.used + int((end - space.used) * chains))
    for k, one in enumerate(useful):
        path += fold(space, one, limit, space.used + max(1, (end - space.used) // (len(useful) - k)))
    return path


def widen(space: Space, layout: Layout, limit: int, budget: int) -> dict | None:
    """The best family with more parts that comes from repeating groups of a family, as two pairs that become three. Half of the families
    are dropped each time."""
    space.used, rows, new = 0, [], [canonical(layout, space.ordered)]
    while new:
        found = []
        for f in new:
            for name, changed in space.changes(f):
                if name.startswith("repeat"):
                    g = space.tidy(changed)[0]
                    if size(g) <= limit and g not in rows and g not in found:
                        found.append(g)
        rows, new = rows + found, found if len(rows) < 100 else []
    if not rows:
        return None
    rounds = max(1, math.ceil(math.log2(len(rows))))
    for _ in range(rounds):
        for f in rows:
            space.fit(f, [], max(1, budget // rounds // len(rows)))
        rows = sorted(rows, key=lambda f: -space.known[f]["score"])[:max(1, len(rows) // 2)]
    return _row(space, rows[0]) if space.known[rows[0]]["u"] is not None else None


def shortest(space: Space, design: list, budget: int) -> dict | None:
    """The best simple rival that comes from folding a design, without looking for other families."""
    space.used, space.effort = 0, budget // 400
    space.settling = 2 * min(FIT, max(SMALL[1], budget // 600))
    smaller(space, [(kind, list(v)) for kind, v in design], space.numbers, budget * 4 // 5, CHAINS)
    rows = sorted((f for f, r in space.known.items() if size(f) <= space.numbers and r["score"] > -math.inf), key=lambda f: -space.known[f]["score"])[:3]
    if not rows:
        return None
    for f in rows:
        space.trail(f, max(1, (budget - space.used) // len(rows)))
    return max((_row(space, f) for f in rows), key=lambda r: r["score"])


def orbits(space: Space, limit: int) -> list[Layout]:
    """Every symmetric family of one or two groups. A group is one part, or a pair of parts that mirror one number or are of opposite kinds, repeated
    any number of times. The second group can share numbers with the first."""
    kinds, out = list(space.names), set()
    forms = [(kind, None, None) for kind in kinds]
    for a, kind in enumerate(kinds):
        for other in kinds if space.ordered else kinds[a:]:
            width = len(space.names[kind])
            if len(space.names[other]) == width and space.twins[kind, other] == list(range(width)):
                forms += [(kind, other, j) for j in range(width)] + ([(kind, other, None)] if other != kind else [])

    def parts(form, copies, slots):
        kind, other, turned = form
        return [(kind, tuple(slots))] * copies, [(other, tuple(reflect(s) if i == turned else s for i, s in enumerate(slots)))] * copies if other else []

    def add(*groups):
        layout = canonical(tuple([p for near, _ in groups for p in near] + [p for _, far in reversed(groups) for p in far]), space.ordered)
        if len(layout) <= space.most and size(layout) <= limit:
            out.add(layout)
    for form in forms:
        one = [("free", i) for i in range(len(space.names[form[0]]))]
        each = 2 if form[1] else 1
        for copies in range(1, space.most // each + 1):
            add(parts(form, copies, one))
            for second in forms:
                back = space.twins[second[0], form[0]]
                for more in range(1, (space.most - each * copies) // (2 if second[1] else 1) + 1):
                    for shared in itertools.product((False, True), repeat=len(back)):
                        if not all(shared) and all(twin is not None for twin, same in zip(back, shared) if same) and len(one) + len(back) - sum(shared) <= limit:
                            add(parts(form, copies, one), parts(second, more, [one[twin] if same else ("free", len(one) + i) for i, (twin, same) in enumerate(zip(back, shared))]))
    return sorted(out)


def symmetric(space: Space, budget: int) -> dict | None:
    """The best simple rival among the symmetric families. Each one gets a short trip, and the best ones go on, half of them each time.
    One changed number seldom leads from one of these families to another, so the search by single changes can miss them."""
    space.used, layouts = 0, orbits(space, space.numbers)
    space.rng.shuffle(layouts)
    if not layouts:
        return None
    each, tried = max(60, budget * 2 // 5 // len(layouts)), []
    for layout in layouts:
        if space.used > budget // 2:
            break
        space.fit(layout, [], each)
        tried.append(layout)
    rows = sorted(tried, key=lambda f: -space.known[f]["score"])[:2 ** FINAL]
    for left in range(FINAL + 1, 0, -1):
        effort = max(1, (budget - space.used) // (left * len(rows)))
        for layout in rows:
            space.trail(layout, effort, OPEN)
        rows = sorted(rows, key=lambda f: -space.known[f]["score"])[:max(1, len(rows) // 2)]
    return _row(space, rows[0]) if space.known[rows[0]]["u"] else None


def _row(space: Space, layout: Layout) -> dict:
    row = space.known[layout]
    value, u = space.polish(layout, row["u"])
    return {"family": space.tell(layout), "numbers": size(layout), "score": value, "search_score": row["score"], "design": space.place(layout, u),
            "from": row.get("change", "given"), "layout": layout}


def hunt(raw: Any, budget: int = 200_000, seed: int = 0) -> dict[str, Any]:
    if isinstance(budget, bool) or not isinstance(budget, int) or budget < 1000:
        raise ValueError("budget must be a whole number, 1000 or more")
    space = raw if isinstance(raw, Space) else Space(raw, seed)
    space.used = 0  # a space that comes back keeps what it knows
    limit, given, space.effort = space.numbers, [], budget // 400
    space.screen, space.settling = min(SCREEN, max(SMALL[0], budget // 2000)), min(FIT, max(SMALL[1], budget // 600))
    if space.terms:  # each trip costs more, and says more
        space.screen, space.settling = 3 * space.screen, 2 * space.settling
    for layout in space.rivals:
        space.fit(layout, [], space.settling * max(1, size(layout)))
        given.append(space.settle(layout)["score"])
    if max(given) == -math.inf:
        raise ValueError("no allowed point was found for the given rivals")
    path = [] if not space.design else smaller(space, space.design, limit, budget // 3) if space.terms else simplify(space, space.design, limit, budget // 3)
    reserve, done = budget * 7 // 10, 0  # along the edge of the rules, a family needs many trips
    _scatter(space, limit, int(budget * SCATTER))
    for width in range(1, WIDTH + 1):  # the best family of each size first, so that a small budget also reaches the larger ones
        closed = False
        while not closed and space.used < reserve:
            closed = True
            for n in range(limit + 1):
                for layout in different(space, n, width):
                    if not space.known[layout]["opened"] and space.used < reserve:
                        closed = False
                        if not space.known[layout].get("settled"):
                            space.settle(layout)
                        _expand(space, layout, limit, reserve)
                        _leap(space, limit, reserve)
        done = width if closed and space.used < reserve else done
    deepen(space, limit, budget - max(space.used, reserve))
    return report(space, limit, done, path)


def deepen(space: Space, limit: int, budget: int) -> None:
    """A long search in each of the best families, dropping half of them each time. A weak optimum would make them look worse."""
    rows = [f for n in range(1, limit + 1) for f in different(space, n, WIDTH)]
    if space.terms:
        rows = sorted(rows, key=lambda f: -space.known[f]["score"])[:2 * WIDTH]
        rows += [f for f in space.rivals if size(f) and f not in rows]
    rounds = max(1, math.ceil(math.log2(max(1, len(rows)))))
    for _ in range(rounds):
        for layout in rows:
            row = space.known[layout]
            effort = budget // rounds // len(rows)
            if space.terms:
                space.fit(layout, [row["u"]] if row["u"] else [], effort)
                continue
            space.fit(layout, [row["u"]], effort // 5, wide=False)
            space.trail(layout, effort * 2 // 5)
            space.fit(layout, [], effort * 2 // 5)
        rows = sorted(rows, key=lambda f: -space.known[f]["score"])[:max(1, len(rows) // 2)]


def different(space: Space, n: int, count: int) -> list[Layout]:
    """The best families of a size without repeating a score: with equal scores they are usually the same design written in two ways."""
    out: list[Layout] = []
    for f in best_of(space, n):
        value = space.known[f]["score"]
        if all(abs(value - space.known[g]["score"]) > SAME * abs(value) for g in out):
            out.append(f)
            if len(out) == count:
                break
    return out


def best_of(space: Space, n: int) -> list[Layout]:
    rows = [f for f, r in space.known.items() if size(f) == n and r["score"] > -math.inf]
    return sorted(rows, key=lambda f: (-space.known[f]["score"], len(f)))


def report(space: Space, limit: int, done: int, path: list) -> dict[str, Any]:
    def check(layout, settle=True):
        row = space.known[layout]
        value, u = space.polish(layout, row["u"]) if settle else (space.score(space.place(layout, row["u"]), space.meshes[-1]), row["u"])
        return {"family": space.tell(layout), "numbers": size(layout), "score": value, "search_score": row["score"], "design": space.place(layout, u),
                "from": row.get("change", "given"), "layout": layout}

    def mirrors(row):
        return sum(s[0] == "mirror" for _, slots in row["layout"] for s in slots)
    base = max((check(f) for f in space.rivals if space.known[f]["u"] is not None), key=lambda r: r["score"])
    if base["score"] == -math.inf:
        raise ValueError("the given rivals are not allowed on the finest mesh")
    front, top = [], -math.inf
    for n in range(limit + 1):
        rows = [r for r in (check(f, False) for f in best_of(space, n)[:2 * WIDTH]) if r["score"] > -math.inf]
        if rows:
            best = max(r["score"] for r in rows)  # among equals, the plainest
            best = check(min((r for r in rows if r["score"] >= best - 1e-6 * abs(best)), key=lambda r: (len(r["design"]), mirrors(r)))["layout"])
            if top == -math.inf or best["score"] > top + 1e-6 * abs(top):
                front.append(best)
                top = best["score"]
    strongest = max(front + [base], key=lambda r: r["score"])
    gain = _gain(strongest["score"], base["score"])
    missing = gain > space.margin
    simplest = None
    if missing:  # the simplest family that already brings nine tenths of what was missing
        simplest = min((r for r in front if _gain(r["score"], base["score"]) >= 0.9 * gain), key=lambda r: r["numbers"])
    return {"schema": SCHEMA, "name": space.name, "missing": missing, "improvement": max(0.0, gain), "given": base, "strongest": strongest,
            "simplest": simplest, "front": front, "simplified": [{"numbers": n, "score": s, "family": space.tell(f)} for n, s, f in path],
            "numbers": limit, "families": len(space.known), "evaluations": space.used, "crashes": space.crashes, "closed": done == WIDTH, "conclusive": missing or done > 0,
            "limits": "A better family can exist: kinds of part that were not declared, more free numbers than allowed, two changes at once or a missed optimum."}


def _gain(a: float, b: float) -> float:
    return (a - b) / abs(b) if b and math.isfinite(b) else math.inf if a > b else 0.0


def explain(r: dict[str, Any]) -> str:
    lines = [f"{r['name']}: " + (f"a kind of rival was missing. It improves the best one given by {r['improvement']:.2%}" if r["missing"] else
                                 "no better kind of rival was found" if r["conclusive"] else "undecided. No better kind of rival was found, but the budget was too small to try enough")]
    lines.append(f"  given      {r['given']['score']:.6g}  {r['given']['family']}")
    if r["missing"]:
        lines.append(f"  simplest   {r['simplest']['score']:.6g}  {r['simplest']['family']}")
        lines.append(f"  strongest  {r['strongest']['score']:.6g}  {r['strongest']['family']}")
    lines.append("  best score for each count of free numbers: " + ", ".join(f"{f['numbers']}: {f['score']:.6g}" for f in r["front"]))
    lines.append(f"  {r['families']} families, {r['evaluations']} evaluations. " +
                 ("Every single change of the best ones was tried." if r["closed"] else "The budget ended before every change was tried."))
    return "\n".join(lines + [r["limits"]])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("problem", help="your own Python file. It is executed")
    parser.add_argument("--out")
    parser.add_argument("--budget", type=int, default=200_000, help="evaluations of the score")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    try:
        if args.out and Path(args.out).exists():
            raise ValueError(f"{args.out} exists already")
        found = hunt(runpy.run_path(args.problem)["problem"], args.budget, args.seed)
        if args.out:
            with open(args.out, "x", encoding="utf-8") as handle:
                json.dump(found, handle, indent=1, allow_nan=False)
                handle.write("\n")
        print(explain(found))
        return 1 if found["missing"] else 0
    except (OSError, ValueError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
