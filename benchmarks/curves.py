"""Curve fits to real datasets as UFD expressions, all chosen by rule. Needs rdatasets 0.2.10 and pandas.

python -m benchmarks.curves problems.json.gz drc nlme datasets
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
import sys

from tools import ufd_transform as T

ROWS, CURVES = 120, 8  # at most, per problem


def op(name, *args): return {"op": name, "args": list(args)}
def c(x): return {"const": float(x)}
def exp(x): return op("exp", x)


def rate(k, x): return exp(op("neg", op("mul", exp(k), c(x))))
def sigmoid(slope, x): return op("div", c(1), op("add", c(1), exp(op("mul", slope, x))))


LINEAR, LOG = (-10, 10), (-5, 5)
# The usual self-starting models of R (stats) and the log-logistic of drc. Observations have x in [0, 1] and |y| <= 1.
# Each entry: boxes of the shape parameters, number of linear coefficients, and the function multiplying each of them.
CATALOG = {
    "logistic": ([(-1, 2), (.01, 2)], 1, lambda p, x: [
        op("div", c(1), op("add", c(1), exp(op("div", op("sub", p[0], c(x)), p[1]))))]),
    "four-parameter logistic": ([(-1, 2), (.01, 2)], 2, lambda p, x: [c(1), op(
        "div", c(1), op("add", c(1), exp(op("div", op("sub", p[0], c(x)), p[1]))))]),
    "asymptotic": ([LOG], 2, lambda p, x: [c(1), rate(p[0], x)]),
    "michaelis-menten": ([(.001, 10)], 1, lambda p, x: [op("div", c(x), op("add", p[0], c(x)))]),
    "biexponential": ([LOG, LOG], 2, lambda p, x: [rate(p[0], x), rate(p[1], x)]),
    "gompertz": ([(0, 20), LOG], 1, lambda p, x: [exp(op("neg", op("mul", p[0], rate(p[1], x))))]),
    "weibull": ([LOG, (.1, 10)], 2, lambda p, x: [c(1), exp(op("neg", op("mul", exp(p[0]), exp(
        op("mul", p[1], c(math.log(max(x, 1e-6))))))))]),
    "log-logistic": ([(-20, 20), (-7, 2)], 2, lambda p, x: [c(1), sigmoid(p[0], op("sub", c(math.log(max(x, 1e-6))), p[1]))]),
}


def key(*parts): return hashlib.sha256("/".join(map(str, parts)).encode()).hexdigest()


def observations(frame, name):
    """x, y and curve of each row, or None. y is the numeric column with most values, x the one most rank-correlated."""
    import pandas as pd
    frame = frame.loc[:, ~frame.columns.duplicated()].reset_index(drop=True)
    numeric = [k for k in frame if pd.api.types.is_numeric_dtype(frame[k]) and not pd.api.types.is_bool_dtype(frame[k])]
    wide = [k for k in numeric if frame[k].nunique() >= 5]
    if len(wide) < 2:
        return None
    y = max(wide, key=lambda k: frame[k].nunique())
    rank = {k: abs(frame[k].astype(float).corr(frame[y].astype(float), method="spearman"))
            for k in wide if k != y and frame[k].min() >= 0 and frame[k].max() > 0}
    rank = {k: v for k, v in rank.items() if v == v}
    if not rank:
        return None
    x = max(rank, key=rank.get)
    frame = frame.dropna(subset=[x, y])
    curves = []
    for k in frame:
        if k not in (x, y) and 2 <= frame[k].nunique():
            levels = [v for v, part in frame.groupby(k, observed=True) if part[x].nunique() >= 5][:CURVES]
            if len(levels) >= 2 and frame[k].nunique() <= 100:
                curves.append((k, levels))
    chosen = min(curves, key=lambda t: key(name, t[0])) if curves else None
    peak_x, peak_y = float(frame[x].max()), float(frame[y].abs().max())
    if not peak_y > 0:
        return None

    def rows(part):
        kept = sorted(range(len(part)), key=lambda i: key(name, i))[:ROWS]
        return [(float(part[x].iloc[i])/peak_x, float(part[y].iloc[i])/peak_y) for i in sorted(kept)]
    single = rows(frame)
    grouped = None
    if chosen:
        parts = [frame[frame[chosen[0]] == level] for level in chosen[1]]
        grouped = [r[:max(5, ROWS//len(parts))] for r in map(rows, parts)]
    return single, grouped, dict(x=str(x), y=str(y), curve=str(chosen[0]) if chosen else None)


def fit(model, curves, shared):
    """Sum of squares. The shape parameters are common to every curve or repeated for each."""
    shapes, count, basis = CATALOG[model]
    boxes, terms = list(shapes) if shared else [], []
    for rows in curves:
        first = 0 if shared else len(boxes)
        if not shared:
            boxes += shapes
        p = [{"var": first+i} for i in range(len(shapes))]
        weights = [{"var": len(boxes)+i} for i in range(count)]
        boxes += [LINEAR]*count
        for x, y in rows:
            predicted = op("sum", *[op("mul", w, b) for w, b in zip(weights, basis(p, x))])
            terms.append(op("pow", op("sub", predicted, c(y)), c(2)))
    return op("add", *terms), len(boxes), [list(map(float, b)) for b in boxes]


def main(target, packages):
    import rdatasets
    problems, used = [], {}
    for package in packages:
        for item in sorted(rdatasets.items(package)):
            item = item.removesuffix(".pkl")
            frame, name = rdatasets.data(package, item), f"{package}/{item}"
            found = observations(frame, name) if hasattr(frame, "columns") else None
            if not found:
                continue
            single, grouped, columns = found
            content = key(single)
            if len(single) < 8 or content in used.values():
                continue
            used[name] = content
            for kind, curves, shared in (("one curve", [single], True), ("own parameters", grouped, False),
                                         ("shared shape", grouped, True)):
                for model in sorted(CATALOG, key=lambda m: key(name, kind, m))[:1] if curves else ():
                    node, n, boxes = fit(model, curves, shared)
                    T.normalize_spec(dict(expression=node, dimension=n, bounds=boxes))
                    problems.append(dict(name=f"{name}, {model}, {kind}", group=name, kind=kind, columns=columns,
                                         dimension=n, bounds=boxes, expression=node))
    with gzip.open(target, "xt", encoding="utf-8") as stream:
        json.dump(dict(packages=packages, problems=problems), stream, separators=(",", ":"))
    kinds = [p["kind"] for p in problems]
    print(len(used), "datasets", {k: kinds.count(k) for k in dict.fromkeys(kinds)}, "largest", max(p["dimension"] for p in problems))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
