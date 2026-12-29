"""Excited arrangements of round nuclei: how long would the best spin trap last?

Every rule leans towards a long life: the aligned state is taken as the lowest of its arrangement, conversion electrons,
fission and beta decay are left out. So a failure here is meaningful and a success is only an upper limit.
"""
import itertools
import json
import math
import sys
from pathlib import Path
from . import decay
from .barrier import extra
from .droplet import levels

HERE = Path(__file__).parent/"results"


def shells(Z, N, q, near=4):
    """Levels around the last nucleon: (energy, size, 2j, parity) and how many nucleons they share."""
    n = (N, Z)[q]
    lev = levels(Z, N, q)
    full = 0
    for i, (e, g, l, j2) in enumerate(lev):
        if full+g >= n:
            break
        full += g
    lo = max(0, i-near+1)
    inside = n-sum(x[1] for x in lev[:lo])
    return [(e, g, j2, l % 2) for e, g, l, j2 in lev[lo:i+near+1]], inside


def arrangements(Z, N, q, moved=3, pair=None):
    """Lowest energy for each aligned spin (2J, parity) of one kind of nucleon."""
    lev, n = shells(Z, N, q)
    pair = pair or 24/math.sqrt(Z+N)           # cost of breaking a pair
    ground = []
    left = n
    for e, g, j2, p in lev:
        k = min(g, left)
        ground.append(k)
        left -= k
    table, count = {}, 0
    idx = range(len(lev))
    changes = set()
    for m in range(moved+1):
        for src in itertools.combinations_with_replacement(idx, m):
            for dst in itertools.combinations_with_replacement(idx, m):
                occ = list(ground)
                for s in src:
                    occ[s] -= 1
                for d in dst:
                    occ[d] += 1
                if all(0 <= k <= lev[i][1] for i, k in enumerate(occ)):
                    changes.add(tuple(occ))
    base = sum(k*x[0] for k, x in zip(ground, lev))
    for occ in changes:
        E0 = sum(k*x[0] for k, x in zip(occ, lev))-base
        # in each level, break 0..all pairs: spin of v aligned unpaired nucleons
        opts = []
        for k, (e, g, j2, p) in zip(occ, lev):
            h = min(k, g-k)
            o = []
            for v in range(h % 2, h+1, 2):
                o.append((sum(j2-2*i for i in range(v)), (v-(h % 2))//2, v % 2))
            opts.append([(J, b, p*(k % 2)) for J, b, _ in o][:3])
        odd = sum(k % 2 for k in occ)
        for c in itertools.product(*opts):
            count += 1
            J, broken, par = sum(x[0] for x in c), sum(x[1] for x in c), sum(x[2] for x in c) % 2
            E = E0+pair*(broken+(odd-n % 2)/2)
            if E < 9 and E < table.get((J, par), 99):
                table[J, par] = E
    return table, count


def states(Z, N, moved=3):
    """Lowest energy of each (2J, parity) of the whole nucleus."""
    a, ca = arrangements(Z, N, 0, moved)
    b, cb = arrangements(Z, N, 1, moved)
    out = {}
    for (J, p), e in a.items():
        for (K, r), f in b.items():
            k = (J+K, (p+r) % 2)
            if e+f < out.get(k, 9):
                out[k] = e+f
    low = min(out.values())
    return {k: v-low for k, v in out.items()}, ca*cb


def gamma(A, E, L, electric):
    """Weisskopf half-life, log10 s."""
    if E <= 0:
        return math.inf
    R = 1.2*A**(1/3)
    f = 2*(L+1)/(L*math.prod(range(2*L+1, 0, -2))**2)*(3/(L+3))**2
    rate = f*decay.ALPHA*(E/197.327)*(E*R/197.327)**(2*L)*3e23
    if not electric:
        rate *= 10*(.10515/R)**2*(197.327/(.10515*938.272))**2/1*1.0
    return math.log10(math.log(2)/rate)


def life(Z, N, Q, J2, par, E, mine, daughter, structure=0.):
    """(gamma, alpha) half-lives of the state. Q is the energy between ground states. structure: extra log10 per unit of L."""
    A = Z+N
    g = math.inf
    for (K, r), f in mine.items():
        if f < E-1e-9:
            L = max(1, abs(J2-K)//2)
            el = (par+r) % 2 == L % 2
            if L < 26:
                g = min(g, gamma(A, E-f, L, el), gamma(A, E-f, L+1, not el))
    a, how = math.inf, None
    for (K, r), f in daughter.items():
        L = abs(J2-K)//2 if (J2-K) % 2 == 0 else 99
        if L == 99:
            continue
        if (par+r) % 2 != L % 2:
            L += 1
        q = Q+E-f
        if q > 2:
            t = decay.alpha(Z, N, q)+extra(Z, A, q, L)+structure*L
            if t < a:
                a, how = t, (L, round(q, 2))
    return g, a, how


def best(Z, N, Q, moved=3, structure=0.):
    mine, c = states(Z, N, moved)
    down, _ = states(Z-2, N-2, moved)
    rows = []
    for (J, p), E in mine.items():
        g, a, how = life(Z, N, Q, J, p, E, mine, down, structure)
        rows.append((decay.join(g, a), J/2, p, round(E, 2), g, a, how))
    return sorted(rows, key=lambda r: -r[0]), c


def polonium(structure=0.):
    """Test: the isomer of polonium-212, measured 45.1 s at 2.93 MeV with spin 18, alpha energy 8.954 between ground states."""
    lead = {(0, 0): 0., (6, 1): 2.615, (10, 1): 3.198}
    out = [decay.alpha(84, 128, 8.954+2.93-f)+extra(84, 212, 8.954+2.93-f, L)+structure*L for f, L in ((0, 18), (2.615, 15), (3.198, 13))]
    return out, decay.join(*out), math.log10(45.1)


STRUCTURE = .26      # log10 per unit of spin carried away. Set so that polonium-212 comes out right: fitted, not predicted


def job(a):
    N, Q = a
    rows, c = best(115, N, Q, 3, STRUCTURE)
    return N, c, [r for r in rows if r[3] > 0][:5]


if __name__ == "__main__":
    from multiprocessing import Pool
    out = {"polonium, no structure": polonium()[1:], "polonium, fitted": polonium(STRUCTURE)[1:], "isotopes": {}}
    print(out)
    res = json.load(open(HERE/"isotopes.json"))["main"]
    total = 0
    with Pool(4) as p:
        for N, c, rows in p.imap(job, [(r["N"], r["q"][1]) for r in res if 178 <= r["N"] <= 190], chunksize=1):
            total += c
            out["isotopes"][115+N] = [dict(log_life=round(float(x[0]), 2), spin=x[1], energy=float(x[3]), log_gamma=round(float(x[4]), 1),
                                      log_alpha=round(float(x[5]), 1), alpha_spin_energy=[x[6][0], float(x[6][1])]) for x in rows]
            print(115+N, c, out["isotopes"][115+N][:2], flush=True)
    out["arrangements"] = total
    print(total)
    json.dump(out, open(HERE/"isomers.json", "w"), indent=1)
