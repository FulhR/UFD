"""Attack on the pressed element 115: another family of models, the single neutron, and thousands of draws of the doubt."""
import json
import math
import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
import random
import sys
from multiprocessing import Pool
from . import droplet, nucleus, shapes
from .answer import HE4, electrons
from .shape_map import B4, NEAR
from .surroundings import HERE, YEAR, energies, correction, fission, load, pressed
from .survey import PAIR

TWENTY = math.log10(20*YEAR)
D = droplet.MN-droplet.MH


def one(a):
    model, Z, N = a
    if model == "drop":
        return a, min(float(shapes.energy(Z, N, (x, y))[0]) for x in NEAR[2:10] for y in B4[1:6])
    r = nucleus.ground(Z, N, model, PAIR[model], tries=3)
    return a, float(r["E"]) if r["ok"] else None


def channels(E, m, N):
    e = lambda z, n: E[m, z, n]
    a = e(115, N)
    return dict(alpha=a-e(113, N-2)+HE4+electrons(113)-electrons(115), minus=a-e(116, N-1)+D+electrons(116)-electrons(115),
                plus=a-e(114, N+1)-D+electrons(114)-electrons(115), two=e(115, N-2)-a, one=e(115, N-1)-a)


def middle(q, N):
    """Fermi momentum half way between losing and catching an electron, or None."""
    lo = hi = None
    for i in range(1200):
        k = .002*1.004**i
        if k > .3:
            break
        if not pressed(q, 115, N, k)["beta_open"]:
            lo = lo or k
            hi = k
    return None if lo is None else ((lo+hi)/2, lo, hi)


def draws(q, N, k, barrier, n=5000, seed=7, doubt=1.5):
    """All the energies move at once. doubt: MeV, 1 sigma, for alpha and for the place of the beta window; half of it for neutrons."""
    rng = random.Random(seed)
    fail = dict(alpha=0, beta=0, neutrons=0, fission=0)
    ok = 0
    for _ in range(n):
        t = dict(q, alpha=q["alpha"]+rng.gauss(0, doubt))
        s = rng.gauss(0, doubt)
        t["minus"], t["plus"] = q["minus"]+s+rng.gauss(0, .4), q["plus"]-s+rng.gauss(0, .4)
        r = pressed(t, 115, N, k)
        u = rng.gauss(0, doubt/2)
        bad = dict(alpha=r["alpha"] < TWENTY, beta=r["beta_open"], neutrons=min(q["two"]+u, q["one"]+u/2+rng.gauss(0, .3)) < 0,
                   fission=fission(115, N, max(0, barrier+rng.gauss(0, 1.5)))+rng.gauss(0, 3) < TWENTY)
        ok += not any(bad.values())
        for c, v in bad.items():
            fail[c] += v
    return ok/n, {c: v/n for c, v in fail.items()}


def any_pressure(q, N, barrier, n=20000, seed=8):
    """Chance that some pressure closes every way out, when the pressure may be chosen after knowing the true energies."""
    rng, ok = random.Random(seed), 0
    for _ in range(n):
        t = dict(q, alpha=q["alpha"]+rng.gauss(0, 1.5))
        s = rng.gauss(0, 1.5)
        t["minus"], t["plus"] = q["minus"]+s+rng.gauss(0, .4), q["plus"]-s+rng.gauss(0, .4)
        u = rng.gauss(0, .75)
        if min(q["two"]+u, q["one"]+u/2+rng.gauss(0, .3)) < 0 or fission(115, N, max(0, barrier+rng.gauss(0, 1.5)))+rng.gauss(0, 3) < TWENTY:
            continue
        ks = [.04+.001*i for i in range(90)]
        ok += any(not r["beta_open"] and r["alpha"] > TWENTY for r in (fast(t, 115, N, k) for k in ks))
    return ok/n


def fast(t, Z, N, k):
    """The same test, with the alpha life only when the beta window is open to it."""
    r = window(t, Z, k)
    return pressed(t, Z, N, k) if r else dict(beta_open=True, alpha=0)


def window(t, Z, k):
    n = k**3/(3*math.pi**2)
    r = (3/(4*math.pi*n))**(1/3)
    mu = math.hypot(k*197.32698, .51099895)-.51099895
    lat = lambda z: -.9*1.43996446/r*z**(5/3)
    return t["minus"]+lat(Z)-lat(Z+1)-mu < 0 and t["plus"]+lat(Z)-lat(Z-1)+mu < 0


def main():
    Ns = [int(x) for x in sys.argv[1].split(",")]
    models = ["drop", "SLy4", "SkM*", "SkP"]
    g, h = load()
    need = {(m, Z, n) for m in models for N in Ns for Z, n in ((115, N), (113, N-2), (116, N-1), (114, N+1), (115, N-2), (115, N-1))}
    with Pool(4) as p:
        E = dict(p.imap_unordered(one, sorted(need, key=lambda x: x[2]), chunksize=1))
    out = []
    for N in Ns:
        for m in models:
            q = channels(E, m, N)
            k = middle(q, N)
            row = dict(model=m, A=115+N, N=N, q={a: round(b, 2) for a, b in q.items()}, barrier=round(h[115, N]["barrier"], 1))
            if k:
                r = pressed(q, 115, N, k[0])
                row.update(kF=k[0], pressure=[pressed(q, 115, N, x)["pressure_Pa"] for x in k], density_kg_m3=r["density"], alpha_inside=round(float(r["q_alpha"]), 2),
                           electrons_MeV=r["electrons_MeV"], width_MeV=round(sum(r["room"]), 2))
                row["survives"], row["fails"] = draws(q, N, k[0], h[115, N]["barrier"], 5000)
                row["some_pressure"] = any_pressure(q, N, h[115, N]["barrier"], 1500)
            out.append(row)
            print(row, flush=True)
    json.dump(out, open(HERE/"attack.json", "w"), indent=1)


if __name__ == "__main__":
    main()
