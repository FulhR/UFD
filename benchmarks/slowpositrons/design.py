"""Slow positrons per electron of a stack of foils behind the target: stops (Geant4) x reach a face x leave the metal x escape from the channel.

A design is a dictionary: height (mm), fill (fraction of tungsten), gap and pitch (um), stagger, cover, B (T). Values before the common calibration factor.
"""
import json
from pathlib import Path
import numpy as np
from .channel import escape

HERE = Path(__file__).parent
TABLE = {(c["height"], c["fill"]): np.array(c["stops"]) for c in json.loads((HERE / "stops.json").read_text(encoding="utf-8"))["cases"]}
HEIGHTS, FILLS = (sorted({k[i] for k in TABLE}) for i in (0, 1))
LIMITS = dict(gap=20., thickness=1.)      # um: what we accept as possible to make

STAIRCASE = dict(height=7., fill=.2, gap=21.2, pitch=52.6, stagger=.5, cover=.91)
STAIRCASE_30 = dict(height=10., fill=.2, gap=29.7, pitch=73., stagger=.5, cover=.97)
MAGNETIC = dict(height=3., fill=.2, gap=42., pitch=12.6, stagger=0., cover=.94, B=.179)
RIVAL = dict(height=3., fill=.2, gap=44.7, pitch=71.2, stagger=0., cover=.93)


def stops(height, fill):
    """Stops per slice, interpolated between the simulated cases (logarithms of both variables)."""
    def place(v, axis):
        v = min(max(v, axis[0]), axis[-1])
        i = min(max(int(np.searchsorted(axis, v)) - 1, 0), len(axis) - 2)
        return i, np.log(v / axis[i]) / np.log(axis[i + 1] / axis[i])
    i, a = place(height, HEIGHTS)
    j, b = place(fill, FILLS)
    logs = [[np.log(np.maximum(TABLE[HEIGHTS[i + p], FILLS[j + q]], 1e-9)) for q in (0, 1)] for p in (0, 1)]
    return np.exp((1 - a) * ((1 - b) * logs[0][0] + b * logs[0][1]) + a * ((1 - b) * logs[1][0] + b * logs[1][1]))


def thickness(d):
    return d["gap"] * d["fill"] / (1 - d["fill"])


def slow_yield(d, L=55., Y0=.33, **conditions):
    """Slow positrons per electron. L: diffusion length in nm. Y0: chance of leaving the metal as slow."""
    t, L = thickness(d), L * 1e-3
    reach = 2 * L / t * np.tanh(t / (2 * L))
    channel = {k: d[k] for k in ("gap", "pitch", "height", "stagger", "cover", "B") if k in d}
    return float((stops(d["height"], d["fill"]) * escape(**{**channel, **conditions})).sum() * reach * Y0 * d["cover"])
