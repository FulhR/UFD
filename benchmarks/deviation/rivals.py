"""What people use today, helped as much as possible: every rival also receives the offsets, gains and drift that UFD knows about.

Splines ask only whether something smooth is left. PySR and Operon look for a formula in one half of the rows, and the other
half decides with an ordinary F test, because a formula cannot be tested on the rows that chose it.
"""
import math
import time

import numpy as np
from scipy.interpolate import BSpline


def _nuisance(tool, case, f):
    parts = [case.slopes(case.best[0])]
    if case.groups:
        parts.append(tool._groups(case, f))
    if case.order is not None:
        parts.append(tool._drift(case))
    return np.hstack(parts)


def _unit(a):
    size = np.linalg.norm(a, axis=0)
    return a[:, size > 0] / size[size > 0]


def _gain(tool, small, big, r):
    """Probability of the improvement from the columns `small` to the columns `big`."""
    a, b = _unit(small), _unit(big)
    la = r - a @ np.linalg.lstsq(a, r, rcond=1e-9)[0] if a.shape[1] else r
    lb = r - b @ np.linalg.lstsq(b, r, rcond=1e-9)[0]
    ra, rb = np.linalg.matrix_rank(a, 1e-9) if a.shape[1] else 0, np.linalg.matrix_rank(b, 1e-9)
    if rb <= ra or len(r) - rb < 3:
        return 1.0
    return tool._tail(float(lb @ lb), float(la @ la), rb - ra, len(r) - rb)


def _one_instrument(tool, case, base, shape, r):
    """The rival also refuses a deviation whose size differs between instruments."""
    if not case.groups:
        return False
    names, which = case.groups
    split = np.hstack([shape * (which == g)[:, None] for g in range(len(names))])
    return _gain(tool, np.hstack([base, shape]), np.hstack([base, split]), r) < 0.01


def _decide(tool, case, base, shape, r, chance):
    return "candidate" if chance < 0.01 and not _one_instrument(tool, case, base, shape, r) else "no"


def _basis(u, low, high):
    knots = np.concatenate([[low] * 4, [(low + high) / 2], [high] * 4])
    return np.nan_to_num(BSpline(knots, np.eye(5), 3, extrapolate=True)(u))


def spline(tool, case, p, f, base, r):
    raw = lambda x, g: np.hstack([_basis(np.asarray(x[k], float), case.x[k].min(), case.x[k].max()) for k in case.names]) * g[:, None]
    shape = case.whiten(raw(case.x, f))
    return _decide(tool, case, base, shape, r, _gain(tool, base, np.hstack([base, shape]), r)), raw


def _formula(fit):
    """Turn a regressor into a rival that proposes on one half of the rows and is judged on the other half."""
    def rival(tool, case, p, f, base, r):
        scale = {k: float(np.median(np.abs(v))) or 1.0 for k, v in case.x.items()}
        table = lambda x: np.column_stack([np.asarray(x[k], float) / scale[k] for k in case.names])
        size = f / case.error  # the relative leftover, whose noise is the same for all the rows
        free = r - _unit(base) @ np.linalg.lstsq(_unit(base), r, rcond=1e-9)[0]
        target = free / size
        half = np.random.default_rng(5).permutation(case.n) % 2 == 0
        law = fit(table(case.x)[half], target[half])
        raw = lambda x, g, law=law: (np.nan_to_num(law(table(x)), posinf=0, neginf=0) * g)[:, None]
        shape = case.whiten(raw(case.x, f))
        chance = _gain(tool, base[~half], np.hstack([base, shape])[~half], r[~half]) if np.any(shape) else 1.0
        verdict = _decide(tool, case, base, shape, r, chance)
        if verdict == "candidate":  # once accepted, all the rows improve the formula
            law = fit(table(case.x), target)
            raw = lambda x, g, law=law: (np.nan_to_num(law(table(x)), posinf=0, neginf=0) * g)[:, None]
        return verdict, raw
    return rival


def _pysr(x, y):
    from pysr import PySRRegressor
    model = PySRRegressor(niterations=200, binary_operators=["+", "-", "*", "/"], unary_operators=["exp", "log", "sqrt", "square", "sin"], maxsize=20,
                          parallelism="serial", deterministic=True, random_state=0, verbosity=0, progress=False, temp_equation_file=True,
                          timeout_in_seconds=90, delete_tempfiles=True)
    unit = float(np.std(y)) or 1.0  # so that tiny leftovers are not a problem for its constants
    model.fit(x, y / unit)
    return lambda z: np.broadcast_to(np.asarray(model.predict(z), float), len(z)) * unit


def _operon(x, y):
    from pyoperon.sklearn import SymbolicRegressor
    unit = float(np.std(y)) or 1.0
    model = SymbolicRegressor(allowed_symbols="add,sub,mul,div,exp,log,sqrt,square,sin,constant,variable", max_length=20, generations=1000,
                              population_size=1000, max_evaluations=1_000_000, optimizer_iterations=5, n_threads=1, random_state=0,
                              model_selection_criterion="minimum_description_length", max_time=60)
    model.fit(x, y / unit)
    return lambda z: np.asarray(model.predict(z), float).reshape(-1) * unit


RIVALS = {"splines": spline, "PySR": _formula(_pysr), "Operon": _formula(_operon)}


def judge(tool, name, raw):
    """The verdict of a rival and a function that predicts with its law."""
    case = tool.Case(raw)
    p = case.best[0]
    f = case.predict(p)
    base = case.whiten(_nuisance(tool, case, f))
    r = case.whiten(case.y - f)
    started = time.perf_counter()
    verdict, shape = RIVALS[name](tool, case, p, f, base, r)
    extra = None
    if case.groups or case.order is not None:
        extra = _nuisance(tool, case, f)[:, len(p):]
    q, (_, size) = case.fit(lambda g: np.hstack([shape(case.x, g)] + ([extra] if extra is not None else [])), starts=1)
    many = shape(case.x, f).shape[1]

    def law(x):
        g = case.predict(q, x)
        return g + shape(x, g) @ size[:many]
    return verdict, law, time.perf_counter() - started


__all__ = ["RIVALS", "judge", "math"]
