"""Translate the global optimization functions of SciPy's own benchmark suite into UFD expressions.

The functions are traced, not rewritten: each is called with symbolic inputs and every arithmetic
operation is recorded. A function that branches on its input, or uses an unsupported operation, is
listed as excluded with the reason. Every translation is compared with the original numerically.

python -m benchmarks.external_import DIR out.json
DIR holds go_benchmark_functions from the scipy 1.17.1 source archive on PyPI.
"""
from __future__ import annotations

import importlib
import json
import math
import sys
import types
import warnings
from random import Random

import numpy as np

from tools import ufd_search as S

LARGE = 8


class Sym:
    def __init__(self, node):
        self.node = node

    @staticmethod
    def of(value):
        if isinstance(value, Sym):
            return value.node
        if isinstance(value, np.ndarray) and value.size == 1:
            return Sym.of(value.item())
        if isinstance(value, (int, float, np.integer, np.floating)):
            return {"const": float(value)}
        raise TypeError("unsupported operand " + type(value).__name__)


def _op(name, *args):
    nodes = [Sym.of(a) for a in args]
    if all("const" in n for n in nodes):
        return Sym({"const": S.evaluate_expression({"op": name, "args": nodes}, [])})
    return Sym({"op": name, "args": nodes})


def _binary(name):
    def forward(a, b):
        return NotImplemented if isinstance(b, np.ndarray) and b.ndim else _op(name, a, b)

    def backward(a, b):
        return NotImplemented if isinstance(b, np.ndarray) and b.ndim else _op(name, b, a)
    return forward, backward


for method, name in (("add", "add"), ("sub", "sub"), ("mul", "mul"), ("truediv", "div"), ("pow", "pow")):
    f, b = _binary(name)
    setattr(Sym, "__%s__" % method, f)
    setattr(Sym, "__r%s__" % method, b)
Sym.__neg__ = lambda a: _op("neg", a)
Sym.__pos__ = lambda a: a
Sym.__abs__ = Sym.fabs = lambda a: _op("abs", a)
for name in ("sin", "cos", "tan", "exp", "log", "sqrt"):  # numpy calls these methods on object arrays
    setattr(Sym, name, lambda a, n=name: _op(n, a))
Sym.log10 = lambda a: _op("div", _op("log", a), math.log(10))
Sym.square = lambda a: _op("pow", a, 2.0)


def _refuse(*_):
    raise TypeError("branches on the input")


for method in ("lt", "le", "gt", "ge", "bool", "float", "int", "index"):
    setattr(Sym, "__%s__" % method, _refuse)


def load(folder):
    # The package only needs one helper from its parent, which would import the whole suite.
    root, common = types.ModuleType("ext"), types.ModuleType("ext.common")
    root.__path__ = [folder]

    class safe_import:
        def __enter__(self): return self
        def __exit__(self, *_): return False
    common.safe_import = safe_import
    sys.modules.update({"ext": root, "ext.common": common})
    module = importlib.import_module("ext.go_benchmark_functions")
    base = module.Benchmark
    return {k: v for k, v in vars(module).items() if isinstance(v, type) and issubclass(v, base) and v is not base}


def translate(cls, dimension=None):
    problem = cls()
    if dimension:
        problem.change_dimensions(dimension)
    n = problem.N
    bounds = [[float(a), float(b)] for a, b in problem.bounds]
    traced = problem.fun(np.array([Sym({"var": i}) for i in range(n)], dtype=object))
    if isinstance(traced, np.ndarray) and traced.size == 1:
        traced = traced.item()
    node = Sym.of(traced)
    S.validate_expression(node, n)
    rng, checked = Random(cls.__name__), 0
    points = [[rng.uniform(*b) for b in bounds] for _ in range(200)]
    points += [[float(v) for v in x] for x in problem.global_optimum if np.size(x) == n]
    for x in points:
        original = float(np.asarray(problem.fun(np.array(x))).item())
        try:
            mine = S.evaluate_expression(node, x)
        except (ValueError, ArithmeticError):
            if math.isfinite(original):
                raise ValueError("translation undefined where the original is finite")
            continue
        if not math.isclose(mine, original, rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError("translation differs from the original")
        checked += 1
    if checked < 100:
        raise ValueError("too few valid points to check the translation")
    if not math.isfinite(problem.fglob):
        raise ValueError("no documented optimum")
    return dict(name=cls.__name__, dimension=n, bounds=bounds, expression=node,
                documented_points=[[float(v) for v in x] for x in problem.global_optimum if np.size(x) == n])


def main():
    warnings.simplefilter("ignore")
    kept, excluded = [], {}
    for name, cls in sorted(load(sys.argv[1]).items()):
        try:
            kept.append(translate(cls))
        except Exception as exc:
            excluded[name] = f"{type(exc).__name__}: {exc}"[:160]
            continue
        # Most of the suite is two-dimensional, so scalable functions are also taken in LARGE dimensions.
        if cls().change_dimensionality:
            try:
                kept.append(translate(cls, LARGE))
            except Exception as exc:
                excluded[f"{name}-{LARGE}"] = f"{type(exc).__name__}: {exc}"[:160]
    with open(sys.argv[2], "x", encoding="utf-8", newline="\n") as stream:
        json.dump(dict(source="scipy 1.17.1 benchmarks/go_benchmark_functions (Andrea Gavana and SciPy developers)",
                       license="BSD-3-Clause, Copyright (c) 2001-2002 Enthought, Inc. 2003, SciPy Developers",
                       problems=kept, excluded=excluded), stream, separators=(",", ":"))
        stream.write("\n")
    print(len(kept), "translated,", len(excluded), "excluded")


if __name__ == "__main__":
    main()
