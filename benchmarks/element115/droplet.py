"""Liquid drop (Lublin-Strasbourg) plus the shell and pairing corrections of a Woods-Saxon potential.

A spherical nucleus. Potential: the "universal" parameters. Drop: Pomorski and Dudek.
"""
import math
from functools import lru_cache
import numpy as np
from .nucleus import HB, E2, mesh, lobatto

SO = 0.011057        # (hbar/2mc)^2, fm^2
MN, MH, MA = 8.0713181, 7.2889711, 2.4249159   # mass excesses of n, H and He-4, MeV


def drop(Z, N, surface=1.0, coulomb=1.0, curvature=1.0):
    """Energy of the drop, MeV (negative when bound)."""
    A = Z+N
    I = (N-Z)/A
    return (-15.4920*(1-1.8601*I**2)*A+16.9707*(1-2.2938*I**2)*A**(2/3)*surface
            + 3.8602*(1+2.3764*I**2)*A**(1/3)*curvature+.6*E2*Z**2/(1.21725*A**(1/3))*coulomb
            - .9181*Z**2/A-10*math.exp(-4.2*abs(I)))


@lru_cache(None)
def levels(Z, N, q, shells=17, grid=(24., 10, 10)):
    """Single-particle levels (energy, degeneracy) in an oscillator basis."""
    m = mesh(*grid)
    A = Z+N
    r = m.r
    V = 49.6*(1+(-1, 1)[q]*.86*(N-Z)/A)
    r0, rs, lam = ((1.347, 1.31, 35.0), (1.275, 1.32, 36.0))[q]
    hb = HB*A/(A-1)
    R, Rs = r0*A**(1/3), rs*A**(1/3)
    U = -V/(1+np.exp((r-R)/.7))
    if q:
        U = U+(Z-1)*E2*np.where(r < R, (3-(r/R)**2)/(2*R), np.where(r > 0, 1/np.maximum(r, 1e-9), 0))
    f = 1/(1+np.exp((r-Rs)/.7))
    S = -lam*SO*V*f*(1-f)/.7*m.ri
    hw = 41/A**(1/3)*1.0
    osc = hw**2/4/hb*r**2
    P, G, w = m.P, m.G, m.w[:, None]
    T = hb*(G.T@(w*G))
    out = []
    for l in range(shells+1):
        C = hb*l*(l+1)*(P.T@(w*(m.ri**2)[:, None]*P))
        n = (shells-l)//2+1
        _, basis = np.linalg.eigh(T+C+P.T@(w*osc[:, None]*P))
        B = basis[:, :n]
        for j2 in ((2*l-1, 2*l+1) if l else (1,)):
            ls = j2*(j2+2)/4-l*(l+1)-.75
            H = B.T@(T+C+P.T@(w*(U+ls*S)[:, None]*P))@B
            out += [(e, j2+1, l, j2) for e in np.linalg.eigvalsh((H+H.T)/2)]
    out.sort()
    return tuple(out)


def smooth_sum(e, g, n, width):
    """Strutinsky's average energy, with a correction polynomial of order 6."""
    from numpy.polynomial.hermite import hermval
    c = np.zeros(7)
    for k in range(4):
        c[2*k] = (-1)**k/(4**k*math.factorial(k))
    x, w = np.polynomial.legendre.leggauss(400)

    def count(lam):
        # integrate the smoothed density up to lam, on a common grid
        lo = e.min()-5*width
        E = lo+(x+1)/2*(lam-lo)
        t = (E[:, None]-e)/width
        d = (np.exp(-t**2)*hermval(t, c)@g)/(width*math.sqrt(math.pi))
        k = w*(lam-lo)/2*d
        return k.sum(), (k*E).sum()
    a, b = e.min(), e.min()+90
    for _ in range(50):
        mid = (a+b)/2
        if count(mid)[0] > n:
            b = mid
        else:
            a = mid
    dens = (count(mid+.05)[0]-count(mid-.05)[0])/.1
    return count(mid)[1], mid, dens


def bcs(e, g, n, G, lo, hi):
    """Constant-force pairing energy among levels lo..hi (pair states), one particle blocked if odd."""
    best = None
    blocks = [None] if n % 2 == 0 else range(max(lo, n//2-3), min(hi, n//2+4))
    for b in blocks:
        idx = [i for i in range(lo, hi) if i != b]
        x = e[idx]
        pairs = n//2-lo
        la, lb = x[0]-10, x[-1]+10

        def gap(lam):
            f = lambda d: (.5/np.sqrt((x-lam)**2+d*d)).sum()*G-1
            if f(1e-3) < 0:
                return 0.
            a_, b_ = 1e-3, 20.
            for _ in range(40):
                c_ = (a_+b_)/2
                a_, b_ = (c_, b_) if f(c_) > 0 else (a_, c_)
            return c_
        for _ in range(40):
            lam = (la+lb)/2
            d = gap(lam)
            v = .5*(1-(x-lam)/np.sqrt((x-lam)**2+d*d+1e-12))
            if v.sum() > pairs:
                lb = lam
            else:
                la = lam
        E = 2*(v*x).sum()-d*d/G-G*(v*v).sum()+(0 if b is None else e[b])
        if best is None or E < best[0]:
            best = (E, d, b)
    return best


def shell(Z, N, q, width=1.2):
    """Shell plus pairing correction (MeV), and the level of the last particle."""
    n = (N, Z)[q]
    lev = levels(Z, N, q)
    e = np.array([x[0] for x in lev])
    g = np.array([x[1] for x in lev], float)
    A = Z+N
    average, lam, dens = smooth_sum(e, g, n, width*41/A**(1/3))
    pairs = np.repeat(e, (g/2).astype(int))
    names = [x[2:] for x in lev for _ in range(int(x[1]//2))]
    filled = 2*pairs[:n//2].sum()+(pairs[n//2] if n % 2 else 0)
    half = 50 if q == 0 else 40
    lo, hi = max(0, n//2-half), n//2+half
    # the force that gives the average gap for evenly spaced levels
    gap0 = 12/math.sqrt(A)
    gs = dens/2                       # pair levels per MeV
    G = 1/(gs*math.asinh(half/gs/gap0))
    E, d, b = bcs(pairs, None, n, G, lo, hi)
    below = 2*pairs[lo:n//2].sum()+(pairs[n//2] if n % 2 else 0)
    pairing = E-(below-G*(n//2-lo))
    smooth = -gs*gap0**2/2            # the same for evenly spaced levels
    return filled-average+pairing-smooth, d, names[b if b is not None else n//2-1]


def energy(Z, N):
    a, b = shell(Z, N, 0), shell(Z, N, 1)
    return dict(E=drop(Z, N)+a[0]+b[0], shell=(a[0], b[0]), gap=(a[1], b[1]), level=(a[2], b[2]), ok=True)
