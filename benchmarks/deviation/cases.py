"""Hidden deviations and traps. Written after the search grammar, by the same model, so the choice of laws is not independent.

Each deviation is a law of physics in which an older theory misses a term. The size of the noise is set so that an expert who
already knows the complete law would gain between 40 and 200 in twice the log-likelihood.
"""
import math

import numpy as np

# name: (old theory, constants, complete law, ranges); "log" spreads the points evenly in the logarithm.
LAWS = {
    "pendulum with large swings": ("a*sqrt(L)", {"a": 2.0}, lambda L, th: 2 * np.sqrt(L) * (1 + th**2 / 16 + 11 * th**4 / 3072), {"L": (0.2, 3), "th": (0.05, 1.5)}),
    "fast particle": ("m*v^2/2", {"m": 1.0}, lambda v: 1 / np.sqrt(1 - v * v) - 1, {"v": (0.05, 0.6)}),
    "dense gas": ("R*T/V", {"R": 8.3}, lambda T, V: 8.3 * T / (V - 0.05) - 3 / V**2, {"T": (0.8, 3), "V": (0.4, 4)}),
    "cold radiation": ("a*f^2*T", {"a": 1.0}, lambda f, T: f**3 / np.expm1(f / T), {"f": (0.1, 2), "T": (1, 4)}),
    "faster sphere in oil": ("a*v*r", {"a": 6 * math.pi}, lambda v, r: 6 * math.pi * v * r * (1 + 3 / 8 * v * r), {"v": (0.05, 1), "r": (0.1, 1)}),
    "screened charge": ("a/r^2", {"a": 1.0}, lambda r: (1 + r / 4) * np.exp(-r / 4) / r**2, {"r": (0.3, 5, "log")}),
    "flattened planet": ("a/r^2", {"a": 4.0}, lambda r: 4 / r**2 + 0.3 / r**4, {"r": (1, 8, "log")}),
    "stiffening spring": ("k*x", {"k": 5.0}, lambda x: 5 * x + 0.8 * x**3, {"x": (0.1, 2)}),
    "wire that heats up": ("V/R", {"R": 10.0}, lambda V: V / (10 * (1 + 0.01 * V * V)), {"V": (0.2, 8)}),
    "interacting magnets": ("a/T", {"a": 3.0}, lambda T: 3 / (T - 1.5), {"T": (6, 60, "log")}),
    "saturating magnet": ("a*B/T", {"a": 1.0}, lambda B, T: np.tanh(B / T), {"B": (0.1, 4), "T": (2, 8)}),
    "cold solid": ("a+0*T", {"a": 25.0}, lambda T: 25 * (1 / T)**2 * np.exp(1 / T) / np.expm1(1 / T)**2, {"T": (0.3, 3)}),
    "electrons in a cold metal": ("b*T^3", {"b": 0.1}, lambda T: 0.1 * T**3 + 0.7 * T, {"T": (1, 20, "log")}),
    "two decays": ("a*exp(-t/s)", {"a": 10.0, "s": 2.0}, lambda t: 9 * np.exp(-t / 2) + 1 * np.exp(-t / 9), {"t": (0, 9)}),
    "stray light": ("e*c", {"e": 1.0}, lambda c: -np.log10(10**-c + 0.01), {"c": (0.05, 2)}),
    "tunnelling reaction": ("a*exp(-E/T)", {"a": 50.0, "E": 6.0}, lambda T: 50 * np.exp(-6 / T) + 0.05, {"T": (0.7, 3)}),
    "inhibited enzyme": ("v*S/(K+S)", {"v": 10.0, "K": 1.0}, lambda S: 10 * S / (1 + S + S * S / 12), {"S": (0.1, 12, "log")}),
    "spread central mass": ("a*r^1.5", {"a": 1.0}, lambda r: r**1.5 / np.sqrt(1 + 0.04 * r**1.2), {"r": (0.4, 12, "log")}),
    "flat rotation": ("sqrt(a/r)", {"a": 40.0}, lambda r: np.sqrt(40 / r + 3), {"r": (1, 20)}),
    "fall with drag": ("g*t^2/2", {"g": 9.8}, lambda t: 9.8 * 4 * np.log(np.cosh(t / 2)), {"t": (0.1, 2.5)}),
    "anomalous Hall signal": ("a*B", {"a": 2.0}, lambda B: 2 * B + 0.7 * np.tanh(B / 0.6), {"B": (0.1, 6)}),
    "start of superconductivity": ("a+b*T", {"a": 1.0, "b": 0.05}, lambda T: (1 + 0.05 * T) / (1 + np.exp(-(T - 9) / 0.7)), {"T": (7, 40)}),
    "quantum oscillation": ("a+b*B", {"a": 5.0, "b": 0.4}, lambda B: 5 + 0.4 * B + 0.12 * np.sin(2 * math.pi * 45 / B), {"B": (5, 14)}),
    "resonance on a background": ("a*exp(-m/s)", {"a": 100.0, "s": 3.0}, lambda m: 100 * np.exp(-m / 3) * (1 + 0.5 / (1 + ((m - 5.2) / 0.35)**2)), {"m": (1, 9)}),
    "quantum defect": ("a/n^2", {"a": 13.6}, lambda n: 13.6 / (n - 0.2)**2, {"n": (2, 25, "log")}),
    "fast Doppler shift": ("a*v", {"a": 1.0}, lambda v: np.sqrt((1 + v) / (1 - v)) - 1, {"v": (0.02, 0.5)}),
    "slipping wall": ("a*P*r^4", {"a": 1.0}, lambda P, r: P * r**4 * (1 + 0.2 / r), {"P": (1, 5), "r": (0.3, 3)}),
    "radiation and contact": ("a*T^4", {"a": 1.0}, lambda T: T**4 + 0.6 * T, {"T": (0.6, 3)}),
    "relaxing gas": ("a*sqrt(T)", {"a": 20.0}, lambda T, f: 20 * np.sqrt(T) * (1 + 0.03 * f * f / (4 + f * f)), {"T": (200, 400), "f": (0.1, 20, "log")}),
    "bent scaling": ("a*M^b", {"a": 1.0, "b": 3.0}, lambda M: M**3.4 / (1 + (M / 3)**2)**0.5, {"M": (0.3, 30, "log")}),
    "phonon scattering": ("a*T", {"a": 4.0}, lambda T: 4 * T / (1 + (T / 25)**2), {"T": (1, 25)}),
    "fifth force": ("G*m/r^2", {"G": 1.0}, lambda m, r: m / r**2 * (1 + 0.08 * (1 + r / 2) * np.exp(-r / 2)), {"m": (1, 10), "r": (0.4, 12, "log")}),
    "salt activity": ("a*T*log(c)+b", {"a": 0.086, "b": 5.0}, lambda T, c: 0.086 * T * np.log(c) + 5 - 0.05 * T * np.sqrt(c), {"T": (3, 4), "c": (0.01, 2, "log")}),
    "leaky polarizer": ("a*cos(q)^2", {"a": 10.0}, lambda q: 10 * (0.97 * np.cos(q)**2 + 0.03), {"q": (0, 1.3)}),
    "vanishing neutrinos": ("a/L^2", {"a": 100.0}, lambda L, E: 100 / L**2 * (1 - 0.4 * np.sin(1.5 * L / E)**2), {"L": (0.5, 5), "E": (2, 8)}),
    "slow clocks": ("a+0*v", {"a": 2.2}, lambda v: 2.2 / np.sqrt(1 - v * v), {"v": (0.05, 0.8)}),
    "oxide growth": ("a*sqrt(t)", {"a": 3.0}, lambda t: np.sqrt(9 * t + 4) - 2, {"t": (0.5, 40, "log")}),
    "wide capillary": ("a/r", {"a": 15.0}, lambda r: 15 / r - r / 3, {"r": (0.3, 3)}),
    "surface tension": ("a-b*T", {"a": 75.0, "b": 0.15}, lambda T: 0.05 * (400 - T)**1.26, {"T": (10, 330)}),
    "heavy atom": ("a*Z^2", {"a": 13.6}, lambda Z: 2 * 18779 * (1 - np.sqrt(1 - (Z / 137)**2)) * 13.6 / 18779, {"Z": (3, 90)}),
}
DEVELOPMENT = {
    "viscosity": ("a*sqrt(T)", {"a": 1.0}, lambda T: np.sqrt(T) / (1 + 110 / T), {"T": (200, 900)}),
    "heavy spring": ("a*sqrt(m)", {"a": 1.0}, lambda m: np.sqrt(m + 0.05), {"m": (0.1, 2)}),
    "weak localisation": ("a+b*T", {"a": 1.0, "b": 0.1}, lambda T: 1 + 0.1 * T - 0.1 * np.log(T), {"T": (0.3, 10)}),
    "thermal lens": ("a*I*L", {"a": 1.0}, lambda I, L: I * L * (1 + 0.1 * I), {"I": (0.2, 5), "L": (0.5, 3)}),
}
TRAPS = ("plain",) * 15 + ("rare large errors",) * 7 + ("errors understated",) * 8 + ("offset or gain of an instrument",) * 12 + ("one bent instrument",) * 9 + ("drift",) * 9


def _draw(rng, ranges, n):
    out = {}
    for k, r in ranges.items():
        out[k] = np.exp(rng.uniform(math.log(r[0]), math.log(r[1]), n)) if len(r) == 3 else rng.uniform(r[0], r[1], n)
    return out


def _constants(start):
    return {k: [v, min(v / 20, v * 20), max(v / 20, v * 20)] for k, v in start.items()}


def _fitted(tool, case):
    """What the old theory gives after adjusting its constants."""
    found = tool.Case(case)
    return found.predict(found.best[0])


def deviation(tool, laws, name, seed):
    formula, start, law, ranges = laws[name]
    rng = np.random.default_rng((seed, sorted(laws).index(name)))
    n = int(rng.integers(35, 121))
    x = _draw(rng, ranges, n)
    truth = law(**x)
    case = {"name": name, "theory": formula, "parameters": _constants(start), "x": x}
    miss = (truth - _fitted(tool, {**case, "y": truth, "error": 0.01 * np.abs(truth)})) / truth
    strength = math.exp(rng.uniform(math.log(40), math.log(200)))
    noise = math.sqrt(np.sum(miss**2) / strength)
    y = truth * (1 + noise * rng.standard_normal(n))
    kind = "one instrument"
    if rng.random() < 0.5:
        many = int(rng.integers(2, 5))
        case["group"] = [f"lab {g}" for g in rng.integers(0, many, n)]
        kind = "several instruments"
        if rng.random() < 0.4:
            gain = dict(zip(sorted(set(case["group"])), 2 * noise * rng.standard_normal(many)))
            y = y + truth * np.array([gain[g] for g in case["group"]])
            kind = "several instruments with gains"
    if rng.random() < 0.3:
        case["order"] = rng.permutation(n).astype(float)
    case.update(y=y, error=np.abs(truth) * noise * (1 if rng.random() < 0.8 else rng.choice([0.6, 1.6])))
    return case, {"deviation": True, "kind": kind, "strength": strength, "noise": noise, "law": law, "ranges": ranges}


def trap(tool, laws, index, seed):
    kind = TRAPS[index]
    rng = np.random.default_rng((seed, 1000 + index))
    name = sorted(laws)[int(rng.integers(len(laws)))]
    formula, start, _, ranges = laws[name]
    n = int(rng.integers(35, 121))
    x = _draw(rng, ranges, n)
    case = {"name": f"{kind}: {name}", "theory": formula, "parameters": _constants(start), "x": x}
    truth = np.broadcast_to(tool._evaluator(formula, list(x) + list(start))(x, start), n).astype(float)
    noise = math.exp(rng.uniform(math.log(0.003), math.log(0.05)))
    e = rng.standard_normal(n)
    strength = math.exp(rng.uniform(math.log(40), math.log(200)))
    stated = 1.0
    if kind == "rare large errors":
        e = rng.standard_t(2.5, n)
    if kind == "errors understated":
        stated = rng.uniform(0.3, 0.6)
    if kind in ("offset or gain of an instrument", "one bent instrument") or (kind == "plain" and rng.random() < 0.5):
        many = int(rng.integers(3 if kind == "one bent instrument" else 2, 5))
        which = rng.integers(0, many, n)
        if kind == "offset or gain of an instrument" and rng.random() < 0.5:  # each laboratory measured its own range
            first = x[sorted(x)[0]]
            which = np.minimum((np.argsort(np.argsort(first + 0.3 * np.ptp(first) * rng.random(n))) * many) // n, many - 1)
        case["group"] = [f"lab {g}" for g in which]
        bad = which == int(rng.integers(many))
        shape = np.zeros(n)
        if kind == "offset or gain of an instrument":
            shape = bad / truth if rng.random() < 0.5 else bad.astype(float)
        elif kind == "one bent instrument":
            u = x[sorted(x)[int(rng.integers(len(x)))]]
            u = (u - u.min()) / np.ptp(u)
            shape = bad * (u**2 if rng.random() < 0.5 else np.sin(3 * u))
        if np.any(shape):
            e = e + shape * math.sqrt(strength / np.sum(shape**2))
    if kind == "drift":
        case["order"] = rng.permutation(n).astype(float)
        t = case["order"] / n
        shape = [t, t**2, np.cumsum(rng.standard_normal(n))[case["order"].astype(int)] / 5][int(rng.integers(3))]
        e = e + (shape - shape.mean()) * math.sqrt(strength / np.sum((shape - shape.mean())**2))
    case.update(y=truth * (1 + noise * e), error=np.abs(truth) * noise * stated)
    return case, {"deviation": False, "kind": kind, "strength": strength, "noise": noise}


def panel(tool, seed, development=False):
    laws = DEVELOPMENT if development else LAWS
    for name in sorted(laws):
        yield deviation(tool, laws, name, seed)
    for index in range(len(TRAPS)):
        yield trap(tool, laws, index, seed)
