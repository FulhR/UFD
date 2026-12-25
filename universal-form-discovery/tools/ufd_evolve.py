#!/usr/bin/env python3
"""Explainable evolution: breed formulations, keep every parent, explain the winner.

The core (`evolve`) works on any problem that can create, change, combine and score a genome.
It records the parents and the edit behind every candidate, so a result comes with
  * its genealogy: the chain of edits from a founder to the winner,
  * its anatomy: what is lost when each part of the winner is removed,
  * a replay: every score in the chain is recomputed by `verify`.

`LawProblem` applies it to data. A genome is a small law  g(y) = c0 + c1*t1 + ... , where g is a change
of variable for the target and each t is a product of powers, or such a product times sin, cos, exp or log
of another one.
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
from itertools import combinations
from operator import mul
from pathlib import Path
from typing import Any

SCHEMA = "ufd.evolve.law.v1"
MAX_BUDGET = 200_000
MAX_ROWS = 5000
MAX_VARIABLES = 8
LINKS = ("identity", "log", "square", "reciprocal", "inverse_square")
FUNCTIONS = {"sin": math.sin, "cos": math.cos, "exp": math.exp, "log": math.log}
WRAPPERS = tuple(FUNCTIONS)
POWERS = tuple(Fraction(*p) for p in ((1, 1), (-1, 1), (2, 1), (-2, 1), (1, 2), (-1, 2), (3, 1), (-3, 1), (3, 2), (-3, 2),
                                       (4, 1), (-4, 1), (1, 3), (2, 3), (-1, 3), (-2, 3)))
SCALES = (1.0, -1.0, 0.5, -0.5, 2.0, -2.0, math.pi, 2 * math.pi)
SIMPLE_TERMS = 90  # size of each half of the dictionary used by guided children
STARTS = 12  # founders grown under each change of variable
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
    """Genome: (link, (term, ...)). Term: (function or None, scale, inside powers, outside powers).

    A term means  prod x^outside * function(scale * prod x^inside), or prod x^inside without a function.
    """

    def __init__(self, rows: list[list[float]], names: list[str], target: str = "y", max_terms: int = 4,
                 library: dict[str, Any] | None = None):
        if not 1 <= len(names) <= MAX_VARIABLES or not 8 <= len(rows) <= MAX_ROWS:
            raise ValueError("a law needs 1 to 8 variables and 8 to 5000 rows")
        if any(len(row) != len(names) + 1 for row in rows):
            raise ValueError("every row must hold one value per variable followed by the target")
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for row in rows for v in row):
            raise ValueError("rows must contain finite numbers")
        self.train = [r for i, r in enumerate(rows) if i % 4 != 3]
        self.names, self.target = list(names), target
        self.max_terms = max(1, min(max_terms, len(self.train) // 5))  # fewer rows per term would only memorize them
        self.holdout = [r for i, r in enumerate(rows) if i % 4 == 3]
        self.library = library or {}
        self.y = [float(r[-1]) for r in self.train]
        mean = sum(self.y) / len(self.y)
        self.variance = sum((v - mean) ** 2 for v in self.y)
        if self.variance <= 0:
            raise ValueError("the target is constant")
        self._simple: list[tuple[Any, list[float]]] | None = None
        self._gram: list[tuple[int, int, float, float]] | None = None
        self.screened = 0  # pairs of terms compared in closed form, on top of the counted evaluations
        self._columns: dict[Any, list[float] | None] = {}
        self._targets: dict[str, list[float] | None] = {}

    # --- numeric meaning
    @staticmethod
    def _term(term: Any, row: list[float]) -> float:
        wrapper, scale, powers, outside = term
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
        return 1.0 / value

    def _column(self, term: Any) -> list[float] | None:
        if term not in self._columns:
            try:
                column = [self._term(term, r) for r in self.train]
                self._columns[term] = column if all(map(math.isfinite, column)) else None
            except (ArithmeticError, ValueError):
                self._columns[term] = None
        return self._columns[term]

    def fit(self, genome: Any) -> list[float] | None:
        link, terms = genome
        if link not in self._targets:
            try:
                self._targets[link] = [self._link(link, y) for y in self.y]
            except (ArithmeticError, ValueError):
                self._targets[link] = None
        target = self._targets[link]
        columns = [[1.0] * len(self.train)] + [self._column(t) for t in terms]
        if target is None or any(c is None for c in columns):
            return None
        return solve_least_squares(columns, target)

    def predict(self, genome: Any, coefficients: list[float], row: list[float]) -> float:
        link, terms = genome
        value = coefficients[0] + sum(c * self._term(t, row) for c, t in zip(coefficients[1:], terms))
        return self._unlink(link, value)

    def nmse(self, genome: Any, coefficients: list[float], rows: list[list[float]] | None = None) -> float:
        """Squared error in the original units, divided by the variance of the training target."""
        rows = self.train if rows is None else rows
        try:
            total = sum((self.predict(genome, coefficients, r) - r[-1]) ** 2 for r in rows)
        except (ArithmeticError, ValueError):
            return math.inf
        return total / self.variance * len(self.train) / len(rows)

    # --- description length, in bits
    @staticmethod
    def structure_bits(genome: Any) -> float:
        link, terms = genome
        bits = 0.0 if link == "identity" else 2.0
        for wrapper, scale, powers, outside in terms:
            bits += 2.0 + (4.0 if wrapper else 0.0) + (0.0 if abs(scale) == 1 else 2.0 if scale in SCALES else 12.0)
            bits += sum(1.0 + abs(p.numerator) + 2.0 * (p.denominator - 1) for p in powers + outside if p)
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
    def _pick(self, rng: random.Random, kind: str, options: tuple, weights: list[float]) -> Any:
        """Prior weights, tilted towards the parts that earlier winners used."""
        counts = self.library.get(kind, {})
        return rng.choices(options, [w * (1 + counts.get(str(o), 0)) for w, o in zip(weights, options)])[0]

    def _power(self, rng: random.Random) -> Fraction:
        return self._pick(rng, "powers", POWERS, [1 / (i + 1) for i in range(len(POWERS))])

    def _powers(self, rng: random.Random, fewest: int) -> tuple[Fraction, ...]:
        d = len(self.names)
        powers = [Fraction(0)] * d
        for i in rng.sample(range(d), rng.randint(fewest, d)):
            powers[i] = self._power(rng)
        return tuple(powers)

    def _new_term(self, rng: random.Random) -> Any:
        wrapper = self._pick(rng, "wrappers", (None,) + WRAPPERS, [8, 1, 1, 1, 1])
        if wrapper is None:
            return self._plain(self._powers(rng, 1))
        return (wrapper, rng.choice(SCALES), self._powers(rng, 1), self._powers(rng, 0))

    def _plain(self, powers: Any) -> Any:
        return (None, 1.0, tuple(powers), (Fraction(0),) * len(self.names))

    def _link_choice(self, rng: random.Random) -> str:
        return self._pick(rng, "links", LINKS, [4, 1, 1, 1, 1])

    @staticmethod
    def _make(link: str, terms: Any) -> Any:
        return (link, tuple(sorted(set(terms), key=repr)))

    def founders(self) -> list[Any]:
        """Simplest first: under every change of variable, the best short laws of the grammar, then their extensions."""
        out = [(g, "founder: the straight line of the logarithms, with rounded powers") for g in self._power_laws()]
        simple = self._simple_directions()
        for link in LINKS:
            rest = self._remaining(link, [])
            if rest is None:
                continue
            follow = [sum(map(mul, column, rest)) for _, column in simple]
            view = self._link_text(link)
            starts = [([simple[i][0]], f"founder: simple term that best follows {view}") for i in nlargest(STARTS, range(len(simple)), key=lambda i: abs(follow[i]))]
            pairs = self._best_pairs(follow) if self.max_terms > 1 else []
            if pairs:
                starts += [([simple[i][0], simple[j][0]], f"founder: best pair for {view} among {len(self._gram)} pairs")
                           for i, j in pairs]
            waves = [t for t, _ in simple if t[0] in ("sin", "cos", "exp")] if link in ("identity", "log") else []
            tuned = [self._tuned(link, [], t) for t in waves]
            tuned = [(abs(sum(map(mul, c, rest))), repr(t), t) for t in tuned if (c := self._direction(t))]
            starts += [([t], f"founder: function whose tuned constant best follows {view}")
                       for _, _, t in nlargest(STARTS, tuned)]
            for terms, label in starts:
                out.append((self._make(link, terms), label))
                while len(terms) < min(3, self.max_terms):
                    terms = terms + [self._guided_term(None, link, terms, 1)]
                    out.append((self._make(link, terms), label + ", extended with what follows the remaining error"))
        return out

    def _best_pairs(self, follow: list[float]) -> list[tuple[int, int]]:
        """Exact search over every pair of simple terms.

        With centered unit columns u, v and target y, the part of y explained by the pair is
        ((u.y)^2 + (v.y)^2 - 2 (u.y)(v.y)(u.v)) / (1 - (u.v)^2), so a pair costs one table lookup and a few products.
        """
        if self._gram is None:
            columns = [c for _, c in self._simple_directions()]
            self._gram = [(i, j, g, 1 - g * g) for i, a in enumerate(columns) for j, b in enumerate(columns[:i])
                          if abs(g := sum(map(mul, a, b))) < 0.999999]
        self.screened += len(self._gram)
        best = nlargest(STARTS, (((follow[i] * follow[i] + follow[j] * follow[j] - 2 * follow[i] * follow[j] * g) / h, i, j)
                                 for i, j, g, h in self._gram))
        return [(i, j) for _, i, j in best]

    def _power_laws(self) -> list[Any]:
        """If all the data are positive, y = c * prod x^p is a straight line in logarithms: solve it, then round p."""
        d = len(self.names)
        if any(v <= 0 for r in self.train for v in r):
            return []
        logs = [[1.0] * len(self.train)] + [[math.log(r[i]) for r in self.train] for i in range(d)]
        solved = solve_least_squares(logs, [math.log(y) for y in self.y])
        if solved is None or any(abs(p) > 6 for p in solved[1:]):
            return []
        powers = tuple(Fraction(p).limit_denominator(4) for p in solved[1:])
        return [self._make("identity", [self._plain(powers)])] if any(powers) else []

    @staticmethod
    def niche(genome: Any) -> str:
        return genome[0]

    def _direction(self, term: Any) -> list[float] | None:
        """The column of a term, centered and scaled to length one."""
        column = self._column(term)
        if column is None:
            return None
        mean = sum(column) / len(column)
        centered = [v - mean for v in column]
        norm = math.sqrt(sum(map(mul, centered, centered)))
        return [v / norm for v in centered] if 1e-9 * abs(mean) < norm < math.inf else None

    def _simple_directions(self) -> list[tuple[Any, list[float]]]:
        """The shortest terms of the grammar, products of powers first."""
        if self._simple is None:
            d = len(self.names)
            zero = (Fraction(0),) * d
            small = [zero[:i] + (p,) + zero[i + 1:] for i in range(d) for p in POWERS[:6]]
            products = {tuple(a + b for a, b in zip(x, y)) for x in small + [zero] for y in small} - {zero}
            if d > 2:
                products |= {tuple(Fraction(s if i in c else 0) for i in range(d)) for c in combinations(range(d), 3)
                             for s in (1, 2)}
            plain = [self._plain(p) for p in products]
            inner = [p for p in products if sum(1 for q in p if q) <= 2 and all(abs(q) in (0, 1, 2) for q in p)]
            wrapped = [(w, k, p, zero) for w in WRAPPERS for k in ((1.0,) if w in ("sin", "cos", "log") else (1.0, -1.0))
                       for p in inner]
            outer = [(w, 1.0, a, b) for w in ("sin", "cos") for a in small if max(a) == 1 for b in small if max(b) in (1, 2)]
            for a, b in combinations(range(d), 2):
                for q in (Fraction(1), Fraction(1, 2)):
                    pair = tuple(q if i in (a, b) else Fraction(0) for i in range(d))
                    outer += [("cos", 1.0, x, pair) for x in small if max(x) == 1]
            key = lambda t: (self.structure_bits(("identity", (t,))), repr(t))
            chosen = sorted(plain, key=key)[:SIMPLE_TERMS] + sorted(wrapped, key=key)[:SIMPLE_TERMS // 2] + sorted(outer, key=key)[:SIMPLE_TERMS // 2]
            pairs = [(t, self._direction(t)) for t in chosen]
            self._simple = [(t, c) for t, c in pairs if c is not None]
        return self._simple

    def _remaining(self, link: str, kept: list[Any]) -> list[float] | None:
        """What the kept terms leave unexplained, in the units of the link."""
        columns = [self._column(t) for t in kept]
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
        directions = self._simple_directions()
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
        wrapper, scale, powers, outside = term
        try:
            inside = [_monomial(r, powers) for r in self.train]
            weight = [_monomial(r, outside) for r in self.train]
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
        return (wrapper, sign * (low + high) / 2, powers, outside)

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
        wrapper, scale, powers, outside = terms[k]
        if wrapper:
            moves += ["scale", "tune", "tune"]
        move = rng.choice(moves)
        old = self._term_text(terms[k])
        if move == "link":
            new = rng.choice([v for v in LINKS if v != link])
            return self._make(new, terms), f"look at {self._link_text(new)} instead of {self._link_text(link)}"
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
            terms[k] = (new, rng.choice(SCALES), powers, outside) if new else self._plain(powers)
        elif move == "tune" and wrapper != "log":
            terms[k] = self._tuned(link, terms[:k] + terms[k + 1:], terms[k])
        elif move in ("scale", "tune"):
            step = math.exp(rng.gauss(0, 1) * 10 ** rng.uniform(-4, 0))
            terms[k] = (wrapper, rng.choice(SCALES) if rng.random() < 0.3 else scale * step, powers, outside)
        elif wrapper and rng.random() < 0.5:
            i = rng.randrange(len(outside))
            value = Fraction(0) if outside[i] and rng.random() < 0.35 else self._power(rng)
            terms[k] = (wrapper, scale, powers, outside[:i] + (value,) + outside[i + 1:])
        else:
            i = rng.randrange(len(powers))
            changed = list(powers)
            changed[i] = Fraction(0) if changed[i] and rng.random() < 0.35 else self._power(rng)
            if not any(changed):
                changed[i] = Fraction(1)
            terms[k] = (wrapper, scale, tuple(changed), outside)
        return self._make(link, terms), f"change {old} into {self._term_text(terms[k])}"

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
                            self._make(link, rest + (self._plain(tuple(a + b for a, b in zip(term[2], term[3]))),))))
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
                "reciprocal": f"1/{self.target}", "inverse_square": f"1/{self.target}^2"}[link]

    def _term_text(self, term: Any) -> str:
        wrapper, scale, powers, outside = term
        product = lambda ps: "*".join(n if p == 1 else f"{n}^{p}" if p.denominator == 1 and p > 0 else f"{n}^({p})"
                                      for n, p in zip(self.names, ps) if p)
        text = product(powers) or "1"
        if wrapper is None:
            return text
        return (product(outside) + "*" if any(outside) else "") + f"{wrapper}({'' if scale == 1 else '-' if scale == -1 else format(scale, '.6g') + '*'}{text})"

    def describe(self, genome: Any) -> str:
        link, terms = genome
        coefficients = self.fit(genome)
        if coefficients is None:
            return f"{self._link_text(link)} ~ " + " + ".join(["1"] + [self._term_text(t) for t in terms])
        size = max(abs(v) for v in self._targets[link]) or 1.0
        parts = []
        for c, t in zip(coefficients, (None,) + tuple(terms)):
            scale = size if t is None else size / (max(abs(v) for v in self._columns[t]) or 1.0)
            if abs(c) > 1e-7 * scale:
                parts.append(format(c, ".6g") + ("" if t is None else "*" + self._term_text(t)))
        return f"{self._link_text(link)} = " + (" + ".join(parts) or "0")

    @staticmethod
    def encode(genome: Any) -> Any:
        return {"link": genome[0], "terms": [{"function": w, "scale": s, "powers": [str(p) for p in ps],
                                              "outside": [str(p) for p in os]} for w, s, ps, os in genome[1]]}

    @classmethod
    def decode(cls, value: Any) -> Any:
        if value["link"] not in LINKS or any(t["function"] not in (None,) + WRAPPERS for t in value["terms"]):
            raise ValueError("unknown link or function")
        return cls._make(value["link"], [(t["function"], float(t["scale"]), tuple(Fraction(p) for p in t["powers"]),
                                          tuple(Fraction(p) for p in t["outside"]))
                                         for t in value["terms"]])


def learn_library(genomes: list[Any]) -> dict[str, dict[str, int]]:
    """Count the parts of earlier winners. The counts tilt later searches and carry no variable names or data."""
    library: dict[str, dict[str, int]] = {"links": {}, "powers": {}, "wrappers": {}}
    for link, terms in genomes:
        for kind, items in (("links", [link]), ("wrappers", [str(t[0]) for t in terms]),
                            ("powers", [str(p) for t in terms for p in t[2] + t[3] if p])):
            for item in items:
                library[kind][item] = library[kind].get(item, 0) + 1
    return library


# ---------------------------------------------------------------- artifact and command line

def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def normalize_spec(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("the specification must be a JSON object")
    unknown = set(raw) - {"name", "variables", "target", "rows", "budget", "seed", "population", "max_terms", "library"}
    if unknown:
        raise ValueError("unknown fields: " + ", ".join(sorted(unknown)))
    spec = {"name": raw.get("name", "law"), "variables": raw.get("variables"), "target": raw.get("target", "y"),
            "rows": raw.get("rows"), "budget": raw.get("budget", 5000), "seed": raw.get("seed", 0),
            "population": raw.get("population", 24), "max_terms": raw.get("max_terms", 4), "library": raw.get("library", {})}
    if (not isinstance(spec["variables"], list) or not all(isinstance(v, str) and v for v in spec["variables"])
            or len(set(spec["variables"])) != len(spec["variables"]) or not isinstance(spec["rows"], list)
            or not all(isinstance(r, list) for r in spec["rows"])):
        raise ValueError("variables must be distinct names and rows must be a list of lists")
    for key, low, high in (("budget", 1, MAX_BUDGET), ("population", 2, 1000), ("max_terms", 1, 6), ("seed", 0, 2**63)):
        value = spec[key]
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            raise ValueError(f"{key} must be an integer from {low} to {high}")
    return spec


def problem_of(spec: dict[str, Any]) -> LawProblem:
    return LawProblem(spec["rows"], spec["variables"], spec["target"], spec["max_terms"], spec["library"])


def run_law(raw: dict[str, Any]) -> dict[str, Any]:
    spec = normalize_spec(raw)
    problem = problem_of(spec)
    run = evolve(problem, spec["budget"], spec["seed"], spec["population"], patience=max(200, spec["budget"] // 5))
    genome = run["records"][run["best"]]["genome"]
    coefficients = problem.fit(genome)
    holdout = problem.nmse(genome, coefficients, problem.holdout)
    explanation = explain(problem, run)
    artifact = {
        "schema": SCHEMA, "spec": spec,
        "law": problem.describe(genome), "genome": problem.encode(genome), "coefficients": coefficients,
        "train_nmse": problem.nmse(genome, coefficients), "holdout_nmse": holdout if math.isfinite(holdout) else None,
        "score_bits": run["records"][run["best"]]["score"], "evaluations": run["evaluations"], "screened_pairs": problem.screened,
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
        problem = problem_of(normalize_spec(artifact["spec"]))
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
        print("\n".join(issues) if issues else "verified: genealogy recomputed and search repeated")
        return 1 if issues else 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
