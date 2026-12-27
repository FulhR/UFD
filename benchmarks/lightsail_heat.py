"""Does the advantage of LIGHTSAIL.md survive heat and the mass of a mechanism? The fixed sail has the same freedom.

    python -m benchmarks.lightsail_heat check           published temperatures and limits of the heat model
    python -m benchmarks.lightsail_heat run [CASE ...]  both sails searched again with a limit of temperature
    python -m benchmarks.lightsail_heat second          absorption and distance in the second program
    python -m benchmarks.lightsail_heat purity          added after the results: how pure the material must be, with mechanism
    python -m benchmarks.lightsail_heat report [purity]

Needs NumPy. Protocol: LIGHTSAIL_HEAT_PROTOCOL.md. Measured indices: public-domain tables of refractiveindex.info, see lightsail/optical.
"""
from __future__ import annotations

import json
import math
import sys
from functools import lru_cache
from multiprocessing import Pool

import numpy as np

from benchmarks import lightsail as z

rivals = z.rivals
TABLE = json.loads((z.OUT / "optical" / "tables.json").read_text(encoding="utf-8"))
CASES = {  # material, laser in nm, k at the laser or None for the table of silicon, highest temperature in K
    "silica, best": ("silica", 1200, 5.1e-10, 1000), "silica, common": ("silica", 1200, 3.0e-7, 1000),
    "nitride, best": ("nitride", 1200, 3.7e-9, 1000), "nitride, common": ("nitride", 1200, 1.8e-7, 1000),
    "titania, best": ("titania", 1200, 1.0e-6, 1000), "titania, common": ("titania", 1200, 4.5e-6, 1000),
    "silicon, 1200 nm": ("silicon", 1200, None, 500), "silicon, 1550 nm": ("silicon", 1550, None, 500),
}
PURITY = {f"{m}, k {k:.0e}": (m, 1200, k, 1000) for m, ks in (("silica", (3e-9, 1e-8, 3e-8, 1e-7)), ("nitride", (1e-8, 2e-8, 4e-8, 8e-8))) for k in ks}
PAYLOAD, LAST, ERROR = 1e-4, 0.2, 0.01
STRENGTH, THREAD = 3.2e9, 3170.0  # Pa, half of the published strength of nitride, and kg/m3
UNEVEN = math.radians(1)  # slope of the sail that the threads across must hold
H, KB, SIGMA = 6.62607015e-34, 1.380649e-23, 5.670374419e-8


@lru_cache(None)
def warm(material, temperature):
    """Wavelength in m, complex permittivity and radiance times the step, from 5 um on."""
    name = material if material != "silicon" else f"silicon {temperature}"
    lam, n, k = np.array(TABLE[name]["infrared"]).T
    lam = lam * 1e-6
    radiance = 2 * H * z.C ** 2 / lam ** 5 / np.expm1(H * z.C / (lam * KB * temperature))
    return lam, (n + 1j * k) ** 2, radiance * np.gradient(lam)


def glow(material, thickness, fill, temperature):
    """Power radiated by both faces in W/m2. Far longer waves than the period see a uniform film with two indices."""
    lam, eps, light = warm(material, temperature)
    along, across = 1 + fill * (eps - 1), 1 / (1 - fill + fill / eps)
    x, w = np.polynomial.legendre.leggauss(6)
    mu, w = (x + 1) / 2, w / 2
    k0, total = 2 * np.pi / lam[:, None], 0
    s2 = 1 - mu ** 2
    flat = 1 + fill * (eps - 1)  # field across the sheet, averaged over the area
    for ex, ey in ((along, across), (across, along)):  # light tilted along the ribbons, and across them
        for kind in "sp":
            if kind == "s":
                kz = np.sqrt(ey[:, None] - s2 + 0j)
                y, out = kz, mu
            else:
                kz = np.sqrt(ex[:, None] * (1 - s2 / flat[:, None]) + 0j)
                y, out = ex[:, None] / kz, 1 / mu
            p = k0 * kz * thickness * 1e-9
            c, s = np.cos(p), np.sin(p)
            a, b = c - 1j * s / y * out, out * c - 1j * y * s
            r, t = (out * a - b) / (out * a + b), 2 * out / (out * a + b)
            total = total + (1 - abs(r) ** 2 - abs(t) ** 2) / 4
    return float(2 * 2 * np.pi * ((total * mu * w).sum(axis=1) * light).sum())


def losses(material, laser, k, temperature, wave):
    if k is not None:
        return np.full(np.shape(wave), k)
    lam, values = np.array(TABLE[f"silicon {temperature}"]["laser"]).T
    return np.exp(np.interp(np.asarray(wave) / 1000, lam, np.log(values)))


def optics(index, period, width, thickness, wave, m):
    """Reflectance, and absorbed share divided by k, of one ribbon per period."""
    small = 1e-6
    period, wave = np.broadcast_arrays(period, wave)
    k0, n, eps = 2 * np.pi / wave, m + 1, (index + 1j * small) ** 2 - 1
    a = np.empty(period.shape + (n, n), complex)

    def f(q):
        return width / period * np.sinc(q * width / period)
    for i in range(n):
        for j in range(n):
            scale = 1 / 2 if i == j == 0 else 1 / math.sqrt(2) if i == 0 or j == 0 else 1
            a[..., i, j] = eps * scale * (f(i - j) + f(i + j))
    d, kx = np.arange(n), np.arange(n) * (wave / period)[..., None]
    a[..., d, d] += 1 - kx ** 2
    q2, v = np.linalg.eig(a)
    q, back = np.sqrt(q2), np.linalg.inv(v)
    h = (k0 * thickness / 2)[..., None] * q
    out = np.zeros_like(a)
    out[..., d, d] = np.sqrt(1 - kx ** 2 + 0j)
    unit = np.zeros(period.shape + (n, 1), complex)
    unit[..., 0, 0] = 1
    even, odd = (np.linalg.solve(y + 1j * out, (1j * out - y) @ unit)[..., 0, 0] for y in ((v * g[..., None, :]) @ back for g in (q * np.tan(h), -q / np.tan(h))))
    r, t = abs((even + odd) / 2) ** 2, abs((even - odd) / 2) ** 2
    return r, (1 - r - t) / small


def grid(design, case, mesh=1, mechanism=0.0, detail=False, program=optics):
    """Distance in Gm of a grid that may spread, with the laser as strong as its temperature allows, up to 100 GW."""
    material, laser, k, limit = CASES[case]
    (thickness, opening, bend), ribbons = z.layout(design)
    if len(ribbons) != 1:
        raise ValueError("one ribbon for each period")
    (width, gap), (index, density) = ribbons[0], z.MATERIAL[material]
    m, count, tries = z.MESH[mesh]
    _, weight, red = z.speeds(count, LAST)
    top, moves, first = math.sqrt((1 + LAST) / (1 - LAST)), opening != 0 or bend != 0, width + gap
    u = np.linspace(1, top, 50)
    grown = first * z.spread(opening, bend, u, top - 1)
    error = ERROR if moves else 0.0
    if np.any(grown * (1 + error) >= laser * u) or grown.min() * (1 - error) < width + 50:
        raise ValueError("the grid would send light sideways, or the ribbons touch")
    period = first * z.spread(opening, bend, red, top - 1) * (1 + (np.linspace(-1, 1, tries)[:, None] * error if error else np.zeros((1, 1))))
    mirror, taken = program(index, period, width, thickness, laser * red, m)
    fill = width / grown.max()
    return finish(mirror.mean(axis=0), taken.max(axis=0), weight, red, case, thickness, fill, density * thickness * 1e-9 * fill * z.AREA, mechanism if moves else 0.0, detail)


def finish(mirror, taken, weight, red, case, thickness, fill, mass, mechanism, detail):
    material, laser, k, limit = CASES[case]
    power, at = 0.0, None
    for t in ((300, 350, 400, 500) if material == "silicon" else (limit,)):  # silicon absorbs more when hot, so a cooler balance can allow more light
        heat = (taken * losses(material, laser, k, t, laser * red) / red ** 2).max()  # the sail also receives the light weaker, by 1 / red^2
        allowed = glow(material, thickness, fill, t) / heat * z.AREA
        if allowed > power:
            power, at = allowed, t
    power = min(power, z.POWER)
    lateral = 2 * power / (z.C * z.AREA) * UNEVEN * math.sqrt(z.AREA) / 2  # N/m
    threads = THREAD * lateral / STRENGTH * z.AREA
    total = PAYLOAD + mass + threads + mechanism * mass
    gm = z.C ** 3 * total / (2 * power) * float((weight / np.maximum(mirror, 1e-12)).sum()) / 1e9
    return {"distance": gm, "power": power, "temperature": at, "mass": mass, "threads": threads} if detail else gm


def pile(design, case, mesh=1, detail=False):
    """The same for flat sheets with fixed gaps."""
    material, laser, k, limit = CASES[case]
    index, density = z.MATERIAL[material]
    _, weight, red = z.speeds(24 * mesh, LAST)
    a, b, small = np.ones_like(red, complex), np.ones_like(red, complex), 1e-6
    for i, (t, g) in enumerate([v for _, v in design][::-1]):
        for n, d in (((1.0, g),) if i else ()) + ((index + 1j * small, t),):
            p = 2 * np.pi * n * d / (laser * red)
            a, b = np.cos(p) * a - 1j * np.sin(p) / n * b, -1j * n * np.sin(p) * a + np.cos(p) * b
    r, t = abs((a - b) / (a + b)) ** 2, abs(2 / (a + b)) ** 2
    depth = sum(v[0] for _, v in design)
    return finish(r, (1 - r - t) / small, weight, red, case, depth, 1.0, density * depth * 1e-9 * z.AREA, 0.0, detail)


def problem(case, moves, mechanism):
    base = z.problem("silicon", moves, 5 if moves else 3, 2)
    base["parts"]["frame"] = base["parts"]["frame"] | {"thickness": [20, 1200]}
    base["parts"]["ribbon"] = {"width": [50, 1400], "gap": [50, 1400]}
    return base | {"name": case, "score": lambda d, mesh: 1 / grid(d, case, mesh, mechanism)}


def run(job):
    case, mechanism = job
    out = {"case": case, "mechanism": mechanism}
    best = max((rivals.hunt(problem(case, True, mechanism), 10_000, s)["strongest"] for s in range(2)), key=lambda r: r["score"])
    out["spreading"] = grid(best["design"], case, 4, mechanism, True) | {"design": best["design"]}
    best = max((rivals.hunt(problem(case, False, 0), 10_000, s)["strongest"] for s in range(2)), key=lambda r: r["score"])
    out["fixed"] = grid(best["design"], case, 4, 0, True) | {"design": best["design"]}
    flat = {"name": case, "score": lambda d, mesh: 1 / pile(d, case, mesh), "meshes": [1, 2], "ordered": True, "rivals": [[["sheet", {}]]], "numbers": 6, "most": 5,
            "parts": {"sheet": {"thickness": [20, 600], "gap": [50, 1400]}}}
    best = rivals.hunt(flat, 10_000, 0)["strongest"]
    out["sheets"] = pile(best["design"], case, 2, True) | {"design": best["design"]}
    return out


def other(index, period, width, thickness, wave, m):
    where, small = [(period / 2, width)], 1e-6
    return (z.currents(index, period, where, thickness, wave, cells=(20, 14)),
            z.currents(index + 1j * small, period, where, thickness, wave, cells=(20, 14), absorbed=True) / small)


def second(row):
    out = {"case": row["case"], "mechanism": row["mechanism"]}
    for name in ("spreading", "fixed"):
        out[name] = [grid(row[name]["design"], row["case"], 2, row["mechanism"], program=p) for p in (optics, other)]
    return out


def report(rows):
    for r in rows:
        rival = min(r["fixed"]["distance"], r["sheets"]["distance"])
        print(f"{r['case']:18} mechanism x{r['mechanism']}: spreading {r['spreading']['distance']:8.3f}  fixed grid {r['fixed']['distance']:8.3f}  sheets {r['sheets']['distance']:8.3f}"
              f"  less {1 - r['spreading']['distance'] / rival:6.1%}  power {r['spreading']['power'] / 1e9:.3g} / {r['fixed']['power'] / 1e9:.3g} / {r['sheets']['power'] / 1e9:.3g} GW")


def main() -> int:
    command, names = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:] or list(CASES)
    if command == "check":
        print("silica plate of 50 um over a black body at 1000 K:", glow("silica", 5e4, 1.0, 1000) / (2 * SIGMA * 1000 ** 4))
        for t in (100, 200, 400):  # published for a simple membrane at 10 GW/m2 and k near 1.8e-7: 700 to 950 K
            red = np.array([1.0])
            a, b = np.ones(1, complex), np.ones(1, complex)
            p = 2 * np.pi * (2 + 1e-6j) * t / 1064
            a, b = np.cos(p) * a - 1j * np.sin(p) / (2 + 1e-6j) * b, -1j * (2 + 1e-6j) * np.sin(p) * a + np.cos(p) * b
            taken = float((1 - abs((a - b) / (a + b)) ** 2 - abs(2 / (a + b)) ** 2)[0]) / 1e-6 * 1.8e-7 * 1e10
            low, high = 100.0, 3000.0
            for _ in range(50):
                mid = (low + high) / 2
                low, high = (mid, high) if glow("nitride", t, 1.0, mid) < taken else (low, mid)
            print(f"nitride membrane of {t} nm at 10 GW/m2: {low:.0f} K, published 700 to 950 K")
        return 0
    if command == "purity" or names == ["purity"]:
        CASES.clear()
        CASES.update(PURITY)
        names, path, command = list(CASES), z.OUT / "heat-purity.json", "run" if command == "purity" else command
    else:
        path = z.OUT / ("heat.json" if command != "second" else "heat-second.json")
    if command == "report":
        report(json.loads(path.read_text(encoding="utf-8")))
        return 0
    if command not in ("run", "second"):
        print(__doc__)
        return 2
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    done = {(r["case"], r["mechanism"]) for r in rows}
    todo = [(c, m) for m in ((1.0,) if CASES.keys() == PURITY.keys() else (0.0, 1.0)) for c in names if (c, m) not in done]
    if command == "second":
        todo = [r for r in json.loads((z.OUT / "heat.json").read_text(encoding="utf-8")) if (r["case"], r["mechanism"]) not in done]
    with Pool(4) as pool:
        for row in pool.imap_unordered(run if command == "run" else second, todo):
            rows.append(z.redteam._plain(row))
            rows.sort(key=lambda r: (r["mechanism"], list(CASES).index(r["case"])))
            path.write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
            print(row["case"], row["mechanism"], "done", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
