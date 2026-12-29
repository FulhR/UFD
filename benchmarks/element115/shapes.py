"""Deformed nuclei: axial Woods-Saxon levels, shell and pairing corrections, and the energy of a deformed drop."""
import math
from functools import lru_cache
import numpy as np
from scipy.special import erf as ERF
from .nucleus import HB, E2
from .droplet import SO, drop

SHELLS = 15
SQ = math.sqrt(math.pi)
GL = np.polynomial.legendre.leggauss(60)
X, WX = np.polynomial.legendre.leggauss(32)
X, WX = X[16:], 2*WX[16:]                                # the shapes are symmetric up and down
XR, WR = np.polynomial.legendre.leggauss(40)


def legendre(l, x):
    return np.polynomial.legendre.legval(x, [0]*l+[1])


def radius(shape, x):
    """R(theta)/R0 with the volume kept. shape = (beta2, beta4)."""
    f = 1+sum(b*math.sqrt((2*l+1)/4/math.pi)*legendre(l, x) for l, b in zip((2, 4), shape))
    g, wg = np.polynomial.legendre.leggauss(64)
    h = 1+sum(b*math.sqrt((2*l+1)/4/math.pi)*legendre(l, g) for l, b in zip((2, 4), shape))
    return f*(2/(wg*h**3).sum())**(1/3)


def slope(shape, x, d=1e-5):
    return (radius(shape, x+d)-radius(shape, x-d))/(2*d)


def potential_of_charge(shape, R0, r, x, top=12):
    """Potential of a uniform charge 1 of the given shape at points r[:,None], x[None,:]; times e^2 it is in MeV."""
    g, wg = np.polynomial.legendre.leggauss(64)
    R = R0*radius(shape, g)
    rho = 3/(4*math.pi*R0**3)
    out = 0
    for l in range(0, top+1, 2):
        rr = r[:, None]
        inside = np.minimum(rr, R)
        a = inside**(l+3)/(l+3)/rr**(l+1)
        far = np.maximum(R, rr)
        b = rr**l*(np.log(far/rr) if l == 2 else (far**(2-l)-rr**(2-l))/(2-l))
        out = out+np.outer(2*math.pi*rho*((a+b)*wg*legendre(l, g)).sum(1), legendre(l, x))
    return out


@lru_cache(None)
def factors(shape):
    """Surface, Coulomb and curvature of the shape, relative to the sphere."""
    g, wg = np.polynomial.legendre.leggauss(64)
    R, D = radius(shape, g), slope(shape, g)
    s2 = 1-g*g
    t = -np.sqrt(s2)*D                                     # dR/dtheta
    surf = (wg*R*np.sqrt(R*R+t*t)).sum()/2
    d = 1e-4
    D2 = (radius(shape, g+d)-2*R+radius(shape, g-d))/d**2
    tt = s2*D2-g*D                                         # d2R/dtheta2
    root = np.sqrt(R*R+t*t)
    k1 = (R*R+2*t*t-R*tt)/root**3
    k2 = (R-t*g/np.sqrt(s2))/(R*root)
    curv = (wg*R*root*(k1+k2)/2).sum()/2
    u, wu = np.polynomial.legendre.leggauss(24)
    e, rho = 0., 3/(4*math.pi)
    P = {l: legendre(l, g) for l in range(0, 13, 2)}
    for i in range(24):                                    # .5 * charge * potential
        q = (u[i]+1)/2
        rr = (q*R)[:, None]
        v = 0
        for l in P:
            low, far = np.minimum(rr, R), np.maximum(R, rr)
            out = rr**l*(np.log(far/rr) if l == 2 else (far**(2-l)-rr**(2-l))/(2-l))
            v = v+2*math.pi*rho*((low**(l+3)/(l+3)/rr**(l+1)+out)*wg*P[l]).sum(1)*P[l]
        e += wu[i]/2*q*q*(wg*R**3*v).sum()
    return surf, e*.5*2*math.pi*3/(4*math.pi)/.6, curv


@lru_cache(None)
def basis(b, shells=SHELLS):
    """Oscillator functions on the grid: values and gradients, for every l and m >= 0. b is the length (fm)."""
    top = b*(math.sqrt(2*shells+3)+3)
    r, wr = (XR+1)/2*top, WR*top/2
    rad = {}
    for l in range(shells+1):
        for n in range((shells-l)//2+1):
            q = (r/b)**2
            L0, L1 = np.ones_like(q), 1+l+.5-q
            lag = [L0, L1]
            for k in range(1, n):
                lag.append(((2*k+1+l+.5-q)*lag[k]-(k+l+.5)*lag[k-1])/(k+1))
            f = (r/b)**l*np.exp(-q/2)*lag[n]
            norm = 1/math.sqrt((wr*r*r*f*f).sum())
            dL = 0 if n == 0 else -_lag(n-1, l+1.5, q)
            df = np.exp(-q/2)*(r/b)**l*((l/r-r/b**2)*lag[n]+dL*2*r/b**2)
            rad[n, l] = (f*norm, df*norm)
    ang = {}
    sin = np.sqrt(1-X*X)
    for m in range(shells+1):
        pmm = math.sqrt(.5*math.prod((2*k+1)/(2*k) for k in range(1, m+1)))*sin**m*(-1)**m
        seq = {m: pmm}
        if m+1 <= shells:
            seq[m+1] = math.sqrt(2*m+3)*X*pmm
        for l in range(m+2, shells+1):
            c = math.sqrt((4*l*l-1)/(l*l-m*m))
            seq[l] = c*(X*seq[l-1]-math.sqrt(((l-1)**2-m*m)/(4*(l-1)**2-1))*seq[l-2])
        for l in range(m, shells+1):
            low = seq.get(l-1, 0) if l > m else 0
            dth = (l*X*seq[l]-(math.sqrt((l*l-m*m)*(2*l+1)/(2*l-1)) if l > m else 0)*low)/sin
            ang[l, m] = (seq[l], dth)
    return r, wr, rad, ang, sin


def _lag(n, a, q):
    L = [np.ones_like(q), 1+a-q]
    for k in range(1, n):
        L.append(((2*k+1+a-q)*L[k]-(k+a)*L[k-1])/(k+1))
    return L[n]


@lru_cache(None)
def pieces(b, shells=SHELLS):
    """For each Omega and parity: the two spin parts of the basis, flattened on the grid with their weights."""
    r, wr, rad, ang, sin = basis(b, shells)
    w = np.sqrt((wr*r*r)[:, None]*WX[None, :]).ravel()
    out = []

    def table(m, par):
        f, fr, ft, key = [], [], [], []
        for l in range(m, shells+1):
            if l % 2 != par:
                continue
            for n in range((shells-l)//2+1):
                R, dR = rad[n, l]
                T, dT = ang[l, m]
                f.append(np.outer(R, T).ravel()*w)
                fr.append(np.outer(dR, T).ravel()*w)
                ft.append(np.outer(R/r, dT).ravel()*w)
                key.append((n, l))
        s = (0, len(w))
        return tuple(np.array(v).reshape(-1, len(w)) if v else np.zeros(s) for v in (f, fr, ft))+(key,)
    for k in range(shells+1):                              # Omega = k + 1/2
        for par in (0, 1):
            up = table(k, par)
            down = table(k+1, par) if k+1 <= shells else (np.zeros((0, len(w))),)*3+([],)
            if len(up[3])+len(down[3]):
                out.append((k, par, up, down))
    return r, out


def kinetic(key, key2, b, hb):
    """T in the oscillator basis (same l, n differs by 0 or 1)."""
    T = np.zeros((len(key), len(key2)))
    for i, (n, l) in enumerate(key):
        for j, (p, k) in enumerate(key2):
            if l == k:
                if n == p:
                    T[i, j] = hb/b**2*(2*n+l+1.5)
                elif abs(n-p) == 1:
                    q = max(n, p)
                    T[i, j] = hb/b**2*math.sqrt(q*(q+l+.5))
    return T


def levels(Z, N, q, shape):
    """Energies of the pair states with Omega and parity, sorted."""
    A = Z+N
    V = 49.6*(1+(-1, 1)[q]*.86*(N-Z)/A)
    r0, rs, lam = ((1.347, 1.31, 35.0), (1.275, 1.32, 36.0))[q]
    hb = HB*A/(A-1)
    b = round(math.sqrt(2*hb/(41/A**(1/3))), 2)
    r, parts = pieces(b)
    rad, der = radius(shape, X), slope(shape, X)
    sin = np.sqrt(1-X*X)

    def well(R0):
        R = R0*rad
        # distance to the surface, along its normal
        n = np.sqrt(1+(sin*der/rad)**2)
        t = (r[:, None]-R)/(.7*n)
        f = 1/(1+np.exp(np.clip(t, -60, 60)))
        return f, n
    f, _ = well(r0*A**(1/3))
    U = -V*f
    if q:
        U = U+(Z-1)*E2*potential_of_charge(shape, r0*A**(1/3), r, X)
    R0 = rs*A**(1/3)
    g, n = well(R0)
    # gradient of -V g, with the normal factor taken as constant along theta
    slope_r = V*g*(1-g)/(.7*n)
    slope_t = slope_r*(R0*sin*der)[None, :]/r[:, None]     # (1/r) d/dtheta = -(1/r) dR/dtheta * d/dr
    Sr, St = slope_r, slope_t
    rho = np.outer(r, sin)
    Srho = Sr*sin+St*X
    Sz = Sr*X-St*sin
    k = -lam*SO
    U, Srho, Sz, rho = U.ravel(), Srho.ravel(), Sz.ravel(), rho.ravel()
    ct, st = np.tile(X, len(r)), np.tile(sin, len(r))
    E, name = [], []
    for om, par, up, dn in parts:
        a, c = len(up[3]), len(dn[3])
        H = np.zeros((a+c, a+c))
        H[:a, :a] = kinetic(up[3], up[3], b, hb)+(up[0]*(U+k*Srho*om/rho))@up[0].T
        if c:
            H[a:, a:] = kinetic(dn[3], dn[3], b, hb)+(dn[0]*(U-k*Srho*(om+1)/rho))@dn[0].T
            dz = up[1]*ct-up[2]*st
            dr = up[1]*st+up[2]*ct
            H[a:, :a] = -k*(dn[0]@(Srho*dz-Sz*(dr-om*up[0]/rho)).T)
            H[:a, a:] = H[a:, :a].T
        e = np.linalg.eigvalsh(H)
        E.append(e)
        name += [(2*om+1, par)]*len(e)
    E = np.concatenate(E)
    o = np.argsort(E)
    return E[o], [name[i] for i in o]


def average_energy(e, n, width):
    """Strutinsky's average energy of pair levels, with a polynomial of order 6, in closed form."""
    def parts(lam):
        x = np.clip((lam-e)/width, -9, 9)
        g = np.exp(-x*x)/SQ
        H1, H2 = 2*x, 4*x*x-2
        H3 = 2*x*H2-4*H1
        H4 = 2*x*H3-6*H2
        H5 = 2*x*H4-8*H3
        H6 = 2*x*H5-10*H4
        occ = .5*(1+ERF(x))-g*(-H1/4+H3/32-H5/384)
        dens = g*(1-H2/4+H4/32-H6/384)
        return occ, dens
    lo, hi = e[0], e[0]+90
    for _ in range(45):
        lam = (lo+hi)/2
        if 2*parts(lam)[0].sum() > n:
            hi = lam
        else:
            lo = lam
    # the energy is the integral of the number: E = lam n - int N dlam
    t, w = GL
    a = e[0]-6*width
    L = a+(t+1)/2*(lam-a)
    N_ = np.array([2*parts(v)[0].sum() for v in L])
    return lam*n-(w*N_).sum()*(lam-a)/2, 2*parts(lam)[1].sum()/width


def bcs(x, pairs, G):
    """Energy of `pairs` pairs with a constant force; Newton on the gap and the chemical potential."""
    lam, d = (x[pairs-1]+x[pairs])/2, 1.
    lo_l, hi_l = x[0]-10, x[-1]+10
    la, lb = lo_l, hi_l
    for _ in range(34):
        lam = (la+lb)/2
        if (.5/np.sqrt((x-lam)**2+1e-6)).sum()*G < 1:
            d = 0.
        else:
            d = d if d > 1e-3 else .7
            for _ in range(12):
                q = np.sqrt((x-lam)**2+d*d)
                f, df = G/2*(1/q).sum()-1, -G/2*(d/q**3).sum()
                d = min(max(d-f/df, d/5), d*5)
        v = .5*(1-(x-lam)/np.sqrt((x-lam)**2+d*d+1e-12))
        if v.sum() > pairs:
            lb = lam
        else:
            la = lam
    return 2*(v*x).sum()-d*d/G-G*(v*v).sum()


def correction(e, n, A, q, width=1.2):
    """Shell plus pairing correction from pair levels."""
    e = e[e < e[0]+100]
    average, dens = average_energy(e, n, width*41/A**(1/3))
    half = 50 if q == 0 else 40
    lo, hi = max(0, n//2-half), min(len(e), n//2+half)
    odd = n % 2
    filled = 2*e[:n//2].sum()+(e[n//2] if odd else 0)
    gap0, gs = 12/math.sqrt(A), dens/2
    G = 1/(gs*math.asinh(half/gs/gap0))
    x, pairs = e[lo:hi], n//2-lo
    if odd:
        E = min(bcs(np.delete(x, k), pairs, G)+x[k] for k in range(pairs-1, pairs+3))
    else:
        E = bcs(x, pairs, G)
    below = 2*x[:pairs].sum()+(x[pairs] if odd else 0)
    return filled-average+E-(below-G*pairs)+gs*gap0**2/2


def energy(Z, N, shape):
    s, c, k = factors(shape)
    d = drop(Z, N, s, c, k)
    sh = sum(correction(levels(Z, N, q, shape)[0], (N, Z)[q], Z+N, q) for q in (0, 1))
    return d+sh, sh
