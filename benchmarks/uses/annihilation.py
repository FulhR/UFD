"""How many pairs of annihilation photons reach two small detectors through a metal wall, and when. Needs NumPy.

  python -m benchmarks.uses.annihilation

A point source of positrons sits against the outer wall. One crystal is outside and the other one inside, behind steel, a
vacuum gap and steel. Photons scatter by Klein and Nishina or are absorbed. Inside a crystal only the first collision counts,
which underestimates the light.
"""
import json

import numpy as np

ME = 510.999  # keV
R0 = 2.8179403e-13  # cm
C = 0.0299792458  # cm/ps
AVOGADRO = 6.02214076e23


def klein_nishina(e):
    """Cross section of one electron, cm2."""
    a = e / ME
    b = 1 + 2 * a
    return 2 * np.pi * R0**2 * ((1 + a) / a**2 * (2 * (1 + a) / b - np.log(b) / a) + np.log(b) / (2 * a) - (1 + 3 * a) / b**2)


def scatter(rng, e):
    """Energy after a collision and cosine of the angle, by rejection."""
    out, cos = np.zeros(len(e)), np.zeros(len(e))
    todo = np.arange(len(e))
    while len(todo):
        c = rng.uniform(-1, 1, len(todo))
        p = 1 / (1 + e[todo] / ME * (1 - c))
        ok = rng.random(len(todo)) * 2 < p * p * (p + 1 / p - 1 + c * c)
        out[todo[ok]], cos[todo[ok]] = p[ok] * e[todo[ok]], c[ok]
        todo = todo[~ok]
    return out, cos


def turn(rng, d, cos):
    phi, sin = rng.uniform(0, 2 * np.pi, len(cos)), np.sqrt(1 - cos**2)
    helper = np.where(np.abs(d[:, 2:3]) < 0.9, [[0.0, 0.0, 1.0]], [[1.0, 0.0, 0.0]])
    u = np.cross(d, helper)
    u /= np.linalg.norm(u, axis=1)[:, None]
    return d * cos[:, None] + sin[:, None] * (np.cos(phi)[:, None] * u + np.sin(phi)[:, None] * np.cross(d, u))


IRON = {"electrons": 7.874 * 26 / 55.845 * AVOGADRO, "photo": 7.874 * 0.00108}  # photoelectric at 511 keV, cm2/g, falls about as E^-3
LYSO = {"electrons": 7.1 * 0.425 * AVOGADRO, "photo": 7.1 * 0.0178}


def coefficients(m, e):
    return m["electrons"] * klein_nishina(e), m["photo"] * (ME / e) ** 3


def through(rng, d, slabs, start):
    """Follow photons in +z through slabs [(thickness, material or None)]. Returns position, direction, energy, time and which ones left."""
    n = len(d)
    x, e, t, alive = np.tile(start, (n, 1)), np.full(n, ME), np.zeros(n), np.ones(n, bool)
    d = d.copy()
    edges = np.concatenate([[0], np.cumsum([s[0] for s in slabs])])
    done = np.zeros(n, bool)
    for _ in range(400):
        run = np.flatnonzero(alive & ~done)
        if not len(run):
            break
        z, up = x[run, 2], d[run, 2] > 0
        layer = np.clip(np.where(up, np.searchsorted(edges, z + 1e-9, "right") - 1, np.searchsorted(edges, z - 1e-9, "right") - 1), 0, len(slabs) - 1)
        limit = np.where(up, edges[layer + 1], edges[layer])
        far = np.abs((limit - z) / np.where(np.abs(d[run, 2]) < 1e-9, 1e-9, d[run, 2]))
        solid = np.array([s[1] is not None for s in slabs])[layer]
        kn, ph = coefficients(IRON, e[run])
        step = np.where(solid, rng.exponential(1, len(run)) / (kn + ph), np.inf)
        hit = step < far
        move = np.minimum(step, far)
        x[run] += d[run] * move[:, None]
        t[run] += move / C
        stay = run[~hit]
        x[stay, 2] = limit[~hit]
        alive[stay[(limit[~hit] <= 0) & (d[stay, 2] < 0)]] = False
        done[stay[(limit[~hit] >= edges[-1]) & (d[stay, 2] > 0)]] = True
        struck = run[hit]
        absorbed = rng.random(len(struck)) < (ph / (kn + ph))[hit]
        alive[struck[absorbed]] = False
        go = struck[~absorbed]
        e[go], cos = scatter(rng, e[go])
        d[go] = turn(rng, d[go], cos)
        alive[go[e[go] < 100]] = False
        alive &= np.abs(x[:, 0]) < 30
    return x, d, e, t, done & alive


def crystal(rng, x, d, e, t, front, side, depth, threshold):
    """First collision in a square crystal that faces the source. Returns the energy left, the time and which photons count."""
    with np.errstate(all="ignore"):
        to = (front - x[:, 2]) / d[:, 2]
    here = x + d * to[:, None]
    ok = (to >= 0) & np.isfinite(to) & (np.abs(here[:, 0]) < side / 2) & (np.abs(here[:, 1]) < side / 2)
    kn, ph = coefficients(LYSO, e)
    step = rng.exponential(1, len(e)) / (kn + ph)
    end = here + d * step[:, None]
    ok &= (end[:, 2] < front + depth) & (np.abs(end[:, 0]) < side / 2) & (np.abs(end[:, 1]) < side / 2)
    after, _ = scatter(rng, e)
    left = np.where(rng.random(len(e)) < ph / (kn + ph), e, e - after)
    return left, t + (to + step) / C, ok & (left > threshold)


def pairs(seed=1, n=3_000_000, side=1.0, depth=1.0, wall=1.0, gap=1.0, air=0.5, threshold=150, cone=0.75):
    """Pairs per decay with two photons, with the direction limited to a cone that covers both crystals after small deflections."""
    rng = np.random.default_rng(seed)
    cos, phi = rng.uniform(cone, 1, n), rng.uniform(0, 2 * np.pi, n)
    sin = np.sqrt(1 - cos**2)
    d = np.column_stack([sin * np.cos(phi), sin * np.sin(phi), cos])
    x, di, e, t, out = through(rng, d, [(wall, "steel"), (gap, None), (wall, "steel")], np.zeros(3))
    ei, ti, inside = crystal(rng, x, di, e, t, 2 * wall + gap + air, side, depth, threshold)
    eo, to, outside = crystal(rng, np.zeros((n, 3)), d, np.full(n, ME), np.zeros(n), air, side, depth, threshold)
    both = out & inside & outside
    share = both.sum() / n * (1 - cone)  # share of the pairs whose line lies in the cone; one photon of each goes inwards and the other outwards
    delay = (ti - to)[both]
    direct = e[both] > ME - 1
    return {"pairs_per_annihilation": float(share), "counted": int(both.sum()), "without_scattering": float(direct.mean()),
            "delay_ps": float(np.median(delay)), "spread_ps": float(np.std(delay)), "light_in_keV": float(np.median(ei[both]))}


def check_iron(n=2_000_000):
    """Share of photons that cross 2 cm of iron without a collision, against NIST, 0.08414 at 500 keV and 0.07704 at 600 keV.

    NIST also counts the scattering without loss of energy, which is left out here because it hardly turns the photon.
    """
    rng = np.random.default_rng(3)
    _, _, e, _, out = through(rng, np.tile([0.0, 0.0, 1.0], (n, 1)), [(2.0, "steel")], np.zeros(3))
    clean = float((out & (e > ME - 1e-6)).mean())
    return {"simulated_cm2_per_g": float(-np.log(clean) / (2 * 7.874)), "tabulated_cm2_per_g": 0.08414 * (ME / 500) ** (np.log(0.07704 / 0.08414) / np.log(1.2))}


if __name__ == "__main__":
    print(json.dumps({"iron": check_iron(), "one centimetre crystals": pairs(), "two centimetre crystals": pairs(side=2.0, depth=2.0, cone=0.6),
                      "one wall": pairs(wall=0.5, gap=0.0)}, indent=1))
