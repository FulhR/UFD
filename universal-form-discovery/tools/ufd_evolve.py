#!/usr/bin/env python3
"""Explainable evolution: breed formulations, keep every parent, explain the winner.

The core (`evolve`) works on any problem that can create, change, combine and score a genome.
It records the parents and the edit behind every candidate, so a result comes with
  * its genealogy: the chain of edits from a founder to the winner,
  * its anatomy: what is lost when each part of the winner is removed,
  * a replay: every score in the chain is recomputed by `verify`.

`LawProblem` applies it to data. A genome is a small law  g(y) = c0 + c1*t1 + ... , where g is a change
of variable for the target and each t is a product of powers, or such a product times sin, cos, exp or log
of another one. Sums and differences of two variables can take the place of a variable, and terms can also sit in a
denominator: g(y) = (c0 + c1*t1 + ...) / (1 + d1*s1 + ...). Both extensions can be switched off with nested=False.
Coefficients are solved by least squares, never guessed. Shorter laws win when they explain the data equally.

A recovered law is a description of the supplied data. It is not proof of causality, novelty or physical truth.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
import time
from fractions import Fraction
from heapq import nlargest
from itertools import combinations, product, zip_longest
from operator import mul
from pathlib import Path
from typing import Any

SCHEMA = "ufd.evolve.law.v1"
MAX_BUDGET = 200_000
MAX_ROWS = 5000
MAX_VARIABLES = 8
LINKS = ("identity", "log", "square", "reciprocal", "inverse_square")
NESTED_LINKS = LINKS + ("sine", "exponential")
QUOTIENT_LINKS = ("identity", "square")  # the quotient of two sums already includes its reciprocal
FUNCTIONS = {"sin": math.sin, "cos": math.cos, "exp": math.exp, "log": math.log}
WRAPPERS = tuple(FUNCTIONS)
POWERS = tuple(Fraction(*p) for p in ((1, 1), (-1, 1), (2, 1), (-2, 1), (1, 2), (-1, 2), (3, 1), (-3, 1), (3, 2), (-3, 2),
                                       (4, 1), (-4, 1), (1, 3), (2, 3), (-1, 3), (-2, 3)))
SCALES = (1.0, -1.0, 0.5, -0.5, 2.0, -2.0, math.pi, 2 * math.pi)
SIMPLE_TERMS = 90  # size of each half of the dictionary used by guided children
DENOMINATORS = 60  # products, and as many functions, also offered below the line
NESTED_TERMS = (240, 80, 180, 80)  # products, functions, products with functions, sums and differences
BEAM = 120  # sets of terms kept while they grow one term at a time
BELOW_BEAM = 4  # the same for each term below the line
GROWN = 8  # sets of each size that become founders
STARTS = 12  # founders grown under each change of variable
PLAIN_TERMS = 4  # terms of the grammar without nested formulas, which is searched first
EXACT = 1e-18  # normalized squared error on rows never used at which the wider grammar is not needed
SCORE_FLOOR = 1e-12  # normalized squared error below which a law counts as exact


# ---------------------------------------------------------------- generic core

def evolve(problem: Any, budget: int, seed: int = 0, population: int = 24, injection: float = 0.15,
           crossover: float = 0.3, patience: int = 0, target: float | None = None) -> dict[str, Any]:
    """Minimize problem.score. Duplicate genomes are rejected before they cost an evaluation.

    problem supplies founder(rng), mutate(rng, genome), crossover(rng, a, b), score(genome) and optionally
    founders() and niche(genome). founders yields (genome, description, parent genomes...) and may look at the
    scores already returned, which lets a problem run its own systematic search first. mutate and crossover
    return (genome, description). score may return math.inf.
    Genomes of different niches never compete for survival, so a slow but better view is not wiped out early.
    patience > 0 starts a fresh population after that many evaluations without progress in the current one.
    """
    if budget < 1 or population < 2:
        raise ValueError("budget must be positive and population at least 2")
    rng = random.Random(seed)
    records: list[dict[str, Any]] = []
    where: dict[Any, int] = {}
    niche = getattr(problem, "niche", lambda genome: 0)
    pools: dict[Any, list[int]] = {}
    started = time.perf_counter()
    queue = iter(getattr(problem, "founders", lambda: [])())
    best = -1
    epoch_best, epoch_start, restarts, duplicates = math.inf, 0, 0, 0
    rank = lambda i: (records[i]["score"], i)

    def parent() -> int:
        if len(pools) > 1 and rng.random() < 0.5:
            pool = pools[rng.choice(sorted(pools, key=repr))]
        else:
            pool = pools[min(pools, key=lambda k: min(map(rank, pools[k])))]
        return min((rng.choice(pool) for _ in range(3)), key=rank)

    attempts, limit = 0, budget * 50
    while len(records) < budget and attempts < limit:
        attempts += 1
        given = next(queue, None)
        if given is not None:
            genome, edit = given[:2]
            parents = tuple(where[g] for g in given[2:] if g in where)
        elif sum(map(len, pools.values())) < population or rng.random() < injection:
            genome, parents, edit = problem.founder(rng), (), "random founder"
        else:
            a = parent()
            if rng.random() < crossover:
                b = parent()
                genome, edit = problem.crossover(rng, records[a]["genome"], records[b]["genome"])
                parents = (a, b)
            else:
                genome, edit = problem.mutate(rng, records[a]["genome"])
                parents = (a,)
        if genome in where:
            duplicates += 1
            continue
        score = problem.score(genome)
        index = where[genome] = len(records)
        records.append({"genome": genome, "parents": parents, "edit": edit, "score": score})
        if math.isfinite(score):
            pool = pools.setdefault(niche(genome), [])
            pool.append(index)
            if len(pool) > 2 * population:
                pool[:] = sorted(pool, key=rank)[:population]
            if best < 0 or score < records[best]["score"]:
                best = index
            if score < epoch_best:
                epoch_best, epoch_start = score, index
        if target is not None and best >= 0 and records[best]["score"] <= target:
            break
        if patience and index - epoch_start >= patience:
            pools, epoch_best, epoch_start = {}, math.inf, index
            restarts += 1
    if best < 0:
        raise ValueError("no candidate could be evaluated; check the data and the bounds")
    return {"records": records, "best": best, "evaluations": len(records), "duplicates_skipped": duplicates,
            "restarts": restarts, "seconds": time.perf_counter() - started}


def lineage(run: dict[str, Any]) -> list[int]:
    """Ancestors of the winner, following the better parent of each child, founder first."""
    records, index, chain = run["records"], run["best"], []
    while True:
        chain.append(index)
        parents = records[index]["parents"]
        if not parents:
            return chain[::-1]
        index = min(parents, key=lambda i: (records[i]["score"], i))


def explain(problem: Any, run: dict[str, Any]) -> dict[str, Any]:
    """Genealogy (how it was reached) and anatomy (why each part is there)."""
    records = run["records"]
    steps, previous = [], None
    for index in lineage(run):
        item = records[index]
        steps.append({"id": index, "parents": list(item["parents"]), "edit": item["edit"],
                      "form": problem.describe(item["genome"]), "genome": problem.encode(item["genome"]),
                      "score": item["score"], "gain": None if previous is None else previous - item["score"]})
        previous = item["score"]
    winner = records[run["best"]]
    anatomy = []
    for part, reduced in problem.ablate(winner["genome"]):
        score = problem.score(reduced)
        anatomy.append({"without": part, "form": problem.describe(reduced),
                        "score": score if math.isfinite(score) else None,
                        "loss": score - winner["score"] if math.isfinite(score) else None})
    return {"genealogy": steps, "anatomy": anatomy,
            "every_part_needed": all(a["loss"] is None or a["loss"] > 0 for a in anatomy)}


# ---------------------------------------------------------------- laws from data

def solve_least_squares(columns: list[list[float]], target: list[float]) -> list[float] | None:
    """Modified Gram-Schmidt with one reorthogonalization. None when the columns are dependent."""
    basis, upper = [], []
    residual = list(target)
    projections = []
    for column in columns:
        norm0 = math.sqrt(sum(v * v for v in column))
        if not 0 < norm0 < math.inf:
            return None
        work, row = list(column), [0.0] * len(basis)
        for _ in range(2):
            for k, q in enumerate(basis):
                dot = sum(a * b for a, b in zip(q, work))
                row[k] += dot
                work = [w - dot * a for w, a in zip(work, q)]
        norm = math.sqrt(sum(v * v for v in work))
        if norm <= 1e-9 * norm0:
            return None
        q = [v / norm for v in work]
        dot = sum(a * b for a, b in zip(q, residual))
        residual = [r - dot * a for r, a in zip(residual, q)]
        basis.append(q)
        upper.append(row + [norm])
        projections.append(dot)
    result = [0.0] * len(basis)
    for i in range(len(basis) - 1, -1, -1):
        total = projections[i] - sum(upper[j][i] * result[j] for j in range(i + 1, len(basis)))
        result[i] = total / upper[i][i]
    return result


def _monomial(row: list[float], powers: tuple[Fraction, ...]) -> float:
    value = 1.0
    for x, p in zip(row, powers):
        if p:
            value *= x ** p.numerator if p.denominator == 1 else x ** float(p)
    if isinstance(value, complex):
        raise ValueError("root of a negative number")
    return value


class LawProblem:
    """Genome: (link, (term, ...)). Term: (function or None, scale, inside powers, outside powers, below).

    A term means  prod x^outside * function(scale * prod x^inside), or prod x^inside without a function.
    Powers refer to the atoms: the variables, then their pairwise differences and sums when nested is true.
    A term below the line multiplies the transformed target, which keeps the fit linear in its coefficient.
    """

    def __init__(self, rows: list[list[float]], names: list[str], target: str = "y", max_terms: int = 5,
                 nested: bool = True):
        if not 1 <= len(names) <= MAX_VARIABLES or not 8 <= len(rows) <= MAX_ROWS:
            raise ValueError("a law needs 1 to 8 variables and 8 to 5000 rows")
        if any(len(row) != len(names) + 1 for row in rows):
            raise ValueError("every row must hold one value per variable followed by the target")
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for row in rows for v in row):
            raise ValueError("rows must contain finite numbers")
        self.width, self.target, self.nested = len(names), target, nested
        self.links = NESTED_LINKS if nested else LINKS
        self._pairs = list(combinations(range(len(names)), 2)) if nested else []
        self.names = list(names) + [f"({names[a]}{sign}{names[b]})" for sign in "-+" for a, b in self._pairs]
        rows = [[*self._atoms(r), r[-1]] for r in rows]
        self.train = [r for i, r in enumerate(rows) if i % 4 != 3]
        self.max_terms = max(1, min(max_terms, len(self.train) // 5))  # fewer rows per term would only memorize them
        self.holdout = [r for i, r in enumerate(rows) if i % 4 == 3]
        self.y = [float(r[-1]) for r in self.train]
        mean = sum(self.y) / len(self.y)
        self.variance = sum((v - mean) ** 2 for v in self.y)
        if self.variance <= 0:
            raise ValueError("the target is constant")
        self._simple: list[tuple[Any, list[float]]] | None = None
        self._gram: list[list[float]] | None = None
        self._offered: dict[str, list[tuple[Any, list[float]]]] = {}
        self.screened = 0  # pairs of terms compared in closed form, on top of the counted evaluations
        self._columns: dict[Any, list[float] | None] = {}
        self._targets: dict[str, list[float] | None] = {}

    # --- numeric meaning
    def _atoms(self, row: Any) -> list[float]:
        x = list(row[:self.width])
        return x + [x[a] - x[b] for a, b in self._pairs] + [x[a] + x[b] for a, b in self._pairs]

    @staticmethod
    def _term(term: Any, row: list[float]) -> float:
        wrapper, scale, powers, outside, _ = term
        value = _monomial(row, powers)
        if wrapper is None:
            return value
        return FUNCTIONS[wrapper](value * scale) * _monomial(row, outside)

    @staticmethod
    def _link(link: str, y: float) -> float:
        if link == "identity":
            return y
        if link == "log":
            return math.log(y)
        if link == "square":
            if y < 0:
                raise ValueError("negative target")
            return y * y
        if link == "inverse_square":
            if y <= 0:
                raise ValueError("the target must be positive")
            return 1.0 / (y * y)
        if link == "sine":
            if abs(y) > math.pi / 2:
                raise ValueError("the sine cannot be undone")
            return math.sin(y)
        if link == "exponential":
            return math.exp(y)
        return 1.0 / y

    @staticmethod
    def _unlink(link: str, value: float) -> float:
        if link == "identity":
            return value
        if link == "log":
            return math.exp(value)
        if link == "square":
            return math.sqrt(value)
        if link == "inverse_square":
            return 1.0 / math.sqrt(value)
        if link == "sine":
            return math.asin(value)
        if link == "exponential":
            return math.log(value)
        return 1.0 / value

    def _column(self, term: Any) -> list[float] | None:
        if term not in self._columns:
            try:
                column = [self._term(term, r) for r in self.train]
                self._columns[term] = column if all(map(math.isfinite, column)) else None
            except (ArithmeticError, ValueError):
                self._columns[term] = None
        return self._columns[term]

    def _seen(self, link: str, term: Any) -> list[float] | None:
        """The column of a term in the linear problem: below the line it carries the transformed target."""
        column = self._column(term[:4] + (False,))
        return column if column is None or not term[4] else list(map(mul, column, self._transformed(link)))

    def _transformed(self, link: str) -> list[float] | None:
        if link not in self._targets:
            try:
                self._targets[link] = [self._link(link, y) for y in self.y]
            except (ArithmeticError, ValueError):
                self._targets[link] = None
        return self._targets[link]

    def fit(self, genome: Any) -> list[float] | None:
        link, terms = genome
        target = self._transformed(link)
        if target is None:
            return None
        columns = [[1.0] * len(self.train)] + [self._seen(link, t) for t in terms]
        return None if any(c is None for c in columns) else solve_least_squares(columns, target)

    def _join(self, genome: Any, coefficients: list[float], values: list[float]) -> float:
        link, terms = genome
        above = coefficients[0] + sum(c * v for c, v, t in zip(coefficients[1:], values, terms) if not t[4])
        below = sum(c * v for c, v, t in zip(coefficients[1:], values, terms) if t[4])
        return self._unlink(link, above / (1.0 - below) if below else above)

    def predict(self, genome: Any, coefficients: list[float], row: Any) -> float:
        """The value of the law for one row of variables."""
        atoms = self._atoms(row)
        return self._join(genome, coefficients, [self._term(t, atoms) for t in genome[1]])

    def nmse(self, genome: Any, coefficients: list[float], rows: list[list[float]] | None = None) -> float:
        """Squared error in the original units, divided by the variance of the training target."""
        rows = self.train if rows is None else rows
        try:
            if rows is self.train:
                columns = [self._column(t[:4] + (False,)) for t in genome[1]]
                values = zip(*columns) if columns else [()] * len(rows)
            else:
                values = ([self._term(t, r) for t in genome[1]] for r in rows)
            total = sum((self._join(genome, coefficients, v) - r[-1]) ** 2 for v, r in zip(values, rows))
        except (ArithmeticError, ValueError):
            return math.inf
        return total / self.variance * len(self.train) / len(rows)

    # --- description length, in bits
    def structure_bits(self, genome: Any) -> float:
        link, terms = genome
        bits = 0.0 if link == "identity" else 2.0
        for wrapper, scale, powers, outside, below in terms:
            bits += 2.0 + (4.0 if wrapper else 0.0) + (0.0 if abs(scale) == 1 else 2.0 if scale in SCALES else 12.0)
            bits += sum(1.0 + abs(p.numerator) + 2.0 * (p.denominator - 1) for p in powers + outside if p) + below
            bits += sum(1.0 for p in powers[self.width:] + outside[self.width:] if p)  # a sum or difference is one more step
        return bits

    def score(self, genome: Any) -> float:
        coefficients = self.fit(genome)
        if coefficients is None:
            return math.inf
        error = self.nmse(genome, coefficients)
        if not math.isfinite(error):
            return math.inf
        n = len(self.train)
        return 0.5 * n * math.log2(error + SCORE_FLOOR) + 0.5 * len(coefficients) * math.log2(n) + self.structure_bits(genome)

    # --- variation
    def _power(self, rng: random.Random) -> Fraction:
        return rng.choices(POWERS, [1 / (i + 1) for i in range(len(POWERS))])[0]

    def _powers(self, rng: random.Random, fewest: int) -> tuple[Fraction, ...]:
        d = self.width
        powers = [Fraction(0)] * len(self.names)
        for i in rng.sample(range(d), rng.randint(fewest, d)):
            powers[i] = self._power(rng)
        if self._pairs and rng.random() < 0.2:
            powers[rng.randrange(d, len(powers))] = self._power(rng)
        return tuple(powers)

    def _new_term(self, rng: random.Random) -> Any:
        wrapper = rng.choices((None,) + WRAPPERS, [8, 1, 1, 1, 1])[0]
        if wrapper is None:
            return self._plain(self._powers(rng, 1))
        return (wrapper, rng.choice(SCALES), self._powers(rng, 1), self._powers(rng, 0), False)

    def _plain(self, powers: Any) -> Any:
        powers = tuple(powers)
        return (None, 1.0, powers + (Fraction(0),) * (len(self.names) - len(powers)), (Fraction(0),) * len(self.names), False)

    def _link_choice(self, rng: random.Random) -> str:
        return rng.choices(self.links, [4] + [1] * (len(self.links) - 1))[0]

    @staticmethod
    def _make(link: str, terms: Any) -> Any:
        if link not in QUOTIENT_LINKS:
            terms = [t[:4] + (False,) for t in terms]
        return (link, tuple(sorted(set(terms), key=repr)))

    def founders(self) -> list[Any]:
        """Simplest first: under every change of variable, the best short laws of the grammar, then their extensions."""
        lines = [(g, "founder: the straight line of the logarithms, with rounded powers") for g in self._power_laws()]
        views = []
        for link in self.links:
            rest = self._remaining(link, [])
            if rest is None:
                continue
            out: list[Any] = []
            views.append(out)
            simple = self._directions(link)
            follow = [sum(map(mul, column, rest)) for _, column in simple]
            view = self._link_text(link)
            if self.nested and self.max_terms > 1:
                sets, compared = self._grow_sets(link, follow)
                for chosen in sets:
                    out.append((self._make(link, [simple[i][0] for i in chosen]),
                                f"founder: among the best sets of {len(chosen)} terms for {view}, {compared} compared"))
            starts = [([simple[i][0]], f"founder: simple term that best follows {view}")
                      for i in nlargest(STARTS, range(len(simple)), key=lambda i: abs(follow[i]))]
            pairs, compared = self._best_pairs(follow) if self.max_terms > 1 and not self.nested else ([], 0)
            if pairs:
                starts += [([simple[i][0], simple[j][0]], f"founder: best pair for {view} among {compared} pairs")
                           for i, j in pairs]
            waves = [t for t, _ in simple if t[0] in ("sin", "cos", "exp") and not t[4]] if link in ("identity", "log") else []
            tuned = [self._tuned(link, [], t) for t in waves]
            tuned = [(abs(sum(map(mul, c, rest))), repr(t), t) for t in tuned if (c := self._direction(link, t))]
            starts += [([t], f"founder: function whose tuned constant best follows {view}")
                       for _, _, t in nlargest(STARTS, tuned)]
            for terms, label in starts:
                out.append((self._make(link, terms), label))
                while len(terms) < min(3, self.max_terms):
                    terms = terms + [self._guided_term(None, link, terms, 1)]
                    out.append((self._make(link, terms), label + ", extended with what follows the remaining error"))
        if self.nested:  # take turns, so that a small budget still tries every change of variable
            return lines + [item for turn in zip_longest(*views) for item in turn if item]
        return lines + [item for out in views for item in out]

    def _products(self, link: str) -> list[list[float]]:
        """Inner products between all the terms offered for a link. Those above the line are shared by all links."""
        directions, shared = self._directions(link), len(self._simple_directions())
        if self._gram is None:
            self._gram = self._table([c for _, c in directions[:shared]], [], 0)
        return self._gram if len(directions) == shared else self._table([c for _, c in directions], self._gram, shared)

    @staticmethod
    def _table(columns: list[list[float]], known: list[list[float]], start: int) -> list[list[float]]:
        size = len(columns)
        gram = [row + [0.0] * (size - start) for row in known] + [[0.0] * size for _ in range(start, size)]
        for i in range(start, size):
            row, column = gram[i], columns[i]
            for j in range(i + 1):
                row[j] = gram[j][i] = sum(map(mul, column, columns[j]))
        return gram

    def _best_pairs(self, follow: list[float], keep: int = STARTS, gram: Any = None) -> tuple[list[tuple[int, int]], int]:
        """Exact search over every pair of simple terms.

        With centered unit columns u, v and target y, the part of y explained by the pair is
        ((u.y)^2 + (v.y)^2 - 2 (u.y)(v.y)(u.v)) / (1 - (u.v)^2), so a pair costs one table lookup and a few products.
        """
        gram = gram or self._products("log")

        def pairs() -> Any:
            for i, a in enumerate(follow):
                square = a * a
                for j, b, g in zip(range(i), follow, gram[i]):
                    if -0.999999 < g < 0.999999:
                        yield (square + b * b - 2 * a * b * g) / (1 - g * g), i, j

        compared = len(follow) * (len(follow) - 1) // 2
        self.screened += compared
        return [(i, j) for _, i, j in nlargest(keep, pairs())], compared

    def _grow_sets(self, link: str, follow: list[float]) -> tuple[list[tuple[int, ...]], int]:
        """Best single terms and pairs, then larger sets that grow one term at a time, all in closed form.

        For every set the search keeps, for each candidate term u, what is left of u.y and u.u after removing the
        terms of the set. The squared first number over the second is exactly what u would add.
        Each term below the line heads its own small search. In a common one, sets with several of them crowd out the
        rest, because the target on both sides fits anything roughly.
        """
        gram, size = self._products(link), len(self._simple_directions())
        above = follow[:size]
        found = [(i,) for i in nlargest(STARTS, range(len(follow)), key=lambda i: abs(follow[i]))]
        pairs, compared = self._best_pairs(above, BEAM, gram)
        found += pairs[:STARTS]

        def add(state: Any, j: int) -> Any:
            chosen, left, room, basis, explained = state
            if j < size:
                axis, own, rest = gram[j], room[j], left[j]
            else:  # only ever the first term of its set
                axis, own, rest = gram[j][:size], 1.0, follow[j]
            root = math.sqrt(own)
            for q in basis:
                factor = q[j]
                axis = [a - factor * b for a, b in zip(axis, q)]
            axis = [a / root for a in axis]
            step = rest / root
            return (chosen + (j,), [a - step * b for a, b in zip(left, axis)],
                    [a - b * b for a, b in zip(room, axis)], basis + [axis], explained + step * step)

        empty = ((), above, [1.0] * size, [], 0.0)
        searches = [([add(add(empty, i), j) for i, j in pairs], BEAM)]
        searches += [([add(empty, j)], BELOW_BEAM) for j in range(size, len(follow))]
        bests: dict[int, list[tuple[float, tuple[int, ...]]]] = {}
        for beam, width in searches:
            for depth in range(len(beam[0][0]) + 1 if beam else 0, self.max_terms + 1):
                grown: dict[tuple[int, ...], tuple[float, int, int]] = {}
                for at, (chosen, left, room, _, explained) in enumerate(beam):
                    gains = [a * a / b if b > 1e-9 else 0.0 for a, b in zip(left, room)]
                    compared += size
                    for k in nlargest(6, range(size), key=gains.__getitem__):
                        if gains[k] and k not in chosen:
                            grown.setdefault(tuple(sorted(chosen + (k,))), (explained + gains[k], at, k))
                best = sorted(grown.values(), key=lambda g: (-g[0], g[1:]))[:width]
                bests.setdefault(depth, []).extend((e, beam[at][0] + (k,)) for e, at, k in best[:GROWN])
                if depth < self.max_terms:
                    beam = [add(beam[at], k) for _, at, k in best]
        for depth in sorted(bests):
            found += [chosen for _, chosen in nlargest(2 * GROWN, bests[depth])]
        return found, compared

    def _power_laws(self) -> list[Any]:
        """If all the data are positive, y = c * prod x^p is a straight line in logarithms: solve it, then round p."""
        d = self.width
        negative = self.nested and max(self.y) < 0
        if any(v <= 0 for r in self.train for v in (*r[:d], -r[-1] if negative else r[-1])):
            return []
        logs = [[1.0] * len(self.train)] + [[math.log(r[i]) for r in self.train] for i in range(d)]
        solved = solve_least_squares(logs, [math.log(abs(y)) for y in self.y])
        if solved is None or any(abs(p) > 6 for p in solved[1:]):
            return []
        powers = tuple(Fraction(p).limit_denominator(4) for p in solved[1:])
        return [self._make("identity", [self._plain(powers)])] if any(powers) else []

    @staticmethod
    def niche(genome: Any) -> str:
        return genome[0]

    def _direction(self, link: str, term: Any) -> list[float] | None:
        """The column of a term, centered and scaled to length one."""
        column = self._seen(link, term)
        if column is None:
            return None
        mean = sum(column) / len(column)
        centered = [v - mean for v in column]
        norm = math.sqrt(sum(map(mul, centered, centered)))
        return [v / norm for v in centered] if 1e-9 * abs(mean) < norm < math.inf else None

    def _directions(self, link: str) -> list[tuple[Any, list[float]]]:
        """The simple terms and, where a quotient makes sense, the shortest ones below the line too."""
        if link not in self._offered:
            offered = self._simple_directions()
            if self.nested and link in QUOTIENT_LINKS:
                short = sorted((t for t, _ in offered if not any(t[3])), key=lambda t: (self._length(t), repr(t)))
                waves = sorted((t for t in short if t[0]), key=lambda t: t[0] != "exp")  # 1/(exp(a/b) - 1) is common
                below = [t for t in short if t[0] is None][:DENOMINATORS] + waves[:DENOMINATORS]
                below = [t[:4] + (True,) for t in below]
                offered = offered + [(t, c) for t in below if (c := self._direction(link, t)) is not None]
            self._offered[link] = offered
        return self._offered[link]

    def _simple_directions(self) -> list[tuple[Any, list[float]]]:
        """The shortest terms of the grammar, products of powers first."""
        if self._simple is None:
            d, pad = self.width, (Fraction(0),) * (len(self.names) - self.width)
            zero = (Fraction(0),) * d
            bases = POWERS[:6] + ((Fraction(3), Fraction(4)) if self.nested else ())
            small = [zero[:i] + (p,) + zero[i + 1:] for i in range(d) for p in bases]
            products = {tuple(a + b for a, b in zip(x, y)) for x in small + [zero] for y in small} - {zero}
            if d > 2:
                products |= {tuple(Fraction(s if i in c else 0) for i in range(d)) for c in combinations(range(d), 3)
                             for s in (1, 2)}
                if self.nested:
                    products |= {tuple(Fraction(signs[c.index(i)] if i in c else 0) for i in range(d))
                                 for c in combinations(range(d), 3) for signs in product((1, -1), repeat=3)}
            plain = [self._plain(p) for p in products]
            inner = [p for p in products if sum(1 for q in p if q) <= 2 and all(abs(q) in (0, 1, 2) for q in p)]
            wrapped = [(w, k, p + pad, zero + pad, False) for w in WRAPPERS for k in ((1.0,) if w in ("sin", "cos", "log") else (1.0, -1.0))
                       for p in inner]
            outer = [(w, 1.0, a + pad, b + pad, False) for w in ("sin", "cos") for a in small if max(a) == 1 for b in small if max(b) in (1, 2)]
            for a, b in combinations(range(d), 2):
                for q in (Fraction(1), Fraction(1, 2)):
                    pair = tuple(q if i in (a, b) else Fraction(0) for i in range(d))
                    outer += [("cos", 1.0, x + pad, pair + pad, False) for x in small if max(x) == 1]
            quota = (SIMPLE_TERMS, SIMPLE_TERMS // 2, SIMPLE_TERMS // 2)
            if self.nested:
                quota = NESTED_TERMS
                pairs_of = [p for p in products if sorted(map(abs, p))[-2:] == [1, 1] and sum(map(abs, p)) == 2] if d > 1 else []
                triples = [p for p in products if sum(1 for q in p if q) == 3 and max(map(abs, p)) == 1]
                wrapped += [("exp", k, p + pad, zero + pad, False) for k in (2.0, -2.0) for p in inner]
                wrapped += [("exp", k, p + pad, zero + pad, False) for k in (1.0, -1.0) for p in triples]
                fronts = [x for x in small if max(x) == 1] + [p for p in pairs_of if min(p) >= 0]
                outer += [(w, k, p + pad, x + pad, False) for w, k in (("cos", 1.0), ("cos", 2.0), ("sin", 1.0), ("log", 1.0))
                          for p in pairs_of for x in fronts]
                outer += [("exp", k, p + pad, x + pad, False) for k in (1.0, -1.0) for p in inner if sum(map(abs, p)) <= 2
                          for x in fronts]
            key = lambda t: (self.structure_bits(("identity", (t,))), repr(t))
            order = (lambda t: (self._length(t), repr(t))) if self.nested else key
            chosen = (sorted(set(plain), key=order)[:quota[0]] + sorted(set(wrapped), key=order)[:quota[1]]
                      + sorted(set(outer), key=order)[:quota[2]])
            if self._pairs:
                chosen += sorted(self._composite_terms(small), key=key)[:quota[3]]
            pairs = [(t, self._direction("identity", t)) for t in chosen]
            self._simple = [(t, c) for t, c in pairs if c is not None]
        return self._simple

    @staticmethod
    def _length(term: Any) -> int:
        """Powers of one common size count once: a*b/c and (a*b)^2 are shorter than a*b^2."""
        powers = [abs(p) for p in term[2] + term[3] if p]
        sizes = sum(2 * p.numerator + 3 * (p.denominator - 1) for p in set(powers))
        return len(powers) + sizes + 2 * (abs(term[1]) != 1)

    def _composite_terms(self, small: list[tuple[Fraction, ...]]) -> list[Any]:
        """Powers, products and waves of the sum or the difference of two variables."""
        size, out = len(self.names), []
        for i in range(self.width, size):
            atom = lambda p: tuple(Fraction(p if k == i else 0) for k in range(size))
            out += [self._plain(atom(p)) for p in (1, 2, -1, -2)]
            out += [(w, 1.0, atom(1), (Fraction(0),) * size, False) for w in ("sin", "cos")]
            for x in small:
                if max(x) == 1:
                    padded = x + (Fraction(0),) * (size - len(x))
                    out += [self._plain(tuple(a + b for a, b in zip(atom(p), padded))) for p in (1, 2)]
                    out.append(("cos", 1.0, atom(1), padded, False))
            for a, b in combinations(range(self.width), 2):
                both = tuple(Fraction(k in (a, b)) for k in range(size))
                out.append(("cos", 1.0, atom(1), both, False))
        return out

    def _remaining(self, link: str, kept: list[Any]) -> list[float] | None:
        """What the kept terms leave unexplained, in the units of the link."""
        columns = [self._seen(link, t) for t in kept] if self._transformed(link) else []
        fitted = self.fit((link, tuple(kept)))
        if fitted is None:
            return None
        rest = [y - fitted[0] for y in self._targets[link]]
        for c, column in zip(fitted[1:], columns):
            rest = [a - c * b for a, b in zip(rest, column)]
        return rest

    def _guided_term(self, rng: random.Random, link: str, kept: list[Any], width: int = 3) -> Any:
        """One of the few simple terms that best follow what the kept terms leave unexplained."""
        rest = self._remaining(link, kept)
        if rest is None:
            return self._new_term(rng)
        directions = self._directions(link)
        ranked = nlargest(width, ((abs(sum(map(mul, column, rest))), i)
                                  for i, (term, column) in enumerate(directions) if term not in kept))
        if not ranked:
            return self._new_term(rng)
        choice = 0 if width == 1 else min(int(rng.expovariate(4 / (width + 1))), len(ranked) - 1)
        return directions[ranked[choice][1]][0]

    def _tuned(self, link: str, kept: list[Any], term: Any) -> Any:
        """Set the inner constant of a function where it best follows the remaining error."""
        rest = self._remaining(link, kept)
        if rest is None:
            return term
        wrapper, scale, powers, outside, below = term
        try:
            inside = [_monomial(r, powers) for r in self.train]
            weight = [_monomial(r, outside) for r in self.train]
            if below:
                weight = list(map(mul, weight, self._targets[link]))
        except (ArithmeticError, ValueError):
            return term
        function, n, sign = FUNCTIONS[wrapper], len(rest), -1.0 if scale < 0 else 1.0

        def match(k: float) -> float:
            try:
                column = [function(sign * k * a) * b for a, b in zip(inside, weight)]
            except (ArithmeticError, ValueError):
                return -1.0
            mean = sum(column) / n
            centered = [v - mean for v in column]
            norm = math.sqrt(sum(map(mul, centered, centered)))
            return abs(sum(map(mul, centered, rest))) / norm if 0 < norm < math.inf else -1.0

        grid = [0.1 * 1.12 ** i for i in range(48)]
        center = max(range(48), key=lambda i: match(grid[i]))
        low, high = grid[center] / 1.12, grid[center] * 1.12
        for _ in range(32):
            a, b = low + 0.382 * (high - low), low + 0.618 * (high - low)
            low, high = (low, b) if match(a) >= match(b) else (a, high)
        return (wrapper, sign * (low + high) / 2, powers, outside, below)

    def founder(self, rng: random.Random) -> Any:
        link = self._link_choice(rng)
        if rng.random() < 0.5:
            return self._make(link, [self._new_term(rng) for _ in range(rng.randint(1, min(2, self.max_terms)))])
        terms: list[Any] = []
        for size in range(rng.randint(1, min(3, self.max_terms))):
            terms.append(self._guided_term(rng, link, terms, 3 if size else 12))
        return self._make(link, terms)

    def mutate(self, rng: random.Random, genome: Any) -> tuple[Any, str]:
        link, terms = genome
        terms = list(terms)
        moves = ["power", "power", "power", "wrap", "link", "new", "replace"]
        if len(terms) < self.max_terms:
            moves += ["add", "add", "guided"]
        if len(terms) > 1:
            moves += ["drop"]
        k = rng.randrange(len(terms))
        wrapper, scale, powers, outside, below = terms[k]
        if wrapper:
            moves += ["scale", "tune", "tune"]
        if self.nested and link in QUOTIENT_LINKS:
            moves += ["side"]
        move = rng.choice(moves)
        old = self._term_text(terms[k])
        if move == "link":
            new = rng.choice([v for v in self.links if v != link])
            return self._make(new, terms), f"look at {self._link_text(new)} instead of {self._link_text(link)}"
        if move == "side":
            terms[k] = terms[k][:4] + (not below,)
            return self._make(link, terms), f"move {old} {'above' if below else 'below'} the line"
        if move == "drop":
            del terms[k]
            return self._make(link, terms), f"drop {old}"
        if move == "add":
            term = self._new_term(rng)
            return self._make(link, terms + [term]), f"add {self._term_text(term)}"
        if move == "guided":
            term = self._guided_term(rng, link, terms)
            return self._make(link, terms + [term]), f"add {self._term_text(term)}, which follows the remaining error"
        if move == "replace":
            kept = terms[:k] + terms[k + 1:]
            term = self._guided_term(rng, link, kept)
            return (self._make(link, kept + [term]),
                    f"replace {old} by {self._term_text(term)}, which follows the remaining error")
        if move == "new":
            terms[k] = self._new_term(rng)
        elif move == "wrap":
            new = rng.choice([w for w in (None,) + WRAPPERS if w != wrapper] + ([wrapper] if wrapper else []))
            terms[k] = (new, rng.choice(SCALES), powers, outside, below) if new else self._plain(powers)[:4] + (below,)
        elif move == "tune" and wrapper != "log":
            terms[k] = self._tuned(link, terms[:k] + terms[k + 1:], terms[k])
        elif move in ("scale", "tune"):
            step = math.exp(rng.gauss(0, 1) * 10 ** rng.uniform(-4, 0))
            terms[k] = (wrapper, rng.choice(SCALES) if rng.random() < 0.3 else scale * step, powers, outside, below)
        elif wrapper and rng.random() < 0.5:
            i = self._slot(rng)
            value = Fraction(0) if outside[i] and rng.random() < 0.35 else self._power(rng)
            terms[k] = (wrapper, scale, powers, outside[:i] + (value,) + outside[i + 1:], below)
        else:
            i = self._slot(rng)
            changed = list(powers)
            changed[i] = Fraction(0) if changed[i] and rng.random() < 0.35 else self._power(rng)
            if not any(changed):
                changed[i] = Fraction(1)
            terms[k] = (wrapper, scale, tuple(changed), outside, below)
        return self._make(link, terms), f"change {old} into {self._term_text(terms[k])}"

    def _slot(self, rng: random.Random) -> int:
        """A variable, or now and then one of the sums and differences."""
        if self._pairs and rng.random() < 0.25:
            return rng.randrange(self.width, len(self.names))
        return rng.randrange(self.width)

    def crossover(self, rng: random.Random, a: Any, b: Any) -> tuple[Any, str]:
        union = sorted(set(a[1]) | set(b[1]), key=repr)
        size = rng.randint(1, min(self.max_terms, len(union)))
        return self._make(rng.choice((a[0], b[0])), rng.sample(union, size)), "combine the terms of two parents"

    def ablate(self, genome: Any) -> list[tuple[str, Any]]:
        link, terms = genome
        out = []
        if link != "identity":
            out.append((f"the change of variable {self._link_text(link)}", self._make("identity", terms)))
        for k, term in enumerate(terms):
            rest = terms[:k] + terms[k + 1:]
            text = self._term_text(term)
            if rest:
                out.append((f"the term {text}", self._make(link, rest)))
            if term[0]:
                out.append((f"the function {term[0]} in {text}",
                            self._make(link, rest + (self._plain(tuple(a + b for a, b in zip(term[2], term[3])))[:4] + (term[4],),))))
            for slot, fewest in ((2, 1), (3, 0)):
                for i, p in enumerate(term[slot]):
                    if p and sum(1 for q in term[slot] if q) > fewest:
                        cut = list(term)
                        cut[slot] = term[slot][:i] + (Fraction(0),) + term[slot][i + 1:]
                        where = f" inside {term[0]}" if term[0] and slot == 2 else ""
                        out.append((f"{self.names[i]}{where} in {text}", self._make(link, rest + (tuple(cut),))))
        return out

    # --- text and storage
    def _link_text(self, link: str) -> str:
        return {"identity": self.target, "log": f"log({self.target})", "square": f"{self.target}^2",
                "reciprocal": f"1/{self.target}", "inverse_square": f"1/{self.target}^2",
                "sine": f"sin({self.target})", "exponential": f"exp({self.target})"}[link]

    def _term_text(self, term: Any) -> str:
        wrapper, scale, powers, outside, _ = term
        powers_text = lambda ps: "*".join(n if p == 1 else f"{n}^{p}" if p.denominator == 1 and p > 0 else f"{n}^({p})"
                                          for n, p in zip(self.names, ps) if p)
        text = powers_text(powers) or "1"
        if wrapper is None:
            return text
        return (powers_text(outside) + "*" if any(outside) else "") + f"{wrapper}({'' if scale == 1 else '-' if scale == -1 else format(scale, '.6g') + '*'}{text})"

    def describe(self, genome: Any) -> str:
        link, terms = genome
        coefficients = self.fit(genome)
        if coefficients is None:
            return f"{self._link_text(link)} ~ " + " + ".join(["1"] + [self._term_text(t) for t in terms])
        size = max(abs(v) for v in self._targets[link]) or 1.0
        above, below = [], []
        for c, t in zip(coefficients, (None,) + tuple(terms)):
            scale = size if t is None else size / (max(abs(v) for v in self._seen(link, t)) or 1.0)
            if abs(c) > 1e-7 * scale:
                (below if t and t[4] else above).append(format(-c if t and t[4] else c, ".6g")
                                                        + ("" if t is None else "*" + self._term_text(t)))
        text = " + ".join(above) or "0"
        return f"{self._link_text(link)} = " + (f"({text}) / (1 + {' + '.join(below)})" if below else text)

    @staticmethod
    def encode(genome: Any) -> Any:
        return {"link": genome[0], "terms": [{"function": w, "scale": s, "powers": [str(p) for p in ps],
                                              "outside": [str(p) for p in os], "below": b} for w, s, ps, os, b in genome[1]]}

    @classmethod
    def decode(cls, value: Any) -> Any:
        if value["link"] not in NESTED_LINKS or any(t["function"] not in (None,) + WRAPPERS for t in value["terms"]):
            raise ValueError("unknown link or function")
        return cls._make(value["link"], [(t["function"], float(t["scale"]), tuple(Fraction(p) for p in t["powers"]),
                                          tuple(Fraction(p) for p in t["outside"]), bool(t["below"]))
                                         for t in value["terms"]])


# ---------------------------------------------------------------- artifact and command line

def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def normalize_spec(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("the specification must be a JSON object")
    unknown = set(raw) - {"name", "variables", "target", "rows", "budget", "seed", "population", "max_terms"}
    if unknown:
        raise ValueError("unknown fields: " + ", ".join(sorted(unknown)))
    spec = {"name": raw.get("name", "law"), "variables": raw.get("variables"), "target": raw.get("target", "y"),
            "rows": raw.get("rows"), "budget": raw.get("budget", 5000), "seed": raw.get("seed", 0),
            "population": raw.get("population", 24), "max_terms": raw.get("max_terms", 5)}
    if (not isinstance(spec["variables"], list) or not all(isinstance(v, str) and v for v in spec["variables"])
            or len(set(spec["variables"])) != len(spec["variables"]) or not isinstance(spec["rows"], list)
            or not all(isinstance(r, list) for r in spec["rows"])):
        raise ValueError("variables must be distinct names and rows must be a list of lists")
    for key, low, high in (("budget", 1, MAX_BUDGET), ("population", 2, 1000), ("max_terms", 1, 6), ("seed", 0, 2**63)):
        value = spec[key]
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            raise ValueError(f"{key} must be an integer from {low} to {high}")
    return spec


def search_law(rows: list[list[float]], names: list[str], budget: int, seed: int = 0, target: str = "y",
               max_terms: int = 5, population: int = 24) -> tuple[LawProblem, dict[str, Any]]:
    """Search the grammar without nested formulas first and widen it only if no exact law appears there.

    Quotients imitate simple laws closely, for example 1/(1 - exp(u)) follows 1/u, and in a common search the
    imitation crowds out the simple law. The narrow grammar gets three quarters of the budget. The better score wins.
    """
    wide = budget // 4
    options, spent = [], 0
    for nested, share in ((False, budget - wide), (True, wide)):
        if not share:
            continue
        problem = LawProblem(rows, names, target, max_terms if nested else min(max_terms, PLAIN_TERMS), nested)
        run = evolve(problem, share, seed, population, patience=max(200, budget // 5))
        spent += run["evaluations"]
        best = run["records"][run["best"]]
        options.append((best["score"], len(options), problem, run))
        if problem.nmse(best["genome"], problem.fit(best["genome"]), problem.holdout) < EXACT:
            break
    _, _, problem, run = min(options, key=lambda option: option[:2])
    return problem, run | {"evaluations": spent, "seconds": sum(o[3]["seconds"] for o in options),
                           "screened": sum(o[2].screened for o in options)}


def run_law(raw: dict[str, Any]) -> dict[str, Any]:
    spec = normalize_spec(raw)
    problem, run = search_law(spec["rows"], spec["variables"], spec["budget"], spec["seed"], spec["target"],
                              spec["max_terms"], spec["population"])
    genome = run["records"][run["best"]]["genome"]
    coefficients = problem.fit(genome)
    holdout = problem.nmse(genome, coefficients, problem.holdout)
    explanation = explain(problem, run)
    artifact = {
        "schema": SCHEMA, "spec": spec,
        "law": problem.describe(genome), "genome": problem.encode(genome), "coefficients": coefficients,
        "train_nmse": problem.nmse(genome, coefficients), "holdout_nmse": holdout if math.isfinite(holdout) else None,
        "score_bits": run["records"][run["best"]]["score"], "evaluations": run["evaluations"], "screened_pairs": run["screened"],
        "nested": problem.nested,
        "duplicates_skipped": run["duplicates_skipped"], "restarts": run["restarts"], "explanation": explanation,
        "limits": "Describes the supplied rows. Not proof of cause, novelty or validity outside their range.",
    }
    artifact["sha256"] = _digest(artifact)
    artifact["microseconds_per_candidate"] = round(1e6 * run["seconds"] / run["evaluations"], 1)
    return artifact


def verify_law(artifact: dict[str, Any], replay: bool = True) -> list[str]:
    """Recompute every score in the genealogy and, unless told otherwise, repeat the whole search."""
    issues = []
    body = {k: v for k, v in artifact.items() if k not in ("sha256", "microseconds_per_candidate")}
    try:
        if _digest(body) != artifact["sha256"]:
            issues.append("the content does not match its digest")
        spec = normalize_spec(artifact["spec"])
        terms = spec["max_terms"] if artifact["nested"] else min(spec["max_terms"], PLAIN_TERMS)
        problem = LawProblem(spec["rows"], spec["variables"], spec["target"], terms, artifact["nested"])
        previous = None
        for step in artifact["explanation"]["genealogy"]:
            score = problem.score(LawProblem.decode(step["genome"]))
            if not math.isclose(score, step["score"], rel_tol=1e-9, abs_tol=1e-6):
                issues.append(f"candidate {step['id']} has a different score")
            if previous is not None and not math.isclose(previous - score, step["gain"], rel_tol=1e-9, abs_tol=1e-6):
                issues.append(f"candidate {step['id']} has a different gain")
            previous = score
        if artifact["explanation"]["genealogy"][-1]["genome"] != artifact["genome"]:
            issues.append("the genealogy does not end at the reported law")
        if replay and not issues and run_law(artifact["spec"])["sha256"] != artifact["sha256"]:
            issues.append("repeating the search gives a different result")
    except (KeyError, TypeError, ValueError, IndexError, ArithmeticError) as error:
        issues.append(f"malformed artifact: {error}")
    return issues


def story(artifact: dict[str, Any]) -> str:
    """The explanation in plain sentences."""
    steps = artifact["explanation"]["genealogy"]
    lines = [f"Law: {artifact['law']}", "", "How it was reached:"]
    for step in steps:
        change = "" if step["gain"] is None else f"  [{step['gain']:+.1f} bits]"
        lines.append(f"  #{step['id']} {step['edit']}: {step['form']}{change}")
    lines += ["", "Why each part is there (bits lost without it):"]
    for part in artifact["explanation"]["anatomy"]:
        lines.append(f"  {part['without']}: " + ("cannot be fitted" if part["loss"] is None else f"{part['loss']:.1f}"))
    if not artifact["explanation"]["anatomy"]:
        lines.append("  a single indivisible term")
    held = artifact["holdout_nmse"]
    lines += ["", "Error on rows never used: " + ("not computable" if held is None else f"{held:.3g} of the variance"),
              artifact["limits"]]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("spec")
    run.add_argument("--out")
    for name in ("verify", "explain"):
        commands.add_parser(name).add_argument("artifact")
    args = parser.parse_args(argv)
    try:
        value = json.loads(Path(args.spec if args.command == "run" else args.artifact).read_text(encoding="utf-8"))
        if args.command == "run":
            artifact = run_law(value)
            if args.out:
                with open(args.out, "x", encoding="utf-8") as handle:
                    json.dump(artifact, handle, indent=1, allow_nan=False)
                    handle.write("\n")
            print(story(artifact))
            return 0
        if args.command == "explain":
            print(story(value))
            return 0
        issues = verify_law(value)
        print("\n".join(issues) if issues else "VERIFIED: genealogy recomputed and search repeated")
        return 1 if issues else 0
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
