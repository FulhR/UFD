"""Half-lives: alpha, beta and electron capture, and an estimate for spontaneous fission. log10 of seconds."""
import math

ME, ALPHA = .51099895, 1/137.035999


def alpha(Z, N, Q):
    """Viola-Seaborg with the coefficients of Sobiczewski, Patyk and Cwiok, as in Karpov and others (2012)."""
    if Q <= 0:
        return math.inf
    h = {(0, 0): 0, (1, 0): .772, (0, 1): 1.066, (1, 1): 1.114}[Z % 2, N % 2]
    return (1.66175*Z-8.5166)/math.sqrt(Q)-.20228*Z-33.9069+h


def alpha_energy(Z, N, logt):
    """Alpha energy that gives a half-life."""
    lo, hi = 1., 20.
    for _ in range(80):
        mid = (lo+hi)/2
        lo, hi = (mid, hi) if alpha(Z, N, mid) > logt else (lo, mid)
    return lo


def _gamma2(g, y):
    """log |Gamma(g+iy)|^2 by the product formula shifted to large arguments."""
    import cmath
    z, f = complex(g, y), 1
    while z.real < 12:
        f *= abs(z)**2
        z += 1
    s = (z-.5)*cmath.log(z)-z+.5*math.log(2*math.pi)+1/(12*z)-1/(360*z**3)
    return 2*s.real-math.log(f)


def beta(Z, A, Q, sign):
    """Allowed decay with log ft = 4.7 (Karpov and others). sign -1: electron out. +1: capture and positron. Q between atoms."""
    if Q <= 0:
        return math.inf
    R = 1.2*A**(1/3)/386.159
    f = 0.
    daughter = Z+1 if sign < 0 else Z-1
    w0 = Q/ME+(1 if sign < 0 else -1)
    if w0 > 1:
        az = ALPHA*daughter
        g = math.sqrt(1-az*az)
        n = 60
        for i in range(n):
            w = 1+(i+.5)/n*(w0-1)
            p = math.sqrt(w*w-1)
            y = -sign*az*w/p
            F = 2*(1+g)*(2*p*R)**(2*g-2)*math.exp(math.pi*y+_gamma2(g, y))/math.gamma(2*g+1)**2
            f += F*p*w*(w0-w)**2*(w0-1)/n
    if sign > 0:
        az = ALPHA*Z
        g = math.sqrt(1-az*az)
        bind = 1-g                       # K electron, in electron masses
        dens = (2*az)**(2*g+1)*(1+g)/(2*math.gamma(2*g+1))*R**(2*g-2)
        if Q/ME > bind:
            f += math.pi/2*dens*(Q/ME-bind)**2
        bl = az*az/8                     # L electrons, a fifth of the K density
        if Q/ME > bl:
            f += .2*math.pi/2*dens*(Q/ME-bl)**2
    return 4.7-math.log10(f) if f > 0 else math.inf


def fission(Z, N, shell):
    """Karpov and others (2012), eq. 19. Barrier: liquid drop plus the shell energy of the ground state. Error: many powers of ten."""
    A = Z+N
    I = (N-Z)/A
    k = 1-1.7826*I*I
    x = Z*Z/A/(50.88*k)
    Es = 17.9439*k*A**(2/3)
    b = (.83*(1-x)**3 if x > 2/3 else .38*(.75-x))*Es if x < 1 else 0
    b = max(0, b-shell)
    y = Z*Z/A
    h = {(0, 0): 0, (1, 1): .80822}.get((Z % 2, N % 2), 1.53897)
    return 1146.44-75.3153*y+1.63792*y*y-.0119827*y**3+b*(7.23613-.0947022*y+h), b


def join(*logs):
    """Half-life with several ways to decay."""
    rate = sum(10**-x for x in logs if x < 300)
    return -math.log10(rate) if rate else math.inf
