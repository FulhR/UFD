"""Row of bored piles in clay under a stiff cap.   units: kN, m, kPa"""
from collections import namedtuple
from dataclasses import dataclass
import math

CU = 80.0          # undrained strength
ALPHA = 0.5        # adhesion on the shaft
G_SOIL = 12000.0   # shear modulus
POISSON = 0.5

Check = namedtuple("Check", "concrete safety settlement spacing")


@dataclass
class Pile:
    x: float         # position along the cap, from the point under the column
    diameter: float
    length: float


def _stiffness(pile):
    # Randolph & Wroth, stiff floating pile, shaft plus base
    r = pile.diameter / 2
    zeta = math.log(2.5 * pile.length * (1 - POISSON) / r)
    return 2 * math.pi * G_SOIL * pile.length / zeta + 4 * G_SOIL * r / (1 - POISSON)


def check_piles(piles, load, moment):
    """Share a column load among the piles and check them.

    load   : vertical load on the cap, kN
    moment : overturning moment along the row, kNm; it can act both ways
    Result : concrete   volume of all the piles, m3
             safety     worst capacity / force, shaft only for piles in tension
             settlement of the cap centre, mm, larger of the two ways
             spacing    smallest centre distance / larger diameter of the two

    No group effect, own weight of the piles neglected.
    """
    if len(piles) < 2:
        raise ValueError("a cap needs two piles or more")
    if any(p.diameter <= 0 or p.length < 2 * p.diameter for p in piles):
        raise ValueError("bad pile size")
    row = sorted(piles, key=lambda p: p.x)
    spacing = min((b.x - a.x) / max(a.diameter, b.diameter)
                  for a, b in zip(row, row[1:]))
    ks = [_stiffness(p) for p in piles]
    s0 = sum(ks)
    s1 = sum(k * p.x for k, p in zip(ks, piles))
    s2 = sum(k * p.x ** 2 for k, p in zip(ks, piles))
    det = s0 * s2 - s1 ** 2
    if det <= 1e-9 * s0 ** 2:
        raise ValueError("piles on top of each other")
    safety, settlement = math.inf, 0.0
    for m in (moment, -moment):
        w = (load * s2 - m * s1) / det
        tilt = (m * s0 - load * s1) / det
        settlement = max(settlement, 1000 * w)
        for k, p in zip(ks, piles):
            force = k * (w + tilt * p.x)
            capacity = ALPHA * CU * math.pi * p.diameter * p.length
            if force > 0:
                capacity += 9 * CU * math.pi * p.diameter ** 2 / 4
            safety = min(safety, capacity / max(abs(force), 1e-9))
    concrete = sum(math.pi * p.diameter ** 2 / 4 * p.length for p in piles)
    return Check(concrete, safety, settlement, spacing)
