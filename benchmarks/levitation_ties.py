"""The strongest simple rival of benchmarks/levitation.py: two wide rings with the same hole and two solid cylinders of the same width.

With 14 free numbers it is the family of the five free magnets without one of them. This tries every pair of ties between heights or
mirrored places that leaves the 12 numbers of a rival, and settles the best ones. About five minutes.

  python -m benchmarks.levitation_ties PAYLOAD
  python -m benchmarks.levitation_ties 1 fold    # with 1 g the ties found by ufd_rivals, from the design that UFD found alone, are better
"""
from __future__ import annotations

import itertools
import json
import sys

import numpy as np

from . import levitation_settle as settle
from .levitation_report import STORE

MAGNETS = (("wide", "hole", "m0", "h0"), ("wide", "hole", "m1", "h1"), ("narrow", None, "m2", "h2"), ("narrow", None, "m3", "h3"))
PAIRS = list(itertools.combinations(range(4), 2))
TIES = [(f"h{i}", f"h{j}", 1.0) for i, j in PAIRS] + [(f"m{i}", f"m{j}", -1.0) for i, j in PAIRS]


def family(ties):
    """Slots of levitation_settle.spread, and how many numbers are free."""
    same, ids, slots = {b: (a, s) for a, b, s in ties}, {}, [(0, 1.0), (1, 1.0), (2, 1.0), None]
    for name in itertools.chain(*MAGNETS):
        sign = 1.0
        while name in same:
            name, s = same[name]
            sign *= s
        slots.append(None if name is None else (ids.setdefault(name, 3 + len(ids)), sign))
    return slots, 3 + len(ids)


def ordered(design):
    """Body, the two rings and the two cylinders, each pair from the bottom up."""
    rings = sorted((p for p in design if p[0] != "body"), key=lambda p: (p[1][1] < 0.3, p[1][2]))
    return [p for p in design if p[0] == "body"] + rings


def search(payload, starts, seed=1):
    rng, rough = np.random.default_rng(seed), []

    def trip(y, slots, signs, spread, mesh=6):
        y = y + rng.normal(0, spread, len(y)) * np.where(np.arange(len(y)) == 4, 0.01, 1) if spread else y
        y, x = settle.settle_simple(y, slots, signs, payload, mesh, 150 if mesh == 6 else 60)
        return settle.value(x, signs, payload, mesh), y
    for ties in itertools.combinations(TIES, 2):
        slots, free = family(ties) if ties[0][1] != ties[1][1] else (None, 0)
        if free != 12:
            continue
        for design in map(ordered, starts):
            signs, y = np.array([1.0 if k == "up" else -1.0 for k, _ in design[1:]]), settle.nearest(design, slots, free)
            value, y = max((trip(y, slots, signs, s) for s in (0, 2.5)), key=lambda t: t[0])
            rough.append((value, ties, slots, signs, y))
    best = []
    for value, ties, slots, signs, y in sorted(rough, key=lambda r: -r[0])[:8]:
        for k in range(13):
            new = trip(y, slots, signs, (0.7, 2.5)[k % 2])
            if new[0] > value:
                value, y = new
        value, y = trip(y, slots, signs, 0, 12)
        best.append((value, [f"{a} = {'-' if s < 0 else ''}{b}" for a, b, s in ties], settle.parts_of(settle.spread(y, slots), signs)))
    return max(best, key=lambda b: b[0])


def fold(payload, budget=650_000, seed=2):
    """The best simple rival that ufd_rivals gets from the first design in levitation/alone/corrected.json."""
    from . import levitation as lev
    from tools import ufd_rivals
    start = json.loads((STORE.parent / "alone" / "corrected.json").read_text())[0]["design"]
    space = ufd_rivals.Space({**lev.question(payload)["problem"], "meshes": [6, 12]}, seed)
    row = ufd_rivals.shortest(space, start, budget)
    return row["score"], row["family"], row["design"]


if __name__ == "__main__":
    wanted = float(sys.argv[1])
    if sys.argv[2:] == ["fold"]:
        print(json.dumps(fold(wanted)))
        raise SystemExit
    print(json.dumps(search(wanted, [r["design"] for r in json.loads(STORE.read_text()) if r["magnets"] == 4])))
