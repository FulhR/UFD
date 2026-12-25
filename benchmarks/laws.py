"""Known laws, unseen while the evolver was tuned, recovered from tables of numbers.

    python -m benchmarks.laws out.json [--panel first] [--noise 0.01] [--methods previous,screen,breed,ufd_gp]
    python -m benchmarks.laws out.json --panel feynman [--methods evolve,previous,previous_long]
    python -m benchmarks.laws out.json --panel other
    python -m benchmarks.laws out.json --panel bonus [--methods staged,previous_long]

The panel `first` follows EVOLVE_PROTOCOL.md, `feynman` and `other` NESTED_PROTOCOL.md and `bonus` STAGED_PROTOCOL.md.
The method staged is the tool as shipped, and evolve its nested grammar alone. The methods previous, screen and breed run
without nested formulas, as the tool did when the first panel was measured.

The optional method gplearn needs `pip install gplearn`; every other method uses the standard library.
"""
import argparse
import json
import math
import random
import statistics
import time
from multiprocessing import Pool

from tools import ufd_evolve, ufd_symbolic

PI = math.pi
sin, cos, exp, log, sqrt = math.sin, math.cos, math.exp, math.log, math.sqrt
R = (1.0, 5.0)
# name: (formula, ranges). Names give the equation number in the Feynman Lectures, where one applies.
LAWS = {
    "I.8.14 distance": (lambda a, b, c, d: sqrt((b - a) ** 2 + (d - c) ** 2), [R] * 4),
    "I.11.19 dot product": (lambda a, b, c, d, e, f: a * d + b * e + c * f, [R] * 6),
    "I.12.4 field of a charge": (lambda q, e, r: q / (4 * PI * e * r * r), [R] * 3),
    "I.13.12 potential difference": (lambda m, n, r, s: m * n * (1 / s - 1 / r), [R] * 4),
    "I.15.3 time dilation shift": (lambda x, u, t: (x - u * t) / sqrt(1 - u * u), [(5, 10), (0.1, 0.8), (1, 2)]),
    "I.16.6 velocity addition": (lambda u, v: (u + v) / (1 + u * v), [(0.1, 0.9)] * 2),
    "I.18.4 center of mass": (lambda m, n, r, s: (m * r + n * s) / (m + n), [R] * 4),
    "I.24.6 oscillator energy": (lambda m, w, v, x: 0.25 * m * (w * w + v * v) * x * x, [(1, 3)] * 4),
    "I.26.2 refraction": (lambda n, t: math.asin(n * sin(t)), [(0.1, 0.9), (0.1, 1.5)]),
    "I.29.16 two waves": (lambda a, b, s, t: sqrt(a * a + b * b - 2 * a * b * cos(s - t)), [R] * 4),
    "I.30.3 grating": (lambda i, n, t: i * sin(n * t / 2) ** 2 / sin(t / 2) ** 2, [R] * 3),
    "I.32.5 radiated power": (lambda q, a, e, c: q * q * a * a / (6 * PI * e * c ** 3), [R] * 4),
    "I.34.14 Doppler": (lambda v, w: sqrt((1 + v) / (1 - v)) * w, [(0.1, 0.9), R]),
    "I.40.1 atmosphere": (lambda n, m, x, t: n * exp(-m * x / t), [R] * 4),
    "I.41.16 black body": (lambda w, t: w ** 3 / (PI ** 2 * (exp(w / t) - 1)), [R] * 2),
    "I.44.4 isothermal work": (lambda n, t, v, w: n * t * log(w / v), [R] * 4),
    "I.47.23 sound speed": (lambda g, p, r: sqrt(g * p / r), [R] * 3),
    "I.48.2 relativistic energy": (lambda m, v, c: m * c * c / sqrt(1 - v * v / c ** 2), [R, (1, 2), (3, 10)]),
    "I.50.26 anharmonic motion": (lambda x, w, t, a: x * (cos(w * t) + a * cos(w * t) ** 2), [(1, 3)] * 4),
    "II.6.15 dipole field": (lambda p, e, r, t: 3 * p * cos(t) * sin(t) / (4 * PI * e * r ** 3), [(1, 3)] * 4),
    "II.11.27 polarization": (lambda n, a: n * a / (1 - n * a / 3), [(0, 1)] * 2),
    "II.15.4 magnetic energy": (lambda m, b, t: -m * b * cos(t), [R] * 3),
    "II.24.17 waveguide": (lambda w, c, d: sqrt(w * w / c ** 2 - PI ** 2 / d ** 2), [(4, 6), (1, 2), (2, 4)]),
    "II.35.18 two-level population": (lambda n, x: n / (exp(x) + exp(-x)), [R, (0.2, 3)]),
    "II.38.3 elasticity": (lambda y, a, d, x: y * a * x / d, [R] * 4),
    "III.4.33 mean oscillator energy": (lambda h, w, t: h * w / (exp(h * w / t) - 1), [(1, 3)] * 3),
    "III.10.19 spin energy": (lambda m, x, y, z: m * sqrt(x * x + y * y + z * z), [R] * 4),
    "III.17.37 angular pattern": (lambda b, a, t: b * (1 + a * cos(t)), [R] * 3),
    "III.19.51 hydrogen levels": (lambda m, q, n: -m * q ** 4 / (8 * n * n), [R] * 3),
    "Pendulum with length and gravity": (lambda l, g: 2 * PI * sqrt(l / g), [R] * 2),
}
FEYNMAN = {
    "I.6.2 normal curve": (lambda t, s: exp(-(t / s) ** 2 / 2) / (sqrt(2 * PI) * s), [(1, 3)] * 2),
    "I.6.2b shifted normal curve": (lambda t, u, s: exp(-((t - u) / s) ** 2 / 2) / (sqrt(2 * PI) * s), [(1, 3)] * 3),
    "I.9.18 gravity in space": (lambda m, n, a, b, c, d, e, f: m * n / ((b - a) ** 2 + (d - c) ** 2 + (f - e) ** 2),
                                [(1, 2), (1, 2), (3, 4), (1, 2), (3, 4), (1, 2), (3, 4), (1, 2)]),
    "I.10.7 moving mass": (lambda m, v, c: m / sqrt(1 - v * v / c ** 2), [R, (1, 2), (3, 10)]),
    "I.12.11 force on a charge": (lambda q, e, b, v, t: q * (e + b * v * sin(t)), [R] * 5),
    "I.13.4 kinetic energy": (lambda m, u, v, w: 0.5 * m * (u * u + v * v + w * w), [R] * 4),
    "I.15.1 momentum": (lambda m, v, c: m * v / sqrt(1 - v * v / c ** 2), [R, (1, 2), (3, 10)]),
    "I.15.3t time change": (lambda x, c, u, t: (t - u * x / c ** 2) / sqrt(1 - u * u / c ** 2), [R, (3, 10), (1, 2), R]),
    "I.18.12 torque": (lambda r, f, t: r * f * sin(t), [R] * 3),
    "I.18.14 angular momentum": (lambda m, r, v, t: m * r * v * sin(t), [R] * 4),
    "I.27.6 focal length": (lambda a, b, n: 1 / (1 / a + n / b), [R] * 3),
    "I.30.5 diffraction angle": (lambda l, d, n: math.asin(l / (n * d)), [(1, 2), (2, 5), R]),
    "I.32.17 scattered power": (lambda e, r, w, z: 4 * PI / 3 * e * e * r * r * w ** 4 / (w * w - z * z) ** 2,
                                [(1, 2), (1, 2), (1, 2), (3, 5)]),
    "I.34.1 frequency of a moving source": (lambda w, v, c: w / (1 - v / c), [R, (1, 2), (3, 10)]),
    "I.39.11 energy of a gas": (lambda g, p, v: p * v / (g - 1), [(2, 5), R, R]),
    "I.43.43 heat conductivity": (lambda g, k, v, a: k * v / (a * (g - 1)), [(2, 5), R, R, R]),
    "II.2.42 heat flow": (lambda k, t, u, a, d: k * (u - t) * a / d, [R] * 5),
    "II.6.11 dipole potential": (lambda p, t, r: p * cos(t) / (4 * PI * r * r), [(1, 3)] * 3),
    "II.6.15a dipole side field": (lambda p, x, y, z, r: 3 * p * z * sqrt(x * x + y * y) / (4 * PI * r ** 5), [(1, 3)] * 5),
    "II.10.9 field in a dielectric": (lambda s, e, x: s / (e * (1 + x)), [R] * 3),
    "II.11.3 driven oscillator": (lambda q, e, m, w, z: q * e / (m * (z * z - w * w)), [(1, 3), (1, 3), (1, 3), (1, 2), (3, 5)]),
    "II.11.17 oriented molecules": (lambda n, p, e, t, k: n * (1 + p * e * cos(t) / k), [(1, 3)] * 5),
    "II.11.28 dielectric constant": (lambda n, a: 1 + n * a / (1 - n * a / 3), [(0, 1)] * 2),
    "II.13.23 moving charge density": (lambda q, v, c: q / sqrt(1 - v * v / c ** 2), [R, (1, 2), (3, 10)]),
    "II.13.34 moving current density": (lambda q, v, c: q * v / sqrt(1 - v * v / c ** 2), [R, (1, 2), (3, 10)]),
    "II.21.32 potential of a moving charge": (lambda q, r, v, c: q / (4 * PI * r * (1 - v / c)), [R, R, (1, 2), (3, 10)]),
    "II.35.21 paramagnet": (lambda n, m, b, t: n * m * math.tanh(m * b / t), [R] * 4),
    "II.36.38 field in a magnet": (lambda m, h, a, n, t: m * h / t + m * a * n / t, [(1, 3)] * 5),
    "II.37.1 energy in a magnet": (lambda m, x, b: m * (1 + x) * b, [R] * 3),
    "II.38.14 shear modulus": (lambda y, s: y / (2 * (1 + s)), [R] * 2),
    "III.4.32 mean number of photons": (lambda w, t: 1 / (exp(w / t) - 1), [R] * 2),
    "III.8.54 transition probability": (lambda e, t, h: sin(e * t / h) ** 2, [(1, 2), (1, 2), (1, 4)]),
    "III.9.52 resonance": (lambda p, t, w, z: p * t * sin((w - z) * t / 2) ** 2 / ((w - z) * t / 2) ** 2, [(1, 3), (1, 3), R, R]),
    "III.14.14 diode": (lambda i, v, t: i * (exp(v / t) - 1), [R, (1, 2), (1, 2)]),
    "III.15.12 energy band": (lambda u, k, d: 2 * u * (1 - cos(k * d)), [R] * 3),
}
OTHER = {
    "Enzyme with a competitor": (lambda v, s, k, i, j: v * s / (k * (1 + i / j) + s), [R] * 5),
    "Hill curve": (lambda v, s, k: v * s * s / (k * k + s * s), [R] * 3),
    "Two adsorbed gases": (lambda p, q, a, b: a * p / (1 + a * p + b * q), [R] * 4),
    "Van der Waals gas": (lambda t, v, a, b: t / (v - b) - a / v ** 2, [R, (3, 8), (1, 3), (0.1, 1)]),
    "Three resistors in parallel": (lambda a, b, c: 1 / (1 / a + 1 / b + 1 / c), [R] * 3),
    "Lensmaker": (lambda n, r, s: 1 / ((n - 1) * (1 / r - 1 / s)), [(1.2, 2), (1, 3), (4, 9)]),
    "Logistic growth": (lambda n, k, r, t: k / (1 + (k / n - 1) * exp(-r * t)), [(0.5, 2), (4, 9), (0.2, 1), R]),
    "Third side of a triangle": (lambda a, b, c: sqrt(a * a + b * b - 2 * a * b * cos(c)), [R, R, (0.3, 2.8)]),
    "Series circuit impedance": (lambda r, w, l, c: sqrt(r * r + (w * l - 1 / (w * c)) ** 2), [R] * 4),
    "Projectile range": (lambda v, t, g: v * v * sin(2 * t) / g, [R, (0.1, 1.4), R]),
    "Resonance amplitude": (lambda r, z: 1 / sqrt((1 - r * r) ** 2 + (2 * z * r) ** 2), [(0.2, 2), (0.1, 1)]),
    "Elliptic orbit": (lambda a, e, t: a * (1 - e * e) / (1 + e * cos(t)), [R, (0.1, 0.8), (0, 6)]),
    "Orbital speed": (lambda m, r, a: sqrt(m * (2 / r - 1 / a)), [R, (1, 3), (2, 5)]),
    "Vapor pressure": (lambda a, b, c, t: exp(a - b / (c + t)), [(1, 3), R, R, R]),
    "Elastic collision": (lambda m, n, u, v: ((m - n) * u + 2 * n * v) / (m + n), [R] * 4),
    "Black hole orbit rate": (lambda r, m: sqrt(1 - 3 * m / r), [(4, 9), (0.1, 1)]),
    "Fin efficiency": (lambda m, l: math.tanh(m * l) / (m * l), [(0.3, 2)] * 2),
    "Beats": (lambda a, u, v, t: a * (cos(u * t) + cos(v * t)), [(1, 3)] * 4),
}
U = (1.0, 3.0)
BONUS = {
    "Rutherford scattering": (lambda z, a, e, t: (z * a / (4 * e * sin(t / 2) ** 2)) ** 2, [U] * 4),
    "Friedmann equation": (lambda g, d, k, c, a: sqrt(8 * PI * g * d / 3 - k * c * c / a ** 2), [U, U, (0.1, 1), (1, 2), U]),
    "Compton scattering": (lambda e, m, c, t: e / (1 + e / (m * c * c) * (1 - cos(t))), [U] * 4),
    "Power in gravitational waves": (lambda g, c, m, n, r: -6.4 * g ** 4 / c ** 5 * (m * n) ** 2 * (m + n) / r ** 5, [(1, 2)] * 5),
    "Relativistic aberration": (lambda t, v, c: math.acos((cos(t) - v / c) / (1 - v / c * cos(t))), [U, U, (4, 6)]),
    "Grating with wide slits": (lambda i, a, d, n: i * (sin(a / 2) / (a / 2) * sin(n * d / 2) / sin(d / 2)) ** 2, [U] * 4),
    "Radial speed in an orbit": (lambda m, e, u, l, r: sqrt(2 / m * (e - u - l * l / (2 * m * r * r))), [U, (8, 12), U, U, U]),
    "Orbit from its energy": (lambda m, k, l, e, t: m * k / l ** 2 * (1 + sqrt(1 + 2 * e * l * l / (m * k * k)) * cos(t)), [U] * 5),
    "Orbit with a rotated axis": (lambda d, a, s, t: d * (1 - a * a) / (1 + a * cos(s - t)), [U, (0.1, 0.9), R, R]),
    "Period of two bodies": (lambda d, g, m, n: 2 * PI * d ** 1.5 / sqrt(g * (m + n)), [U] * 4),
    "Eccentricity in a Coulomb field": (lambda e, l, m, z, q: sqrt(1 + 2 * e * l * l / (m * (z * q * q) ** 2)), [U] * 5),
    "Energy of a charge in a field": (lambda m, c, p, q, a, v: sqrt((p - q * a) ** 2 * c * c + m * m * c ** 4) + q * v, [U] * 6),
    "Slightly anharmonic oscillator": (lambda m, p, w, x, a, y: (p * p + (m * w * x) ** 2 * (1 + a * x / y)) / (2 * m), [U] * 6),
    "Force near a charged sphere": (lambda q, y, v, d: q / y ** 2 * (v * d - q * d * y ** 3 / (y * y - d * d) ** 2), [U, (4, 6), U, U]),
    "Potential off the axis": (lambda q, r, d, a: q / sqrt(r * r + d * d - 2 * r * d * cos(a)), [U, (4, 6), U, U]),
    "Potential around a dielectric sphere": (lambda e, t, k, a, r: e * cos(t) * ((k - 1) / (k + 2) * a ** 3 / r ** 2 - r), [U, U, U, U, (4, 6)]),
    "Doppler shift at an angle": (lambda w, v, c, t: w * sqrt(1 - v * v / c ** 2) / (1 + v / c * cos(t)), [U, U, (4, 6), (0, 6)]),
    "Density of the universe": (lambda g, c, k, a, h: 3 / (8 * PI * g) * (c * c * k / a ** 2 + h * h), [U] * 5),
    "Pressure of the universe": (lambda g, c, k, a, h, q: -1 / (8 * PI * g) * (c ** 4 * k / a ** 2 + c * c * h * h * (1 - 2 * q)), [U] * 6),
    "Klein-Nishina formula": (lambda a, m, w, z, t: PI * (a * z / (m * w)) ** 2 * (z / w + w / z - sin(t) ** 2), [U] * 5),
    "Cell voltage": (lambda e, t, n, a, b: e - t / n * log(a / b), [R] * 5),
    "Settling speed": (lambda a, b, r, m: (a - b) * r * r / m, [(5, 9), (1, 4), R, R]),
    "Refrigerator performance": (lambda c, h: c / (h - c), [(1, 4), (5, 9)]),
    "Ideal engine work": (lambda q, c, h: q * (1 - c / h), [R, (1, 4), (5, 9)]),
    "Mean temperature difference": (lambda a, b: (a - b) / log(a / b), [(5, 9), (1, 4)]),
    "Resonance peak": (lambda e, r, g: g / ((e - r) ** 2 + g * g / 4), [R, R, U]),
    "Fall from a height": (lambda m, a, b: sqrt(2 * m * (1 / a - 1 / b)), [R, (1, 3), (4, 9)]),
    "Enzyme inhibited by its substrate": (lambda v, s, k, i: v * s / (k + s + s * s / i), [R] * 4),
    "Pressure along a pipe": (lambda p, d, v, w: p + d * (v * v - w * w) / 2, [R] * 4),
    "Hanging cable": (lambda a, x: a * math.cosh(x / a), [R, U]),
    "Damped oscillation": (lambda a, g, w, t: a * exp(-g * t) * cos(w * t), [R, (0.1, 1), U, U]),
    "Charging capacitor": (lambda v, t, r, c: v * (1 - exp(-t / (r * c))), [R, R, U, U]),
    "Triangle area": (lambda a, b, c: a * b * sin(c) / 2, [R, R, (0.2, 2.9)]),
    "Cone surface": (lambda r, h: PI * r * (r + sqrt(r * r + h * h)), [R] * 2),
    "Load in a voltage divider": (lambda v, a, b: v * v * b / (a + b) ** 2, [R] * 3),
    "Reaction rate with two temperatures": (lambda k, e, s, t: k * exp(e * (1 / s - 1 / t)), [R, U, U, U]),
    "Heat through two layers": (lambda t, u, a, b, k, l: (t - u) / (a / k + b / l), [(5, 9), (1, 4), U, U, U, U]),
    "Transverse shift in glass": (lambda d, t, n: d * sin(t) * (1 - cos(t) / sqrt(n * n - sin(t) ** 2)), [R, (0.1, 1.4), (1.2, 2.5)]),
    "Predator with handling time": (lambda a, n, h: a * n / (1 + a * h * n), [R] * 3),
    "Drag with terminal speed": (lambda v, g, t: v * math.tanh(g * t / v), [R, U, (0.1, 1)]),
}
PANELS = {"first": dict(LAWS), "feynman": FEYNMAN, "other": OTHER, "bonus": BONUS}
LAWS |= FEYNMAN | OTHER | BONUS
ROWS, FRESH, EXACT = 80, 300, 1e-6
METHODS = ("staged", "evolve", "previous", "previous_long", "screen", "breed", "ufd_gp", "gplearn")


def table(name, rows, seed, stretch=1.0):
    function, ranges = LAWS[name]
    rng, out = random.Random(f"{name}/{seed}/{stretch}"), []
    while len(out) < rows:
        x = [rng.uniform(a, b if stretch == 1.0 or b <= 1 else a + (b - a) * stretch) for a, b in ranges]
        try:
            y = function(*x)
        except (ValueError, ZeroDivisionError):
            continue
        out.append((*x, y))
    return out


class WithoutSweep(ufd_evolve.LawProblem):
    """The breeder alone: no ordered founders."""

    def founders(self):
        return []


def fit(method, rows, budget, seed):
    """Return (predictor, text)."""
    d = len(rows[0]) - 1
    names = [f"x{i}" for i in range(d)]
    if method == "staged":
        problem, run = ufd_evolve.search_law([list(r) for r in rows], names, budget * 4 // 3, seed)
        genome = run["records"][run["best"]]["genome"]
        coefficients = problem.fit(genome)
        return lambda x: problem.predict(genome, coefficients, x), problem.describe(genome)
    if method in ("evolve", "previous", "previous_long", "screen", "breed"):
        problem = (WithoutSweep if method == "breed" else ufd_evolve.LawProblem)(
            [list(r) for r in rows], names, max_terms=5 if method == "evolve" else 4, nested=method == "evolve")
        budget *= 3 if method == "previous_long" else 1
        size = min(budget, len(list(problem.founders()))) if method == "screen" else budget
        run = ufd_evolve.evolve(problem, size, seed, patience=budget // 5)
        genome = run["records"][run["best"]]["genome"]
        coefficients = problem.fit(genome)
        return lambda x: problem.predict(genome, coefficients, x), problem.describe(genome)
    if method == "ufd_gp":
        spec = {"problem_id": "law", "dimension": d, "rows": [{"x": list(r[:-1]), "y": r[-1]} for r in rows],
                "budget": budget, "seed": seed, "max_depth": 6,
                "constant_library": [{"value": v, "unit": {}} for v in (-1, 0.25, 0.5, 1, 2, 3, 4, 6, 8, PI)]}
        best = ufd_symbolic.run_search(spec)["archive"][0]["expression"]
        plain = ufd_symbolic.plain_expression(best)
        return lambda x: ufd_symbolic.evaluate_expression(plain, list(x)), json.dumps(plain)
    from gplearn.genetic import SymbolicRegressor
    import numpy as np
    generations = max(1, budget // 500)
    model = SymbolicRegressor(population_size=500, generations=generations, random_state=seed, const_range=(-10, 10),
                              function_set=("add", "sub", "mul", "div", "sqrt", "log", "sin", "cos", "inv", "neg"),
                              parsimony_coefficient=0.001)
    data = np.array(rows)
    model.fit(data[:, :-1], data[:, -1])
    return lambda x: float(model.predict(np.array([x]))[0]), str(model._program)


def judge(predict, rows):
    """Largest error relative to the spread of the true values, and squared error over variance."""
    mean = statistics.fmean(r[-1] for r in rows)
    spread = statistics.pstdev(r[-1] for r in rows)
    worst = total = 0.0
    for r in rows:
        try:
            error = abs(predict(r[:-1]) - r[-1])
        except (ArithmeticError, ValueError):
            return math.inf, math.inf
        if not math.isfinite(error):
            return math.inf, math.inf
        worst, total = max(worst, error / spread), total + error * error
    return worst, total / sum((r[-1] - mean) ** 2 for r in rows)


def trial(task):
    name, method, seed, budget, noise = task
    rows = table(name, ROWS, seed)
    if noise:
        rng = random.Random(f"noise/{name}/{seed}")
        rows = [(*r[:-1], r[-1] * (1 + noise * rng.gauss(0, 1))) for r in rows]
    started = time.perf_counter()
    predict, text = fit(method, rows, budget, seed)
    seconds = time.perf_counter() - started
    worst, nmse = judge(predict, table(name, FRESH, f"fresh{seed}"))
    outside, _ = judge(predict, table(name, FRESH, f"outside{seed}", 1.5))
    finite = lambda v: v if math.isfinite(v) else None
    return {"law": name, "method": method, "seed": seed, "recovered": worst < EXACT and outside < EXACT,
            "worst": finite(worst), "worst_outside": finite(outside), "nmse": finite(nmse), "seconds": seconds, "text": text}


def summarize(records, methods):
    out = {}
    for m in methods:
        mine = [r for r in records if r["method"] == m]
        laws = {r["law"] for r in mine}
        solved = {n: sum(r["recovered"] for r in mine if r["law"] == n) for n in laws}
        runs = len(mine) // len(laws)
        out[m] = {"recovered_runs": sum(r["recovered"] for r in mine), "runs": len(mine),
                  "laws_recovered_in_most_runs": sum(2 * v > runs for v in solved.values()), "laws": len(laws),
                  "median_nmse": statistics.median(math.inf if r["nmse"] is None else r["nmse"] for r in mine),
                  "median_seconds": statistics.median(r["seconds"] for r in mine)}
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--noise", type=float, default=0.0)
    parser.add_argument("--methods", default="evolve,previous,previous_long")
    parser.add_argument("--panel", choices=PANELS, default="first")
    parser.add_argument("--seeds", default="101,102,103,104,105")
    parser.add_argument("--budget", type=int, default=3000)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    methods, seeds = args.methods.split(","), [int(s) for s in args.seeds.split(",")]
    if any(m not in METHODS for m in methods):
        parser.error("unknown method")
    tasks = [(n, m, s, args.budget, args.noise) for n in PANELS[args.panel] for m in methods for s in seeds]
    with Pool(args.jobs) as pool:
        records = pool.map(trial, tasks, chunksize=1)
    result = {"protocol": f"benchmarks/{'EVOLVE' if args.panel == 'first' else 'NESTED'}_PROTOCOL.md",
              "panel": args.panel, "budget": args.budget, "noise": args.noise, "seeds": seeds,
              "rows": ROWS, "summary": summarize(records, methods), "records": records}
    with open(args.out, "x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=1)
        handle.write("\n")
    print(json.dumps(result["summary"], indent=1))


if __name__ == "__main__":
    main()
