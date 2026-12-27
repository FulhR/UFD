"""Sails pushed by a laser: does a sail of ribbons that spreads during the flight need less distance than the best fixed one?

The laser has one colour. The faster the sail goes, the redder it sees it, up to 22 % at a fifth of the speed of light.
A fixed sail must reflect the whole band. Here the distance between ribbons may grow, so that a narrow reflection follows the colour.

    python -m benchmarks.lightsail check                 published designs, and both programs against each other
    python -m benchmarks.lightsail kinds [CASE ...]      does ufd_rivals find by itself that the sail should spread?
    python -m benchmarks.lightsail alone                 the whole investigation, without help
    python -m benchmarks.lightsail duel [CASE ...]       best spreading sail, best fixed sail and audit
    python -m benchmarks.lightsail second [CASE ...]     the final designs in the second program, with tilt and other errors
    python -m benchmarks.lightsail extra [CASE ...]      added after the results: equal averages in both programs, heat, time and free area

Needs NumPy. Protocol and limits: LIGHTSAIL_PROTOCOL.md. Lengths in nm, distances in millions of km (Gm).
"""
from __future__ import annotations

import json
import math
import sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "universal-form-discovery"))
from tools import ufd_investigate as investigate  # noqa: E402
from tools import ufd_redteam as redteam  # noqa: E402
from tools import ufd_rivals as rivals  # noqa: E402

C, OUT = 299792458.0, HERE / "lightsail"
MATERIAL = {"silica": (1.45, 2200.0), "nitride": (2.0, 3100.0), "titania": (2.3, 4000.0), "silicon": (3.5, 2330.0)}  # index, kg/m3
AREA, POWER = 10.0, 1e11  # m2 at its widest, W on the sail
CASES = {  # material, payload in kg, laser in nm, final speed over c, relative error of the period
    "silica": ("silica", 1e-4, 1200, 0.2, 0.01), "nitride": ("nitride", 1e-4, 1200, 0.2, 0.01),
    "titania": ("titania", 1e-4, 1200, 0.2, 0.01), "silicon": ("silicon", 1e-4, 1200, 0.2, 0.01),
    "nitride, 1 g": ("nitride", 1e-3, 1200, 0.2, 0.01), "silicon, 1 g": ("silicon", 1e-3, 1200, 0.2, 0.01),
    "nitride, 0.1 c": ("nitride", 1e-4, 1200, 0.1, 0.01), "silicon, 0.1 c": ("silicon", 1e-4, 1200, 0.1, 0.01),
}
MESH = {1: (4, 14, 5), 2: (6, 24, 9), 4: (9, 48, 21)}  # harmonics on each side, speeds, errors of the period


# ---------------------------------------------------------------- first program: Fourier modes of the grid

@lru_cache(None)
def speeds(count: int, last: float):
    """Speeds, weights of the distance and redshift seen by the sail."""
    x, w = np.polynomial.legendre.leggauss(count)
    b = last / 2 * (x + 1)
    return b, last / 2 * w * b / np.sqrt(1 - b * b) / (1 - b) ** 2, np.sqrt((1 + b) / (1 - b))


def reflect(index, period, ribbons, thickness, wave, m=6, tilt=0.0):
    """Reflectance of a grid of ribbons in vacuum, field along the ribbons. `ribbons` has (centre, width); arrays in `period` and `wave`."""
    period, wave = np.broadcast_arrays(np.asarray(period, float), np.asarray(wave, float))
    k0, contrast, single = 2 * np.pi / wave, index ** 2 - 1, len(ribbons) == 1 and tilt == 0
    n = m + 1 if single else 2 * m + 1
    order = np.arange(n) if single else np.arange(-m, m + 1)
    if single:  # only even modes are excited
        def f(q):
            a = np.pi * q * ribbons[0][1] / period
            return ribbons[0][1] / period * np.sinc(a / np.pi)
        a = np.empty(period.shape + (n, n))
        for i in range(n):
            for j in range(n):
                scale = 1 / 2 if i == j == 0 else 1 / math.sqrt(2) if i == 0 or j == 0 else 1
                a[..., i, j] = contrast * scale * (f(i - j) + f(i + j))
    else:
        a = np.empty(period.shape + (n, n), complex)
        table = {q: sum(w / period * np.sinc(q * w / period) * np.exp(-2j * np.pi * q * np.asarray(c) / period) for c, w in ribbons) for q in range(-2 * m, 2 * m + 1)}
        for i in range(n):
            for j in range(n):
                a[..., i, j] = contrast * table[i - j]
    kx = math.sin(tilt) + order * (wave / period)[..., None]
    d = np.arange(n)
    a[..., d, d] += 1 - kx ** 2
    q2, v = np.linalg.eigh(a)
    q = np.sqrt(q2 + 0j)
    q = np.where(abs(q) < 1e-9, 1e-9, q)
    h, back = (k0 * thickness / 2)[..., None] * q, np.conj(np.swapaxes(v, -1, -2))
    out = np.zeros_like(a, complex)
    out[..., d, d] = np.sqrt(1 - kx ** 2 + 0j)
    unit = np.zeros(period.shape + (n, 1), complex)
    unit[..., 0 if single else m, 0] = 1
    total = 0
    for inner in (q * np.tan(h), -q / np.tan(h)):  # fields even and odd across the sheet
        y = v @ (inner[..., None] * back)
        total = total + np.linalg.solve(y + 1j * out, (1j * out - y) @ unit)[..., 0 if single else m, 0] / 2
    return abs(total) ** 2


def layout(design):
    frames, ribbons = [v for k, v in design if k == "frame"], [v for k, v in design if k == "ribbon"]
    if len(frames) != 1 or not ribbons:
        raise ValueError("a sail is one frame and its ribbons")
    return (list(frames[0]) + [0, 0])[:3], ribbons  # a fixed frame has only its thickness


def spread(opening, bend, red, most):
    """How much the period has grown when the light is `red` times redder."""
    u = red - 1
    return 1 + opening * u + bend * u * (1 - u / most)


def distance(design, case, mesh=1, error=None, tilt=0.0, program=reflect, load=0.0):
    """Distance to the final speed, in Gm. `load` is extra mass in kg, for whatever moves the ribbons."""
    material, payload, laser, last, wrong = CASES[case]
    (thickness, opening, bend), ribbons = layout(design)
    index, density = MATERIAL[material]
    m, count, tries = MESH[mesh]
    b, weight, red = speeds(count, last)
    top = math.sqrt((1 + last) / (1 - last))
    moves = opening != 0 or bend != 0
    error = (wrong if moves else 0.0) if error is None else error  # a fixed sail is given no error, in its favour
    first = sum(w + g for w, g in ribbons)
    grown = first * spread(opening, bend, red, top - 1)
    widest = first * float(np.max(spread(opening, bend, np.linspace(1, top, 50), top - 1)))
    if np.any(first * spread(opening, bend, np.linspace(1, top, 50), top - 1) * (1 + error) >= laser * np.linspace(1, top, 50) / (1 + math.sin(abs(tilt)))):
        raise ValueError("the grid would send light sideways")
    metal = sum(w for w, _ in ribbons)
    period = grown * (1 + (np.linspace(-1, 1, tries)[:, None] * error if error else np.zeros((1, 1))))
    if period.min() < metal + 50 * len(ribbons) * 0.999:
        raise ValueError("the ribbons touch")
    air, place, where = (period - metal) / (first - metal), np.zeros_like(period), []
    for w, g in ribbons:  # ribbons are rigid, only the air between them grows
        where.append((place + w / 2, w))
        place = place + w + g * air
    mirror = program(index, period, where, thickness, laser * red, m, tilt).mean(axis=0)
    mass = payload + load + density * thickness * 1e-9 * metal / widest * AREA
    return C ** 3 * mass / (2 * POWER) * float((weight / np.maximum(mirror, 1e-12)).sum()) / 1e9


# ---------------------------------------------------------------- second program: currents inside the ribbons

def currents(index, period, ribbons, thickness, wave, m=6, tilt=0.0, cells=(16, 12), waves=80, absorbed=False):
    """The same reflectance from the integral equation of the field inside the ribbons. It shares no step with `reflect`."""
    period, wave = np.broadcast_arrays(np.asarray(period, float), np.asarray(wave, float))
    out = np.empty(period.shape)
    for at in np.ndindex(period.shape):
        L, k = period[at], 2 * np.pi / wave[at]
        xs, hs = [], []
        for c, w in ribbons:
            c = float(np.broadcast_to(c, period.shape)[at])
            n = cells[0]
            xs += [c - w / 2 + w * (i + .5) / n for i in range(n)]
            hs += [w / n] * n
        xs, hs = np.array(xs), np.array(hs)
        nz, dz = cells[1], thickness / cells[1]
        zs = (np.arange(nz) + .5) * dz
        q = np.arange(-waves, waves + 1)
        kx = k * math.sin(tilt) + 2 * np.pi * q / L
        kz = np.sqrt(k * k - kx ** 2 + 0j)
        # each cell sends plane waves; the average over the cell in x is exact, and so is the integral in z
        left = np.exp(1j * np.outer(xs, kx))
        right = np.conj(left) * np.sinc(np.outer(hs, kx) / 2 / np.pi) * hs[:, None]
        gap = abs(zs[:, None] - zs[None, :])
        far = np.exp(1j * kz[:, None, None] * gap) * (2 * np.sin(kz * dz / 2) / kz)[:, None, None]
        own = (2 * (np.exp(1j * kz * dz / 2) - 1) / (1j * kz))[:, None, None]
        inside = np.where(gap > 0, far, own) * (1j / (2 * L * kz))[:, None, None]
        push = k * k * (index ** 2 - 1)
        g = np.einsum("ap,bp,pcd->acbd", left, right, inside, optimize=True)
        size = len(xs) * nz
        wavein = np.exp(1j * k * math.sin(tilt) * xs)[:, None] * np.exp(1j * k * math.cos(tilt) * zs)[None, :]
        e = np.linalg.solve(np.eye(size) - push * g.reshape(size, size), wavein.reshape(size)).reshape(len(xs), nz)
        k0 = k * math.cos(tilt)
        side = np.conj(np.exp(1j * k * math.sin(tilt) * xs)) * hs
        shape = 2 * math.sin(k0 * dz / 2) / k0 * 1j * push / (2 * L * k0)
        r = shape * (side @ e @ np.exp(1j * k0 * zs))
        if absorbed:
            t = 1 + shape * (side @ e @ np.exp(-1j * k0 * zs))
            out[at] = 1 - abs(r) ** 2 - abs(t) ** 2
        else:
            out[at] = abs(r) ** 2
    return out


# ---------------------------------------------------------------- the questions, as UFD reads them

FRAME = {"thickness": [20, 450], "opening": [0, 1.5, 0], "bend": [-1, 1, 0]}
RIBBON = {"width": [50, 1100], "gap": [50, 1100]}


def problem(case, moves=True, numbers=4, most=5):
    return {"name": f"sail of {case}" + ("" if moves else ", fixed"), "score": lambda design, mesh: 1 / distance(design, case, mesh), "meshes": [1, 2, 4], "ordered": True,
            "parts": {"frame": FRAME if moves else {"thickness": FRAME["thickness"]}, "ribbon": RIBBON},
            "rivals": [[["frame", {"opening": 0, "bend": 0} if moves else {}], ["ribbon", {}]]], "numbers": numbers, "most": most}


def plain(index, thickness, laser=1200.0, weight=2e-3, last=0.2):
    """Distance of a sheet without holes, exact, for the published comparisons: total mass in kg, 100 GW."""
    return stack([index], [thickness], laser, weight, last)


def stack(indices, depths, laser, weight, last=0.2):
    _, w, red = speeds(48, last)
    a, b = np.ones_like(red, complex), np.ones_like(red, complex)
    for n, d in zip(indices[::-1], depths[::-1]):
        p = 2 * np.pi * n * d / (laser * red)
        a, b = np.cos(p) * a + 1j * np.sin(p) / n * b, 1j * n * np.sin(p) * a + np.cos(p) * b
    return C ** 3 * weight / (2 * POWER) * float((w / abs((a - b) / (a + b)) ** 2).sum()) / 1e9


def sheets(case):
    """The other known way: flat sheets with fixed gaps."""
    material, payload, laser, last, _ = CASES[case]
    index, density = MATERIAL[material]

    def score(design, mesh):
        depth, gaps = [v[0] for k, v in design if k == "sheet"], [v[1] for k, v in design if k == "sheet"]
        if not depth:
            raise ValueError("no sheet")
        indices, depths = [], []
        for t, g in zip(depth, gaps):
            indices += [index, 1.0]
            depths += [t, g]
        return 1 / stack(indices[:-1], depths[:-1], laser, payload + density * sum(depth) * 1e-9 * AREA, last)
    return {"name": f"sheets of {case}", "score": score, "meshes": [1, 2], "ordered": True, "parts": {"sheet": {"thickness": [20, 450], "gap": [50, 1100]}},
            "rivals": [[["sheet", {}]]], "numbers": 8, "most": 5}


PUBLISHED = [
    {"name": "silica sheet of 206 nm (Ilic 2018), Gm", "compute": lambda: plain(1.45, 206), "value": 60.6, "tolerance": 0.01},
    {"name": "five silica sheets (Ilic 2018), Gm", "compute": lambda: stack([1.45, 1] * 4 + [1.45], [130, 484, 140, 473, 143, 473, 140, 484, 130], 1200, 2e-3), "value": 9.4, "tolerance": 0.01},
    {"name": "silicon, gap, silicon and silica (Ilic 2018), Gm", "compute": lambda: stack([3.5, 1, 3.5, 1.45], [34, 506, 33, 5], 1200, 2e-3), "value": 9.0, "tolerance": 0.01},
]


def kinds(case):
    r = rivals.hunt(problem(case), 40_000, 0)
    row = {"case": case, "missing": r["missing"], "given": 1 / r["given"]["score"], "best": 1 / r["strongest"]["score"], "simplest": r["simplest"] and r["simplest"]["design"],
           "front": [{"numbers": f["numbers"], "distance": 1 / f["score"], "design": f["design"]} for f in r["front"]], "evaluations": r["evaluations"]}
    row["spreads"] = bool(r["simplest"]) and any(k == "frame" and v[1] > 0 for k, v in r["simplest"]["design"])
    return row


def duel(case):
    fixed = max((rivals.hunt(problem(case, False, 7, 4), 40_000, s)["strongest"] for s in range(2)), key=lambda r: r["score"])
    flat = rivals.hunt(sheets(case), 40_000, 0)["strongest"]
    found = [rivals.hunt(problem(case, True, 6, 4), 40_000, s)["strongest"] for s in range(3)]
    best = max(found, key=lambda r: r["score"])
    (thick, *_), bars = layout(fixed["design"])  # the frame can stand anywhere in the list
    count = len(bars)

    def unpack(u):
        return [("frame", [u[0]])] + [("ribbon", list(u[1 + 2 * i:3 + 2 * i])) for i in range(count)]
    start = [thick] + [v for r in bars for v in r]
    gain = best["score"] / fixed["score"] - 1

    def other(design):
        return 1 / distance(design, case, 1, program=currents)

    audit = redteam.audit({
        "name": f"spreading sail of {case}", "claim": gain, "design": best["design"], "design_score": lambda d, mesh: 1 / distance(d, case, mesh),
        "rival": start, "rival_score": lambda u, mesh: 1 / distance(unpack(u), case, mesh), "rival_bounds": [[20, 450]] + [[50, 1100]] * (2 * count), "meshes": [4, 2],
        "families": problem(case, False, 7, 4), "families_budget": 20_000, "published": PUBLISHED,
        "second_design": other, "second_rival": lambda u: other(unpack(u)), "second_budget": 0, "rules": [], "samples": [],
        "runs": [r["score"] for r in found],
        "build": [{"name": "ribbons and gaps of 50 nm or more", "margin": lambda d: min(min(r) for r in layout(d)[1]) - 49.99},
                  {"name": "sheet of 20 nm or more", "margin": lambda d: layout(d)[0][0] - 19.99}]}, 1000, 0)
    return {"case": case, "spreading": 1 / best["score"], "design": best["design"], "runs": [1 / r["score"] for r in found], "fixed": 1 / fixed["score"], "fixed_design": fixed["design"],
            "sheets": 1 / flat["score"], "sheets_design": flat["design"], "audit": redteam._plain(audit)}


def second(row):
    """The final designs with the second program and with errors that the search did not see."""
    case, design = row["case"], row["design"]
    red = speeds(24, CASES[case][3])[2]
    out = {"case": case}
    for name, d in (("spreading", design), ("fixed", row["fixed_design"])):
        out[name] = {"first": distance(d, case, 4), "second": [distance(d, case, 2, program=lambda *a, c=c: currents(*a, cells=c)) for c in ((12, 8), (20, 14))],
                     "tilt": {str(t): _try(d, case, t) for t in (0.1, 0.3, 1.0, 3.0)}}
    out["error"] = {str(e): _try(design, case, 0.0, e) for e in (0.0, 0.003, 0.01, 0.02, 0.03)}
    low, high = 0.0, 1.0  # kg that the mechanism may weigh before the fixed sail wins
    for _ in range(60):
        middle = (low + high) / 2
        low, high = (middle, high) if distance(design, case, 2, load=middle) < row["fixed"] else (low, middle)
    out["mechanism"] = low
    (thickness, *_), ribbons = layout(design)
    material = MATERIAL[CASES[case][0]]
    out["mass"] = {"spreading": material[1] * thickness * 1e-9 * AREA * sum(w for w, _ in ribbons) / sum(w + g for w, g in ribbons)
                   / float(np.max(spread(*layout(design)[0][1:], np.linspace(1, red.max(), 50), math.sqrt((1 + CASES[case][3]) / (1 - CASES[case][3])) - 1)))}
    return out


def extra(row):
    """Decided after seeing the results of the other steps."""
    case, out = row["case"], {"case": row["case"]}
    material, payload, laser, last, _ = CASES[case]
    index, density = MATERIAL[material]
    for name, design in (("spreading", row["design"]), ("fixed", row["fixed_design"])):
        lost = []

        def dark(n, *rest):
            lost.append(currents(complex(n, 1e-6), *rest, absorbed=True) / 1e-6)
            return np.ones_like(lost[-1])
        distance(design, case, 1, program=dark)
        out[name] = {"first": distance(design, case, 4), "second": distance(design, case, 4, program=lambda *a: currents(*a, cells=(20, 14))),
                     "absorbed over k, mean and largest": [float(lost[0].mean()), float(lost[0].max())]}
    (thickness, opening, bend), ribbons = layout(row["design"])
    b, w, red = speeds(48, last)
    first, metal = sum(a + g for a, g in ribbons), sum(a for a, _ in ribbons)
    grown = first * spread(opening, bend, red, red.max() - 1)
    mirror = reflect(index, grown, [(first / 2, metal)] if len(ribbons) == 1 else [], thickness, laser * red)
    mass = payload + density * thickness * 1e-9 * AREA * metal / grown.max()
    out["seconds"] = float((w / b * C ** 2 * mass / (2 * POWER) / mirror).sum())  # as the laser clock sees it; dt = dx / v, without the delay of the light
    out["growth"] = float(spread(opening, bend, math.sqrt((1 + last) / (1 - last)), math.sqrt((1 + last) / (1 - last)) - 1)) - 1
    if payload == 1e-4 and last == 0.2:  # the area is free and the laser array has a given width: what counts is sqrt(kg/m2) times the mean of 1/R
        def scale(rho, score):
            return score * (payload + rho * AREA) * C ** 3 / (2 * POWER) / 1e9 / math.sqrt(rho)

        def grid(design, mesh):
            (t, *move), bars = layout(design)
            wide = sum(a + g for a, g in bars) * float(np.max(spread(*move, np.linspace(1, math.sqrt(1.5), 50), math.sqrt(1.5) - 1)))
            return scale(density * t * 1e-9 * sum(a for a, _ in bars) / wide, 1 / distance(design, case, mesh))
        thick = {"thickness": [20, 1200]}
        flat = sheets(case)
        pile = flat["score"]
        tries = {"spreading": problem(case, True, 6, 3), "fixed grid": problem(case, False, 5, 3)}
        for q in tries.values():
            q["parts"] = {"frame": q["parts"]["frame"] | thick, "ribbon": RIBBON}
            q["score"] = grid
        tries["sheets"] = flat | {"score": lambda d, m: scale(density * sum(v[0] for _, v in d) * 1e-9, pile(d, m))}
        out["free area"] = {k: {"value": 1 / r["score"], "design": r["design"]} for k, r in ((k, rivals.hunt(q, 20_000, 0)["strongest"]) for k, q in tries.items())}
    return out


def _try(design, case, tilt, error=None):
    try:
        return distance(design, case, 4, error=error, tilt=math.radians(tilt))
    except ValueError as broken:
        return str(broken)


def main() -> int:
    command, names = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:] or list(CASES)
    if command == "check":
        for known in PUBLISHED:
            print(f"{known['name']}: {known['compute']():.4g}, published {known['value']}")
        silicon = [("frame", [107, 0, 0]), ("ribbon", [120, 970])]
        print(f"fixed silicon grid like the published one: {distance(silicon, 'silicon', 4):.3f} Gm, published 1.9")
        return 0
    if command == "alone":
        field = {"name": "Sails pushed by a laser", "questions": [{"name": c, "problem": problem(c), "published": PUBLISHED, "samples": [], "rules": []} for c in CASES]}
        folder = OUT / "alone"
        folder.mkdir(parents=True, exist_ok=True)
        result = investigate.investigate(field, 150_000, 0)
        (folder / "result.json").write_text(json.dumps(redteam._plain(result), indent=1) + "\n", encoding="utf-8")
        print(result["conclusion"], result.get("why"))
        return 0
    if command not in ("kinds", "duel", "second", "extra"):
        print(__doc__)
        return 2
    path = OUT / f"{command}.json"
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    todo = [c for c in names if c not in {r["case"] for r in rows}]
    if command in ("second", "extra"):
        saved = {r["case"]: r for r in json.loads((OUT / "duel.json").read_text(encoding="utf-8"))}
        todo = [saved[c] for c in todo]
    with Pool(4) as pool:
        for row in pool.imap_unordered({"kinds": kinds, "duel": duel, "second": second, "extra": extra}[command], todo):
            rows.append(redteam._plain(row))
            rows.sort(key=lambda r: list(CASES).index(r["case"]))
            path.write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
            print(row["case"], "done", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
