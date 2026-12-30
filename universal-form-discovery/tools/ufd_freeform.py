#!/usr/bin/env python3
"""Free-form design: start from nothing but a linear physical law and find the shape of a field and of its sources.

The goal is a field that is strong on one surface while it stays below a limit where the sources are:

    score = min |F| on the strong points / max |F| on the limit points,     F = sum of c_k * mode_k.

No shape is given. The engine races families of shapes, grows the winner one group of modes at a time, abandons what
does not pay, removes every part that is not needed and records each decision. `explain` tells that path in order.

Laws
  vacuum  F is the gradient of a harmonic potential inside a ball and its sources are outside: static magnetic or
          electric fields, gravity, steady heat flow, ideal flow. The field is zero at the centre. The result has a
          rigorous lower bound and a ceiling. With `build`, real coils are designed for a magnetic field.
  table   the response of any linear system, computed elsewhere: one vector per source and point.

  ufd_freeform.py run SPEC [--out ARTIFACT]
  ufd_freeform.py explain ARTIFACT
  ufd_freeform.py verify ARTIFACT

A design is the best one found, not a proven optimum. Rounding errors are covered by a margin, not by directed rounding.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from collections import deque
from operator import mul
from pathlib import Path
from typing import Any, Callable, Iterable

SCHEMA = "ufd.freeform.v1"
SHARPNESS = (8, 30, 100, 400, 1500, 6000)  # the smooth score approaches the real one as this grows
ROUNDING = 1e-9  # relative margin for floating-point errors in certificates
SERIES = 100  # degrees used while searching coils
FINE_SERIES = 200  # degrees used to refine and report them
MESH_GAP = 0.004  # largest relative difference allowed between the search mesh and a finer one
KELVIN_PER_TESLA = 0.67171  # Bohr magneton over Boltzmann constant: ground-state hydrogen and antihydrogen
MU0 = 4e-7 * math.pi
PATIENCE = 3  # groups of modes in a row that may fail before growth stops
FAMILIES = (("rings", "circular rings around one axis", lambda m, sine: m == 0),
            ("two-fold", "repeats twice around the axis", lambda m, sine: m % 2 == 0 and not sine),
            ("three-fold", "repeats three times around the axis", lambda m, sine: m % 3 == 0 and not sine),
            ("free", "no symmetry at all", lambda m, sine: True))

Matrix = list  # rows of floats, one column per mode


def dot(a: Iterable[float], b: Iterable[float]) -> float:
    return sum(map(mul, a, b))


# ---------------------------------------------------------------- the search, for any linear law

class Goal:
    """Sets of points with the response of every mode. Each set is (rows, components per point)."""

    def __init__(self, strong: tuple[Matrix, int], limits: list[tuple[Matrix, int]], zero: Matrix = ()):
        self.strong, self.limits = strong, [part for part in limits if part[0]]
        self.size = len(strong[0][0])
        self._sets = [(rows, list(zip(*rows)), size, sign)
                      for (rows, size), sign in [(strong, -1)] + [(part, 1) for part in self.limits]]
        self._zero: Matrix = []  # orthonormal rows whose field must vanish
        for row in zero:
            row = list(row)
            for kept in self._zero:
                overlap = dot(row, kept)
                row = [a - overlap * b for a, b in zip(row, kept)]
            length = math.sqrt(dot(row, row))
            if length > 1e-12 * max(1.0, max(map(abs, row))):
                self._zero.append([a / length for a in row])

    def project(self, c: list[float]) -> list[float]:
        for row in self._zero:
            overlap = dot(row, c)
            c = [a - overlap * b for a, b in zip(c, row)]
        return c

    @staticmethod
    def squares(rows: Matrix, size: int, c: list[float]) -> tuple[list[float], list[float]]:
        values = [dot(row, c) for row in rows]
        return values, [sum(v * v for v in values[i:i + size]) for i in range(0, len(values), size)]

    def smooth(self, c: list[float], p: float) -> tuple[float, list[float]]:
        """log(max on the limit) - log(min on the strong points), both smoothed, and its gradient."""
        c = self.project(c)
        evaluated = [(columns, size, sign, *self.squares(rows, size, c)) for rows, columns, size, sign in self._sets]
        total, gradient = 0.0, [0.0] * len(c)
        for wanted in (-1, 1):
            chosen = [e for e in evaluated if e[2] == wanted]
            logs = [[wanted * p / 2 * math.log(q + 1e-300) for q in e[4]] for e in chosen]
            top = max(map(max, logs))
            weights = [[math.exp(max(-700.0, v - top)) for v in group] for group in logs]
            mass = sum(map(sum, weights))
            total += (top + math.log(mass)) / p
            for (columns, size, sign, values, squares), group in zip(chosen, weights):
                pull = [sign * w / mass / (q + 1e-300) for w, q in zip(group, squares)]
                scaled = [v * pull[i // size] for i, v in enumerate(values)]
                gradient = [g + dot(column, scaled) for g, column in zip(gradient, columns)]
        return total, self.project(gradient)

    def score(self, c: list[float]) -> float:
        c = self.project(c)
        top = max(max(self.squares(rows, size, c)[1]) for rows, size in self.limits)
        return math.sqrt(min(self.squares(*self.strong, c)[1]) / top) if top > 0 else 0.0

    def scaled(self, c: list[float]) -> list[float]:
        """The same shape with its largest value on the limit points equal to one."""
        c = self.project(c)
        top = math.sqrt(max(max(self.squares(rows, size, c)[1]) for rows, size in self.limits))
        if not top > 0:
            raise ValueError("a shape can vanish on every limit point, so the score has no bound: add limit points")
        return [a / top for a in c]

    def only(self, keep: list[int]) -> Goal:
        def cut(rows):
            return [[row[k] for k in keep] for row in rows]
        return Goal((cut(self.strong[0]), self.strong[1]), [(cut(r), s) for r, s in self.limits], cut(self._zero))


def descend(f: Callable, x: list[float], steps: int, memory: int = 24) -> list[float]:
    """Limited-memory BFGS with a backtracking line search."""
    value, slope = f(x)
    pairs: deque = deque(maxlen=memory)
    for _ in range(steps):
        d, used = [-g for g in slope], []
        for s, y, r in reversed(pairs):
            a = r * dot(s, d)
            used.append(a)
            d = [u - a * v for u, v in zip(d, y)]
        if pairs:
            s, y, r = pairs[-1]
            shrink = 1 / (r * dot(y, y))
            d = [shrink * u for u in d]
        for (s, y, r), a in zip(pairs, reversed(used)):
            b = r * dot(y, d)
            d = [u + (a - b) * v for u, v in zip(d, s)]
        steep = dot(slope, d)
        if not steep < 0:
            if not pairs:
                break
            pairs.clear()
            continue
        t = 1.0 if pairs else min(1.0, 0.1 / max(map(abs, d)))
        for _ in range(25):
            trial = [a + t * b for a, b in zip(x, d)]
            new, new_slope = f(trial)
            if new <= value + 1e-4 * t * steep:
                break
            bend = 2 * (new - value - t * steep)
            t = min(0.5 * t, max(0.1 * t, -steep * t * t / bend)) if bend > 0 else 0.5 * t
        else:
            if not pairs:
                break
            pairs.clear()
            continue
        s, y = [a - b for a, b in zip(trial, x)], [a - b for a, b in zip(new_slope, slope)]
        curve = dot(s, y)
        if curve > 1e-12 * math.sqrt(dot(s, s) * dot(y, y)):
            pairs.append((s, y, 1 / curve))
        gain, x, value, slope = value - new, trial, new, new_slope
        if gain < 1e-10:
            break
    return x


def fit(goal: Goal, starts: int, rng: random.Random, guess: list[float] | None = None, steps: int = 300,
        sharpness: tuple = SHARPNESS) -> tuple[float, list[float]]:
    """Best shape from several starts. All starts are compared halfway and only the best three are finished."""
    sizes = [math.sqrt(sum(dot(row, row) for row in column) / len(column)) or 1.0
             for column in ([[row[k]] for rows, _ in goal.limits for row in rows] for k in range(goal.size))]
    points = [list(guess)] if guess and any(guess) else []
    while len(points) < max(1, starts):
        points.append([rng.gauss(0, 1) / s for s in sizes])

    def unit(c):  # the variables of the search have modes of similar size
        return [a * s for a, s in zip(c, sizes)]

    def climb(z, levels):
        for p in levels:
            def f(z, p=p):
                value, slope = goal.smooth([a / s for a, s in zip(z, sizes)], p)
                return value, [g / s for g, s in zip(slope, sizes)]
            top = max(map(abs, z))
            z = descend(f, [a / top for a in z], steps)
        return z

    def quality(z):
        return goal.score([a / s for a, s in zip(z, sizes)])

    middle = len(sharpness) // 2
    runs = sorted((climb(unit(c), sharpness[:middle]) for c in points), key=quality, reverse=True)
    if guess and any(guess):
        runs = runs[:3] + [unit(guess)]  # the guess itself may already be sharp
    ends = [climb(z, sharpness[middle:]) for z in runs[:4 if guess else 3]]
    best = max(ends + runs, key=quality)
    c = goal.scaled([a / s for a, s in zip(best, sizes)])
    return goal.score(c), c


def refine(goal: Goal, fine: Goal, c: list[float], rng: random.Random, rounds: int = 12) -> tuple[Goal, list[float], int]:
    """Add the worst points of a finer mesh to the search until both meshes agree.

    Without this, a search places its peaks between the points of the mesh and reports a score that is not real.
    """
    added = 0
    for _ in range(rounds):
        c = goal.scaled(c)
        coarse = goal.score(c)
        if fine.score(c) >= coarse * (1 - MESH_GAP):
            break
        strong, limits = [], []
        for (rows, size), (more, _), sign in [(goal.strong, fine.strong, -1)] + [
                (a, b, 1) for a, b in zip(goal.limits, fine.limits)]:
            squares = Goal.squares(more, size, c)[1]
            bad = [i for i, q in enumerate(squares) if (q > 0.98 if sign > 0 else q < 1.02 * coarse ** 2)]
            bad = sorted(bad, key=lambda i: -sign * squares[i])[:120]
            known = {tuple(rows[k]) for k in range(0, len(rows), size)}
            new = [i for i in bad if tuple(more[i * size]) not in known]
            added += len(new)
            (strong if sign < 0 else limits).append((rows + [row for i in new for row in more[i * size:(i + 1) * size]], size))
        goal = Goal(strong[0], limits, goal._zero)
        _, c = fit(goal, 1, rng, c, steps=200, sharpness=SHARPNESS[2:])
    return goal, c, added


def carve(goal: Goal, c: list[float], names: list[str], allowed: float, rng: random.Random,
          starts: int = 1) -> tuple[Goal, list[float], list[str], list[dict]]:
    """Remove sources, weakest first, while the total loss stays below the allowed fraction."""
    first, removed = goal.score(c), []
    while goal.size > 1:
        reach = [abs(c[k]) * max(max(abs(row[k]) for row in rows) for rows, _ in goal.limits) for k in range(goal.size)]
        weak = min(range(goal.size), key=reach.__getitem__)
        keep = [k for k in range(goal.size) if k != weak]
        smaller = goal.only(keep)
        guess = [c[k] for k in keep]
        score = smaller.score(guess)
        if score < first * (1 - allowed):
            score, guess = fit(smaller, starts, rng, guess, steps=150, sharpness=SHARPNESS[2:])
            if score < first * (1 - allowed):
                break
        removed.append({"part": names[weak], "score": score})
        goal, c, names = smaller, smaller.scaled(guess), [names[k] for k in keep]
    return goal, c, names, removed


# ---------------------------------------------------------------- vacuum fields inside a ball

def _terms(l: int, m: int) -> list[tuple[float, int, int]]:
    """Solid harmonic of degree l and order m, divided by Re or Im (x+iy)^m: terms a * (r^2)^k * z^q."""
    f = math.factorial
    return [((-1) ** k * math.comb(l, k) * math.comb(2 * l - 2 * k, l) * f(l - 2 * k) / f(l - 2 * k - m) / 2 ** l
             / math.sqrt(f(l + m) / f(l - m)), k, l - 2 * k - m) for k in range((l - m) // 2 + 1)]


def harmonic_gradient(mode: tuple[int, int, bool], point: tuple[float, float, float]) -> tuple[float, float, float]:
    l, m, sine = mode
    x, y, z = point
    rr, w = x * x + y * y + z * z, complex(x, y)
    value = dz = dr = 0.0
    for a, k, q in _terms(l, m):
        value += a * rr ** k * z ** q
        dz += a * rr ** k * q * z ** (q - 1) if q else 0.0
        dr += a * k * rr ** (k - 1) * z ** q if k else 0.0
    power, slope = w ** m, m * w ** (m - 1) if m else 0j
    if sine:
        angular, ax, ay = power.imag, slope.imag, slope.real
    else:
        angular, ax, ay = power.real, slope.real, -slope.imag
    return (ax * value + angular * dr * 2 * x, ay * value + angular * dr * 2 * y, angular * (dr * 2 * z + dz))


def sphere_points(flat: bool, count: int) -> list[tuple[float, float, float]]:
    """Directions: half a meridian when the field has an axis, a spiral over the sphere otherwise."""
    if flat:
        return [(math.sin(t), 0.0, math.cos(t)) for t in (math.pi * i / (count - 1) for i in range(count))]
    golden, points = math.pi * (1 + math.sqrt(5)), []
    for i in range(count):
        z = 1 - (2 * i + 1) / count
        s = math.sqrt(1 - z * z)
        points.append((s * math.cos(golden * (i + 0.5)), s * math.sin(golden * (i + 0.5)), z))
    return points


def vacuum_modes(family: str, degree: int) -> list[tuple[int, int, bool]]:
    accept = next(rule for name, _, rule in FAMILIES if name == family)
    return [(degree, m, sine) for m in range(degree + 1) for sine in ((False, True) if m else (False,)) if accept(m, sine)]


def vacuum_goal(modes: list, wall: float, source: float, count: int = 0) -> Goal:
    flat = all(m == 0 for _, m, _ in modes)
    top = max(l for l, _, _ in modes)
    directions = sphere_points(flat, count or (max(41, 10 * top + 1) if flat else max(150, 14 * top * top)))

    def rows(radius):
        out = []
        for d in directions:
            values = [harmonic_gradient(mode, tuple(radius * a for a in d)) for mode in modes]
            out += [[v[i] for v in values] for i in ((0, 2) if flat else (0, 1, 2))]
        return out, 2 if flat else 3
    return Goal(rows(wall), [rows(source)])


def certify(modes: list, c: list[float], wall: float, source: float, slack: float = 1e-3) -> dict[str, Any]:
    """Bounds that hold at every point of both spheres, not only at samples.

    On a great circle each component of the field is a trigonometric polynomial of degree n = l - 1. If its largest
    value on the sphere is M, then at a distance d the value is still at least M cos(n d), and by Bernstein's
    inequality it changes by at most n M d. Cells of the sphere are divided until those two facts decide each one.
    """
    n = max(l for l, _, _ in modes) - 1
    flat = all(m == 0 for _, m, _ in modes)

    def strength(radius, t, f):
        point = (radius * math.sin(t) * math.cos(f), radius * math.sin(t) * math.sin(f), radius * math.cos(t))
        values = [harmonic_gradient(mode, point) for mode in modes]
        return math.sqrt(sum(dot(c, (v[i] for v in values)) ** 2 for i in range(3)))

    def cells(radius, decided):
        """Divide until decided(strength at the centre, distance from it) and return the number of cells."""
        start = 4 * (n + 1)
        around = 1 if flat else 2 * start
        stack = [(math.pi * (i + 0.5) / start, 2 * math.pi * (j + 0.5) / around if not flat else 0.0,
                  math.pi / start / 2, 0.0 if flat else math.pi / around)
                 for i in range(start) for j in range(around)]
        done = 0
        while stack:
            t, f, dt, df = stack.pop()
            reach = dt + df * max(math.sin(min(max(t + e, 0.0), math.pi)) for e in (-dt, 0, dt)) if df else dt
            if df and abs(t - math.pi / 2) < dt:
                reach = dt + df
            done += 1
            if done > 400_000:
                raise ValueError("the certificate needs too many cells")
            if decided(strength(radius, t, f), reach):
                continue
            for s in (-0.5, 0.5):
                for u in ((-0.5, 0.5) if df else (0,)):
                    stack.append((t + s * dt, f + u * df, dt / 2, df / 2))
        return done

    samples = 4000 if flat else 6000
    points = sphere_points(flat, samples)

    def sampled(radius, choose):
        return choose(math.sqrt(sum(dot(c, (harmonic_gradient(mode, tuple(radius * a for a in d))[i] for mode in modes)) ** 2
                                    for i in range(3))) for d in points)

    slack = slack if flat else max(slack, 0.03)
    upper = sampled(source, max) * (1 + slack)
    # A cell that contains the maximum M has M cos(n d) <= strength at its centre, so M <= upper if all cells pass.
    outside = cells(source, lambda v, d: n * d < 1 and v <= upper * math.cos(n * d) * (1 - ROUNDING))
    lower = sampled(wall, min) - slack * upper
    inside = cells(wall, lambda v, d: v - n * upper * d >= lower + ROUNDING * upper) if lower > 0 else 0
    return {"at_least": max(0.0, lower) / upper, "strong_at_least": max(0.0, lower), "limit_at_most": upper,
            "cells": inside + outside, "degree": n}


# ---------------------------------------------------------------- coils: circular windings with a rectangular section

def _gauss(n: int) -> list[tuple[float, float]]:
    nodes = []
    for i in range(n):
        x = math.cos(math.pi * (i + 0.75) / (n + 0.5))
        for _ in range(100):
            p, q = 1.0, 0.0
            for k in range(1, n + 1):
                p, q = ((2 * k - 1) * x * p - (k - 1) * q) / k, p
            slope = n * (x * p - q) / (x * x - 1)
            x -= p / slope
            if abs(p / slope) < 1e-15:
                break
        nodes.append((x, 2 / ((1 - x * x) * slope * slope)))
    return nodes


def _legendre(x: float, top: int) -> list[float]:
    p = [1.0, x]
    for k in range(2, top + 1):
        p.append(((2 * k - 1) * x * p[-1] - (k - 1) * p[-2]) / k)
    return p


class Winding:
    """Blocks of uniform current around the z axis, in spherical coordinates.

    A block is (inner radius, outer radius, first angle, last angle) with unit current density. Its vector potential is
    expanded in associated Legendre functions, so the field is exact up to the last degree, also inside the conductor.
    Fields are in units of mu0 * current density * length.
    """

    def __init__(self, blocks: list[tuple[float, float, float, float]], top: int):
        self.blocks, self.top = blocks, top
        nodes, spans, self.angular = _gauss(max(24, top // 4)), {}, []
        for _, _, a, b in blocks:
            if (a, b) not in spans:
                total = [0.0] * (top + 1)
                for u, w in nodes:
                    x = math.cos((a + b) / 2 + (b - a) / 2 * u)
                    p = _legendre(x, top + 1)
                    for k in range(1, top + 1):  # sin * (-dP_k/dangle)
                        total[k] += w * (b - a) / 2 * k * (k + 1) / (2 * k + 1) * (p[k - 1] - p[k + 1])
                spans[a, b] = [0.0] + [total[k] / (2 * k * (k + 1)) for k in range(1, top + 1)]
            self.angular.append(spans[a, b])

    def field(self, radius: float, angles: list[float]) -> tuple[Matrix, int]:
        """Rows of the radial and polar components at each angle, one column per block."""
        radial, polar = [], []
        parts: dict[tuple[float, float], tuple[list[float], list[float]]] = {}
        r = radius
        for (r0, r1, _, _), weight in zip(self.blocks, self.angular):
            if (r0, r1) not in parts:
                up, down = [0.0], [0.0]
                cut = min(max(r, r0), r1)
                for k in range(1, self.top + 1):
                    # Currents below the point count with r^-(k+1), and those above it with r^k.
                    up.append((cut * (cut / r) ** (k + 2) - r0 * (r0 / r) ** (k + 2)) * r / (k + 3) if r > r0 else 0.0)
                    down.append(0.0 if r >= r1 else r * r * math.log(r1 / cut) if k == 2
                                else r * r * ((r / r1) ** (k - 2) - (r / cut) ** (k - 2)) / (2 - k))
                parts[r0, r1] = up, down
            up, down = parts[r0, r1]
            radial.append([w * (u + d) / r * k * (k + 1) for k, (w, u, d) in enumerate(zip(weight, up, down))])
            polar.append([w * (k * u - (k + 1) * d) / r for k, (w, u, d) in enumerate(zip(weight, up, down))])
        rows = []
        for t in angles:
            p = _legendre(math.cos(t), self.top + 1)
            s = math.sin(t)
            dp = [0.0] + [k * (k + 1) / (2 * k + 1) * (p[k - 1] - p[k + 1]) / s if s > 1e-9 else 0.0
                          for k in range(1, self.top + 1)]
            rows += [[dot(q, p) for q in radial], [dot(q, dp) for q in polar]]
        return rows, 2


def coil_blocks(build: dict[str, Any], mirrored: bool) -> list[tuple[float, float, float, float]]:
    layers, rows = build["layers"], build["rows"]
    low, high = math.radians(build["opening_degrees"]), math.pi - math.radians(build["opening_degrees"])
    r = [build["inner"] + (build["outer"] - build["inner"]) * i / layers for i in range(layers + 1)]
    t = [low + (high - low) * i / rows for i in range(rows + 1)]
    return [(r[i], r[i + 1], t[j], t[j + 1]) for i in range(layers) for j in range(rows // 2 if mirrored else rows)]


def coil_goal(blocks: list, build: dict[str, Any], wall: float, mirrored: bool, top: int, fine: int = 1) -> Goal:
    """The limit is the field anywhere in the shell of conductor, and the current density if one is given."""
    n = len(blocks)
    winding = Winding(blocks + [(a, b, math.pi - d, math.pi - c) for a, b, c, d in blocks] if mirrored else blocks, top)
    count = max(31, 4 * build["rows"] + 1) * fine
    angles = [math.pi / (2 if mirrored else 1) * i / (count - 1) for i in range(count)]

    def join(part):  # a mirrored block carries the opposite current
        return ([[row[k] - row[k + n] for k in range(n)] for row in part[0]], part[1]) if mirrored else part

    levels = 2 * build["layers"] * fine
    shell: Matrix = []
    for i in range(levels + 1):
        shell += join(winding.field(build["inner"] + (build["outer"] - build["inner"]) * i / levels, angles))[0]
    limits = [(shell, 2)]
    if build["current_limit"]:
        limits.append(([[1 / build["current_limit"] if j == k else 0.0 for j in range(n)] for k in range(n)], 1))
    centre = [] if mirrored else [winding.field(1e-6 * wall, [0.0])[0][0]]
    return Goal(join(winding.field(wall, angles)), limits, centre)


def _pair(a: float, b: float, t: float, u: float, build: dict[str, Any], wall: float, top: int, fine: int) -> float:
    """Score of two equal coils with opposite currents, between radii a and b and between angles t and u."""
    goal = coil_goal([(a, b, t, u)], build | {"layers": 2, "rows": 14, "current_limit": None}, wall, True, top, fine)
    weakest = math.sqrt(min(goal.squares(*goal.strong, [1.0])[1]))
    largest = math.sqrt(max(goal.squares(*goal.limits[0], [1.0])[1]))
    return weakest / max(largest, 1 / build["current_limit"] if build["current_limit"] else 0.0)


def two_coils(build: dict[str, Any], wall: float, rng: random.Random) -> tuple[float, dict[str, list[float]]]:
    """The classical trap: two equal coils with opposite currents. Its four dimensions are free, not tied to the grid."""
    low = math.radians(build["opening_degrees"])

    def pair(x, top, fine):
        a, b = sorted(build["inner"] + (build["outer"] - build["inner"]) * v for v in x[:2])
        t, u = sorted(low + (math.pi / 2 - low) * v for v in x[2:])
        if b - a < 0.02 * wall or u - t < 0.02:
            return 0.0, {}
        return _pair(a, b, t, u, build, wall, top, fine), {"radius": [a, b], "angle_degrees": [math.degrees(t), math.degrees(u)]}

    # Differential evolution on a light model, then the best members are measured like any other coil.
    crowd = [[rng.random() for _ in range(4)] for _ in range(24)]
    values = [pair(x, 60, 1)[0] for x in crowd]
    for _ in range(30):
        for i, x in enumerate(crowd):
            p, q, r = rng.sample(crowd, 3)
            top = crowd[max(range(len(crowd)), key=values.__getitem__)]
            base = top if rng.random() < 0.5 else p
            y = [min(1.0, max(0.0, b + 0.7 * (c - d))) if rng.random() < 0.8 else a for a, b, c, d in zip(x, base, q, r)]
            value = pair(y, 60, 1)[0]
            if value >= values[i]:
                crowd[i], values[i] = y, value
    best = sorted(range(len(crowd)), key=values.__getitem__, reverse=True)[:8]
    return max((pair(crowd[i], FINE_SERIES + 40, 3) for i in best), key=lambda found: found[0])


def tolerance(goal: Goal, c: list[float], centre: Matrix, rng: random.Random, error: float, trials: int) -> float:
    """Worst score when every block misses its current by up to `error`, without correcting the centre."""
    worst = math.inf
    free = Goal(goal.strong, goal.limits)
    for _ in range(trials):
        d = [v * (1 + rng.uniform(-error, error)) for v in c]
        middle = math.sqrt(sum(dot(row, d) ** 2 for row in centre))
        top = math.sqrt(max(max(free.squares(rows, size, d)[1]) for rows, size in free.limits))
        worst = min(worst, free.score(d) - middle / top)
    return worst


# ---------------------------------------------------------------- the autonomous path

def _mode_name(mode: tuple[int, int, bool]) -> str:
    l, m, sine = mode
    return f"degree {l}" + (f" order {m}{' sine' if sine else ''}" if m else "")


def explore_vacuum(spec: dict[str, Any], rng: random.Random, note: Callable) -> dict[str, Any]:
    wall, source, gain, starts = spec["wall"], spec["source"], spec["min_gain"], spec["starts"]
    single = []
    for degree in range(2, min(spec["max_degree"], 4) + 1):
        modes = vacuum_modes("rings", degree)
        single.append((vacuum_goal(modes, wall, source).score([1.0]), degree))
    note("textbook", "one pure ring-shaped mode at a time", f"best is degree {max(single)[1]}", max(single)[0],
         modes=[(max(single)[1], 0, False)], coefficients=[1.0])

    pilot = min(4, spec["max_degree"])
    race = []
    for name, text, _ in FAMILIES:
        if name not in spec["families"]:
            continue
        modes = [m for degree in range(2, pilot + 1) for m in vacuum_modes(name, degree)]
        tries = max(starts, 60 // len(modes))  # small families are cheap and also have false summits
        score, c = fit(vacuum_goal(modes, wall, source), tries, rng, sharpness=SHARPNESS[:4])
        goal = vacuum_goal(modes, wall, source, 181 if name == "rings" else 1200)
        race.append((goal.score(c), len(modes), name, text, modes, c))
    top = max(r[0] for r in race)
    winner = min((r for r in race if r[0] >= top - gain), key=lambda r: r[1])
    for score, size, name, text, modes, c in race:
        kept = name == winner[2]
        why = "simplest family among the best" if kept else "worse" if score < top - gain else \
            "not better than a simpler family"
        note("race", f"family '{name}': {text}, {size} modes up to degree {pilot}", ("keep: " if kept else "abandon: ") + why,
             score, modes=modes, coefficients=c)

    family, modes, c, best, misses = winner[2], [], [], 0.0, 0
    for degree in range(2, spec["max_degree"] + 1):
        added = vacuum_modes(family, degree)
        trial = modes + added
        goal = vacuum_goal(trial, wall, source)
        score, d = fit(goal, starts if modes else 2 * starts, rng, c + [0.0] * len(added) if modes else None)
        score = vacuum_goal(trial, wall, source, 361 if family == "rings" else 1500).score(d)
        if score > best + gain:
            note("grow", f"add degree {degree}", f"keep: gains {score - best:.4f}", score, modes=trial, coefficients=d)
            modes, c, best, misses = trial, d, score, 0
        else:
            note("grow", f"add degree {degree}", f"abandon: gains {max(0.0, score - best):.4f}, less than {gain:g}", score,
                 modes=trial, coefficients=d)
            misses += 1
            if misses == PATIENCE:
                note("stop", f"{PATIENCE} degrees in a row did not pay", "stop growing", best, modes=modes, coefficients=c)
                break
    c = vacuum_goal(modes, wall, source, 361 if family == "rings" else 1500).scaled(c)
    c = [float(f"{v:.10g}") for v in c]
    anatomy = []
    for degree in sorted({m[0] for m in modes}):
        rest = [k for k, m in enumerate(modes) if m[0] != degree]
        if rest:
            goal = vacuum_goal([modes[k] for k in rest], wall, source)
            score, _ = fit(goal, 2, rng, [c[k] for k in rest], sharpness=SHARPNESS[1:5])
            anatomy.append({"without": f"degree {degree}", "score": score, "loss": best - score})
    certificate = certify(modes, c, wall, source)
    if certificate["at_least"] > wall / source:
        raise ValueError("the certificate exceeds the ceiling, so one of the two is wrong")
    note("certify", "bound the field at every point of both spheres", "holds everywhere, not only at samples",
         certificate["at_least"], modes=modes, coefficients=c)
    return {"law": "vacuum", "family": family, "modes": modes, "coefficients": c, "score": best, "anatomy": anatomy,
            "certificate": certificate, "ceiling": wall / source}


def explore_coils(spec: dict[str, Any], ideal: dict[str, Any], rng: random.Random, note: Callable) -> dict[str, Any]:
    build, wall = spec["build"], spec["wall"]
    if ideal["family"] != "rings":
        raise ValueError("coils can only be designed for the ring family")
    mirrored = all(m[0] % 2 == 0 for m in ideal["modes"])
    if mirrored:
        note("inherit", "the ideal field only kept even degrees", "coils come in mirrored pairs with opposite currents",
             ideal["score"])
    blocks = coil_blocks(build, mirrored)
    goal = coil_goal(blocks, build, wall, mirrored, SERIES)
    fine = coil_goal(blocks, build, wall, mirrored, FINE_SERIES, 2)
    classic, shape = two_coils(build, wall, rng)
    note("rival", "two equal coils with opposite currents, with free size and place", "this is the design to beat",
         classic, coil=shape)
    score, c = fit(goal, spec["starts"], rng, steps=200)
    real = fine.score(c)
    note("coils", f"{len(blocks)} free blocks" + (" and their mirror images" if mirrored else ""),
         f"distrust: a mesh with four times more points gives {real:.4f}" if real < score * (1 - MESH_GAP) else "keep", score)
    goal, c, added = refine(goal, fine, c, rng)
    note("refine", f"search again with the {added} worst points of the finer mesh", "both meshes agree"
         if fine.score(c) >= goal.score(c) * (1 - MESH_GAP) else "the finer mesh still gives less", fine.score(c))
    names = [str(k) for k in range(len(blocks))]
    slim, c, names, removed = carve(goal, c, names, build["simplify"], rng)
    keep = [int(k) for k in names]
    slim, c, _ = refine(slim, fine.only(keep), c, rng)
    kept = [blocks[k] for k in keep]
    note("carve", f"remove blocks while losing less than {100 * build['simplify']:g} %",
         f"{len(removed)} of {len(blocks)} blocks were not needed", fine.only(keep).score(c))
    finest = coil_goal(kept, build, wall, mirrored, FINE_SERIES + 40, 3)
    coarse, c = slim.score(c), [float(f"{v:.8g}") for v in finest.scaled(c)]
    score = finest.score(c)
    if score > ideal["ceiling"] or score < 0.98 * coarse:
        raise ValueError(f"the coils exploit the mesh: {coarse:.4f} in the search and {score:.4f} on a finer mesh")
    note("recheck", f"measure once more with {FINE_SERIES + 40} degrees and a third mesh", "reported value, below the "
         f"ceiling and {100 * (coarse - score) / coarse:.2f} % from the search", score)
    table = [{"radius": [a, b], "angle_degrees": [math.degrees(t), math.degrees(u)], "current": v}
             for (a, b, t, u), v in zip(kept, c)]
    if mirrored:
        table += [{"radius": e["radius"], "angle_degrees": [180 - e["angle_degrees"][1], 180 - e["angle_degrees"][0]],
                   "current": -e["current"]} for e in reversed(table)]
    every = [(e["radius"][0], e["radius"][1], *map(math.radians, e["angle_degrees"])) for e in table]
    whole = coil_goal(every, build, wall, False, SERIES)
    middle = Winding(every, SERIES).field(1e-6 * wall, [0.0, math.pi / 2])[0]
    error = 0.01
    worst = tolerance(whole, [e["current"] for e in table], middle, rng, error, 50)
    note("tolerance", f"50 trials with every current wrong by up to {100 * error:g} %", "worst case", worst)
    return {"blocks": table, "score": score, "classical": classic, "worst_with_current_errors": worst,
            "current_error": error, "mirrored": mirrored, "real_units": real_units(spec, table, score)}


def real_units(spec: dict[str, Any], table: list[dict], score: float) -> dict[str, Any] | None:
    scale = spec["build"].get("scale")
    if not scale:
        return None
    field, metre = scale["peak_field_tesla"], scale["wall_radius_metre"] / spec["wall"]
    density = field / (MU0 * metre)  # one unit of current density, in A/m^2
    volume = turns = 0.0
    for e in table:
        (a, b), (t, u) = e["radius"], map(math.radians, e["angle_degrees"])
        area = (b * b - a * a) / 2 * (u - t) * metre ** 2
        e["ampere_turns"] = e["current"] * density * area
        volume += 2 * math.pi * (b ** 3 - a ** 3) / 3 * (math.cos(t) - math.cos(u)) * metre ** 3
        turns += abs(e["ampere_turns"])
    return {"peak_field_tesla": field, "wall_field_tesla": score * field, "wall_radius_metre": scale["wall_radius_metre"],
            "largest_current_density_A_per_mm2": max(abs(e["current"]) for e in table) * density / 1e6,
            "conductor_volume_cm3": volume * 1e6, "total_ampere_turns": turns,
            "magnetic_pressure_MPa": field ** 2 / (2 * MU0) / 1e6,
            "trap_depth_kelvin_ground_state_antihydrogen": score * field * KELVIN_PER_TESLA}


def table_goal(spec: dict[str, Any]) -> Goal:
    def rows(name):
        data = spec[name]
        size = len(data[0][0])
        return [[source[i][k] for source in data] for i in range(len(data[0])) for k in range(size)], size
    return Goal(rows("strong"), [rows("limit")], rows("zero")[0] if spec["zero"] else ())


def explore_table(spec: dict[str, Any], rng: random.Random, note: Callable) -> dict[str, Any]:
    goal, names = table_goal(spec), spec["sources"]
    single = [goal.only([k]).score([1.0]) if not spec["zero"] else 0.0 for k in range(goal.size)]
    first = max(range(goal.size), key=single.__getitem__)
    note("textbook", "one source at a time", f"best is {names[first]}", single[first])
    score, c = fit(goal, spec["starts"], rng)
    note("free", f"all {goal.size} sources together", "keep" if score > single[first] else "no better than one source", score)
    slim, c, kept, removed = carve(goal, c, names, spec["min_gain"], rng)
    note("carve", f"remove sources while losing less than {100 * spec['min_gain']:g} %",
         f"{len(removed)} of {goal.size} sources were not needed", slim.score(c))
    c = [float(f"{v:.10g}") for v in slim.scaled(c)]
    anatomy = []
    for k, name in enumerate(kept):
        rest = [j for j in range(len(kept)) if j != k]
        if rest:
            loss, _ = fit(slim.only(rest), 2, rng, [c[j] for j in rest], sharpness=SHARPNESS[1:5])
            anatomy.append({"without": name, "score": loss, "loss": slim.score(c) - loss})
    return {"law": "table", "sources": kept, "coefficients": c, "score": slim.score(c), "anatomy": anatomy}


# ---------------------------------------------------------------- specification, artifact and explanation

def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _number(value: Any, name: str, low: float, high: float, whole: bool = False) -> Any:
    if isinstance(value, bool) or not isinstance(value, int if whole else (int, float)) or not low <= value <= high:
        raise ValueError(f"{name} must be {'an integer' if whole else 'a number'} from {low:g} to {high:g}")
    return value


def _known(raw: Any, allowed: set[str], where: str) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError(f"{where} must be a JSON object")
    if set(raw) - allowed:
        raise ValueError(f"unknown fields in {where}: " + ", ".join(sorted(set(raw) - allowed)))
    return raw


def _responses(data: Any, name: str, count: int) -> list:
    shape = None
    if not isinstance(data, list) or len(data) != count:
        raise ValueError(f"{name} needs one list of points per source")
    for source in data:
        if not isinstance(source, list) or not source or not all(isinstance(p, list) and p for p in source):
            raise ValueError(f"{name}: each source needs a vector for every point")
        found = len(source), len(source[0])
        shape = shape or found
        if found != shape or any(len(p) != shape[1] for p in source):
            raise ValueError(f"{name}: all sources need the same points and components")
        for point in source:
            for v in point:
                _number(v, name, -1e12, 1e12)
    if shape[0] * count > 2_000_000:
        raise ValueError(f"{name} is too large")
    return data


def normalize_spec(raw: Any) -> dict[str, Any]:
    common = {"name", "domain", "question", "law", "seed", "starts", "min_gain"}
    law = raw.get("law") if isinstance(raw, dict) else None
    if law not in ("vacuum", "table"):
        raise ValueError("law must be 'vacuum' or 'table'")
    _known(raw, common | ({"wall", "source", "max_degree", "families", "build"} if law == "vacuum"
                          else {"sources", "strong", "limit", "zero"}), "the specification")
    spec = {"name": raw.get("name", "free form"), "domain": raw.get("domain", "field design"),
            "question": raw.get("question", ""), "law": law,
            "seed": _number(raw.get("seed", 0), "seed", 0, 2 ** 63, True),
            "starts": _number(raw.get("starts", 6), "starts", 1, 200, True),
            "min_gain": _number(raw.get("min_gain", 0.004), "min_gain", 1e-6, 0.5)}
    if not all(isinstance(spec[k], str) for k in ("name", "domain", "question")):
        raise ValueError("name, domain and question must be text")
    if law == "table":
        names = raw.get("sources")
        if (not isinstance(names, list) or not 1 <= len(names) <= 400 or not all(isinstance(n, str) and n for n in names)
                or len(set(names)) != len(names)):
            raise ValueError("sources must be a list of 1 to 400 distinct names")
        spec |= {"sources": names, "strong": _responses(raw.get("strong"), "strong", len(names)),
                 "limit": _responses(raw.get("limit"), "limit", len(names)),
                 "zero": _responses(raw["zero"], "zero", len(names)) if raw.get("zero") else None}
        return spec
    families = raw.get("families", [f[0] for f in FAMILIES])
    if not isinstance(families, list) or not families or set(families) - {f[0] for f in FAMILIES}:
        raise ValueError("families must be chosen from " + ", ".join(f[0] for f in FAMILIES))
    wall = _number(raw.get("wall", 1.0), "wall", 1e-3, 1e3)
    spec |= {"wall": wall, "source": _number(raw.get("source"), "source", wall, 20 * wall),
             "max_degree": _number(raw.get("max_degree", 12), "max_degree", 2, 24, True), "families": families,
             "build": None}
    if raw.get("build") is not None:
        b = _known(raw["build"], {"inner", "outer", "layers", "rows", "opening_degrees", "current_limit", "simplify",
                                  "scale"}, "build")
        inner = _number(b.get("inner", spec["source"]), "inner", spec["source"], 20 * wall)
        spec["build"] = {
            "inner": inner, "outer": _number(b.get("outer"), "outer", inner * 1.001, 40 * wall),
            "layers": _number(b.get("layers", 2), "layers", 1, 8, True),
            "rows": _number(b.get("rows", 14), "rows", 2, 60, True),
            "opening_degrees": _number(b.get("opening_degrees", 15), "opening_degrees", 0, 80),
            "current_limit": None if b.get("current_limit") is None
            else _number(b["current_limit"], "current_limit", 1e-6, 1e9),
            "simplify": _number(b.get("simplify", 0.01), "simplify", 0, 0.5), "scale": None}
        if spec["build"]["rows"] % 2:
            raise ValueError("rows must be even")
        if b.get("scale") is not None:
            scale = _known(b["scale"], {"peak_field_tesla", "wall_radius_metre", "current_density_A_per_mm2"}, "scale")
            field = _number(scale.get("peak_field_tesla"), "peak_field_tesla", 1e-6, 100)
            radius = _number(scale.get("wall_radius_metre"), "wall_radius_metre", 1e-6, 100)
            density = scale.get("current_density_A_per_mm2")
            spec["build"]["scale"] = {"peak_field_tesla": field, "wall_radius_metre": radius,
                                      "current_density_A_per_mm2": density}
            if density is not None:
                _number(density, "current_density_A_per_mm2", 1e-6, 1e6)
                spec["build"]["current_limit"] = density * 1e6 * MU0 * radius / wall / field
    return spec


LIMITS = {
    "vacuum": "Best design found, not a proven optimum. The certificate covers the ideal field. The ceiling holds for every "
              "field that is zero at the centre. The values of the coils are calculated, not measured on a device. Heat, "
              "forces, quenches, supports and how particles enter are not modelled.",
    "table": "Best design found, not a proven optimum. It is only as good as the supplied responses."}


def run(raw: Any) -> dict[str, Any]:
    spec = normalize_spec(raw)
    rng, steps = random.Random(spec["seed"]), []

    def note(step, tried, decision, score, **data):
        steps.append({"step": step, "tried": tried, "decision": decision, "score": score} | data)

    if spec["law"] == "vacuum":
        design = explore_vacuum(spec, rng, note)
        if spec["build"]:
            design["coils"] = explore_coils(spec, design, rng, note)
    else:
        design = explore_table(spec, rng, note)
    artifact = {"schema": SCHEMA, "spec": spec, "steps": steps, "design": design, "limits": LIMITS[spec["law"]]}
    artifact = json.loads(json.dumps(artifact, allow_nan=False))
    artifact["sha256"] = _digest(artifact)
    return artifact


def verify(artifact: Any) -> list[str]:
    """Compute again every recorded shape, the certificate, the coils and their units.

    The search is not repeated, so the scores of the trials with wrong currents and of the shape without each part
    are only checked against the other places where the artifact states them.
    """
    issues = []

    def same(a, b, what, tolerance=1e-6):
        if not math.isclose(a, b, rel_tol=tolerance, abs_tol=1e-9):
            issues.append(f"{what}: {b:.6g} is recorded but {a:.6g} was computed")

    def losses(design):
        for part in design["anatomy"]:
            same(design["score"] - part["score"], part["loss"], "loss without " + part["without"])

    try:
        if artifact["schema"] != SCHEMA or _digest({k: v for k, v in artifact.items() if k != "sha256"}) != artifact["sha256"]:
            issues.append("the content does not match its digest")
        spec, design = artifact["spec"], artifact["design"]
        if normalize_spec({k: v for k, v in spec.items() if v is not None}) != spec:
            issues.append("the specification is not in its normal form")
        if artifact.get("limits") != LIMITS[spec["law"]]:
            issues.append("the stated limits were changed")
        if spec["law"] == "table":
            goal = table_goal(spec).only([spec["sources"].index(name) for name in design["sources"]])
            same(goal.score(design["coefficients"]), design["score"], "score")
            losses(design)
            return issues
        wall, source = spec["wall"], spec["source"]
        for i, step in enumerate(artifact["steps"]):
            if step["step"] in ("race", "grow", "stop"):
                modes = [tuple(m) for m in step["modes"]]
                flat = all(m[1] == 0 for m in modes)
                count = (181 if flat else 1200) if step["step"] == "race" else 361 if flat else 1500
                same(vacuum_goal(modes, wall, source, count).score(step["coefficients"]), step["score"], f"step {i + 1}")
        modes = [tuple(m) for m in design["modes"]]
        found = certify(modes, design["coefficients"], wall, source)
        if set(found) != set(design["certificate"]):
            issues.append("certificate: unexpected fields")
        for name, value in found.items():
            same(value, design["certificate"][name], "certificate" if name == "at_least" else f"certificate, {name}")
        flat = all(m[1] == 0 for m in modes)
        same(vacuum_goal(modes, wall, source, 361 if flat else 1500).score(design["coefficients"]), design["score"], "score")
        losses(design)
        same(wall / source, design["ceiling"], "ceiling")
        coils = design.get("coils")
        if coils:
            blocks = [(*e["radius"], *map(math.radians, e["angle_degrees"])) for e in coils["blocks"]]
            goal = coil_goal(blocks, spec["build"], wall, False, FINE_SERIES + 40, 3)
            same(goal.score([e["current"] for e in coils["blocks"]]), coils["score"], "coils", 2e-3)
            table = [dict(e) for e in coils["blocks"]]
            units = real_units(spec, table, coils["score"])
            if (units is None) != (coils["real_units"] is None) or units and set(units) != set(coils["real_units"]):
                issues.append("real units: unexpected fields")
            for name, value in (units or {}).items():
                same(value, coils["real_units"][name], f"real units, {name}")
            for i, (e, made) in enumerate(zip(coils["blocks"], table), 1):
                if units:
                    same(made["ampere_turns"], e["ampere_turns"], f"ampere-turns of winding {i}")
            notes = {s["step"]: s["score"] for s in artifact["steps"]}
            for step, name in (("rival", "classical"), ("tolerance", "worst_with_current_errors"), ("recheck", "score")):
                same(notes[step], coils[name], f"coils, {name}")
            shape = next(s["coil"] for s in artifact["steps"] if s["step"] == "rival")
            if shape:
                same(_pair(*shape["radius"], *map(math.radians, shape["angle_degrees"]), spec["build"], wall,
                           FINE_SERIES + 40, 3), coils["classical"], "rival")
    except (KeyError, TypeError, ValueError, IndexError, ArithmeticError) as error:
        issues.append(f"malformed artifact: {error!r}")
    return issues


def story(artifact: dict[str, Any]) -> str:
    """The path in plain sentences, in the order in which it happened, followed by the building plan."""
    spec, design = artifact["spec"], artifact["design"]
    lines = [f"# {spec['name']}", "", spec["question"] or "Which field is strongest where it is wanted for the same limit at its sources?",
             "", "## How the answer was reached", ""]
    for i, s in enumerate(artifact["steps"], 1):
        lines.append(f"{i}. **{s['step']}** — {s['tried']}. Score {s['score']:.4f}. {s['decision'][0].upper()}{s['decision'][1:]}.")
    lines += ["", "## The mathematics", "", "Score = min |F| on the strong points / max |F| on the limit points.", ""]
    if spec["law"] == "vacuum":
        proof = design["certificate"]
        lines += [f"F = grad(phi), and phi is the sum of these harmonic terms, with the wall at radius {spec['wall']:g} and the sources "
                  f"outside {spec['source']:g}:", ""]
        lines += [f"- {_mode_name(tuple(m))}: {c:.8g}" for m, c in zip(design["modes"], design["coefficients"])]
        lines += ["", f"- Found: {design['score']:.4f}. Certified at every point: at least {proof['at_least']:.4f} ({proof['cells']} cells).",
                  f"- No field that is zero at the centre can exceed {design['ceiling']:.4f}."]
    else:
        lines += [f"- {name}: {c:.8g}" for name, c in zip(design["sources"], design["coefficients"])]
    lines += ["", "What is lost without each part:", ""]
    lines += [f"- {a['without']}: {a['loss']:.4f}" for a in design["anatomy"]] or ["- it is a single part"]
    coils = design.get("coils")
    if coils:
        lines += ["", "## Building plan", "",
                  f"Circular windings around one axis. Score {coils['score']:.4f}, against {coils['classical']:.4f} for the best pair of "
                  f"opposite coils found in the same space. With every current wrong by up to {100 * coils['current_error']:g} %, at least "
                  f"{coils['worst_with_current_errors']:.4f} in 50 trials.", ""]
        units = coils["real_units"]
        lines += ["| Winding | Radius | Angle from the axis | Relative current density |" + (" Ampere-turns |" if units else ""),
                  "|---:|---|---|---:|" + ("---:|" if units else "")]
        top = max(abs(e["current"]) for e in coils["blocks"])
        for i, e in enumerate(coils["blocks"], 1):
            lines.append(f"| {i} | {e['radius'][0]:.4g} to {e['radius'][1]:.4g} | {e['angle_degrees'][0]:.1f}° to {e['angle_degrees'][1]:.1f}° | "
                         f"{e['current'] / top:+.3f} |" + (f" {e['ampere_turns']:+.0f} |" if units else ""))
        if units:
            lines += [""] + [f"- {name.replace('_', ' ')}: {value:.4g}" for name, value in units.items()]
    lines += ["", "## Reality check", "", "Not done yet, so this advantage is undecided. Score this design and its rival, unchanged, with the physics that "
              "this law leaves out, and give the scores to ufd_reality.py."]
    return "\n".join(lines + ["", "## Limits", "", artifact["limits"]])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    go = commands.add_parser("run")
    go.add_argument("spec")
    go.add_argument("--out")
    for name in ("explain", "verify"):
        commands.add_parser(name).add_argument("artifact")
    args = parser.parse_args(argv)
    try:
        value = json.loads(Path(args.spec if args.command == "run" else args.artifact).read_text(encoding="utf-8"))
        if args.command == "run":
            artifact = run(value)
            if args.out:
                with open(args.out, "x", encoding="utf-8") as handle:
                    json.dump(artifact, handle, indent=1, allow_nan=False)
                    handle.write("\n")
            print(story(artifact))
            return 0
        if args.command == "explain":
            print(story(value))
            return 0
        issues = verify(value)
        print("\n".join(["NOT VERIFIED"] + issues) if issues else
                  "VERIFIED: the shapes, the certificate and the coils were computed again. Not repeated: the search, "
                  "the trials with wrong currents and the loss without each part")
        return 1 if issues else 0
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
