"""Mean wall power of a superconducting magnet that holds a steady field.

SI units. Sources of every number are in benchmarks/COLD_COAST.md.
"""
import math
from functools import lru_cache

import numpy as np
from scipy.special import ellipe, ellipk

MU0 = 4e-7 * math.pi
WARM = 300.0

NOMINAL = {
    "tape": 0.85, "use": 0.60, "mli": 1.0, "wall": 5.0, "fibre": 4.0,
    "lift": 1.0, "contact": 1.0, "idle": 0.002, "joint": 10e-9,
}
PESSIMISTIC = {
    "tape": 0.85 * 0.75, "use": 0.60, "mli": 3.0, "wall": 15.0, "fibre": 8.0,
    "lift": 0.75, "contact": 0.3, "idle": 0.001, "joint": 50e-9,
}

# --- superconducting tape ---------------------------------------------------
WIDTH, THICK = 4e-3, 0.11e-3
# (T, B, A) for a 4 mm tape, field normal to it
TAPE = [(20, 5, 663), (20, 10, 412), (30, 2, 681), (30, 5, 448), (30, 7, 357), (50, 3, 242)]


def _fit():
    rows = np.array([[1, -t, -math.log(b)] for t, b, _ in TAPE])
    return np.linalg.lstsq(rows, np.log([a for *_, a in TAPE]), rcond=None)[0]


FIT = _fit()


def critical_current(temperature, field):
    """Amperes in one 4 mm tape, field normal to it. Fitted from 20 to 50 K, 2 to 10 T."""
    return math.exp(FIT[0] - FIT[1] * temperature - FIT[2] * math.log(max(field, 1.0)))


# --- field ------------------------------------------------------------------
def loop_field(a, z0, r, z):
    """Br, Bz of loops of radius a at z0 with 1 A, at (r, z)."""
    d = z - z0
    s = (a + r) ** 2 + d**2
    m = 4 * a * r / s
    k, e = ellipk(m), ellipe(m)
    q = (a - r) ** 2 + d**2
    f = MU0 / (2 * math.pi * np.sqrt(s))
    bz = f * (k + (a**2 - r**2 - d**2) / q * e)
    br = np.where(r > 0, f * d / np.where(r > 0, r, 1) * (-k + (a**2 + r**2 + d**2) / q * e), 0)
    return br, bz


def centre_field(a1, a2, b, j):
    return MU0 * j * b * math.log((a2 + math.hypot(a2, b)) / (a1 + math.hypot(a1, b)))


@lru_cache(maxsize=None)
def _shape(alpha, beta, n):
    """Highest field in the winding and energy, for a1 = 1 and centre field 1 T."""
    j = 1 / centre_field(1, alpha, beta, 1)
    dr, dz = (alpha - 1) / n, 2 * beta / n
    rs, zs = 1 + dr * (np.arange(n) + 0.5), -beta + dz * (np.arange(n) + 0.5)
    src_r, src_z = (x.ravel()[None, :] for x in np.meshgrid(rs, zs))
    pr, pz = (x.ravel()[:, None] for x in np.meshgrid(1 + dr * np.arange(n + 1), -beta + dz * np.arange(n // 2, n + 1)))
    br, bz = loop_field(src_r, src_z, pr, pz)
    br, bz = (x.sum(1) * j * dr * dz for x in (br, bz))
    peak = float(np.hypot(br, bz).max())
    hoop = float((np.abs(bz) * pr[:, 0]).max() * j)
    return peak, hoop


def shape(alpha, beta, n=16):
    """Interpolated in a grid of logarithms, so that a search is fast."""
    x, y = math.log(alpha - 1) * 5, math.log(beta) * 5
    i, k = math.floor(x), math.floor(y)
    u, v = x - i, y - k
    total = np.zeros(2)
    for p, wp in ((i, 1 - u), (i + 1, u)):
        for q, wq in ((k, 1 - v), (k + 1, v)):
            total += wp * wq * np.array(_shape(1 + math.exp(p / 5), math.exp(q / 5), n))
    return total


# --- heat capacity (J/kg/K) -------------------------------------------------
T_CU = [20, 30, 40, 50, 60, 80, 100, 200, 300]
C_CU = [6.7, 27, 60, 99, 137, 205, 254, 356, 385]
T_ICE = [20, 30, 40, 50, 60, 80, 100]
C_ICE = [90, 180, 270, 350, 418, 561, 676]


# --- coolers: (T, W of lift) at full power, input W, least input W ------------
COOLERS = {
    "GTLT": ([27.5, 30, 35, 50], [0, 1, 3, 9], 240, 70),
    "GT": ([35, 77, 150, 300], [0, 16, 37, 37], 240, 70),
    "MT": ([40, 77, 150, 300], [0, 5, 11.5, 11.5], 80, 30),
}
SUPPLY = 0.85
STANDBY = 0.3
FAN = 10.0


def lift(cooler, temperature, data):
    t, q, *_ = COOLERS[cooler]
    if temperature > t[-1]:
        t, q, *_ = COOLERS["GT"]
    return data["lift"] * float(np.interp(temperature, t, q))


def restart_energy(cooler, temperature, mass=0.3):
    """Joules at the wall to cool the bare cold tip and its block from room temperature."""
    grid = np.linspace(temperature, WARM, 60)
    mid, step = (grid[1:] + grid[:-1]) / 2, grid[1] - grid[0]
    seconds = sum(mass * np.interp(t, T_CU, C_CU) * step / max(lift(cooler, t, NOMINAL), 0.3) for t in mid)
    return seconds * (COOLERS[cooler][2] / SUPPLY + FAN)


# --- the whole device -------------------------------------------------------
def coil(x, field, hole, data, hot):
    """x: a2-a1, b, shells in the hole. Returns the coil or None if it cannot be made."""
    build, b, shells = x
    a1 = hole / 2 + 1e-3 + 1.5e-3 * (1 + shells) + 1.5e-3   # wall, gaps, former
    a2 = a1 + build
    j = field / centre_field(a1, a2, b, 1)
    peak, hoop = shape(a2 / a1, b / a1)
    peak, stress = peak * field, hoop * field**2
    fill = (4.0 / 4.3) * 0.95
    current = j * WIDTH * THICK / fill
    allowed = data["use"] * data["tape"] * critical_current(hot, peak)
    volume = math.pi * (a2**2 - a1**2) * 2 * b
    return {
        "a1": a1, "a2": a2, "b": b, "j": j, "peak": peak, "stress": stress / fill,
        "current": current, "allowed": allowed, "mass": 8900 * volume * 0.95,
        "tape_m": volume * fill / (WIDTH * THICK), "pancakes": max(2, round(2 * b / 4.3e-3)),
    }


def leaks(c, hole, layers, shells, ice, data, face):
    """Watts that reach the cold mass, by cause."""
    ice_length = ice / (920 * math.pi * (c["a2"] ** 2 - c["a1"] ** 2)) if ice else 0
    length = 2 * c["b"] + ice_length + 0.01
    t = layers / 1000  # 10 layers per cm
    r = c["a2"] + 3e-3 + t / 2
    outer = 2 * math.pi * r * (length + t) + 2 * math.pi * r**2
    mass = c["mass"] + 1.15 * ice + 0.5
    fibre = 2 * 2 * 5 * 9.81 * mass / 600e6
    return {
        "insulation": data["mli"] * 30 / layers * outer,
        "hole": data["wall"] / (1 + shells) * 2 * math.pi * (hole / 2 + 1e-3) * (length + 2 * t),
        "supports": fibre * data["fibre"] * 255 / 0.1,
        "wires": 0.010,
        "joints": 4 * data["joint"] * c["pancakes"] * c["current"] ** 2,
        "cooler joint": face,
    }, mass


def duty(leak, t1, t2, copper, ice, cooler, data, restart, face_resistance=True):
    """Mean wall power of a cooler that brings the mass from t2 to t1 and then stops."""
    grid = np.linspace(t1, t2, 9)
    mid, step = (grid[1:] + grid[:-1]) / 2, grid[1] - grid[0]
    stored = on = 0.0
    for t in mid:
        heat = (copper * np.interp(t, T_CU, C_CU) + ice * np.interp(t, T_ICE, C_ICE)) * step
        low, high = 0.0, lift(cooler, t, data)
        for _ in range(30):                       # tip is colder than the magnet
            q = (low + high) / 2
            low, high = (q, high) if q < lift(cooler, t - q / data["contact"], data) else (low, q)
        if low <= 1.2 * leak:
            return None
        stored += heat
        on += heat / (low - leak)
    off = stored / leak
    joules = on * (COOLERS[cooler][2] / SUPPLY + FAN) + (restart_energy(cooler, t1) / data["lift"] if restart else 0)
    return {"power": joules / (on + off) + STANDBY, "on_h": on / 3600, "off_h": off / 3600}


def steady(leak, temperature, cooler, data):
    """A cooler that never stops. Its fan is not counted, in favour of this rival."""
    full, idle = lift(cooler, temperature - leak / data["contact"], data), data["idle"] * (WARM - temperature)
    if full < leak:
        return None
    top, least = COOLERS[cooler][2:]
    return max(least, top * (leak + idle) / (full + idle)) / SUPPLY + STANDBY


BOUNDS = [(3e-3, 90e-3), (8e-3, 150e-3), (0, 3), (15, 60), (0, 12), (30, 48), (1, 18)]


def evaluate(x, field, hole, data, kind, cooler):
    """x: build, half length, shells, layers, ice, coldest T, swing. Returns (power, detail).

    kind: "coast" takes the cooler away between runs, "cycle" leaves it joined,
    "steady" never stops, "leads" is steady with permanent current leads.
    """
    build, b, shells, layers, ice, t1, swing = x
    shells = int(round(shells))
    still = kind in ("steady", "leads")
    hot = t1 if still else t1 + swing
    ice = 0.0 if still else ice
    c = coil((build, b, shells), field, hole, data, hot)
    bad = max(0, c["current"] / c["allowed"] - 1) + max(0, c["stress"] / 400e6 - 1)
    if bad:
        return 1e4 * (1 + bad), None
    face = 0.015 * data["wall"] / 5 if kind == "coast" else (data["idle"] * (WARM - hot) if kind == "cycle" else 0)
    parts, mass = leaks(c, hole, layers, shells, ice, data, face)
    if kind == "leads":
        parts["leads"] = 2 * 0.045 * c["current"]
    leak = sum(parts.values())
    if still:
        power = steady(leak, t1, cooler, data)
        run = {"power": power}
    else:
        run = duty(leak, t1, hot, c["mass"] + 0.5, ice, cooler, data, kind == "coast")
        power = run and run["power"]
    if power is None:
        return 5e3 + leak, None
    return power, {**c, **run, "leak": leak, "parts": parts, "cold_mass": mass, "ice": ice,
                   "shells": shells, "layers": layers, "t1": t1, "t2": hot, "cooler": cooler, "kind": kind}
