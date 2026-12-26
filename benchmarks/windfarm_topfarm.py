"""Optimize a wind-farm layout with TopFarm, DTU's layout optimizer, on the objective of search_multi.

python -m benchmarks.windfarm_topfarm OUT N SECONDS SEED SHARE METHOD ENERGY

METHOD  slsqp      random legal starts, then TopFarm's SLSQP driver
        smart      TopFarm's smart start, then its SLSQP driver
        sgd        random legal starts, TopFarm's stochastic gradient descent, then its SLSQP driver
        random     smart start, then TopFarm's random search driver
ENERGY  the shared library built from windfarm/energy.c (the same function search_multi maximizes), or
        "pywake" for TopFarm's usual setup, with the two PyWake selection models themselves

SHARE is the weight of the first model. Starts are repeated until the time is over. The best legal layout met is
written to OUT. Needs topfarm (tested with 2.7.1) and py_wake (2.6.20). Protocol: WIND_FARM_TOPFARM.md.
"""
import contextlib
import ctypes
import io
import math
import sys
import time
from pathlib import Path

import numpy as np

from benchmarks.windfarm import RADIUS, problems
from benchmarks.windfarm_transfer import models, rose

SPACING = 260.0
MARGIN = 0.05
WD = np.arange(64) * 360 / 64
WS = np.array([6.0, 8.0, 10.0, 12.0])


class TimeOver(Exception):
    pass


class Compiled:
    """The two approximate models of search_multi.c."""

    def __init__(self, path, share):
        self.lib = ctypes.CDLL(str(Path(path).resolve()))
        self.lib.energy_value.restype = ctypes.c_double
        self.lib.energy_setup(ctypes.c_double(share))

    def _call(self, x, y, gradient):
        x, y = (np.ascontiguousarray(v, dtype=float) for v in (x, y))
        g = np.zeros((2, len(x)))
        point = [v.ctypes.data_as(ctypes.c_void_p) for v in (x, y, g[0], g[1])]
        if not gradient:
            point[2:] = [None, None]
        value = self.lib.energy_value(point[0], point[1], len(x), point[2], point[3])
        return g / 1000 if gradient else value / 1000

    def value(self, x, y):
        return self._call(x, y, False)

    def gradient(self, x, y):
        return self._call(x, y, True)

    sampled_gradient = gradient


class PyWake:
    """The two PyWake selection models on 64 directions and 4 speeds, or on 50 sampled wind conditions."""

    def __init__(self, share, rng):
        table = models()[1]
        self.parts = [(share, table["niayifar_2016"]), (1 - share, table["nygaard_2022"])]
        self.rng = rng
        edge = np.exp(-(np.array([5, 7, 9, 11, 13]) / 9.0) ** 2)
        weight = np.outer(rose(64), -np.diff(edge)).ravel()
        self.wd = np.repeat(WD, 4)
        self.ws = np.tile(WS, 64)
        self.weight = weight * len(weight)
        fine = rose(3600)
        self.cumulative = np.cumsum(fine)

    def _sum(self, x, y, weight, wd, ws):
        total = 0
        for share, model in self.parts:
            power = model(x, y, wd=wd, ws=ws, time=True, return_simulationResult=False)[2]
            total = total + share * (power.sum(0).reshape(-1) * weight).sum() / len(wd) * 8.76e-6
        return total

    def value(self, x, y):
        return float(self._sum(np.asarray(x), np.asarray(y), self.weight, self.wd, self.ws))

    def _gradient(self, x, y, weight, wd, ws):
        from py_wake.utils.gradients import autograd
        run = autograd(lambda x, y: self._sum(x, y, weight, wd, ws), vector_interdependence=True, argnum=[0, 1])
        return np.array(run(np.asarray(x, dtype=float), np.asarray(y, dtype=float)))

    def gradient(self, x, y):
        return self._gradient(x, y, self.weight, self.wd, self.ws)

    def sampled_gradient(self, x, y, samples=50):
        wd = np.searchsorted(self.cumulative, self.rng.random(samples)).clip(0, 3599) / 10
        ws = 9 * np.sqrt(-np.log(self.rng.uniform(math.exp(-(25 / 9) ** 2), math.exp(-(3 / 9) ** 2), samples)))
        return self._gradient(x, y, np.ones(samples), wd, ws)


def random_start(rng, n, radius):
    """Uniform legal layout, by rejection."""
    points = []
    while len(points) < n:
        for _ in range(5000):
            r, a = radius * math.sqrt(rng.random()), 2 * math.pi * rng.random()
            p = (r * math.cos(a), r * math.sin(a))
            if all(math.dist(p, q) >= SPACING + 1 for q in points):
                points.append(p)
                break
        else:
            points = []
        if len(points) == n:
            return np.array(points).T


def build(n, energy, driver, state, seen, sampled=False):
    from topfarm import TopFarmProblem
    from topfarm.constraint_components.boundary import CircleBoundaryConstraint
    from topfarm.constraint_components.constraint_aggregation import DistanceConstraintAggregation
    from topfarm.constraint_components.spacing import SpacingConstraint
    from topfarm.cost_models.cost_model_wrappers import AEPCostModelComponent

    boundary = CircleBoundaryConstraint((0, 0), RADIUS[n] - MARGIN)
    spacing = SPACING + MARGIN
    # In the stochastic phase only the gradient is used, so the value is not computed.
    cost = AEPCostModelComponent(
        ["x", "y"], n, (lambda x, y: 0.0) if sampled else seen,
        (lambda x, y: seen.clock(energy.sampled_gradient, x, y)) if sampled
        else (lambda x, y: seen.clock(energy.gradient, x, y)))
    constraints = (DistanceConstraintAggregation(boundary, n, spacing, None) if sampled
                   else [SpacingConstraint(spacing), boundary])
    return TopFarmProblem(design_vars={"x": state[0], "y": state[1]}, cost_comp=cost, driver=driver,
                          constraints=constraints)


class Best:
    """Energy with a deadline that remembers the best legal layout."""

    def __init__(self, energy, end):
        self.energy, self.end = energy, end
        self.layout, self.score, self.calls, self.gradients = None, -math.inf, 0, 0

    def clock(self, function, x, y):
        self.gradients += 1
        if time.monotonic() > self.end:
            raise TimeOver
        return function(x, y)

    def __call__(self, x, y):
        if time.monotonic() > self.end:
            raise TimeOver
        self.calls += 1
        value = self.energy.value(x, y)
        if value > self.score:
            hubs = [(f"{a:.6f}", f"{b:.6f}") for a, b in zip(x, y)]
            if not problems(hubs):
                self.layout, self.score = hubs, value
        return value


def smart_start(n, energy, seed, end):
    """TopFarm's smart start, with the wake map of the first selection model at 9 m/s."""
    import xarray as xr
    from py_wake.literature.gaussian_models import Niayifar_PorteAgel_2016
    from py_wake.site import XRSite
    from py_wake.turbulence_models import CrespoHernandez
    from topfarm.cost_models.py_wake_wrapper import PyWakeAEPCostModelComponent
    from topfarm.easy_drivers import EasyScipyOptimizeDriver
    radius = RADIUS[n] - MARGIN
    axis = np.arange(-radius, radius + 1, 65.0)
    xx, yy = np.meshgrid(axis, axis)
    site = XRSite(xr.Dataset({"P": ("wd", rose(64)), "TI": 0.075}, coords={"wd": WD}))
    model = Niayifar_PorteAgel_2016(site, models()[0], turbulenceModel=CrespoHernandez())
    component = PyWakeAEPCostModelComponent(model, n)
    problem = build(n, energy, EasyScipyOptimizeDriver(disp=False), np.zeros((2, n)), Best(energy, end))
    aep = component.get_aep4smart_start(wd=WD, ws=[9.0])
    problem.smart_start(xx, yy, aep, random_pct=2, seed=seed, show_progress=False)
    return np.array([problem["x"], problem["y"]])


def run(n, seconds, seed, share, method, source):
    from topfarm.drivers.random_search_driver import RandomizeTurbinePosition_Circle
    from topfarm.easy_drivers import EasyRandomSearchDriver, EasyScipyOptimizeDriver, EasySGDDriver
    begin = time.monotonic()
    rng = np.random.default_rng(seed)
    np.random.seed(seed)
    energy = PyWake(share, rng) if source == "pywake" else Compiled(source, share)
    best, starts = Best(energy, begin + seconds), 0
    try:
        while True:
            starts += 1
            if method in ("smart", "random"):
                state = smart_start(n, energy, int(rng.integers(1 << 31)), best.end)
            else:
                state = random_start(rng, n, RADIUS[n] - MARGIN)
            if method == "random":
                driver = EasyRandomSearchDriver(RandomizeTurbinePosition_Circle(), max_iter=10**9, max_time=seconds)
                build(n, energy, driver, state, best).optimize()
            if method == "sgd":
                driver = EasySGDDriver(maxiter=SGD_STEPS, learning_rate=26.0, gamma_min_factor=0.1)
                problem = build(n, energy, driver, state, best, sampled=True)
                problem.optimize()
                state = np.array([problem["x"], problem["y"]])
            driver = EasyScipyOptimizeDriver(maxiter=1000, tol=1e-7, disp=False)
            build(n, energy, driver, state, best).optimize()
            print(f"{starts} {time.monotonic() - begin:.0f}s {best.score:.4f}", file=sys.stderr, flush=True)
    except TimeOver:
        pass
    return best, starts


SGD_STEPS = 300


def main(args):
    if len(args) != 7:
        print(__doc__)
        return 2
    out, n, seconds, seed, share, method, source = args
    with contextlib.redirect_stdout(io.StringIO()):
        best, starts = run(int(n), float(seconds), int(seed), float(share), method, source)
    if best.layout is None:
        print("no legal layout")
        return 1
    Path(out).write_text("".join(f"{x} {y}\n" for x, y in best.layout), encoding="utf-8")
    print(n, method, seed, f"{best.score:.4f}", starts, best.calls, best.gradients)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
