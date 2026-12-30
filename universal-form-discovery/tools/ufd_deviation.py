#!/usr/bin/env python3
"""Look for behaviour that the known theory does not explain, in measured data.

  ufd_deviation.py run CASE --out ARTIFACT    CASE is a JSON file, or a Python file that defines `case`
  ufd_deviation.py verify ARTIFACT            repeat the whole search and compare (JSON cases only)

Give the measurements, the theory with its free constants and, if you have them, the errors, the instrument or laboratory
of each row (`group`) and the order in which the rows were taken (`order`). The tool
  1. fits the theory, with nothing else,
  2. compares every correction of a large grammar, and every pair of them, with what the theory leaves over,
  3. repeats the same search on shuffled leftovers, so the bar rises with the number of corrections tried,
  4. asks whether an instrument, a drift or a few rows could be the cause, and predicts rows the search has not seen,
  5. lists the forms that the data cannot tell apart, and the measurement that would tell them apart or refute them.

A deviation is a candidate. Most of them are errors of measurement or a theory applied outside its limits. Needs NumPy and SciPy.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, NamedTuple

try:
    from . import ufd_sim_core as core
except ImportError:
    import ufd_sim_core as core
try:
    import numpy as np
    from scipy import optimize, stats
except ImportError:
    np = optimize = stats = None

SCHEMA = "ufd.deviation.v1"
MAX_ROWS, MAX_VARIABLES, MAX_TERMS = 5000, 5, 4000
SIMULATIONS = 400
BLOCK = 256  # rows of the table of pairs that fit in the cache of the processor
PARALLEL = 0.98  # two corrections more alike than this are not added together
SAME = 0.9999  # and more alike than this are the same one
FEW = 5.0  # a correction that lives in fewer rows than this describes those rows, not a law
CLOSE = 4.0  # difference in twice the log-likelihood below which the data do not separate two forms
VERDICTS = {
    "few_rows": "the difference disappears without a few rows. Measure those rows again",
    "theory_enough": "no correction does better than the best one found in shuffled data",
    "candidate": "a deviation that shuffled data, the instruments given and the unseen rows do not explain away",
    "instrument_effect": "the instruments, or groups of rows, disagree with each other, and that explains the difference",
    "drift": "the difference follows the order in which the rows were taken",
    "unexplained_scatter": "the rows scatter more than their stated errors, but without any form",
    "undecided": "something is there, but these rows cannot say whether the cause is the instruments or the law",
}


class Term(NamedTuple):
    family: str
    text: str
    simple: float
    values: Any  # one column, or two for a wave of unknown phase
    call: Any  # the same for other values of the variables


# ------------------------------------------------------------------ the case

def _evaluator(text: str, names: list[str]):
    space = {**core.FUNCTIONS, "sin": np.sin, "cos": np.cos, "tan": np.tan, "asin": np.arcsin, "acos": np.arccos, "atan": np.arctan,
             "atan2": np.arctan2, "sinh": np.sinh, "cosh": np.cosh, "tanh": np.tanh, "exp": np.exp, "log": np.log, "sqrt": np.sqrt,
             "abs": np.abs, "min": np.minimum, "max": np.maximum, "hypot": np.hypot, "pi": math.pi, "__builtins__": {}}
    space["erf"] = np.vectorize(math.erf, otypes=[float])
    tree = core.parse(text, names, "theory")

    class Floats(ast.NodeTransformer):
        def visit_Constant(self, node):
            return ast.Constant(float(node.value))
    code = compile(ast.fix_missing_locations(ast.Expression(Floats().visit(tree))), "<theory>", "eval")
    return lambda x, p: eval(code, space, {**x, **p})  # noqa: S307 - the tree was checked by parse


class Case:
    """The rows, the theory and its fit. All the later work happens in units of the error of each row."""

    def __init__(self, raw: dict[str, Any]):
        if np is None:
            raise core.Refused("this tool needs NumPy and SciPy")
        core.keys(raw, "case", ("x", "y", "theory"), ("schema", "name", "parameters", "error", "covariance", "group", "order", "reach",
                                                      "alpha", "simulations", "seed", "rounds", "about"))
        if not isinstance(raw["x"], dict) or not 1 <= len(raw["x"]) <= MAX_VARIABLES:
            raise core.Refused(f"x must hold 1 to {MAX_VARIABLES} variables")
        self.names = list(raw["x"])
        self.x = {k: self._numbers(v, k) for k, v in raw["x"].items()}
        self.y = self._numbers(raw["y"], "y")
        n = self.n = len(self.y)
        if not 12 <= n <= MAX_ROWS or any(len(v) != n for v in self.x.values()):
            raise core.Refused(f"x and y must have the same length, from 12 to {MAX_ROWS} rows")
        start = raw.get("parameters", {})
        if not isinstance(start, dict) or any(not isinstance(v, (list, tuple)) or len(v) != 3 for v in start.values()):
            raise core.Refused('parameters must be like {"a": [start, lowest, highest]}')
        self.constants = list(start)
        self.start = np.array([core.number(v[0], k) for k, v in start.items()])
        self.low = np.array([core.number(v[1], k) for k, v in start.items()])
        self.high = np.array([core.number(v[2], k) for k, v in start.items()])
        if np.any(self.low >= self.high) or np.any(self.start < self.low) or np.any(self.start > self.high):
            raise core.Refused("each parameter needs lowest < highest, and a start between them")
        self.formula = raw["theory"] if isinstance(raw["theory"], str) else None
        self.theory = _evaluator(raw["theory"], self.names + self.constants) if self.formula else raw["theory"]
        self.stated = "error" in raw or "covariance" in raw
        self.error = None
        if "covariance" in raw:
            cov = np.asarray(raw["covariance"], float)
            if cov.shape != (n, n) or not np.all(np.isfinite(cov)):
                raise core.Refused("covariance must be a square table with one row per measurement")
            try:
                self.white = np.linalg.inv(np.linalg.cholesky(cov))
            except np.linalg.LinAlgError:
                raise core.Refused("covariance must be positive definite") from None
            self.error = np.sqrt(np.diag(cov))
        else:
            self.error = self._numbers(raw["error"], "error") if "error" in raw else np.full(n, float(np.std(self.y)) or 1.0)
            if len(self.error) != n or np.any(self.error <= 0):
                raise core.Refused("error must be positive, one for each row")
            self.white = None
        self.groups = self._labels(raw.get("group"))
        self.order = self._numbers(raw["order"], "order") if raw.get("order") is not None else None
        if self.order is not None and len(self.order) != n:
            raise core.Refused("order must have one number for each row")
        self.reach = {k: (float(v.min()), float(v.max())) for k, v in self.x.items()}
        for k, v in raw.get("reach", {}).items():
            if k not in self.x:
                raise core.Refused(f"reach: {k} is not a variable")
            low, high = core.point(v, "reach", 2)
            self.reach[k] = (min(low, self.reach[k][0]), max(high, self.reach[k][1]))
        self.alpha = core.number(raw.get("alpha", 0.01), "alpha", 1e-6, 0.5)
        self.simulations = int(core.number(raw.get("simulations", SIMULATIONS), "simulations", 20, 100000))
        if self.alpha * (self.simulations // 2 + 1) < 1:  # half of them use bell-shaped noise and the other half the leftovers
            raise core.Refused(f"alpha {self.alpha:g} needs at least {2 * math.ceil(1 / self.alpha) - 2} simulations")
        self.seed = int(core.number(raw.get("seed", 0), "seed", 0, 2**31))
        self.best = self.fit()

    @staticmethod
    def _numbers(values: Any, name: str):
        try:
            found = np.asarray(values, float)
        except (TypeError, ValueError, OverflowError):
            raise core.Refused(f"{name} must be a list of numbers") from None
        if found.ndim != 1 or not np.all(np.isfinite(found)):
            raise core.Refused(f"{name} must be a list of finite numbers")
        return found

    def _labels(self, group: Any):
        if group is None:
            return None
        if len(group) != self.n:
            raise core.Refused("group must have one label for each row")
        labels = [str(g) for g in group]
        names = sorted(set(labels))
        return (names, np.array([names.index(g) for g in labels])) if len(names) > 1 else None

    def whiten(self, column: Any):
        column = np.asarray(column, float)
        if self.white is not None:
            return self.white @ column
        return column / (self.error if column.ndim == 1 else self.error[:, None])

    def predict(self, p: Any, x: Any = None):
        x = self.x if x is None else x
        with np.errstate(all="ignore"):
            value = self.theory(x, dict(zip(self.constants, map(float, p))))
        return np.broadcast_to(np.asarray(value, float), next(iter(x.values())).shape).copy()

    def fit(self, extra: Any = None, rows: Any = None, starts: int = 8):
        """Least squares for the constants, and at the same time for the size of any extra correction.

        `extra(f)` returns the columns to add. Their sizes are solved exactly at every step.
        """
        rows = slice(None) if rows is None else rows

        def left(p, full=False):
            f = self.predict(p)
            if not np.all(np.isfinite(f)):
                return np.full(self.n, 1e6)[rows]
            r = self.whiten(self.y - f)[rows]
            size = np.zeros(0)
            if extra is not None:
                a = self.whiten(extra(f))[rows]
                if not np.all(np.isfinite(a)):
                    return np.full(self.n, 1e6)[rows]
                size = np.linalg.lstsq(a, r, rcond=None)[0]
                r = r - a @ size
            return (r, size) if full else r
        if not len(self.start):
            return np.zeros(0), left(self.start, True)
        origin = self.best[0] if hasattr(self, "best") else self.start
        rng = np.random.default_rng(self.seed)
        found = None
        for k in range(starts):
            p0 = origin if k == 0 else self.low + (self.high - self.low) * rng.random(len(self.start))
            try:
                got = optimize.least_squares(left, np.clip(p0, self.low, self.high), bounds=(self.low, self.high),
                                             x_scale=np.maximum(np.abs(p0), 1e-6 * (self.high - self.low)), method="trf", xtol=1e-12, ftol=1e-12,
                                             gtol=1e-12, max_nfev=200)
            except (ValueError, np.linalg.LinAlgError):
                continue
            if found is None or got.cost < found.cost * (1 - 1e-9):
                found = got
        if found is None or not np.all(np.isfinite(self.predict(found.x))):
            raise core.Refused("the theory cannot be calculated for these rows and constants")
        return found.x, left(found.x, True)

    def slopes(self, p: Any):
        """How the theory moves with each constant, so that a correction is not credited with what a constant can do."""
        columns = []
        for k in range(len(p)):
            step = 1e-6 * max(abs(p[k]), 1e-3 * (self.high[k] - self.low[k]))
            up, down = p.copy(), p.copy()
            up[k], down[k] = min(p[k] + step, self.high[k]), max(p[k] - step, self.low[k])
            columns.append((self.predict(up) - self.predict(down)) / (up[k] - down[k]))
        return np.array(columns).T.reshape(self.n, len(p))


# ------------------------------------------------------------------ the corrections

def _power(x, p):
    with np.errstate(all="ignore"):
        return np.power(x, p)


def _show(name: str, p: float) -> str:
    return name if p == 1 else f"{name}^{p:g}" if p > 0 else f"{name}^({p:g})"


def grammar(case: Case) -> list[Term]:
    """Corrections, simplest first: powers, logarithms, exponentials, saturations, thresholds, peaks and waves, and products of them."""
    names, x = case.names, case.x
    out: list[Term] = []

    def add(family, text, simple, call):
        with np.errstate(all="ignore"):
            values = call(x)
        values = values if isinstance(values, tuple) else (values,)
        if all(np.all(np.isfinite(v)) for v in values):
            out.append(Term(family, text, simple, values, call))

    add("power", "1", 0, lambda v: np.ones_like(v[names[0]]))
    whole = (1, -1, 2, -2, 3, -3, 4, -4)
    broken = (0.5, -0.5, 1.5, -1.5, 2.5, 1 / 3, 2 / 3, -1 / 3, -2 / 3, -2.5, 6, -6)
    for n in names:
        for p in whole + broken:
            add("power", _show(n, round(p, 3)), 1 + abs(p) / 2 + (p in broken), lambda v, n=n, p=p: _power(v[n], p))
        add("power", f"log({n})", 2, lambda v, n=n: np.log(v[n]))
        add("power", f"log({n})^2", 4, lambda v, n=n: np.log(v[n]) ** 2)
    coordinates = {n: (lambda v, n=n: v[n]) for n in names}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            for p in whole[:6] + broken[:4]:
                for q in whole[:6] + broken[:4]:
                    add("power", _show(a, p) + "*" + _show(b, q), 2 + (abs(p) + abs(q)) / 2 + (p in broken) + (q in broken),
                        lambda v, a=a, b=b, p=p, q=q: _power(v[a], p) * _power(v[b], q))
            coordinates[f"({a}/{b})"] = lambda v, a=a, b=b: v[a] / v[b]
            coordinates[f"({b}/{a})"] = lambda v, a=a, b=b: v[b] / v[a]
            coordinates[f"({a}*{b})"] = lambda v, a=a, b=b: v[a] * v[b]
    for i, a in enumerate(names):  # three variables at a time, only with short powers
        for j, b in enumerate(names[i + 1:], i + 1):
            for c in names[j + 1:]:
                for p in (1, -1, 2, -2):
                    for q in (1, -1, 2, -2):
                        for s in (1, -1, 2, -2):
                            add("power", "*".join((_show(a, p), _show(b, q), _show(c, s))), 4 + (abs(p) + abs(q) + abs(s)) / 2,
                                lambda v, a=a, b=b, c=c, p=p, q=q, s=s: _power(v[a], p) * _power(v[b], q) * _power(v[c], s))
    shaped: list[tuple[str, str, float, str, Any]] = []
    for name, get in list(coordinates.items()):
        with np.errstate(all="ignore"):
            u = get(x)
        if not np.all(np.isfinite(u)):
            continue
        low, high, single = float(u.min()), float(u.max()), name in names
        span = high - low
        if span <= 0:
            continue
        few = 1 if single else 2  # composite coordinates get a coarser scan
        for length in np.geomspace(0.03, 3, 24)[::few] * span:
            shaped.append(("exponential", f"exp(-{name}/{length:.4g})", 3, name, lambda v, g=get, s=length, o=low: np.exp(-(g(v) - o) / s)))
            shaped.append(("exponential", f"exp({name}/{length:.4g})", 3, name, lambda v, g=get, s=length, o=high: np.exp((g(v) - o) / s)))
        if low >= 0:
            for size in np.geomspace(max(low, 0.01 * high) / 3, 3 * high, 20)[::few]:
                shaped.append(("saturation", f"1/(1+{name}/{size:.4g})", 3, name, lambda v, g=get, s=size: 1 / (1 + g(v) / s)))
                shaped.append(("saturation", f"1/(1+({name}/{size:.4g})^2)", 4, name, lambda v, g=get, s=size: 1 / (1 + (g(v) / s) ** 2)))
                shaped.append(("saturation", f"exp(-({name}/{size:.4g})^2)", 4, name, lambda v, g=get, s=size: np.exp(-(g(v) / s) ** 2)))
                shaped.append(("saturation", f"exp(-{size:.4g}/{name})", 4, name, lambda v, g=get, s=size: np.exp(-s / g(v))))
        if not single:
            continue
        scales = [(name, get, low, high)]
        if low > 0 and high > 5 * low:
            scales.append((f"log({name})", lambda v, g=get: np.log(g(v)), math.log(low), math.log(high)))
        ordered = np.sort(u)
        for center in np.quantile(ordered, np.linspace(0.06, 0.94, 24)):
            shaped.append(("threshold", f"max(0, {name}-{center:.4g})", 4, name, lambda v, g=get, c=center: np.maximum(0, g(v) - c)))
            shaped.append(("threshold", f"step({name} > {center:.4g})", 4, name, lambda v, g=get, c=center: (g(v) > c).astype(float)))
        for label, scale, a, b in scales:
            for width in (0.02, 0.04, 0.08, 0.16):
                for center in np.arange(a, b + 1e-12 * (b - a), width * (b - a)):
                    shaped.append(("peak", f"peak({label} at {center:.4g}, width {width * (b - a):.3g})", 5, name,
                                   lambda v, g=scale, c=center, w=width * (b - a): np.exp(-0.5 * ((g(v) - c) / w) ** 2)))
        waves = list(scales)
        if low > 0 and high > 2 * low:
            waves.append((f"1/{name}", lambda v, g=get: 1 / g(v), 1 / high, 1 / low))
        for label, scale, a, b in waves:
            most = min(12.0, case.n / 6)
            for turns in np.arange(0.75, most, 0.25):
                k = 2 * math.pi * turns / (b - a)
                shaped.append(("wave", f"wave({label}, period {2 * math.pi / k:.4g})", 5, name,
                               lambda v, g=scale, k=k, o=a: (np.sin(k * (g(v) - o)), np.cos(k * (g(v) - o)))))
    for family, text, simple, _, call in shaped:
        add(family, text, simple, call)
    if len(names) > 1:  # one variable shapes the correction and another one sets its size
        for family, text, simple, name, call in shaped:
            if family in ("peak", "wave") or name not in names:
                continue
            for other in names:
                if other != name:
                    for p in (1, -1, 2):
                        add(family, _show(other, p) + "*" + text, simple + 1 + abs(p) / 2, lambda v, c=call, o=other, p=p: _power(v[o], p) * c(v))
    return sorted(out, key=lambda t: t.simple)


class Library:
    """The corrections as columns, freed from what the constants (and optionally the instruments) can already do."""

    def __init__(self, case: Case, terms: list[Term], theory: Any, nuisance: Any):
        self.n = case.n
        base = case.whiten(nuisance) if nuisance.shape[1] else np.zeros((case.n, 0))
        size = np.linalg.norm(base, axis=0)
        base = base[:, size > 0] / size[size > 0]
        u, s, _ = np.linalg.svd(base, full_matrices=False) if base.shape[1] else (base, np.zeros(0), None)
        self.basis = u[:, s > 1e-9 * (s[0] if len(s) else 1)]
        single, meta, waves, wave_meta = [], [], [], []
        for t in terms:
            for times in (False, True):
                (waves if len(t.values) == 2 else single).extend(v * theory if times else v for v in t.values)
                (wave_meta if len(t.values) == 2 else meta).append((t, times))
        table, kept = self._clean(case, np.array(single).T)
        weight = table * table
        spread = 1 / np.sum(weight * weight, axis=0)  # how many rows carry it: 1 when a single row does
        wide = spread >= min(FEW, self.n / 6)
        table, meta = table[:, wide], [meta[i] for i, w in zip(kept, wide) if w]
        # Drop the columns that only repeat a simpler one.
        keep, table = self._distinct(table)
        self.columns, self.meta = table[:, :MAX_TERMS], [meta[i] for i in keep][:MAX_TERMS]
        self.families = {f: np.array([i for i, (t, _) in enumerate(self.meta) if t.family == f]) for f in
                         sorted({t.family for t, _ in self.meta})}
        self.wave = self.wave2 = np.zeros((self.n, 0))
        self.wave_meta: list[Any] = []
        if waves:
            both = np.array(waves).T
            a, ka = self._clean(case, both[:, 0::2], drop=False)
            raw = self._free(case.whiten(both[:, 1::2]))
            raw -= a * np.sum(a * raw, axis=0)
            size = np.linalg.norm(raw, axis=0)
            good = np.array([i for i in range(len(wave_meta)) if i in ka and size[i] > 1e-3 * np.linalg.norm(case.whiten(both[:, 1::2][:, i]))], int)
            self.wave, self.wave2 = a[:, good], raw[:, good] / size[good]
            self.wave_meta = [wave_meta[i] for i in good]
        small = self.columns.astype(np.float32)
        g = small.T @ small
        with np.errstate(divide="ignore"):
            h = np.where(np.abs(g) < PARALLEL, 1 / (1 - g * g), 0).astype(np.float32)
        self.blocks = []
        for i in range(0, len(g), BLOCK):
            j = min(i + BLOCK, len(g))
            self.blocks.append((i, j, 2 * g[i:j, :j], h[i:j, :j]))
        self.singles = len(self.meta)
        self.hypotheses = self.singles + len(self.wave_meta) + self.singles * (self.singles - 1) // 2
        self.free = self.n - self.basis.shape[1]

    def _free(self, a):
        for _ in range(2):
            a = a - self.basis @ (self.basis.T @ a)
        return a

    def _clean(self, case, raw, drop=True):
        raw = case.whiten(raw)
        before = np.linalg.norm(raw, axis=0)
        a = self._free(raw)
        after = np.linalg.norm(a, axis=0)
        good = np.isfinite(after) & (after > 1e-5 * before) & (before > 0)
        if drop:
            return a[:, good] / after[good], np.flatnonzero(good)
        return a / np.where(good, after, 1), set(np.flatnonzero(good).tolist())

    def _distinct(self, a):
        keep: list[int] = []
        chosen = np.zeros((self.n, a.shape[1]), np.float32)
        small = a.astype(np.float32)
        for start in range(0, a.shape[1], BLOCK):
            part = small[:, start:start + BLOCK]
            old = np.max(np.abs(chosen[:, :len(keep)].T @ part), axis=0) if keep else np.zeros(part.shape[1])
            inner = np.abs(part.T @ part)
            taken: list[int] = []
            for k in range(part.shape[1]):
                if old[k] < SAME and (not taken or inner[k, taken].max() < SAME):
                    taken.append(k)
            chosen[:, len(keep):len(keep) + len(taken)] = part[:, taken]
            keep += [start + k for k in taken]
        return keep, a[:, keep]

    def scan(self, r: Any, top: int = 0):
        """The best share of the leftover that one correction, one wave or one pair explains, by family."""
        r = r / np.linalg.norm(r)
        c = r @ self.columns
        share = c * c
        best = {f: float(share[i].max()) for f, i in self.families.items()}
        if len(self.wave_meta):
            w = (r @ self.wave) ** 2 + (r @ self.wave2) ** 2
            best["wave"] = float(w.max())
        found: list[tuple[float, tuple[int, ...]]] = []
        pair, c32 = 0.0, c.astype(np.float32)
        square = c32 * c32
        for i, j, twice, h in self.blocks:
            v = c32[i:j, None] * twice
            v *= c32[None, :j]
            np.subtract(square[None, :j], v, out=v)
            v += square[i:j, None]
            v *= h
            high = float(v.max())
            pair = max(pair, high)
            if top and high > 0:
                k = min(top, v.size - 1)
                flat = np.argpartition(v, v.size - k, axis=None)[-k:]
                found += [(float(v.flat[q]), (i + int(q) // j, int(q) % j)) for q in flat]
        best["pair"] = min(pair, 1.0)
        best = {f: self._evidence(v) for f, v in best.items()}
        if not top:
            return best
        ones = [(float(share[k]), ("one", int(k))) for k in np.argsort(-share)[:top]]
        if len(self.wave_meta):
            ones += [(float(w[k]), ("wave", int(k))) for k in np.argsort(-w)[:top]]
        pairs, seen = [], set()
        for v, (a, b) in sorted(found, reverse=True):
            key = (min(a, b), max(a, b))
            if key not in seen and a != b:
                seen.add(key)
                pairs.append((v, ("pair",) + key))
            if len(pairs) == top:
                break
        return best, ones, pairs

    def _evidence(self, share: float) -> float:
        """Twice the gain in log-likelihood when the size of the errors is not trusted either."""
        return -self.free * math.log(max(1 - min(share, 1.0), 1e-12))


def _parallel(function, items):
    with ThreadPoolExecutor(max(1, min(8, os.cpu_count() or 1))) as pool:
        return list(pool.map(function, items))


def chance(library: Library, r: Any, simulations: int, seed: int, order: Any = None, alpha: float = 0.01):
    """How often the same search finds something as good when the leftovers are shuffled, and therefore have no form."""
    free = library._free
    observed = library.scan(r)
    centre = r - r.mean()
    rho = 0.0
    if order is not None:
        s = centre[np.argsort(order, kind="stable")]
        rho = float(np.clip(np.sum(s[1:] * s[:-1]) / np.sum(s * s), 0, 0.95))
        rho = rho if rho > 2 / math.sqrt(len(s)) else 0.0
    place = np.argsort(np.argsort(order, kind="stable"), kind="stable") if order is not None else None

    def one(k):
        rng = np.random.default_rng((seed, k))
        noise = rng.permutation(centre) if k % 2 else rng.standard_normal(len(r))
        if rho:  # neighbours in time share part of their error
            wave = np.empty_like(noise)
            last = noise[0]
            for i, e in enumerate(noise):
                last = wave[i] = rho * last + math.sqrt(1 - rho * rho) * e if i else e
            noise = wave[place]
        return library.scan(free(noise))
    runs = _parallel(one, range(simulations))
    families = [f for f in observed if any(v[f] > 0 for v in runs)]
    mean = {f: np.mean([v[f] for v in runs]) for f in families}
    spread = {f: np.std([v[f] for v in runs]) or 1.0 for f in families}
    # Each kind of correction competes against its own chance level, so a large family does not hide a small one.
    height = lambda v: max((v[f] - mean[f]) / spread[f] for f in families)
    top, tops = height(observed), [height(v) for v in runs]
    worst = 0.0
    for kind in (0, 1):  # bell-shaped noise, and the real leftovers in another order
        mine = tops[kind::2]
        worst = max(worst, (1 + sum(t >= top for t in mine)) / (1 + len(mine)))
    needed = {f: mean[f] + spread[f] * float(np.quantile(tops, 1 - alpha)) for f in families}
    return float(worst), needed, max(families, key=lambda f: (observed[f] - mean[f]) / spread[f]), rho


# ------------------------------------------------------------------ the investigation

def _parts(library: Library, key: tuple) -> list[tuple[Term, bool]]:
    return [library.wave_meta[key[1]]] if key[0] == "wave" else [library.meta[i] for i in key[1:]]


def _columns(parts, x, f):
    out = []
    with np.errstate(all="ignore"):
        for t, times in parts:
            values = t.call(x)
            for v in values if isinstance(values, tuple) else (values,):
                out.append(np.asarray(v, float) * f if times else np.asarray(v, float) * np.ones_like(f))
    return np.array(out).T


def _text(parts, size) -> str:
    out, k = [], 0
    for t, times in parts:
        if len(t.values) == 2:
            a, b = size[k:k + 2]
            body, amount = t.text.replace("wave(", "sin(").replace(", period", f" with phase {math.atan2(b, a):.3g} at the lowest value, period"), math.hypot(a, b)
            k += 2
        else:
            body, amount = t.text, size[k]
            k += 1
        out.append(f"{amount:+.4g}" + ("" if body == "1" else "*" + body) + ("*theory" if times else ""))
    return "theory " + " ".join(out)


def _tail(full, small, extra, free) -> float:
    """Probability of such a gain by chance for corrections fixed beforehand."""
    if free <= 0 or full <= 0:
        return 1.0
    return float(stats.f.sf((small - full) / extra / (full / free), extra, free))


def _groups(case: Case, f: Any):
    """An offset and a gain for each instrument, when it has rows enough, measured from the average instrument.

    What all the instruments share stays out, because that is a property of the world and not of one of them.
    """
    names, which = case.groups
    counts = np.bincount(which)
    out = []
    for times, members in ((1.0, range(len(names))), (f, [g for g in range(len(names)) if counts[g] >= 5])):
        members = list(members)
        last = (which == members[-1]) / counts[members[-1]] if members else None
        out += [((which == g) / counts[g] - last) * counts.max() * times for g in members[:-1]]
    return np.array(out).T.reshape(case.n, len(out))


def _drift(case: Case):
    t = np.argsort(np.argsort(case.order)) / (case.n - 1) * 2 - 1
    return np.array([t, 1.5 * t * t - 0.5, 2.5 * t ** 3 - 1.5 * t]).T


def _rss(case, r, nuisance):
    a = case.whiten(nuisance)
    a = a[:, np.linalg.norm(a, axis=0) > 0]
    if not a.shape[1]:
        return float(r @ r), 0
    a = a / np.linalg.norm(a, axis=0)
    size, _, rank, _ = np.linalg.lstsq(a, r, rcond=1e-9)
    left = r - a @ size
    return float(left @ left), int(rank)


def search(raw: dict[str, Any]) -> dict[str, Any]:
    """Look for a deviation. With `rounds`, accept it, add it to the theory with a free size and look for the next one."""
    if not isinstance(raw, dict):
        raise core.Refused("a case must be an object")
    rounds = int(core.number(raw.get("rounds", 1), "rounds", 1, 12))
    first, best = _once(raw)
    out, now = first, raw
    while rounds > 1 and out["verdict"] == "candidate":
        rounds -= 1
        now = _extended(now, best)
        out, best = _once(now)
        first.setdefault("next_rounds", []).append({k: out[k] for k in ("verdict", "search", "form", "also_possible", "theory", "groups") if k in out})
    return first


def _extended(raw, best):
    """The theory together with an accepted correction, whose size is one more free constant."""
    before, number = Case(raw), sum(k.startswith("size_") for k in raw.get("parameters", {}))
    sizes = [f"size_{number + i + 1}" for i in range(best["count"])]
    free = {k: [float(v), float(low), float(high)] for k, v, low, high in zip(before.constants, best["p"], before.low, before.high)}
    free |= {k: [float(v), -100 * abs(float(v)) - 1e-300, 100 * abs(float(v)) + 1e-300] for k, v in zip(sizes, best["size"])}

    def theory(x, p):
        f = before.theory(x, {k: p[k] for k in before.constants})
        f = np.asarray(f, float) * np.ones_like(next(iter(x.values())))
        return f + _columns(best["parts"], x, f) @ np.array([p[k] for k in sizes])
    return {**raw, "theory": theory, "parameters": free}


def _once(raw: dict[str, Any]) -> tuple[dict[str, Any], Any]:
    case = Case(raw)
    p, (r, _) = case.best
    f = case.predict(p)
    scale = float(r @ r)
    freedom = case.n - len(p)
    out: dict[str, Any] = {"schema": SCHEMA, "name": raw.get("name", "case"), "rows": case.n,
                           "theory": {"constants": dict(zip(case.constants, map(float, p))),
                                      "typical_miss": float(np.sqrt(np.mean((case.y - f) ** 2)))}}
    if case.stated:
        out["theory"]["scatter_over_stated_errors"] = math.sqrt(scale / freedom)
        out["theory"]["chance_of_this_scatter"] = float(stats.chi2.sf(scale, freedom))
    not_checked = []
    if case.groups is None:
        not_checked.append("whether the instrument is the cause: all the rows count as one instrument. Give `group`, or repeat it with another one")
    if case.order is None:
        not_checked.append("a drift with time: give `order`")
    if not case.stated:
        not_checked.append("whether the scatter agrees with the errors: give `error`")
    not_checked += ["errors in x", "whether the theory was used outside its limits", "whether the form is already published"]
    out["not_checked"] = not_checked
    if scale <= 1e-24 * float(np.sum(case.whiten(case.y) ** 2)):
        return _end(out, "theory_enough"), None
    terms = grammar(case)
    slopes = case.slopes(p)
    plain = Library(case, terms, f, slopes)
    chance_plain, needed, family, rho = chance(plain, r, case.simulations, case.seed, case.order, case.alpha)
    out["search"] = {"corrections": len(plain.meta) + len(plain.wave_meta), "hypotheses": plain.hypotheses,
                     "hypotheses_with_shuffled_data": plain.hypotheses * (1 + case.simulations), "chance": chance_plain,
                     "chance_means": "how often the same search does as well on shuffled leftovers", "alpha": case.alpha}
    if rho:
        out["search"]["errors_shared_by_neighbours"] = rho
    out["would_have_seen"] = _reach_of_search(case, plain, r, f, needed)
    nuisance, blame = slopes, None
    base, rank = _rss(case, r, slopes)
    for kind, columns in (("instrument_effect", _groups(case, f) if case.groups else None), ("drift", _drift(case) if case.order is not None else None)):
        if columns is None:
            continue
        both = np.hstack([nuisance, columns])
        small, more = _rss(case, r, both)
        if case.n - more < 8:
            not_checked.append(("offsets and gains of the instruments" if kind == "instrument_effect" else "drift") + ": too few rows")
            continue
        p_value = _tail(small, _rss(case, r, nuisance)[0], max(more - rank, 1), case.n - more) if more > rank else 1.0
        out.setdefault("causes", {})[kind] = {"chance": p_value}
        if p_value < case.alpha and blame is None:
            blame = kind
        nuisance, rank = both, more
    found = chance_plain <= case.alpha
    if not found:
        if blame:
            return _end(out, blame), None
        if case.stated and out["theory"]["chance_of_this_scatter"] < 1e-3:
            return _end(out, "unexplained_scatter"), None
        return _end(out, "theory_enough"), None
    library, chance_strict = plain, chance_plain
    if nuisance.shape[1] > slopes.shape[1]:
        library = Library(case, terms, f, nuisance)
        rest = library._free(r)
        chance_strict = chance(library, rest, case.simulations, case.seed + 1, case.order, case.alpha)[0]
        out["search"]["chance_after_the_instruments"] = chance_strict
        if chance_strict > case.alpha:
            return _end(out, blame or "undecided"), None
    out["search"]["unseen_gain"] = _unseen(case, library, library._free(r), nuisance)
    forms = _forms(case, plain, r, f, nuisance if library is not plain else None)
    best = forms[0]
    out["form"], out["also_possible"] = _describe(best), [_describe(g) for g in forms[1:9]]
    out["forms_the_data_cannot_separate"] = len(forms)
    out["largest_effect"] = float(np.max(np.abs(best["y"] - best["f"]) / np.maximum(np.abs(best["f"]), 1e-300)))
    if case.groups:
        out["groups"] = _agreement(case, forms, f, slopes)
        if out["groups"]["carried_by"]:
            return _end(out, "instrument_effect"), None
    out["search"]["chance_without_the_strongest_rows"] = _without_strongest(case, best, r, nuisance)
    if out["search"]["chance_without_the_strongest_rows"] > 0.05:
        return _end(out, "few_rows"), None
    if out["search"]["unseen_gain"] <= 0:
        return _end(out, "undecided"), None
    out["next_measurement"] = _next(case, forms)
    return _end(out, "candidate"), best


def _end(out, verdict):
    return {**out, "verdict": verdict, "meaning": VERDICTS[verdict]}


def _reach_of_search(case, library, r, f, needed):
    """The size of a smooth deviation that would have passed the bar, as a share of the theory. It gives a negative result its meaning."""
    rows, base = [], float(r @ r) / max(library.free, 1)
    for k, (t, times) in enumerate(library.meta):
        if t.family != "power" or "*" in t.text or not times:
            continue
        amplitude = math.sqrt(base * library.free * (math.exp(min(needed["power"] / library.free, 50)) - 1))
        raw = np.asarray(t.values[0], float) * f
        whole = case.whiten(raw)
        size = amplitude / max(float(library.columns[:, k] @ whole), 1e-300)
        typical = np.sqrt(np.mean((size * raw) ** 2)) / np.sqrt(np.mean(f ** 2)) if np.any(f) else math.nan
        rows.append((typical, t.text))
    if not rows:
        return None
    rows.sort()
    return {"smooth_correction": float(rows[len(rows) // 2][0]), "means": "typical size, as a share of the theory, of a smooth correction that would pass the bar"}


def _unseen(case, library, r, nuisance, folds: int = 4):
    """Search again without a quarter of the rows and predict them. Positive: closer to the unseen rows than the theory."""
    if case.white is not None:
        a = case.whiten(nuisance)
    else:
        a = nuisance / case.error[:, None]
    a = a[:, np.linalg.norm(a, axis=0) > 0]
    a = a / np.linalg.norm(a, axis=0) if a.shape[1] else a
    part = np.random.default_rng((case.seed, 7)).permutation(case.n) % folds
    before = after = 0.0
    for k in range(folds):
        seen, away = part != k, part == k
        basis, s, _ = np.linalg.svd(a[seen], full_matrices=False) if a.shape[1] else (a[seen], np.zeros(0), None)
        basis = basis[:, s > 1e-9 * (s[0] if len(s) else 1)]
        columns = library.columns[seen] - basis @ (basis.T @ library.columns[seen])
        rs = r[seen] - basis @ (basis.T @ r[seen])
        size = np.linalg.norm(columns, axis=0)
        size[size < 0.2] = np.inf  # what is left to see in the other rows is too little
        share = ((rs @ columns) / size) ** 2 / (rs @ rs)
        choice = [library.columns[:, [int(np.argmax(share))]]]
        value = float(share.max())
        if len(library.wave_meta):
            w = [np.column_stack([library.wave[:, q], library.wave2[:, q]]) for q in np.argsort(-((rs @ library.wave[seen]) ** 2 + (rs @ library.wave2[seen]) ** 2))[:3]]
            for m in w:
                ms = m[seen] - basis @ (basis.T @ m[seen])
                got = ms @ np.linalg.lstsq(ms, rs, rcond=None)[0]
                if float(got @ got) / (rs @ rs) > value + 0.05:
                    value, choice = float(got @ got) / (rs @ rs), [m]
        plain = np.linalg.lstsq(a[seen], r[seen], rcond=1e-9)[0] if a.shape[1] else np.zeros(0)
        full = np.hstack([a, choice[0]])
        better = np.linalg.lstsq(full[seen], r[seen], rcond=1e-9)[0]
        before += float(np.sum((r[away] - a[away] @ plain) ** 2))
        after += float(np.sum((r[away] - full[away] @ better) ** 2))
    return float(1 - after / before)


def _without_strongest(case, g, r, nuisance):
    """Probability of the correction, already chosen, when the three rows that support it most are taken away."""
    shape = case.whiten(_columns(g["parts"], case.x, g["f"]) @ g["size"])
    a = case.whiten(nuisance)
    a = a[:, np.linalg.norm(a, axis=0) > 0]
    a = a / np.linalg.norm(a, axis=0) if a.shape[1] else a
    free = shape - a @ np.linalg.lstsq(a, shape, rcond=1e-9)[0] if a.shape[1] else shape
    rest = r - a @ np.linalg.lstsq(a, r, rcond=1e-9)[0] if a.shape[1] else r
    rows = np.argsort(-free * rest)[3:]
    small, big = a[rows], np.column_stack([a[rows], shape[rows] / (np.linalg.norm(shape) or 1)])
    fit = lambda m: float(np.sum((r[rows] - (m @ np.linalg.lstsq(m, r[rows], rcond=1e-9)[0] if m.shape[1] else 0)) ** 2))
    return _tail(fit(big), fit(small), 1, len(rows) - np.linalg.matrix_rank(big, 1e-9))


def _forms(case, library, r, f, nuisance):
    """Refit the constants together with the best corrections, and keep every form that the data do not separate."""
    _, ones, pairs = library.scan(library._free(r), top=40)
    out = []
    others = None if nuisance is None or nuisance.shape[1] == 0 else nuisance[:, len(case.constants):]
    for _, key in ones + pairs[:20]:
        parts = _parts(library, key)
        make = lambda g, parts=parts: _columns(parts, case.x, g) if others is None else np.hstack([_columns(parts, case.x, g), others])
        try:
            p, (left, size) = case.fit(make, starts=1)
        except core.Refused:
            continue
        g, count = case.predict(p), sum(len(t.values) for t, _ in parts)
        if not np.all(np.isfinite(size)):
            continue
        out.append({"parts": parts, "p": p, "size": size[:count], "rss": float(left @ left), "count": count, "f": g,
                    "y": g + _columns(parts, case.x, g) @ size[:count], "simple": sum(t.simple + times * 0.5 for t, times in parts)})
    if not out:
        raise core.Refused("no correction could be fitted together with the theory")
    for g in out:
        g["cost"] = case.n * math.log(max(g["rss"], 1e-300)) + g["count"] * math.log(case.n) * (2 if len(g["parts"]) > 1 else 1)
    low = min(g["cost"] for g in out)
    near = [g for g in out if g["cost"] <= low + CLOSE]
    return sorted(near, key=lambda g: g["cost"] + g["simple"] / 2)


def _describe(g):
    return {"law": _text(g["parts"], g["size"]), "families": sorted({t.family for t, _ in g["parts"]}),
            "constants_refitted": [float(v) for v in g["p"]], "leftover": g["rss"]}


def _agreement(case, forms, f, slopes):
    """Does every instrument see the same correction? Uses the possible form on which they agree best."""
    names, which = case.groups
    base = np.hstack([slopes, _groups(case, f)])
    r = case.whiten(case.y - f)
    answer = None
    for g in forms[:8]:
        shape = _columns(g["parts"], case.x, g["f"]) @ g["size"]
        split = np.array([shape * (which == k) for k in range(len(names))]).T
        common, rank = _rss(case, r, np.hstack([base, shape[:, None]]))
        apart, more = _rss(case, r, np.hstack([base, split]))
        same = _tail(apart, common, max(more - rank, 1), case.n - more) if more > rank and case.n - more > 3 else 1.0
        if answer is None or same > answer[0]:
            answer = (same, shape)
    same, shape = answer
    alone = {}
    for k, name in enumerate(names):
        rows = which != k
        a = case.whiten(np.hstack([base, shape[:, None]]))[rows]
        with np.errstate(all="ignore"):
            size = np.linalg.norm(a, axis=0)
        a = a[:, size > 0] / size[size > 0]
        full = r[rows] - a @ np.linalg.lstsq(a, r[rows], rcond=1e-9)[0]
        less = r[rows] - a[:, :-1] @ np.linalg.lstsq(a[:, :-1], r[rows], rcond=1e-9)[0]
        free = int(rows.sum()) - int(np.linalg.matrix_rank(a, 1e-9))
        alone[name] = _tail(float(full @ full), float(less @ less), 1, free) if free > 2 else 1.0
    lost = [n for n, v in alone.items() if v > 0.05]
    carried = lost if same < 0.01 and lost else []
    return {"chance_that_they_agree": same, "chance_without_each_one": alone, "carried_by": carried,
            "seen_by_more_than_one": not lost}


def _next(case, forms):
    """Where theory and candidate differ most, and where the candidates differ from each other, inside the reach."""
    rng = np.random.default_rng((case.seed, 11))
    if len(case.names) == 1:
        name = case.names[0]
        points = {name: np.linspace(*case.reach[name], 400)}
    else:
        points = {k: low + (high - low) * rng.random(4000) for k, (low, high) in case.reach.items()}
    f = case.predict(case.best[0], points)
    values = []
    for g in forms[:8]:
        h = case.predict(g["p"], points)
        values.append(h + _columns(g["parts"], points, h) @ g["size"])
    values = np.array(values)
    nearest = np.argmin(sum(((points[k][:, None] - case.x[k][None, :]) / max(np.ptp(case.x[k]), 1e-300)) ** 2 for k in case.names), axis=1)
    error = case.error[nearest] if case.stated else np.full(len(f), math.sqrt(forms[0]["rss"] / case.n) * case.error[0])
    grow = np.maximum(np.abs(f) / np.maximum(np.abs(case.y[nearest]), 1e-300), 1) if case.stated else 1.0
    error = error * np.where(np.isfinite(grow), grow, 1.0)
    with np.errstate(all="ignore"):
        refute = np.min(np.abs(values - f), axis=0) / error
        between = (values.max(axis=0) - values.min(axis=0)) / error
    out = {}
    for key, score in (("to_refute", refute), ("to_tell_the_forms_apart", between)):
        if key == "to_tell_the_forms_apart" and len(values) < 2:
            continue
        score = np.where(np.isfinite(score) & np.isfinite(f), score, -1)
        k = int(np.argmax(score))
        out[key] = {"at": {n: float(points[n][k]) for n in case.names}, "theory": float(f[k]), "candidate": float(values[0][k]),
                    "all_forms": [float(values[:, k].min()), float(values[:, k].max())], "errors_apart": float(score[k])}
    return out


# ------------------------------------------------------------------ command line

def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def load(path: Path) -> dict[str, Any]:
    if path.suffix == ".py":
        spec = importlib.util.spec_from_file_location("ufd_deviation_case", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.case
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("theory"), str):
        raise core.Refused("a JSON case needs its theory as a formula")
    return raw


def _alike(a: Any, b: Any) -> bool:
    """Equal except for the last digits, which depend on the linear algebra library."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_alike(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(_alike, a, b))
    if isinstance(a, float) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=1e-3, abs_tol=1e-9)
    return a == b


def verify(artifact: dict[str, Any]) -> list[str]:
    """Repeat the search and compare everything that it says, also the chances, the causes and the next measurement."""
    if artifact.get("schema") != SCHEMA or not isinstance(artifact.get("case"), dict):
        return ["not an artifact with its case inside; a Python case must be run again by hand"]
    if artifact.get("case_sha256") != _digest(artifact["case"]):
        return ["the case was changed after the run"]
    result = artifact.get("result")
    if not isinstance(result, dict):
        return ["the artifact has no result"]
    again = json.loads(json.dumps(search(artifact["case"])))
    return [f"{k} differs" for k in sorted(result.keys() | again.keys()) if k not in result or k not in again or not _alike(result[k], again[k])]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("case", type=Path)
    run.add_argument("--out", type=Path)
    check = commands.add_parser("verify")
    check.add_argument("artifact", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            if args.out and args.out.exists():
                raise core.Refused(f"output already exists: {args.out}")
            raw = load(args.case)
            result = search(raw)
            plain = args.case.suffix != ".py"
            artifact = {"schema": SCHEMA, "case": raw if plain else None, "case_sha256": _digest(raw) if plain else None, "result": result}
            if args.out:
                with args.out.open("x", encoding="utf-8") as stream:
                    json.dump(artifact, stream, indent=1, allow_nan=False)
            print(json.dumps(result, indent=1))
            return 0
        issues = verify(json.loads(args.artifact.read_text(encoding="utf-8")))
        print("VERIFIED: the whole search was repeated" if not issues else "FAILED: " + "; ".join(issues))
        return 1 if issues else 0
    except (core.Refused, OSError, ValueError, TypeError, OverflowError, AttributeError) as error:
        print("ERROR: " + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
