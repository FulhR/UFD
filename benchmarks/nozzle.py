"""Magnetic nozzles for an antimatter engine. See ANTIMATTER_NOZZLE.md.

python -m benchmarks.nozzle score        efficiency of the stored designs in a fine mesh, about a minute
python -m benchmarks.nozzle second       the same designs in a second program: full three-dimensional motion in the field of polygons
python -m benchmarks.nozzle published    the published nozzle, with its field cut at the ends of the coil and with the true field
python -m benchmarks.nozzle draw C FILE.png   both nozzles of a case and some pion paths. Needs matplotlib
python -m benchmarks.nozzle search B free 0 100   case, kind, seed and generations. Kinds: cone, curved_cone, double_cone, mirror, three, free

Needs NumPy, SciPy and g++. Lengths in metres, fields in tesla, momenta in tesla metres. The engine pushes along -z and the pions leave along +z.
"""
import ctypes
import json
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

HERE = Path(__file__).with_name("nozzle")
MU0, THICK, PEAK, PION = 4e-7 * np.pi, 0.1, 12.0, 139.57
CASES = {"A": (80e6, 1.0), "B": (150e6, 1.0), "C": (360e6, 1.0), "D": (150e6, 1.5)}  # stored energy, distance of the conductors to the source
STARTS = {"cone": [-.5, 2.5, .75, .65, -.95], "curved_cone": [-.7, 2.5, .8, .7, -1.1, .12], "double_cone": [-.7, .7, .3, .5, .5, 1.5, .6, .4, 0.],
          "mirror": [.3, -.1, .6, .3, -.3, .45, .3], "three": [-.4, -.4, .3, 1, .2, -.1, .4, .4, 1., .4, .4, .15]}


@lru_cache(None)
def library():
    out = Path(tempfile.mkdtemp()) / "trace.so"
    subprocess.run(["g++", "-O3", "-shared", "-fPIC", "-o", out, HERE / "trace.cpp"], check=True)
    lib, a, d, i = ctypes.CDLL(str(out)), np.ctypeslib.ndpointer(np.float64, flags="C"), ctypes.c_double, ctypes.c_int
    lib.potential.argtypes = [i, a, a, a, a, i, a, a, a]
    lib.trace.argtypes = [i, a, a, a, a, a, a, a, d, d, d, i, a, a, a, a, d, a]
    return lib


@lru_cache(None)
def spectrum(count=6000, seed=1):
    """Sorted momenta of the charged pions of an annihilation at rest, in MeV/c: phase space with 5 +- 1 pions."""
    random, out = np.random.default_rng(seed), []
    while len(out) < count:
        k = int(np.clip(round(random.normal(5, 1)), 3, 8))
        while True:  # massless particles first, then masses, with the weight of RAMBO
            q, c, f = -np.log(random.random((k, 2)).prod(1)), 2 * random.random(k) - 1, 2 * np.pi * random.random(k)
            s = np.sqrt(1 - c * c)
            v = np.c_[s * np.cos(f), s * np.sin(f), c] * q[:, None]
            energy, total = q.sum(), v.sum(0)
            mass = np.sqrt(energy ** 2 - (total ** 2).sum())
            b, g, scale = -total / mass, energy / mass, 1876.5 / mass
            along = v @ b
            p = np.linalg.norm(scale * (v + b * q[:, None] + along[:, None] * b / (1 + g)), axis=1)
            low, high = 0.0, 1.0
            for _ in range(40):
                y = (low + high) / 2
                low, high = (y, high) if np.sqrt(PION ** 2 + (y * p) ** 2).sum() < 1876.5 else (low, y)
            real = y * p
            e = np.sqrt(real ** 2 + PION ** 2)
            if random.random() < y ** (2 * k - 3) * np.prod(p / e) * p.sum() / (p ** 2 / e).sum():
                break
        out += list(real)
    return np.sort(np.array(out[:count]))


def particles(count, shift=0.3):
    """Evenly spread directions and momenta. `shift` gives another set."""
    pick = (((np.arange(count) * .6180339887498949 + shift) % 1) * len(spectrum())).astype(int)
    return (np.arange(count) + .5) / count * 2 - 1, spectrum()[pick] * 1e-3 / .299792458


# ---------------------------------------------------------------- shapes: radius, height, current per metre and length of each strip

def straight(r0, z0, r1, z1, k0, k1, n):
    u = (np.arange(n) + .5) / n
    return r0 + (r1 - r0) * u, z0 + (z1 - z0) * u, k0 + (k1 - k0) * u, np.full(n, np.hypot(r1 - r0, z1 - z0) / n)


def layout(kind, x, n):
    u = (np.arange(n) + .5) / n
    if kind in ("cone", "curved_cone"):
        return 1 + x[0] + x[1] * u, -3 * x[2] + u * 5 * abs(x[3]), 1 + x[4] * u + (x[5] * u * u if len(x) > 5 else 0), np.full(n, np.hypot(x[1], 5 * x[3]) / n)
    if kind == "double_cone":
        z0, z1 = -3 * x[1], -3 * x[1] + 3 * abs(x[3])
        parts = [straight(1 + x[0], z0, 1 + x[2], z1, 1, x[4], n // 2), straight(1 + x[2], z1, 1 + x[5], z1 + 3 * abs(x[6]), x[7], x[8], n - n // 2)]
    elif kind == "mirror":
        parts = [straight(1 + x[4], -3 * x[5], 1 + x[4], -3 * x[5] + abs(x[6]) + .05, 1, 1, n - n * 2 // 3),
                 straight(1 + x[0], 3 * x[1], 1 + x[0], 3 * x[1] + 4 * abs(x[2]), x[3], x[3], n * 2 // 3)]
    elif kind == "three":
        parts = [straight(1 + r, 3 * z, 1 + r, 3 * z + abs(w) + .05, k, k, n // 3) for r, z, w, k in np.reshape(x, (3, 4))]
    elif kind == "parts":  # any number of cones, each with its two ends and its two currents
        rows = np.reshape(x, (-1, 6))
        parts = [straight(*row, n // len(rows)) for row in rows]
    else:
        knots = np.linspace(0, 1, len(x) // 3)
        r, z, k = (CubicSpline(knots, q) for q in np.reshape(x, (3, -1)))
        return 1 + r(u), 3 * z(u), k(u), np.hypot(r(u, 1), 3 * z(u, 1)) / n
    return tuple(np.concatenate(q) for q in zip(*parts))


def place(kind, x, case, n):
    """The layout with the conductors moved out to the shield distance, or None if it cannot be built."""
    r, z, k, w = layout(kind, np.asarray(x), n)
    if np.abs(np.r_[r, z]).max() > 8 or w.sum() > 14 or w.min() * n < (.1 if n > 150 else .12):
        return None
    away, least = np.hypot(r, z), CASES[case][1] + THICK / 2
    if away.min() < least:
        f = np.maximum(1, least / np.maximum(away, .05))
        r, z = r * f, z * f
        w = np.where(f > 1, np.minimum(np.hypot(np.gradient(r), np.gradient(z)), 1.5 * w * f), w)
    step = np.minimum(np.r_[abs(r[0] - r[1]), np.abs(np.diff(r))], w)
    return None if (r - step / 2).min() < (.09 if n > 150 else .1) else (r, z, k, w)


def directions(r, z, w):
    """Unit vector along each strip, from its neighbours in the same piece."""
    joined = np.r_[False, np.hypot(np.diff(r), np.diff(z)) < .75 * (w[1:] + w[:-1]) + .02, False]
    first, last = np.arange(len(r)) - joined[:-1], np.arange(len(r)) + joined[1:]
    t = np.c_[r[last] - r[first], z[last] - z[first]]
    t[first == last] = 0, 1
    return t / np.linalg.norm(t, axis=1)[:, None], joined


def potential(r, z, amps, soft, x, y):
    out = np.zeros(len(x))
    library().potential(len(r), r, z, amps, soft, len(x), np.ascontiguousarray(x), np.ascontiguousarray(y), out)
    return out


def field(r, z, amps, soft, x, y, e=1e-3):
    a = [potential(r, z, amps, soft, p, q) for p, q in ((x, y + e), (x, y - e), (x + e, y), (x - e, y))]
    return np.hypot((a[1] - a[0]) / 2 / e, ((x + e) * a[2] - (x - e) * a[3]) / 2 / e / x)


def magnet(kind, x, case, strips=56, fine=120, energy=None):
    """The nozzle with the largest current that the energy and the peak field allow, or None."""
    shape, coarse = place(kind, x, case, fine), place(kind, x, case, strips)
    if shape is None or coarse is None:
        return None
    r, z, k, w = shape
    along = np.r_[0, np.cumsum(np.hypot(np.diff(r), np.diff(z)))]
    apart = np.hypot(r[:, None] - r, z[:, None] - z)
    if (apart[np.abs(np.subtract.outer(along, along)) > (.36 if fine > 200 else .35)] < (.11 if fine > 200 else .12)).any():
        return None  # two parts of the coil overlap
    amps, core = k * w, .2235 * (w + THICK)
    flux = 2 * np.pi * r * potential(r, z, amps, core ** 2 / 2, r, z)
    own = MU0 * r * amps  # replace the self term of each loop by the exact one of a flat strip
    alone = np.array([potential(r[i:i + 1], z[i:i + 1], amps[i:i + 1], core[i:i + 1] ** 2 / 2, r[i:i + 1], z[i:i + 1])[0] for i in range(len(r))])
    stored = ((flux - 2 * np.pi * r * alone + own * (np.log(8 * r / core) - 1.75)) * amps).sum() / 2
    t, joined = directions(r, z, w)
    normal, place_ = np.c_[t[:, 1], -t[:, 0]] * THICK / 2, np.c_[r, z]
    starts, stops = np.flatnonzero(~joined[:-1]), np.flatnonzero(~joined[1:])
    points = np.r_[place_ + normal, place_ - normal, place_[starts] - t[starts] * THICK / 2, place_[stops] + t[stops] * THICK / 2]
    peak = field(r, z, amps, np.maximum(.03, w) ** 2 / 2, np.maximum(points[:, 0], .01), points[:, 1]).max()
    scale = min(np.sqrt((energy or CASES[case][0]) / stored), PEAK / peak)
    r, z, k, w = coarse
    return {"r": r, "z": z, "amps": k * w * scale, "w": w, "energy": stored * scale ** 2, "peak": peak * scale}


def efficiency(m, count=900, step=.05, shift=.3, spread=0.0, momentum=1.0, cell=None):
    """Backward momentum over the sum of the sizes of the momenta. spread: size of the source, standard deviation in metres."""
    size = max(12.0, 2.5 * np.abs(np.r_[m["r"], m["z"]]).max())
    c, p = particles(count, shift)
    p, out, t = p * momentum, np.zeros(count), directions(m["r"], m["z"], m["w"])[0]
    x0, z0 = np.random.default_rng(5).normal(0, 1, (2, count)) * spread
    library().trace(len(m["r"]), m["r"], m["z"], m["amps"], np.maximum(.03, m["w"] / 2) ** 2, t[:, 0].copy(), t[:, 1].copy(), m["w"] * .51, THICK / 2,
                    size, cell or size / 150, count, np.arccos(c), p, x0.copy(), z0.copy(), step, out)
    return float((out * p).sum() / p.sum())


def score(kind, x, case, strips=56, fine=120, **options):
    m = magnet(kind, x, case, strips, fine)
    return efficiency(m, **options) if m else 0.0


def final(kind, x, case, **options):
    return score(kind, x, case, 168, 252, **{"count": 6000, "step": .02, "shift": .7, **options})


def covered(m):
    """Share of the sphere around the source that the conductors cover."""
    g, seen = np.linspace(-1, 1, 20001), np.zeros(20001, bool)
    for r, z, w in zip(m["r"], m["z"], m["w"]):
        middle, half = np.arctan2(r, z), np.arctan2(w / 2, np.hypot(r, z))
        seen |= (g >= np.cos(middle + half)) & (g <= np.cos(max(middle - half, 0)))
    return float(seen.mean())


def evolve(f, x, size, many, rounds, seed):
    """Covariance matrix adaptation, the largest f wins."""
    random, n, half = np.random.default_rng(seed), len(x), many // 2
    w = np.log(half + .5) - np.log(np.arange(half) + 1)
    w /= w.sum()
    m = 1 / (w ** 2).sum()
    cs, cc = (m + 2) / (n + m + 5), (4 + m / n) / (n + 4 + 2 * m / n)
    damp, c1 = 1 + cs + 2 * max(0, np.sqrt((m - 1) / (n + 1)) - 1), 2 / ((n + 1.3) ** 2 + m)
    cm, usual = min(1 - c1, 2 * (m - 2 + 1 / m) / ((n + 2) ** 2 + m)), np.sqrt(n) * (1 - 1 / 4 / n + 1 / 21 / n / n)
    cov, ps, pc, best = np.eye(n), np.zeros(n), np.zeros(n), (-1.0, np.array(x, float))
    for t in range(rounds):
        d, v = np.linalg.eigh(cov)
        d = np.sqrt(np.maximum(d, 1e-14))
        y = (random.normal(size=(many, n)) * d) @ v.T
        values = np.array([f(x + size * q) for q in y])
        order = np.argsort(-values)
        if values[order[0]] > best[0]:
            best = values[order[0]], x + size * y[order[0]]
        top = y[order[:half]]
        move = w @ top
        x = x + size * move
        ps = (1 - cs) * ps + np.sqrt(cs * (2 - cs) * m) * (v @ ((v.T @ move) / d))
        calm = np.linalg.norm(ps) / np.sqrt(1 - (1 - cs) ** (2 * t + 2)) < (1.4 + 2 / (n + 1)) * usual
        pc = (1 - cc) * pc + calm * np.sqrt(cc * (2 - cc) * m) * move
        cov = (1 - c1 - cm) * cov + c1 * np.outer(pc, pc) + cm * (top.T * w) @ top
        size *= np.exp(cs / damp * (np.linalg.norm(ps) / usual - 1))
    return best


def loosen(kind, x, knots=7):
    """The free form closest to another kind: a start for the search."""
    r, z, k, w = layout(kind, np.asarray(x), 84)
    s, t = (np.cumsum(w) - w / 2) / w.sum(), np.linspace(0, 1, knots)
    a = np.stack([CubicSpline(t, row)(s) for row in np.eye(knots)], 1)
    targets = r - 1, z / 3, k / np.abs(k).max()
    return np.concatenate([np.linalg.lstsq(np.r_[a, .05 * np.eye(knots)], np.r_[q, .05 * np.interp(t, s, q)], rcond=None)[0] for q in targets])


# ---------------------------------------------------------------- checks

def second(m, count=200, sides=48, far=30.0):
    """Efficiency with other methods: motion in three dimensions in the Biot-Savart field of polygons. It shares only the design and the momenta."""
    c, p = particles(count)
    f = (np.arange(sides) + .5) * 2 * np.pi / sides
    ones = np.ones(sides)
    middle = np.stack([np.outer(m["r"], np.cos(f)), np.outer(m["r"], np.sin(f)), np.outer(m["z"], ones)], 2).reshape(-1, 3)
    piece = np.stack([-np.outer(m["r"], np.sin(f)), np.outer(m["r"], np.cos(f)), np.outer(0 * m["r"], ones)], 2).reshape(-1, 3) * 2 * np.pi / sides
    amps, soft = np.repeat(m["amps"], sides), np.repeat(np.maximum(.03, m["w"] / 2) ** 2, sides)
    turn, s = 2 * np.pi * np.random.default_rng(0).random(count), np.sqrt(1 - c * c)
    x, u, out, left = np.zeros((count, 3)), np.c_[s * np.cos(turn), s * np.sin(turn), c], np.zeros(count), np.arange(count)
    tangent = directions(m["r"], m["z"], m["w"])[0]
    while len(left):
        X, U = x[left], u[left]
        h = np.where(np.linalg.norm(X, axis=1) > 8, .2, .05)[:, None]
        X = X + h / 2 * U
        b = np.zeros_like(X)
        for i in range(0, len(X), 8):
            d = X[i:i + 8, None] - middle
            b[i:i + 8] = 1e-7 * (np.cross(piece, d) * (amps / ((d * d).sum(2) + soft) ** 1.5)[..., None]).sum(1)
        t = b * h / 2 / p[left][:, None]
        U = U + np.cross(U + np.cross(U, t), 2 * t / (1 + (t * t).sum(1))[:, None])
        X = X + h / 2 * U
        x[left], u[left] = X, U
        d = np.stack([np.hypot(X[:, 0], X[:, 1])[:, None] - m["r"], X[:, 2][:, None] - m["z"]], 2)
        along = (d * tangent).sum(2)
        hit = ((np.abs(along) <= m["w"] * .51) & ((d ** 2).sum(2) - along ** 2 < (THICK / 2) ** 2)).any(1)
        gone = np.linalg.norm(X, axis=1) > far
        out[left[gone]] = U[gone, 2]
        left = left[~(hit | gone)]
    return float((out * p).sum() / p.sum())


def published(peak=12.5, end=0.325, place_=0.77, length=3.8, radius=1.5, cut=True, beam=0.0, count=6000, step=.004):
    """The nozzle of arXiv 1205.2281: a coil whose field falls evenly from `peak` to `end`. cut: no field outside, as published."""
    if not cut:
        u = (np.arange(168) + .5) / 168
        amps = (peak + (end - peak) * u) / MU0 * length / 168
        m = {"r": np.full(168, radius), "z": length * (u - place_), "amps": amps, "w": np.full(168, length / 168)}
        return efficiency(m, count, .02, .7)
    c, p = particles(count)
    q, s, momentum = p * 299.792458, np.sqrt(1 - c * c), np.sqrt((938.27 + beam) ** 2 - 938.27 ** 2)  # a beam moving backwards adds its own momentum
    b = momentum / (2 * 938.27 + beam)
    v = np.c_[q * s, 0 * s, (q * c + b * np.sqrt(q * q + PION ** 2)) / np.sqrt(1 - b * b)]
    size = np.linalg.norm(v, axis=1)
    u, p, x, live = v / size[:, None], size / 299.792458, np.c_[0 * s, 0 * s, 0 * s + place_ * length], np.ones(count, bool)
    slope = (peak - end) / length
    while live.any():
        f = np.c_[slope * x[:, 0] / 2, slope * x[:, 1] / 2, peak - slope * x[:, 2]]
        t = f * step / 2 / p[:, None]
        new = u + np.cross(u + np.cross(u, t), 2 * t / (1 + (t * t).sum(1))[:, None])
        live &= (x[:, 2] >= 0) & (x[:, 2] <= length) & (np.hypot(x[:, 0], x[:, 1]) < radius)
        u = np.where(live[:, None], new, u)
        x = x + np.where(live[:, None], u * step, 0)
    return float((p * u[:, 2]).sum() / p.sum())


def draw(case, picture):
    """Half sections of both nozzles with pions of the mean momentum. Paths in a frame that turns with the pion."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    figure, axes = plt.subplots(1, 2, figsize=(12.5, 4.2), facecolor="white", sharey=True)
    p = spectrum().mean() * 1e-3 / .299792458
    for ax, (name, q) in zip(axes, json.loads((HERE / "designs.json").read_text())[case].items()):
        m = magnet(q["kind"], q["x"], case, 168, 252)
        soft, angle, e, h = np.maximum(.03, m["w"] / 2) ** 2, np.arccos(np.linspace(-.98, .98, 25)), 1e-3, .02
        x, y, u, v = np.zeros(25), np.zeros(25), np.sin(angle), np.cos(angle)

        def pull(x, y):
            a = lambda x, y: np.sign(x) * potential(m["r"], m["z"], m["amps"], soft, np.abs(x), y)
            now = a(x, y)
            return -now * (a(x + e, y) - a(x - e, y)) / 2 / e / p ** 2, -now * (a(x, y + e) - a(x, y - e)) / 2 / e / p ** 2
        path, (fx, fy) = [(x, y)], pull(x, y)
        for _ in range(700):
            u, v = u + h / 2 * fx, v + h / 2 * fy
            x, y = x + h * u, y + h * v
            fx, fy = pull(x, y)
            u, v = u + h / 2 * fx, v + h / 2 * fy
            path.append((x, y))
        path = np.array(path)
        for i in range(25):
            ax.plot(path[:, 1, i], np.abs(path[:, 0, i]), color="#8a94a3" if v[i] > 0 else "#c0392b", lw=.8)
        strength = np.abs(m["amps"] / m["w"]) / 1e6
        dots = ax.scatter(m["z"], m["r"], c=strength, s=26, cmap="viridis", zorder=3, vmin=0, vmax=10)
        ax.plot(0, 0, "*", color="black", ms=11, zorder=4)
        ax.set(title=f"{'Free form' if name == 'free' else 'Best rival, ' + q['kind'].replace('_', ' ')}: {q['efficiency']:.1%} of the momentum", xlim=(-4.5, 7), ylim=(0, 5),
               aspect="equal", xlabel="distance along the axis (m), exhaust to the right")
        figure.colorbar(dots, ax=ax, label="current (MA per metre)", shrink=.6)
    axes[0].set_ylabel("distance from the axis (m)")
    figure.tight_layout()
    figure.savefig(picture, dpi=130)


def main(argv):
    if argv[0] == "published":
        print("the paper: 0.85 with the source at 77 % of the length")
        for q in (.6, .7, .77, .85):
            print(f"source at {q:.0%}: {published(place_=q):.3f} at rest, {published(place_=q, beam=10):.3f} with a beam of 10 MeV")
        print(f"true field of the same coil: {published(cut=False):.3f}")
    elif argv[0] == "draw":
        draw(*argv[1:3])
    elif argv[0] == "search":
        case, kind, seed, rounds = argv[1], argv[2], int(argv[3]), int(argv[4])
        stored = json.loads((HERE / "designs.json").read_text())
        rival = max((q for q in stored[case].values() if q["kind"] != "free"), key=lambda q: q["efficiency"])
        x = loosen(rival["kind"], rival["x"]) if kind == "free" else np.array(STARTS[kind])
        value, x = evolve(lambda q: score(kind, q, case), x + (.02 if kind == "free" else .15) * np.random.default_rng(seed).normal(size=len(x)),
                          .06 if kind == "free" else .15, 20 if kind == "free" else 14, rounds, seed)
        print(json.dumps({"kind": kind, "search": round(value, 4), "efficiency": round(final(kind, x, case), 4), "x": [round(float(v), 5) for v in x]}))
    else:
        for case, designs in json.loads((HERE / "designs.json").read_text()).items():
            for name, q in designs.items():
                m = magnet(q["kind"], q["x"], case, 168, 252) if argv[0] == "score" else magnet(q["kind"], q["x"], case, 84, 252)
                if argv[0] == "score":
                    print(case, name, q["kind"], f"efficiency {final(q['kind'], q['x'], case):.4f}, {m['energy'] / 1e6:.0f} MJ, {m['peak']:.1f} T, covers {covered(m):.2f}", flush=True)
                else:
                    print(case, name, q["kind"], f"second program {second(m):.4f}, first with the same particles {efficiency(m, 200, .02):.4f}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or ["score"])
