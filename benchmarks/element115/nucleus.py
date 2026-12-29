"""Spherical Skyrme Hartree-Fock with BCS pairing: a nucleus from its protons and neutrons.

The radial functions live on spectral elements (Gauss-Lobatto nodes), where the energy and
its matrix use only first derivatives, so the solution is the minimum of the same discrete energy.
"""
from functools import lru_cache
import numpy as np

HB = 20.73553        # hbar^2/2m, MeV fm^2
E2 = 1.43996446      # MeV fm
FORCES = {           # t0 t1 t2 t3 x0 x1 x2 x3 alpha W0 J2
    "SLy4": (-2488.913, 486.818, -546.395, 13777.0, .834, -.344, -1.0, 1.354, 1/6, 123.0, 0),
    "SkM*": (-2645.0, 410.0, -135.0, 15595.0, .09, 0, 0, 0, 1/6, 130.0, 0),
    "SkP": (-2931.70, 320.62, -337.41, 18708.97, .29215, .65318, -.53732, .18103, 1/6, 100.0, 1),
    "SLy5": (-2484.88, 483.13, -549.40, 13763.0, .778, -.328, -1.0, 1.267, 1/6, 126.0, 1),
    "SIII": (-1128.75, 395.0, -95.0, 14000.0, .45, 0, 0, 1.0, 1.0, 120.0, 0),
}


def lobatto(n):
    """Nodes, weights and derivative matrix with n+1 points on [-1, 1]."""
    p = np.polynomial.legendre.Legendre.basis(n)
    x = np.concatenate(([-1.], np.sort(p.deriv().roots().real), [1.]))
    v = p(x)
    w = 2/(n*(n+1)*v**2)
    d = np.zeros((n+1, n+1))
    for i in range(n+1):
        for j in range(n+1):
            if i != j:
                d[i, j] = v[i]/v[j]/(x[i]-x[j])
    d[0, 0], d[n, n] = -n*(n+1)/4, n*(n+1)/4
    return x, w, d


class Mesh:
    """Every element keeps its own copy of the shared nodes; P joins them."""
    def __init__(self, radius=18., elements=9, order=10):
        x, w, d = lobatto(order)
        h = radius/elements
        m = order+1
        self.r = np.concatenate([(k+(x+1)/2)*h for k in range(elements)])
        self.w = np.tile(w*h/2, elements)
        total = elements*order+1
        P = np.zeros((elements*m, total))
        for k in range(elements):
            for i in range(m):
                P[k*m+i, k*order+i] = 1
        D = np.kron(np.eye(elements), d*2/h)
        P = P[:, 1:-1]                       # zero at the centre and at the wall
        s = 1/np.sqrt(P.T@self.w)
        self.P = P*s                         # orthonormal basis: columns
        ri = np.where(self.r > 0, 1/np.maximum(self.r, 1e-12), 0)
        self.ri = ri
        self.G = D@self.P - ri[:, None]*self.P  # u' - u/r


@lru_cache(None)
def mesh(*a):
    return Mesh(*a)


BLOCKS = [(l, j2) for l in range(10) for j2 in ((2*l-1, 2*l+1) if l else (1,))]
LS = np.array([(j2*(j2+2)/4 - l*(l+1) - .75) for l, j2 in BLOCKS])
LL = np.array([l*(l+1) for l, _ in BLOCKS], float)
DEG = np.array([j2+1 for _, j2 in BLOCKS], float)


def bcs(e, deg, gap, number, block=None):
    """Occupation v2 of each pair state; one particle may be blocked in level `block`."""
    free = deg.copy()
    n = number
    if block is not None:
        free[block] -= 2
        n -= 1
    lo, hi = e.min()-20, e.max()
    for _ in range(70):
        lam = (lo+hi)/2
        # 5 MeV window, as is usual for a zero-range pairing force
        f = 1/(1+np.exp(np.clip((e-lam-5)/.5, -60, 60)))
        q = np.sqrt((e-lam)**2+(gap*f)**2+1e-12)
        v2 = .5*(1-(e-lam)/q)
        if (free*v2).sum() > n:
            hi = lam
        else:
            lo = lam
    uv = f*(gap*f)/(2*q)
    occ = free*v2
    if block is not None:
        occ[block] += 1
    return occ, free*uv, lam, q


def solve(Z, N, force="SLy4", pair=(0., 0.), grid=(18., 9, 10), start=None, block=(None, None),
          steps=300, tol=2e-5, levels=8):
    """Return energy (MeV), densities and levels. pair = strengths of the pairing force (n, p)."""
    m = mesh(*grid)
    t0, t1, t2, t3, x0, x1, x2, x3, al, W0, j2on = FORCES[force]
    A = Z+N
    r, w, ri = m.r, m.w, m.ri
    good = r > 0
    vol = 4*np.pi*r**2
    iv = np.where(good, 1/np.maximum(vol, 1e-300), 0)
    a = (t1*(2+x1)+t2*(2+x2))/8
    b = (t2*(2*x2+1)-t1*(2*x1+1))/8
    c = (3*t1*(2+x1)-t2*(2+x2))/32
    d = -(3*t1*(2*x1+1)+t2*(2*x2+1))/32
    e1, e2 = (-(t1*x1+t2*x2)/16, (t1-t2)/16) if j2on else (0., 0.)
    hb = HB*(1-1/A)
    num = (N, Z)
    if start is None:
        R = 1.17*A**(1/3)
        shape = 1/(1+np.exp((r-R)/.55))
        shape /= (vol*w*shape).sum()
        s = dict(rho=np.array([N*shape, Z*shape]), tau=np.zeros((2, len(r))), J=np.zeros((2, len(r))),
                 dr=np.array([n*-shape*(1-1/(1+np.exp((r-R)/.55)))/.55 for n in num]),
                 kap=np.array([shape*20, shape*20]))
        kf = (3*np.pi**2*np.maximum(s["rho"], 1e-12))**(2/3)
        s["tau"] = .6*kf*s["rho"]
    else:
        s = {k: start[k].copy() for k in ("rho", "tau", "J", "dr", "kap")}
    P, G, W = m.P, m.G, w[:, None]
    last, mix, old = None, .5, None
    for it in range(steps):
        rho, tau, J, dr, kap = s["rho"], s["tau"], s["J"], s["dr"], s["kap"]
        T, tt, JJ, dd = rho.sum(0), tau.sum(0), J.sum(0), dr.sum(0)
        rp = rho[1]
        inner = np.cumsum(w*vol*rp)-.5*w*vol*rp
        outer = (w*vol*rp*ri).sum()
        # direct Coulomb by integrating on the elements
        VC = E2*coulomb(m, rp)
        Tp = np.maximum(T, 1e-14)
        occs, uvs, eig, lams, qps, gaps = [], [], [], [], [], []
        new = dict(rho=np.zeros_like(rho), tau=np.zeros_like(rho), J=np.zeros_like(rho),
                   dr=np.zeros_like(rho), kap=np.zeros_like(rho))
        shape = 1-T/.32
        for q in (0, 1):
            B = hb+a*T+b*rho[q]
            U = (t0/2*((2+x0)*T-(2*x0+1)*rho[q])
                 + t3/24*((2+x3)*(2+al)*Tp**(al+1)
                          - (2*x3+1)*(al*Tp**(al-1)*(rho**2).sum(0)+2*Tp**al*rho[q]))
                 + a*tt+b*tau[q])
            if q:
                U = U+VC-E2*(3/np.pi)**(1/3)*np.maximum(rp, 0)**(1/3)
            V = 2*c*dd+2*d*dr[q]+W0/2*(JJ+J[q])
            S = (W0/2*(dd+dr[q])+2*e1*JJ+2*e2*J[q])*ri
            VG = P.T@(W*V[:, None]*G)
            H0 = G.T@(W*B[:, None]*G)+P.T@(W*U[:, None]*P)+VG+VG.T
            C = P.T@(W*(B*ri**2)[:, None]*P)
            O = P.T@(W*S[:, None]*P)
            H = H0+LL[:, None, None]*C+LS[:, None, None]*O
            ev, vec = np.linalg.eigh(H)
            ev, vec = ev[:, :levels], vec[:, :, :levels]
            u = np.einsum("ai,bik->bka", P, vec)
            du = np.einsum("ai,bik->bka", G, vec)
            g = pair[q]*shape
            delta = g/2*kap[q]
            gap = np.abs(np.einsum("a,bka->bk", w*delta, u**2))
            shp = ev.shape
            deg = np.repeat(DEG[:, None], levels, 1)
            bl = None if block[q] is None else block[q][0]*levels+block[q][1]
            occ, uv, lam, qp = bcs(ev.ravel(), deg.ravel(), gap.ravel(), num[q], bl)
            occ, uv = occ.reshape(shp), uv.reshape(shp)
            uu = u**2
            new["rho"][q] = np.einsum("bk,bka->a", occ, uu)*iv
            new["dr"][q] = np.einsum("bk,bka->a", occ, 2*u*du)*iv
            new["tau"][q] = (np.einsum("bk,bka->a", occ, du**2)
                             + np.einsum("bk,bka->a", occ*LL[:, None], uu)*ri**2)*iv
            new["J"][q] = np.einsum("bk,bka->a", occ*LS[:, None], uu)*iv*ri
            new["kap"][q] = np.einsum("bk,bka->a", uv, uu)*iv
            occs.append(occ); eig.append(ev); lams.append(lam); qps.append(qp.reshape(shp))
            gaps.append((uv*gap).sum()/max(uv.sum(), 1e-9)); uvs.append(uv)
        E = energy(m, new, (t0, t3, x0, x3, al, W0, a, b, c, d, e1, e2), hb, pair)
        change = (vol*w*np.abs(new["rho"]-rho)).sum()/A
        if last is not None and abs(E-last) < tol and change < 2e-5:
            break
        last = E
        # linear mixing, with Anderson's correction once it is close
        vec_in = np.concatenate([s[k].ravel() for k in s])
        res = np.concatenate([new[k].ravel() for k in s])-vec_in
        scale = np.concatenate([np.tile(np.sqrt(vol*w), 2) for _ in s])
        hist = (old or [])[-5:]
        hist.append((vec_in, res))
        old = hist
        if len(hist) > 2 and it > 8:
            dR = np.array([(res-h[1]) for h in hist[:-1]]).T
            dX = np.array([(vec_in-h[0]) for h in hist[:-1]]).T
            g_ = np.linalg.lstsq(dR*scale[:, None], res*scale, rcond=1e-6)[0]
            nxt = vec_in-dX@g_+mix*(res-dR@g_)
        else:
            nxt = vec_in+mix*res
        n = len(r)
        s = {k: nxt[2*n*i:2*n*(i+1)].reshape(2, n) for i, k in enumerate(s)}
        s["rho"] = np.maximum(s["rho"], 0)
    return dict(E=E, it=it, ok=it < steps-1, change=change, occ=occs, eig=eig, lam=lams, qp=qps, gap=gaps, mesh=m, **new)


def coulomb(m, rp):
    """Potential of a sphere-symmetric charge, integrated exactly on each element."""
    key = "_C"
    if not hasattr(m, key):
        n = len(m.r)
        order = int(np.argmax(np.isclose(np.diff(m.r), 0)))
        k = order+1
        el = n//k
        x, w_, _ = lobatto(order)
        h = m.r[k-1]-m.r[0]
        # integral of the Lagrange functions from -1 to x_i
        inv = np.linalg.inv(np.polynomial.legendre.legvander(x, order))
        Q = np.array([np.polynomial.legendre.legval(x, np.polynomial.legendre.legint(row, lbnd=-1))
                      for row in np.eye(order+1)]).T@inv
        I = np.zeros((n, n))
        for e in range(el):
            I[e*k:(e+1)*k, e*k:(e+1)*k] = Q*h/2
            for f in range(e):
                I[e*k:(e+1)*k, f*k:(f+1)*k] = m.w[f*k:(f+1)*k]
        setattr(m, key, I)
    I = getattr(m, key)
    f1, f2 = 4*np.pi*m.r**2*rp, 4*np.pi*m.r*rp
    q1, q2 = I@f1, I@f2
    return q1*m.ri+(m.w*f2).sum()-q2


def energy(m, s, p, hb, pair):
    t0, t3, x0, x3, al, W0, a, b, c, d, e1, e2 = p
    rho, tau, J, dr = s["rho"], s["tau"], s["J"], s["dr"]
    T, tt, JJ, dd = rho.sum(0), tau.sum(0), J.sum(0), dr.sum(0)
    sq = (rho**2).sum(0)
    Tp = np.maximum(T, 1e-14)
    h = (hb*tt+t0/4*((2+x0)*T**2-(2*x0+1)*sq)+t3/24*Tp**al*((2+x3)*T**2-(2*x3+1)*sq)
         + a*tt*T+b*(tau*rho).sum(0)+c*dd**2+d*(dr**2).sum(0)
         + W0/2*(JJ*dd+(J*dr).sum(0))+e1*JJ**2+e2*(J**2).sum(0)
         + .5*E2*coulomb(m, rho[1])*rho[1]-.75*E2*(3/np.pi)**(1/3)*np.maximum(rho[1], 0)**(4/3))
    for q in (0, 1):
        h = h+pair[q]/4*(1-T/.32)*s["kap"][q]**2
    return float((m.w*4*np.pi*m.r**2*h).sum())


def pairing_strength(force, neutron_gap=1.32, proton_gap=1.20):
    """Strengths that give the usual gaps of tin-120 (neutrons) and samarium-144 (protons)."""
    out = []
    for Z, N, q, goal in ((50, 70, 0, neutron_gap), (62, 82, 1, proton_gap)):
        lo, hi = -650., -300.
        for _ in range(12):
            v = (lo+hi)/2
            p = (v, 0.) if q == 0 else (0., v)
            if solve(Z, N, force, p)["gap"][q] > goal:
                lo = v
            else:
                hi = v
        out.append(round((lo+hi)/2, 1))
    return tuple(out)


def ground(Z, N, force, pair, tries=3, grid=(18., 9, 10)):
    """Lowest energy, trying the last odd nucleon in several levels."""
    base = solve(Z, N, force, pair, grid)
    odd = (N % 2, Z % 2)
    if not any(odd):
        return dict(E=base["E"], ok=base["ok"], gap=base["gap"], level=(None, None))
    pick = []
    for q in (0, 1):
        if odd[q]:
            order = np.argsort(base["qp"][q].ravel())[:tries]
            pick.append([tuple(int(i) for i in np.unravel_index(k, base["qp"][q].shape)) for k in order])
        else:
            pick.append([None])
    best = None
    for bn in pick[0]:
        for bp in pick[1]:
            s = solve(Z, N, force, pair, grid, start=base, block=(bn, bp))
            if s["ok"] and (best is None or s["E"] < best["E"]):
                name = tuple(None if b is None else [int(BLOCKS[b[0]][0]), int(BLOCKS[b[0]][1])] for b in (bn, bp))
                best = dict(E=s["E"], ok=True, gap=s["gap"], level=name)
    return best or dict(E=float("nan"), ok=False, gap=base["gap"], level=(None, None))
