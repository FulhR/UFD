"""Reheated search against standard methods on shape problems from seven fields. See MAXMIN_PROTOCOL.md.

python -m benchmarks.maxmin run --out FILE [--seconds 3] [--seeds 1 2 3] [--round 2]     needs NumPy, SciPy, casadi, clarabel, cma
python -m benchmarks.maxmin report FILE                                                      standard library only
python -m benchmarks.maxmin check FILE                                                       scores measured again, needs NumPy
"""
import os

for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_name, "1")  # one core per run, for every method
import argparse  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import random  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import warnings  # noqa: E402
from multiprocessing import Pool  # noqa: E402
from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "universal-form-discovery" / "tools"))
try:
    import numpy as np
except ImportError:
    np = None
import ufd_freeform as freeform  # noqa: E402
import ufd_maxmin as maxmin  # noqa: E402

INSTANCES = {1: range(1, 7), 2: range(101, 109)}
OURS = "reheated"
RIVALS = ("lbfgs-soft/multi", "lbfgs-soft/hop", "ipopt/hop", "ipopt-hot/hop", "slsqp-set/hop", "slsqp/multi", "sca/hop", "cmaes",
          "earlier")
SECOND = ("lbfgs-sharp/multi", "lbfgs-soft/multi", "ipopt/hop", "ipopt-hot/hop", "slsqp/multi", "slsqp-set/hop")
SOFT = (1, 2, 4, 8, 16, 40, 100, 400, 2000, 8000)
TIE = {1: 1e-4, 2: 1e-3}  # relative difference that counts as equal in each round


# ---------------------------------------------------------------- 1. problems: strong points, limit points, unknown sources

def _real(h):
    """Complex responses (points, sources) as two real components and twice as many real unknowns."""
    return np.stack([np.concatenate([h.real, -h.imag], 1), np.concatenate([h.imag, h.real], 1)], 1)


def _ball(rng, count, radius, centre=(0, 0, 0)):
    d = rng.normal(size=(count, 3))
    d *= (radius * rng.random(count) ** (1 / 3) / np.linalg.norm(d, axis=1))[:, None]
    return d + np.array(centre)


def _sphere(rng, count, radius):
    d = rng.normal(size=(count, 3))
    return radius * d / np.linalg.norm(d, axis=1)[:, None]


def _far(points, sources):
    d = points[:, None] - sources
    return d, np.linalg.norm(d, axis=2)


def ultrasound(rng):
    """Heating a tumour with a cap of transducers: pressure in the target against pressure in healthy tissue."""
    n, wave = int(rng.integers(8, 21)), 2 * math.pi / 1.5  # millimetres, 1 MHz in water
    t, f = np.arccos(rng.uniform(0.6, 1, n)), rng.uniform(0, 2 * math.pi, n)
    source = 80 * np.stack([np.sin(t) * np.cos(f), np.sin(t) * np.sin(f), -np.cos(t)], 1)
    target = _ball(rng, int(rng.integers(40, 121)), rng.uniform(1.5, 4))
    shell = _sphere(rng, int(rng.integers(150, 301)), rng.uniform(8, 20))
    h = [np.exp((1j * wave - 0.005) * r) / r for _, r in (_far(target, source), _far(shell, source))]
    return _real(h[0]), _real(h[1])


def resonance(rng):
    """Transmit coils of a magnetic resonance scanner: field in a slice against electric field near the skin."""
    from scipy.special import hankel1
    n, k = int(rng.integers(8, 17)), complex(rng.uniform(25, 45), rng.uniform(3, 8))  # 1/m, tissue at 7 T
    angle = 2 * math.pi * (np.arange(n) + rng.uniform(-0.2, 0.2, n)) / n
    source = 0.14 * np.stack([np.cos(angle), np.sin(angle)], 1)

    def points(count, low, high):
        r, a = np.sqrt(rng.uniform(low ** 2, high ** 2, count)), rng.uniform(0, 2 * math.pi, count)
        return np.stack([r * np.cos(a), 0.8 * r * np.sin(a)], 1)

    def distance(p):
        d = p[:, None] - source
        return d, np.linalg.norm(d, axis=2)
    d, r = distance(points(int(rng.integers(80, 201)), 0, 0.09))
    slope = hankel1(1, k * r) / r
    turning = slope * (d[..., 1] - 1j * d[..., 0])  # the rotating part of the magnetic field
    skin = hankel1(0, k * distance(points(int(rng.integers(100, 251)), 0.09, 0.1))[1])
    return _real(turning), _real(skin)


def electrodes(rng):
    """Electric stimulation: field in a deep region against field at the scalp, in a uniform conductor."""
    n = int(rng.integers(12, 33))
    source = _sphere(rng, n + 1, 1.0)
    source[:, 2] = np.abs(source[:, 2])

    def field(p):
        d, r = _far(p, source)
        e = np.moveaxis(d / r[..., None] ** 3, 1, 2)
        return e[..., :-1] - e[..., -1:]  # what enters by one electrode leaves by the last one
    middle = _ball(rng, 1, 0.3)[0]
    skin = _sphere(rng, int(rng.integers(150, 301)), 0.88)
    return field(_ball(rng, int(rng.integers(40, 121)), rng.uniform(0.1, 0.35), middle)), field(skin)


def antenna(rng):
    """A flat antenna that covers a region of the sky: gain inside against the power of each element and stray gain."""
    n = int(rng.integers(8, 25))
    place = rng.uniform(-1, 1, (n, 2)) * math.sqrt(n) * 0.3  # wavelengths
    u = rng.uniform(-1, 1, (4000, 2))
    u = u[(u ** 2).sum(1) < 1]
    shape = rng.uniform(0.15, 0.5, 2)
    inside = (((u - rng.uniform(-0.3, 0.3, 2)) / shape) ** 2).sum(1)
    beam, stray = u[inside < 1][:int(rng.integers(50, 151))], u[inside > 2.5][:int(rng.integers(60, 151))]
    h = [np.exp(2j * math.pi * p @ place.T) for p in (beam, stray)]
    return _real(h[0]), np.concatenate([_real(np.eye(n) + 0j), _real(h[1] * rng.uniform(0.3, 1))])


def levitation(rng):
    """Upright electromagnets under a table: field along a path against field at their surface."""
    n = int(rng.integers(12, 31))
    source = np.concatenate([rng.uniform(-1, 1, (n, 2)), np.zeros((n, 1))], 1)

    def field(p):
        d, r = _far(p, source)
        e = 3 * d * d[..., 2:] / r[..., None] ** 5
        e[..., 2] -= 1 / r ** 3
        return np.moveaxis(e, 1, 2)
    t = np.linspace(0, 1, int(rng.integers(40, 121)))
    a, b, phase = *rng.uniform(0.3, 0.9, 2), rng.uniform(0, 6)
    path = np.stack([a * np.cos(2 * math.pi * t), b * np.sin(4 * math.pi * t + phase), rng.uniform(0.3, 0.6) + 0 * t], 1)
    grid = rng.uniform(-1.1, 1.1, (int(rng.integers(150, 301)), 2))
    top = np.concatenate([grid, np.full((len(grid), 1), 0.2)], 1)
    return field(path), field(top)


def sound(rng):
    """Loudspeakers in a room with walls: level over the audience against level outside it, at one note."""
    n, wave = int(rng.integers(8, 21)), 2 * math.pi * rng.uniform(150, 500) / 343
    room = rng.uniform((5, 4, 2.5), (9, 7, 3.5))
    source = rng.uniform(0.2, 0.8, (n, 3)) * room
    source[np.arange(n), rng.integers(0, 2, n)] = 0.1

    def level(p):
        total = 0
        for axis in (None, 0, 1, 2):
            for wall in ((0,) if axis is None else (0, 1)):
                image = source.copy()
                if axis is not None:
                    image[:, axis] = 2 * wall * room[axis] - image[:, axis]
                r = np.maximum(_far(p, image)[1], 0.1)
                total = total + (1 if axis is None else 0.7) * np.exp(1j * wave * r) / r
        return total
    middle = room / 2
    seats = middle + rng.uniform(-1, 1, (int(rng.integers(40, 121)), 3)) * (1.0, 0.8, 0.1)
    rest = rng.uniform(0.05, 0.95, (600, 3)) * room
    rest = rest[(np.abs(rest - middle) > (1.4, 1.2, 0)).any(1) & (_far(rest, source)[1].min(1) > 0.3)][:int(rng.integers(100, 251))]
    return _real(level(seats)), _real(level(rest))


def plate(rng):
    """Shaking a plate: movement at chosen places, up or down, against the force of each actuator and the movement elsewhere."""
    n, ratio = int(rng.integers(10, 31)), rng.uniform(0.6, 1)
    source, places = rng.uniform(0.05, 0.95, (n, 2)), rng.uniform(0.1, 0.9, (int(rng.integers(30, 101)), 2))
    m = np.array([(i, j) for i in range(1, 11) for j in range(1, 11)])
    stiff = (m[:, 0] ** 2 + (m[:, 1] / ratio) ** 2) ** 2
    drive = np.quantile(stiff, rng.uniform(0.1, 0.4))
    gain = 1 / (stiff - drive + 0.02 * drive * np.sign(stiff - drive + 1e-9))

    def shape(p):
        return np.sin(math.pi * p[:, :1] * m[:, 0]) * np.sin(math.pi * p[:, 1:] * m[:, 1])
    quiet = rng.uniform(0.02, 0.98, (int(rng.integers(20, 61)), 2))
    moves = [(shape(p) * gain) @ shape(source).T for p in (places, quiet)]
    unit = np.abs(moves[0]).max()
    return moves[0][:, None] / unit, np.concatenate([np.eye(n), moves[1] / unit * rng.uniform(0.3, 1)])[:, None]


def heaters(rng):
    """Heaters and coolers on a sheet: flow of heat over a region against flow at the rim, to drive a current of particles."""
    n = int(rng.integers(10, 31))
    angle = 2 * math.pi * (np.arange(n + 1) + rng.uniform(-0.3, 0.3, n + 1)) / (n + 1)
    source = np.stack([np.cos(angle), np.sin(angle)], 1) * rng.uniform(1.0, 1.4, (n + 1, 1))

    def flow(p):
        d = p[:, None] - source
        e = np.moveaxis(d / (d ** 2).sum(2)[..., None], 1, 2)
        return e[..., :-1] - e[..., -1:]  # what enters by the others leaves by the last one
    r, a = np.sqrt(rng.uniform(rng.uniform(0, 0.4), 0.7, int(rng.integers(40, 121)))), rng.uniform(0, rng.uniform(3, 2 * math.pi), 121)
    rim = 2 * math.pi * rng.random(int(rng.integers(100, 251)))
    return flow(np.stack([r * np.cos(a[:len(r)]), r * np.sin(a[:len(r)])], 1)), flow(0.92 * np.stack([np.cos(rim), np.sin(rim)], 1))


def tweezers(rng):
    """Two plates of small loudspeakers that hold particles in air: sound at the particles against sound at a delicate sample and each speaker."""
    n, wave = int(rng.integers(5, 13)), 2 * math.pi / 8.6  # millimetres, 40 kHz
    source = np.concatenate([np.concatenate([rng.uniform(-40, 40, (n, 2)), np.full((n, 1), z)], 1) for z in (-50.0, 50.0)])
    beads = rng.uniform(-1, 1, (int(rng.integers(20, 81)), 3)) * rng.uniform(5, 25)
    sample = _ball(rng, int(rng.integers(60, 151)), 8, (0, rng.uniform(28, 38), 0))
    h = []
    for p in (beads, sample):
        d, r = _far(p, source)
        h.append(50 * np.exp(1j * wave * r) / r * (np.abs(d[..., 2]) / r))
    return _real(h[0]), np.concatenate([_real(np.eye(2 * n) + 0j), _real(h[1] * rng.uniform(0.3, 1))])


FIELDS = {f.__name__: f for f in (ultrasound, resonance, electrodes, antenna, levitation, sound, plate)}
LATER = {f.__name__: f for f in (heaters, tweezers)}  # written for the second round


def problem(field, instance):
    models = FIELDS | LATER
    return models[field](np.random.default_rng([20261226, list(models).index(field), instance]))


def measure(strong, limit, c):
    """Separate from every method."""
    c = np.asarray(c, float)
    if not np.isfinite(c).all() or not c.any():
        return 0.0
    return float(np.sqrt(((strong @ c) ** 2).sum(1).min() / ((limit @ c) ** 2).sum(1).max()))


# ---------------------------------------------------------------- 2. rivals. All of them receive the problem already scaled

class Late(Exception):
    pass


def _clock(end):
    if time.process_time() > end:
        raise Late


def _unit(p, x):
    return x / math.sqrt(max(list(p.squares(x))[1]))


def _slsqp(p, x, end, keep, a=None, b=None):
    from scipy.optimize import minimize
    x, a, b = _unit(p, x), p.a if a is None else a, p.b if b is None else b

    def parts(z):
        return (np.einsum("jkn,n->jk", m, z[:-1]) for m in (a, b))

    def values(z):
        _clock(end)
        keep(z[:-1])
        f, g = parts(z)
        return np.concatenate([(f ** 2).sum(1) - z[-1], 1 - (g ** 2).sum(1)])

    def slopes(z):
        f, g = parts(z)
        return np.block([[2 * np.einsum("jk,jkn->jn", f, a), -np.ones((len(a), 1))],
                         [-2 * np.einsum("jk,jkn->jn", g, b), np.zeros((len(b), 1))]])
    down = np.append(np.zeros(p.size), -1.0)
    x = minimize(lambda z: -z[-1], np.append(x, min(list(p.squares(x))[0])), jac=lambda z: down, method="SLSQP",
                 constraints={"type": "ineq", "fun": values, "jac": slopes}, options={"maxiter": 300, "ftol": 1e-9}).x[:-1]
    keep(x)
    return x


def _slsqp_set(p, x, end, keep):
    """SLSQP on a small set of points that grows with the ones it violates."""
    f, g = p.squares(x)
    a, b = set(np.argsort(f)[:2 * p.size]), set(np.argsort(-g)[:2 * p.size])
    for _ in range(12):
        some_a, some_b = sorted(a), sorted(b)
        x = _slsqp(p, x, end, keep, p.a[some_a], p.b[some_b])
        if not np.isfinite(x).all() or not x.any():
            break
        f, g = p.squares(x)
        more_a = {i for i in np.argsort(f)[:p.size] if f[i] < f[some_a].min() * (1 - 1e-6)} - a
        more_b = {i for i in np.argsort(-g)[:p.size] if g[i] > g[some_b].max() * (1 + 1e-6)} - b
        if not more_a and not more_b:
            break
        a |= more_a
        b |= more_b
    return x


def _lbfgs(p, x, end, keep, stages=SOFT):
    """Smoothed score, from soft to sharp, which is the classical form of the same idea."""
    from scipy.optimize import minimize
    k, h = p.a.shape[1], p.b.shape[1]
    for sharp in stages:
        def cost(x, s=sharp):
            _clock(end)
            u, v = p.rows_a @ x, p.rows_b @ x
            f, g = (u.reshape(-1, k) ** 2).sum(1) + 1e-300, (v.reshape(-1, h) ** 2).sum(1) + 1e-300
            lf, lg = -s / 2 * np.log(f), s / 2 * np.log(g)
            ef, eg = np.exp(lf - lf.max()), np.exp(lg - lg.max())
            slope = p.rows_b.T @ (v * np.repeat(eg / eg.sum() / g, h)) - p.rows_a.T @ (u * np.repeat(ef / ef.sum() / f, k))
            return (lf.max() + math.log(ef.sum()) + lg.max() + math.log(eg.sum())) / s, slope
        x = minimize(cost, x / np.linalg.norm(x), jac=True, method="L-BFGS-B", options={"maxiter": 400, "maxcor": 20}).x
        keep(x)
    return x


def _ipopt(p, extra):
    import casadi as ca
    z = ca.MX.sym("z", p.size + 1)
    f, g = (ca.reshape(ca.DM(rows) @ z[:-1], m.shape[1], len(m)) for rows, m in ((p.rows_a, p.a), (p.rows_b, p.b)))
    options = {"ipopt.print_level": 0, "print_time": 0, "ipopt.max_iter": 300, "ipopt.tol": 1e-7, "ipopt.sb": "yes"}
    solver = ca.nlpsol("s", "ipopt", {"x": z, "f": -z[-1], "g": ca.vertcat(ca.sum1(f ** 2).T - z[-1], 1 - ca.sum1(g ** 2).T)},
                       options | extra)

    def go(p, x, end, keep):
        _clock(end)
        x = _unit(p, x)
        x = np.array(solver(x0=np.append(x, min(list(p.squares(x))[0])), lbg=0)["x"]).ravel()[:-1]
        # A solve cannot be interrupted, so the last one may end a little late. It counts, in favour of Ipopt.
        keep(x)
        return x
    return go


def _sca(p):
    """Successive convex approximation with Clarabel, the usual method for max-min beams."""
    import clarabel
    import scipy.sparse as sp
    h, many = p.b.shape[1], len(p.b)
    cone = np.zeros((many * (h + 1), p.size + 1))
    for i in range(h):
        cone[np.arange(many) * (h + 1) + 1 + i, :-1] = -p.b[:, i]
    right = np.zeros(len(p.a) + len(cone))
    right[len(p.a)::h + 1] = 1
    cones = [clarabel.NonnegativeConeT(len(p.a))] + [clarabel.SecondOrderConeT(h + 1)] * many
    settings = clarabel.DefaultSettings()
    settings.verbose = False
    down = np.append(np.zeros(p.size), -1.0)

    def go(p, x, end, keep):
        last = 0.0
        for _ in range(60):
            _clock(end)
            f = np.einsum("jkn,n->jk", p.a, x)
            f /= np.sqrt((f ** 2).sum(1))[:, None] + 1e-300
            rows = np.vstack([np.concatenate([-np.einsum("jk,jkn->jn", f, p.a), np.ones((len(p.a), 1))], 1), cone])
            x = np.array(clarabel.DefaultSolver(sp.csc_matrix((p.size + 1,) * 2), down, sp.csc_matrix(rows), right, cones,
                                                settings).solve().x)[:-1]
            if not np.isfinite(x).all() or not x.any():
                break
            score = keep(x)
            if score < last * (1 + 1e-6):
                break
            last = score
        return x
    return go


def _repeat(p, local, hop, seed, end):
    """Restarts from random shapes, or hops around the best shape of the run with the same scales as the new search."""
    rng, best, here, idle, count = np.random.default_rng(seed), [0.0, None], [0.0, None], 0, 0
    try:
        while True:
            _clock(end)
            mine = [0.0, None]

            def keep(x, mine=mine):
                f, g = p.squares(x)
                score = math.sqrt(f.min() / g.max()) if g.max() > 0 else 0.0
                for place in (mine, best):
                    if score > place[0]:
                        place[:] = score, x.copy()
                return score
            x = z = p.spread @ rng.normal(size=p.size)
            if hop and here[1] is not None and idle < 40:
                x = here[1] / math.sqrt(here[1] @ p.metric @ here[1]) + rng.choice([.1, .2, .4, .8]) * z / math.sqrt(z @ p.metric @ z)
            else:
                here, idle = [0.0, None], 0
            try:
                local(p, x, end, keep)
            except (np.linalg.LinAlgError, ValueError):
                pass
            count += 1
            here, idle = (mine, 0) if mine[0] > here[0] * (1 + 1e-6) else (here, idle + 1)
    except Late:
        pass
    return best[1], count


def _cmaes(p, seed, end):
    import cma
    best, count = (0.0, None), 0
    k, h = p.a.shape[1], p.b.shape[1]
    while time.process_time() < end:
        count += 1
        run = cma.CMAEvolutionStrategy(np.random.default_rng([seed, count]).normal(size=p.size), 0.5,
                                       {"seed": 1000 * seed + count, "verbose": -9})
        while not run.stop() and time.process_time() < end:
            points = np.array(run.ask())
            f, g = (((points @ rows.T).reshape(len(points), -1, c) ** 2).sum(2) for rows, c in ((p.rows_a, k), (p.rows_b, h)))
            score = np.sqrt(f.min(1) / g.max(1))
            run.tell(list(points), list(-score))
            best = max(best, (score.max(), points[score.argmax()]), key=lambda r: r[0])
    return best[1], count


def _earlier(p, seed, seconds):
    """The search inside ufd_freeform, in plain Python."""
    goal = freeform.Goal((p.rows_a.tolist(), p.a.shape[1]), [(p.rows_b.tolist(), p.b.shape[1])])
    rng, best, end, count = random.Random(seed), (0.0, None), time.process_time() + seconds, 0
    while time.process_time() < end:
        best = max(best, freeform.fit(goal, 1, rng), key=lambda r: r[0])  # a start in progress is allowed to finish
        count += 1
    return np.array(best[1]), count


def solve(strong, limit, method, seed, seconds):
    """Returns coefficients, number of local searches and processor seconds. Preparing a solver does not count."""
    p = maxmin.Problem(strong, [limit])
    if method == OURS:
        start = time.process_time()
        r = maxmin.search(p, seed, seconds=seconds)
        return r["coefficients"], r["solves"], time.process_time() - start
    name, _, mode = method.partition("/")
    hot = {"ipopt.mu_init": 10.0, "ipopt.mu_linear_decrease_factor": 0.5}
    local = {"slsqp": lambda: _slsqp, "slsqp-set": lambda: _slsqp_set, "lbfgs-soft": lambda: _lbfgs,
             "lbfgs-sharp": lambda: lambda *a: _lbfgs(*a, SOFT + (40000, 200000, 1000000)), "sca": lambda: _sca(p),
             "ipopt": lambda: _ipopt(p, {}), "ipopt-hot": lambda: _ipopt(p, hot)}.get(name, lambda: None)()
    start = time.process_time()
    x, count = _cmaes(p, seed, start + seconds) if name == "cmaes" else _earlier(p, seed, seconds) if name == "earlier" else \
        _repeat(p, local, mode == "hop", seed, start + seconds)
    used = time.process_time() - start
    return (p.coefficients(x).tolist() if x is not None else []), count, used


# ---------------------------------------------------------------- 3. the comparison

def _job(job):
    field, instance, method, seed, seconds = job
    warnings.filterwarnings("ignore")
    strong, limit = problem(field, instance)
    c, count, used = solve(strong, limit, method, seed, seconds)
    return {"field": field, "instance": instance, "method": method, "seed": seed, "score": measure(strong, limit, c) if c else 0.0,
            "solves": count, "seconds": round(used, 2), "c": [float(f"{v:.9g}") for v in c]}


def run(out, seconds, seeds, methods, workers, stage):
    import scipy.optimize  # noqa: F401  loaded before the clocks start
    import scipy.special  # noqa: F401
    import casadi  # noqa: F401
    import clarabel  # noqa: F401
    import cma  # noqa: F401
    methods = methods or [OURS, *(RIVALS if stage == 1 else SECOND)]
    fields = FIELDS if stage == 1 else FIELDS | LATER
    jobs = [(f, i, m, s, seconds) for s in seeds for f in fields for i in INSTANCES[stage] for m in methods]
    rows = []
    with Pool(workers) as pool:
        for row in pool.imap(_job, jobs):
            rows.append(row)
            if len(rows) % 100 == 0:
                print(f"{len(rows)} of {len(jobs)}", file=sys.stderr, flush=True)
    Path(out).write_text('{"round": %d, "seconds": %g, "rows": [\n' % (stage, seconds) + ",\n".join(json.dumps(r) for r in rows) + "\n]}\n", encoding="utf-8")


def _sign_test(better, worse):
    n = better + worse
    return sum(math.comb(n, i) for i in range(better, n + 1)) / 2 ** n


def compare(data):
    rows, tie = data["rows"], TIE[data.get("round", 1)]
    keys = sorted({(r["field"], r["instance"]) for r in rows})
    methods = sorted({r["method"] for r in rows}, key=lambda m: (m != OURS, m))
    top = {k: max(r["score"] for r in rows if (r["field"], r["instance"]) == k) for k in keys}

    def mean(method, wanted):
        v = [r["score"] / top[r["field"], r["instance"]] for r in rows if r["method"] == method and (r["field"], r["instance"]) in wanted]
        return sum(v) / len(v)
    share = {m: {k: mean(m, {k}) for k in keys} for m in methods}
    fields = [f for f in dict.fromkeys(k[0] for k in keys)]
    table = {}
    for m in methods:
        better = sum(share[OURS][k] > share[m][k] + tie for k in keys)
        worse = sum(share[m][k] > share[OURS][k] + tie for k in keys)
        table[m] = {"mean": mean(m, set(keys)), "fields": {f: mean(m, {k for k in keys if k[0] == f}) for f in fields},
                    "better": better, "equal": len(keys) - better - worse, "worse": worse, "p": _sign_test(better, worse)}
    rivals, floor = sorted((m for m in methods if m != OURS), key=lambda m: table[m]["p"]), 0.0
    for i, m in enumerate(rivals):  # Holm
        floor = table[m]["corrected"] = max(floor, min(1.0, table[m]["p"] * (len(rivals) - i)))
    return table


def report(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    table = compare(data)
    fields = list(table[OURS]["fields"])
    print(f"{data['seconds']:g} s. Mean score as a part of the best one found by any method, and problems where the reheated search is better / equal / worse")
    print("| Method | Mean | " + " | ".join(fields) + " | Better / equal / worse | Corrected p |\n|" + "---|" * (len(fields) + 4))
    for m, r in sorted(table.items(), key=lambda kv: -kv[1]["mean"]):
        end = " | |" if m == OURS else f" {r['better']} / {r['equal']} / {r['worse']} | {r['corrected']:.2g} |"
        print(f"| {m} | {r['mean']:.4f} | " + " | ".join(f"{v:.3f}" for v in r["fields"].values()) + " |" + end)
    return 0


def check(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    bad = [r for r in data["rows"] if r["c"] and abs(measure(*problem(r["field"], r["instance"]), r["c"]) / r["score"] - 1) > 1e-4]
    print(f"{len(data['rows']) - len(bad)} of {len(data['rows'])} scores agree")
    return int(bool(bad))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    go = commands.add_parser("run")
    go.add_argument("--out", required=True)
    go.add_argument("--seconds", type=float, default=3)
    go.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    go.add_argument("--methods", nargs="+")
    go.add_argument("--round", type=int, default=1, choices=(1, 2))
    go.add_argument("--workers", type=int, default=4)
    for name in ("report", "check"):
        commands.add_parser(name).add_argument("file")
    args = parser.parse_args(argv)
    if args.command == "run":
        return run(args.out, args.seconds, args.seeds, args.methods, args.workers, args.round)
    return {"report": report, "check": check}[args.command](args.file)


if __name__ == "__main__":
    raise SystemExit(main())
