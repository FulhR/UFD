"""Deformed ground states of element 115, their lives, and what pressure would do to them."""
import json
import math
import random
import statistics as st
from pathlib import Path
from . import decay, droplet
from .answer import HE4, bias, electrons, quantile, text
from .barrier import extra
from .measured import DATA
from .shape_map import B4, NEAR, OUT, WIDE

HERE = Path(__file__).parent/"results"
YEAR = 3.15576e7
E2, HC, ME = 1.43996446, 197.32698, .51099895


def load():
    """Ground state (energy, shape), other hollows and the barrier of every nucleus."""
    ground, hollows = {}, {}
    for l in open(OUT):
        r = json.loads(l)
        g, E, k = (WIDE if r["wide"] else NEAR), r["E"], (r["Z"], r["N"])
        n, m = len(g), len(B4)
        inner = [(E[i][j], i, j) for i in range(n) for j in range(m) if abs(g[i]) <= .36]
        low = min(inner)
        ground[k] = (low[0], g[low[1]], B4[low[2]])
        if r["wide"]:
            # flood from the ground state until the edge at the stretched side is reached
            import heapq
            seen, heap, top = {(low[1], low[2])}, [(low[0], low[1], low[2])], low[0]
            while heap:
                e, i, j = heapq.heappop(heap)
                top = max(top, e)
                if i == n-1:
                    break
                for a, b in ((i+1, j), (i-1, j), (i, j+1), (i, j-1)):
                    if 0 <= a < n and 0 <= b < m and (a, b) not in seen:
                        seen.add((a, b))
                        heapq.heappush(heap, (E[a][b], a, b))
            local = []
            for i in range(1, n-1):
                for j in range(1, m-1):
                    if E[i][j] < min(E[a][b] for a in (i-1, i, i+1) for b in (j-1, j, j+1) if (a, b) != (i, j)):
                        local.append((round(E[i][j]-low[0], 2), g[i], B4[j]))
            hollows[k] = dict(barrier=top-low[0], others=sorted(local)[:6], shapes=n*m)
    return ground, hollows


def fission(Z, N, barrier):
    """The formula of Karpov and others with the barrier of this model."""
    y = Z*Z/(Z+N)
    h = {(0, 0): 0, (1, 1): .80822}.get((Z % 2, N % 2), 1.53897)
    return 1146.44-75.3153*y+1.63792*y*y-.0119827*y**3+barrier*(7.23613-.0947022*y+h)


def energies(g, Z, N):
    """Energies set free (MeV, between neutral atoms): alpha, electron out, capture, and the cost of taking out 2 neutrons."""
    e = lambda z, n: g[z, n][0] if (z, n) in g else None
    d = droplet.MN-droplet.MH
    a, c, m, p, s = e(Z, N), e(Z-2, N-2), e(Z+1, N-1), e(Z-1, N+1), e(Z, N-2)
    f = lambda x, v: None if x is None else a-x+v
    return dict(alpha=f(c, HE4+electrons(Z-2)-electrons(Z)), minus=f(m, d+electrons(Z+1)-electrons(Z)),
                plus=f(p, -d+electrons(Z-1)-electrons(Z)), two=None if s is None else s-a)


def correction(g):
    v = [q-energies(g, *k)["alpha"] for k, (q, _) in DATA.items() if k[1] >= 170 and k in g and energies(g, *k)["alpha"] is not None]
    n = len(v)
    left = [x-(sum(v)-x)/(n-1) for x in v]
    return st.mean(v), math.sqrt(sum(x*x for x in left)/n), n


def lives(g, h, draws=4000, seed=1):
    rng = random.Random(seed)
    c, err, n = correction(g)
    rows = []
    for N in range(172, 259):
        if (115, N) not in g:
            continue
        q = energies(g, 115, N)
        if q["alpha"] is None:
            continue
        # beyond the measured region the doubt grows: 0.05 MeV per neutron away from 177, set by hand
        far = max(0, N-177)*.05
        s = math.hypot(err, min(far, 1.5))
        out = []
        for _ in range(draws):
            x = [decay.alpha(115, N, q["alpha"]+c+rng.gauss(0, s))+rng.gauss(0, SPREAD)]
            for k, sign in (("minus", -1), ("plus", 1)):
                if q[k] is not None:
                    x.append(decay.beta(115, 115+N, q[k]+rng.gauss(0, s), sign)+rng.gauss(0, 1))
            out.append(decay.join(*x))
        b = h.get((115, N), {}).get("barrier")
        rows.append(dict(A=115+N, N=N, shape=g[115, N][1:], q={k: None if v is None else round(v, 2) for k, v in q.items()},
                         life=[round(quantile(out, p), 2) for p in (.05, .5, .95)], barrier=None if b is None else round(b, 1),
                         fission=None if b is None else round(fission(115, N, b), 1),
                         years20=sum(v >= math.log10(20*YEAR) for v in out)/draws))
    return rows, (c, err, n)


SPREAD = bias()[1]


def pressed(q, Z, N, kF, shift=0.):
    """Half-lives inside electrons with Fermi momentum kF (1/fm). shift moves the energies, to test the doubt."""
    n = kF**3/(3*math.pi**2)
    r = (3/(4*math.pi*n))**(1/3)                       # radius per electron
    mu = math.hypot(kF*HC, ME)-ME
    lattice = lambda z: -.9*E2/r*z**(5/3)
    qa = q["alpha"]+shift+lattice(Z)-lattice(Z-2)-lattice(2)
    cell = r*Z**(1/3)
    ta = math.inf
    if qa > 0:
        ta = decay.alpha(Z, N, q["alpha"]+shift)+extra(Z, Z+N, qa, 0, cell, q["alpha"]+shift)
    out = q["minus"]+shift+lattice(Z)-lattice(Z+1)-mu   # an electron must find an empty place
    into = q["plus"]+shift+lattice(Z)-lattice(Z-1)+mu
    # captures from a dense gas and decays above it take far less than years once they are open
    beta = -math.inf if out > 0 or into > 0 else math.inf
    p = (kF*HC)**4/(12*math.pi**2*HC**3)*1.602176634e32       # Pa, fast electrons
    rho = (Z+N)*1.66054e-27*n/Z*1e45
    return dict(alpha=ta, q_alpha=qa, beta_open=beta < 0, room=(-out, -into), pressure_Pa=p, density=rho, electrons_MeV=mu)


def search(g, h, shift=(0., 0., 0.)):
    """Every isotope and pressure. Keeps those that last 20 years against every decay."""
    good, tried = [], 0
    c = correction(g)[0]
    for (Z, N) in sorted(g):
        if Z != 115 or (115, N) not in h:
            continue
        q = energies(g, 115, N)
        if None in (q["alpha"], q["minus"], q["plus"]) or (q["two"] is not None and q["two"]+shift[2] < 0):
            continue
        q = dict(q, alpha=q["alpha"]+c+shift[0], minus=q["minus"]+shift[1], plus=q["plus"]-shift[1])
        sf = fission(115, N, h[115, N]["barrier"])
        for i in range(400):
            kF = .002*1.0125**i
            tried += 1
            r = pressed(q, 115, N, kF)
            if not r["beta_open"] and min(r["alpha"], sf) > math.log10(20*YEAR):
                good.append(dict(N=N, A=115+N, kF=kF, fission=sf, barrier=h[115, N]["barrier"], shape=g[115, N][1:], **r))
    return good, tried


if __name__ == "__main__":
    g, h = load()
    rows, c = lives(g, h, 20000)
    print("correction, error, nuclei", c)
    for r in rows:
        print(r["A"], r["shape"], r["q"], *(text(x) if x < 300 else "inf" for x in r["life"]), "P20", r["years20"], "barrier", r["barrier"], "SF", r["fission"])
    good, tried = search(g, h)
    print("tried", tried, "good", len(good))
    good.sort(key=lambda x: x["pressure_Pa"])
    for x in good[:3]+good[-1:]:
        print(x)
    iso = {115+k[1]: v["others"] for k, v in h.items() if k[0] == 115}
    json.dump(dict(correction=c, isotopes=rows, shapes_tried=sum(len(NEAR if not json.loads(l)["wide"] else WIDE)*len(B4) for l in open(OUT)),
                   pressures_tried=tried, best_pressed=good[:40], other_hollows=iso), open(HERE/"surroundings.json", "w"), indent=1)
