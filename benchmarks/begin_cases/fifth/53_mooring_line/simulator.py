# Static shape and price of a mooring line made of chain and polyester rope.
# lengths and diameters in m, forces in kN
from dataclasses import dataclass
from math import asinh, sqrt


@dataclass
class Chain:
    length: float
    diameter: float      # bar diameter


@dataclass
class Rope:
    length: float
    diameter: float


# prices: chain by the kilo, rope by the kilo, and a shackle set for every joint
_CHAIN_PRICE, _ROPE_PRICE, _JOINT = 2.4, 6.0, 650.0


def _data(part):
    """submerged weight kN/m, breaking load kN, price per metre"""
    d = part.diameter
    if part.length <= 0 or d <= 0:
        raise ValueError("a piece of line needs a length and a diameter")
    if isinstance(part, Chain):
        kg = 19900 * d ** 2                      # studless
        mm = d * 1000
        return 0.87 * kg * 9.81e-3, 0.0223 * mm ** 2 * (44 - 0.08 * mm), kg * _CHAIN_PRICE
    kg = 798 * d ** 2
    return 0.26 * kg * 9.81e-3, 170500 * d ** 2, kg * _ROPE_PRICE


def _hang(pieces, H, V):
    """Rise and reach of hanging pieces, with vertical force V at the lower end."""
    rise = reach = 0.0
    for L, w in pieces:
        V2 = V + w * L
        rise += (sqrt(H * H + V2 * V2) - sqrt(H * H + V * V)) / w
        reach += H / w * (asinh(V2 / H) - asinh(V / H))
        V = V2
    return rise, reach, V


def _cut(pieces, s):
    """What is left of the line when the first s metres lie on the bottom."""
    left = []
    for L, w in pieces:
        if s < L:
            left.append((L - s, w))
        s = max(0.0, s - L)
    return left


def mooring_line(line, pull, water_depth):
    """
    The line is a list of Chain and Rope pieces starting AT THE ANCHOR and
    ending at the buoy, which floats on the surface and drags sideways with
    `pull`. Flat seabed at `water_depth`, inextensible line, no current and
    no friction on the bottom, so the horizontal force is the same all along.

    Gives back a dict with
      cost          everything, joints included, in euro
      grounded      metres of line resting on the seabed
      rope_grounded metres of that which are rope (chafing!)
      uplift        vertical force on the anchor, 0 while some line is grounded
      safety        lowest breaking load / tension of all the pieces
      reach         horizontal distance from anchor to buoy

    A line shorter than the depth is a ValueError.
    """
    if not line or pull <= 0:
        raise ValueError("need a line and a pull")
    data = [_data(p) for p in line]
    pieces = [(p.length, d[0]) for p, d in zip(line, data)]
    total = sum(p.length for p in line)
    if total <= water_depth:
        raise ValueError("the line does not reach the surface")

    grounded = uplift = 0.0
    if _hang(pieces, pull, 0.0)[0] >= water_depth:
        lo, hi = 0.0, total                       # some of it lies down
        for _ in range(45):
            mid = (lo + hi) / 2
            if _hang(_cut(pieces, mid), pull, 0.0)[0] > water_depth:
                lo = mid
            else:
                hi = mid
        grounded = lo
    else:
        lo, hi = 0.0, pull                        # taut, the anchor is lifted
        while _hang(pieces, pull, hi)[0] < water_depth and hi < 1e9 * pull:
            hi *= 2
        for _ in range(60):
            mid = (lo + hi) / 2
            if _hang(pieces, pull, mid)[0] < water_depth:
                lo = mid
            else:
                hi = mid
        uplift = lo
    reach = grounded + _hang(_cut(pieces, grounded), pull, uplift)[1]

    # tension is largest at the upper end of each piece
    V, s, safety, rope_down = uplift, grounded, float("inf"), 0.0
    for part, (w, strength, _) in zip(line, data):
        down = min(s, part.length)
        s -= down
        V += w * (part.length - down)
        safety = min(safety, strength / sqrt(pull ** 2 + V ** 2))
        if isinstance(part, Rope):
            rope_down += down
    cost = sum(p.length * d[2] for p, d in zip(line, data)) + _JOINT * (len(line) - 1)
    return dict(cost=cost, grounded=grounded, rope_grounded=rope_down,
                uplift=uplift, safety=safety, reach=reach)
