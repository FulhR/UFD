"""Slow positrons in the channel between two metal foils cut in strips.

The channel has a gap w (along x) and a height H (along y, the way out). Both walls carry flat strips of pitch p that cover a fraction b of it, and the
potential falls from strip to strip, V in all. One wall is displaced by stagger x p. The field is the exact solution of Laplace's equation between two planes,
tabulated and interpolated. A positron leaves the metal along the normal with the emission energy plus thermal motion, and each time it touches a wall it is
reflected with probability R or lost. Lengths in micrometres, H in millimetres, volts, tesla, kelvin.
"""
import numpy as np
import numba as nb

QM = 1.75882e11                      # charge over mass of the positron, C/kg
NX = 17                              # field nodes across the gap


def staircase(y, p, b, H, V, dy):
    """Potential of a wall: flat on the strips, linear in the slits, with mean slope -V/H. It is the mean over each cell of the grid: with the value at its
    centre, the edges of the strips move by up to half a cell and a search finds pitches that profit from it."""
    e = (1 - b) / 2

    def integral(u):
        j = np.floor(u)
        f = u - j
        o = np.zeros_like(f) - e / 4
        low, high = f < e, f > 1 - e
        o[low] = -(e * f[low] - f[low]**2 / 2) / (2 * e)
        o[high] += (f[high] - (1 - e))**2 / (4 * e)
        return j * u - j * (j + 1) / 2 + u / 2 + o

    return V * (1 - (integral((y + dy / 2) / p) - integral((y - dy / 2) / p)) * p * p / (dy * H))


def fields(left, right, w, dy):
    """Ex and Ey on a grid, from the potentials of both walls. The slope is removed first, and the rest is continued by reflection at both ends."""
    n = len(left)
    ends = max(4, n // 200)
    mean = (left + right) / 2
    s0, s1 = mean[:ends].mean(), mean[-ends:].mean()
    slope = s0 + (s1 - s0) * np.linspace(0, 1, n)
    k = 2 * np.pi * np.fft.rfftfreq(2 * n, dy)
    A, C = (np.fft.rfft(np.concatenate([q - slope, (q - slope)[::-1]])) for q in (left, right))
    Ex, Ey = np.empty((n, NX), np.float32), np.empty((n, NX), np.float32)
    den = 1 - np.exp(-2 * np.maximum(k * w, 1e-9))
    for i, x in enumerate(np.linspace(0, w, NX)):
        near, far, far2, near2 = np.exp(-k * x), np.exp(-k * (2 * w - x)), np.exp(-k * (w - x)), np.exp(-k * (w + x))
        sl, sr, cl, cr = (near - far) / den, (far2 - near2) / den, (near + far) / den, (far2 + near2) / den
        sl[0], sr[0] = 1 - x / w, x / w
        ex = k * (A * cl - C * cr)
        ex[0] = (A[0] - C[0]) / w
        Ex[:, i] = np.fft.irfft(ex, 2 * n)[:n]
        Ey[:, i] = -np.fft.irfft(1j * k * (A * sl + C * sr), 2 * n)[:n] - (s1 - s0) / (n * dy)
    return Ex, Ey


@nb.njit(cache=True, fastmath=True)
def fly(n, Ex, Ey, w, H, dy, p, b, shift, B, across, R, T, energy, seed, step):
    """Escape probability in 20 slices of the height where the positron is born. Half of them start on each wall."""
    np.random.seed(seed)
    ny, nx = Ex.shape
    dx, strips, wc = w / (nx - 1), max(1, int(H / p + 1e-6)), QM * np.sqrt(B * B + across * across)
    good, born, vt = np.zeros(20), np.zeros(20), np.sqrt(1.380649e-23 * T / 9.1094e-31)
    for i in range(n):
        side = i % 2
        y = (np.random.randint(strips) + (1 - b) / 2 + b * np.random.random()) * p + side * shift
        if y >= H:
            y -= H
        q = min(19, int(20 * y / H))
        born[q] += 1
        vn = np.sqrt(2 * QM * energy + 2 * vt**2 * (-np.log(1 - np.random.random())))
        x, vx, vy, vz, t = (1e-10 if side == 0 else w - 1e-10), (vn if side == 0 else -vn), vt * np.random.normal(), vt * np.random.normal(), 0.0
        while t < 2e-7:
            fy = y / dy - .5
            j = min(max(int(fy), 0), ny - 2)
            fy = min(max(fy - j, 0.0), 1.0)
            fx = x / dx
            k = min(max(int(fx), 0), nx - 2)
            fx -= k
            ex = (Ex[j, k] * (1 - fx) + Ex[j, k + 1] * fx) * (1 - fy) + (Ex[j + 1, k] * (1 - fx) + Ex[j + 1, k + 1] * fx) * fy
            ey = (Ey[j, k] * (1 - fx) + Ey[j, k + 1] * fx) * (1 - fy) + (Ey[j + 1, k] * (1 - fx) + Ey[j + 1, k + 1] * fx) * fy
            dt = step * w / (np.sqrt(vx * vx + vy * vy + vz * vz) + 1e4)
            if wc > 0:
                dt = min(dt, .06 / wc)
            c = QM * dt / 2
            vx += c * ex
            vy += c * ey
            if wc > 0:                                          # Boris rotation, field B along y and a stray part along z
                ty, tz = c * B, c * across
                g = 2 / (1 + ty * ty + tz * tz)
                px, py, pz = vx + vy * tz - vz * ty, vy - vx * tz, vz + vx * ty
                vx += g * (py * tz - pz * ty)
                vy += g * (-px * tz)
                vz += g * (px * ty)
            vx += c * ex
            vy += c * ey
            x += vx * dt
            y += vy * dt
            t += dt
            if y > H:
                good[q] += 1
                break
            if y < 0:
                break
            if x < 0 or x > w:
                if np.random.random() > R:
                    break
                x = -x if x < 0 else 2 * w - x
                vx = -vx
    return good / np.maximum(born, 1)


def escape(gap, pitch, height, stagger=0., cover=.94, B=0., V=1000., R=.56, T=1000., energies=(2.7, 3., 3.3), offset=0., patches=0., across=0., n=5000, seed=1,
           grid=None, step=.02):
    """Escape by slice of height, averaged over the emission energies.

    offset: volts between neighbouring foils that should be equal. patches: rms volts of every strip. across: stray field along the strips' normal plane, T.
    """
    w, p, H = gap * 1e-6, pitch * 1e-6, height * 1e-3
    dy = grid * 1e-6 if grid else max(.4e-6, min(1.25e-6, p / 32))
    ny = int(round(H / dy))
    dy = H / ny
    y = (np.arange(ny) + .5) * dy
    left, right = staircase(y, p, cover, H, V, dy), staircase(y - stagger * p, p, cover, H, V, dy) - V * stagger * p / H + offset
    if patches:
        r = np.random.default_rng(seed)
        a, c = r.normal(0, patches, (2, int(H / p) + 3))
        left, right = left + a[np.floor(y / p).astype(int)], right + c[np.floor(y / p - stagger).astype(int) + 1]
    Ex, Ey = fields(left, right, w, dy)
    return np.mean([fly(n, Ex, Ey, w, H, dy, p, cover, stagger * p, B, across, R, T, e, seed + 1000 * i, step) for i, e in enumerate(energies)], 0)
