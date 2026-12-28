"""A second program for the escape: SciPy's DOP853 with events at the walls and the field summed mode by mode. It shares no code with channel.py.

The channel is taken as infinitely periodic, so the ends are not modelled. python -m benchmarks.slowpositrons.independent [batches of 150 positrons]
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.integrate import solve_ivp

QM = 1.75882e11


def modes(p, b, V, H, count=14):
    s = (np.arange(40000) + .5) / 40000
    e = (1 - b) / 2
    o = np.where(s > 1 - e, (s - 1 + e) / (2 * e), np.where(s < e, -(e - s) / (2 * e), 0.))
    g = -(V * p / H) * (.5 + o - s)                           # potential of a wall minus its mean slope
    return np.array([2 * np.mean(g * np.exp(-2j * np.pi * m * s)) for m in range(1, count + 1)])


def escape(gap, pitch, height, stagger=0., cover=.94, B=0., V=1000., R=.56, T=1000., energy=3., n=150, seed=1):
    r = np.random.default_rng(seed)
    w, p, H = gap * 1e-6, pitch * 1e-6, height * 1e-3
    c = modes(p, cover, V, H)
    k = 2 * np.pi * np.arange(1, len(c) + 1) / p
    other, q, mirror = c * np.exp(-1j * k * stagger * p), 1 - np.exp(-2 * k * w), np.exp(-k * w)

    def motion(t, u):
        x, y, vx, vy, vz = u
        x = min(max(x, -1e-7), w + 1e-7)
        a, z, phase = np.exp(-k * x), np.exp(-k * (w - x)), np.exp(1j * k * y)
        ex = np.real(np.sum(phase * k * (c * (a + mirror * z) - other * (z + mirror * a)) / q))
        ey = V / H - np.real(np.sum(1j * k * phase * (c * (a - mirror * z) + other * (z - mirror * a)) / q))
        return [vx, vy, QM * (ex - vz * B), QM * ey, QM * vx * B]

    walls = [lambda t, u: u[0], lambda t, u: u[0] - w, lambda t, u: u[1] - H]
    for event, sign in zip(walls, (-1, 1, 1)):
        event.terminal, event.direction = True, sign
    vt, out = np.sqrt(1.380649e-23 * T / 9.1094e-31), 0
    for i in range(n):
        side = i % 2
        y = (r.integers(int(H / p)) + (1 - cover) / 2 + cover * r.random() + side * stagger) * p
        vn = np.sqrt(2 * QM * energy - 2 * vt * vt * np.log(1 - r.random()))
        u = np.array([1e-10 if side == 0 else w - 1e-10, y - H if y > H else y, vn if side == 0 else -vn, vt * r.normal(), vt * r.normal()])
        while True:
            s = solve_ivp(motion, (0, 1e-7), u, method="DOP853", rtol=1e-7, atol=[1e-10, 1e-9, 1, 1, 1], events=walls)
            u = s.y[:, -1].copy()
            if len(s.t_events[2]):
                out += 1
                break
            if r.random() > R or s.status != 1:
                break
            u[2], u[0] = -u[2], 1e-10 if len(s.t_events[0]) else w - 1e-10
    return out / n


def job(a):
    return escape(**a[0], seed=a[1])


if __name__ == "__main__":
    from .channel import escape as main
    from .design import HERE, MAGNETIC, RIVAL, STAIRCASE
    m, out = int(sys.argv[1]) if len(sys.argv) > 1 else 24, {}
    with ProcessPoolExecutor() as pool:
        for name, d in {"staircase, 21 um": STAIRCASE, "magnetic, 42 um": MAGNETIC, "best rival": RIVAL}.items():
            d = {k: v for k, v in d.items() if k != "fill"}
            v = np.array(list(pool.map(job, [(d, 500 + s) for s in range(m)])))
            out[name] = dict(second_program=round(float(v.mean()), 4), error=round(float(v.std(ddof=1) / m**.5), 4), main=round(float(main(**d, energies=(3.,), n=60000, grid=1., step=.01).mean()), 4))
            print(name, out[name], flush=True)
    (HERE / "independent.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
