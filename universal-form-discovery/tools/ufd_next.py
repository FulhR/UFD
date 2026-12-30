#!/usr/bin/env python3
"""Which calculation or experiment to do next, given the results so far (needs numpy).

  ufd_next.py ask SPEC.json [--out ANSWER.json]     what to do next, what to expect and whether it is worth it
  ufd_next.py verify ANSWER.json                    choose again and compare

A model of many smooth functions that agree with the results (a Gaussian process) says what each candidate could give and how sure that
is. Its settings are not fixed at one best guess: many sets that fit the data vote, which matters when there are few results.
See references/NEXT.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

SCHEMA = "ufd.next.v1"
_ROOT5 = math.sqrt(5.0)


def _phi(z: np.ndarray) -> np.ndarray:
    return np.exp(-0.5 * z * z) / math.sqrt(2 * math.pi)


def _below(z: np.ndarray) -> np.ndarray:
    """Normal distribution function, with a relative error under 2e-7 in the upper half (Numerical Recipes erfc)."""
    x = np.abs(z) / math.sqrt(2)
    t = 1 / (1 + 0.5 * x)
    c = (-1.26551223, 1.00002368, 0.37409196, 0.09678418, -0.18628806, 0.27886807, -1.13520398, 1.48851587, -0.82215223, 0.17087277)
    s = np.zeros_like(t)
    for q in reversed(c):
        s = s * t + q
    tail = 0.5 * t * np.exp(-x * x + s)
    return np.where(z > 0, 1 - tail, tail)


def bent(y: np.ndarray) -> tuple[np.ndarray, float]:
    """The results on a scale where they look normal (Yeo-Johnson), centred and with unit spread."""
    z = (y - np.median(y)) / (np.std(y) or 1.0)

    def bend(a: float) -> np.ndarray:
        up, down = np.maximum(z, 0), np.maximum(-z, 0)
        one = np.log1p(up) if abs(a) < 1e-9 else ((up + 1) ** a - 1) / a
        two = np.log1p(down) if abs(a - 2) < 1e-9 else ((down + 1) ** (2 - a) - 1) / (2 - a)
        return np.where(z >= 0, one, -two)

    def fit(a: float) -> float:
        w = bend(a)
        spread = np.var(w)
        # The last term keeps the scale straight unless the data insist.
        return -0.5 * len(z) * math.log(spread + 1e-12) + (a - 1) * float(np.sum(np.sign(z) * np.log1p(np.abs(z)))) - 2 * (a - 1) ** 2

    a = max(np.linspace(-1, 3, 41), key=fit) if len(y) > 4 else 1.0
    w = bend(float(a))
    return (w - w.mean()) / (w.std() or 1.0), float(a)


class Model:
    """Gaussian process whose settings are a crowd of samples of their posterior, moved a little after each result."""

    def __init__(self, dims: int, seed: int = 0, crowd: int | None = None):
        self.d = dims
        self.rng = np.random.default_rng(seed)
        size = crowd or 2 * (dims + 3)
        self.size = size + size % 2
        # log length of each input, log strength, log noise
        self.centre = np.r_[np.full(dims, math.sqrt(2) + 0.5 * math.log(dims) - 1.0), 0.0, -4.0]
        self.width = np.r_[np.full(dims, 1.2), 0.7, 1.5]
        self.t = self.centre + self.width * self.rng.standard_normal((self.size, dims + 2))
        self.p: np.ndarray | None = None

    def _cover(self, t: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        """Matern 5/2 between two sets of points, for every member of the crowd."""
        s = np.exp(-t[:, None, :self.d])
        u, v = a[None] * s, b[None] * s
        square = (u * u).sum(-1)[:, :, None] + (v * v).sum(-1)[:, None, :] - 2 * u @ v.transpose(0, 2, 1)
        r = np.sqrt(np.maximum(square, 0))
        return np.exp(t[:, self.d])[:, None, None] * (1 + _ROOT5 * r + 5 / 3 * r * r) * np.exp(-_ROOT5 * r)

    def _factor(self, t: np.ndarray, x: np.ndarray) -> np.ndarray:
        k = self._cover(t, x, x)
        i = np.arange(len(x))
        k[:, i, i] += np.exp(t[:, self.d + 1])[:, None] + 1e-6 * (1 + k[:, 0, 0])[:, None]
        return np.linalg.cholesky(k)

    def _score(self, t: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        prior = -0.5 * (((t - self.centre) / self.width) ** 2).sum(-1)
        t = np.clip(t, -12, 12)
        try:
            c = self._factor(t, x)
        except np.linalg.LinAlgError:
            if len(t) == 1:
                return np.array([-np.inf])
            return np.concatenate([self._score(q[None], x, y) for q in t])
        w = np.linalg.solve(c, np.broadcast_to(y[None, :, None], (len(t), len(y), 1)))[..., 0]
        return prior - 0.5 * (w * w).sum(-1) - np.log(np.diagonal(c, axis1=1, axis2=2)).sum(-1)

    def learn(self, x: np.ndarray, y: np.ndarray, rounds: int) -> None:
        """Stretch moves (Goodman and Weare, 2010): each half of the crowd moves along lines through the other half."""
        p, half = self._score(self.t, x, y), self.size // 2
        for _ in range(rounds):
            for a, b in ((slice(0, half), slice(half, None)), (slice(half, None), slice(0, half))):
                z = (1 + self.rng.random(half)) ** 2 / 2
                other = self.t[b][self.rng.integers(half, size=half)]
                new = other + z[:, None] * (self.t[a] - other)
                q = self._score(new, x, y)
                yes = np.log(self.rng.random(half)) < (self.d + 1) * np.log(z) + q - p[a]
                self.t[a], p[a] = np.where(yes[:, None], new, self.t[a]), np.where(yes, q, p[a])

    def expect(self, x: np.ndarray, y: np.ndarray, c: np.ndarray, voters: int | None = None) -> tuple[np.ndarray, np.ndarray]:
        """Mean and spread that each member of the crowd gives to each candidate."""
        t = np.clip(self.t if voters is None else self.t[self.rng.permutation(self.size)[:voters]], -12, 12)
        f, k = self._factor(t, x), self._cover(t, x, c)
        w = np.linalg.solve(f, np.concatenate([k, np.broadcast_to(y[None, :, None], (len(t), len(y), 1))], axis=2))
        k, r = w[:, :, :-1], w[:, :, -1:]
        return (k * r).sum(1), np.sqrt(np.maximum(np.exp(t[:, self.d])[:, None] - (k * k).sum(1), 1e-10))


def gain(mean: np.ndarray, spread: np.ndarray, best: float) -> np.ndarray:
    """Expected improvement over the best, averaged over the crowd."""
    z = (mean - best) / spread
    return (spread * (z * _below(z) + _phi(z))).mean(0)


def chance(mean: np.ndarray, spread: np.ndarray, best: float) -> np.ndarray:
    return _below((mean - best) / spread).mean(0)
