"""Translate CUTEst problems without general constraints into UFD expressions.

S2MPJ stores each objective as a sum of groups. This follows its evaluation routine with symbolic values and
compares every translation with the original numerically. Needs optiprofiler.
"""
from __future__ import annotations

import json
import math
import random
import warnings
from unittest import mock

import numpy as np

from benchmarks.external_import import Sym
from tools import ufd_search as S

NODES = 20_000


def _scalar(value):
    if isinstance(value, Sym):
        return value
    value = np.asarray(value)
    item = value.flatten()[0] if value.size else 0.0
    return item if isinstance(item, Sym) else float(item)


def _total(terms):
    terms = [t for t in terms if isinstance(t, Sym) or t != 0]
    if not terms:
        return 0.0
    if len(terms) == 1:
        return terms[0]
    return Sym({"op": "add", "args": [Sym.of(t) for t in terms]})


def _times(weight, value):
    if weight == 1:
        return value
    return weight*value


def symbolic(native, values):
    """The objective of a native S2MPJ problem as one expression node. values holds symbols or fixed numbers."""
    native.getglobs()
    x = np.array([[v] for v in values], dtype=object)
    zeros, helper = np.zeros, type(native).__init__.__globals__
    total = []
    if getattr(native, "H", None) is not None:
        h = native.H.tocoo()
        total += [_times(.5*v, x[i, 0]*x[j, 0]) for i, j, v in zip(h.row, h.col, h.data) if v]
    linear = native.A.tocsr() if hasattr(native, "A") else None

    def entry(name, index):
        values = getattr(native, name, None)
        return None if values is None or index >= len(values) else values[index]
    with (mock.patch.object(np, "zeros", lambda shape, dtype=None: zeros(shape, dtype=object)),
          mock.patch.dict(helper, to_scalar=_scalar)):
        for g in map(int, native.objgrps):
            scale = entry("gscale", g)
            scale = 1.0 if scale is None or abs(float(np.ravel(scale)[0])) <= 1e-15 else float(np.ravel(scale)[0])
            constant, terms = entry("gconst", g), []
            if linear is not None and g < linear.shape[0]:
                row = linear.getrow(g).tocoo()
                terms += [_times(float(v), x[j, 0]) for j, v in zip(row.col, row.data) if v]
            if constant is not None:
                terms.append(-float(np.ravel(constant)[0]))
            weights = entry("grelw", g)
            for k, e in enumerate(entry("grelt", g) if entry("grelt", g) is not None else []):
                points = x[np.array([int(v) for v in native.elvar[e]])]
                value = _scalar(getattr(native, native.elftype[e])(native, 1, points, e))
                terms.append(value if weights is None else _times(float(weights[k]), value))
            inner, kind = _total(terms), entry("grftype", g)
            if kind is not None and kind != "TRIVIAL":
                inner = _scalar(getattr(native, kind)(native, 1, inner, g))
            total.append(inner/scale if scale != 1 else inner)
    return Sym.of(_total(total))


def translate(name, native, objective, box):
    """Return the expression, dimension and box, after comparing it with the original at 40 random points of the box."""
    lower, upper = np.ravel(native.xlower), np.ravel(native.xupper)
    free = [i for i in range(len(lower)) if lower[i] < upper[i]]
    dimension, values = len(free), [float(v) for v in lower]
    for k, i in enumerate(free):
        values[i] = Sym({"var": k})
    node = symbolic(native, values)
    S.validate_expression(node, dimension, limit=NODES)
    f, rng, checked = S.compile_expression(node, dimension, NODES), random.Random(name), 0
    for _ in range(40):
        x = [rng.uniform(*b) for b in box]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            original = objective(x)
        try:
            mine = f(x)
        except (ValueError, ArithmeticError):
            if math.isfinite(original):
                raise ValueError("translation undefined where the original is finite")
            continue
        if not math.isclose(mine, original, rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError(f"translation differs from the original: {mine} {original}")
        checked += 1
    if checked < 10:
        raise ValueError("too few valid points to check the translation")
    json.dumps(node, allow_nan=False)
    return node, dimension, [list(b) for b in box]
