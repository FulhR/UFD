"""Mean wall power of a superconducting magnet that holds a steady field.

SI units. Sources of every number are in benchmarks/COLD_COAST.md.
"""
import math
from bisect import bisect_right
from functools import lru_cache

import numpy as np
from scipy.special import ellipe, ellipk

MU0 = 4e-7 * math.pi
WARM = 300.0

NOMINAL = {
    "tape": 0.85, "use": 0.60, "mli": 1.0, "wall": 5.0, "fibre": 4.0,
    "lift": 1.0, "contact": 1.0, "idle": 0.002, "joint": 10e-9,
    "fluid": 3.0, "tubes": 1.0,
}
PESSIMISTIC = {
    "tape": 0.85 * 0.75, "use": 0.60, "mli": 3.0, "wall": 15.0, "fibre": 8.0,
    "lift": 0.75, "contact": 0.3, "idle": 0.001, "joint": 50e-9,
    "fluid": 1.0, "tubes": 2.0,
}

# --- superconducting tape ---------------------------------------------------
WIDTH, THICK = 4e-3, 0.11e-3
# (T, B, A) for a 4 mm tape, field normal to it
TAPE = [(20, 5, 663), (20, 10, 412), (30, 2, 681), (30, 5, 448), (30, 7, 357), (50, 3, 242)]


def interp(x, xs, ys):
    """Straight lines between points, constant outside. Faster than NumPy for one number."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = bisect_right(xs, x)
    return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - xs[i - 1]) / (xs[i] - xs[i - 1])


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


def shape(alpha, beta, n=32):
    """Interpolated in a grid of logarithms, so that a search is fast."""
    x, y = math.log(alpha - 1) * 5, math.log(beta) * 5
    i, k = math.floor(x), math.floor(y)
    u, v = x - i, y - k
    peak = hoop = 0.0
    for p, wp in ((i, 1 - u), (i + 1, u)):
        for q, wq in ((k, 1 - v), (k + 1, v)):
            one, two = _shape(1 + math.exp(p / 5), math.exp(q / 5), n)
            peak += wp * wq * one
            hoop += wp * wq * two
    return peak, hoop


# --- heat capacity (J/kg/K) -------------------------------------------------
T_CU = [20, 30, 40, 50, 60, 80, 100, 200, 300]
C_CU = [6.7, 27, 60, 99, 137, 205, 254, 356, 385]
T_ICE = [20, 30, 40, 50, 60, 80, 100, 200]
C_ICE = [90, 180, 270, 350, 418, 561, 676, 1170]
T_AL = [50, 100, 150, 200, 300]
C_AL = [142, 481, 684, 797, 902]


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
    return data["lift"] * float(interp(temperature, t, q))


def restart_energy(cooler, temperature, mass=0.3, start=WARM):
    """Joules at the wall to cool the bare cold tip and its block from a starting temperature."""
    grid = np.linspace(temperature, start, 60)
    mid, step = (grid[1:] + grid[:-1]) / 2, grid[1] - grid[0]
    seconds = sum(mass * interp(t, T_CU, C_CU) * step / max(lift(cooler, t, NOMINAL), 0.3) for t in mid)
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
        "insulation": blanket(layers, WARM, 45.0, data) * outer,
        "hole": data["wall"] / (1 + shells) * 2 * math.pi * (hole / 2 + 1e-3) * (length + 2 * t),
        "supports": fibre * data["fibre"] * 255 / 0.1,
        "wires": 0.010,
        "joints": 4 * data["joint"] * c["pancakes"] * c["current"] ** 2,
        "cooler joint": face,
    }, mass


def heat_flow(cooler, temperature, data, joint=None, freezes=0.0):
    """Watts that the cooler takes from a body through the pressed joint: its tip is colder."""
    joint = joint or data["contact"]
    low, high = 0.0, min(lift(cooler, temperature, data), max(0.0, joint * (temperature - freezes)))
    for _ in range(16):
        q = (low + high) / 2
        low, high = (q, high) if q < lift(cooler, temperature - q / joint, data) else (low, q)
    return low


def cooling_time(cooler, t1, t2, capacity, leak, data, steps=5, joint=None, freezes=0.0):
    """(J stored, s of cooler) to bring a body from t2 to t1, or None if it cannot."""
    step = (t2 - t1) / steps
    stored = seconds = 0.0
    for i in range(steps):
        t = t1 + (i + 0.5) * step
        q = heat_flow(cooler, t, data, joint, freezes)
        if q <= 1.2 * leak:
            return None
        heat = capacity(t) * step
        stored, seconds = stored + heat, seconds + heat / (q - leak)
    return stored, seconds


def wall(cooler):
    return COOLERS[cooler][2] / SUPPLY + FAN


def duty(leak, t1, t2, copper, ice, cooler, data, restart):
    """Mean wall power of a cooler that brings the mass from t2 to t1 and then stops."""
    run = cooling_time(cooler, t1, t2, lambda t: copper * interp(t, T_CU, C_CU) + ice * interp(t, T_ICE, C_ICE),
                       leak, data)
    if run is None:
        return None
    off = run[0] / leak
    joules = run[1] * wall(cooler) + (restart_energy(cooler, t1) / data["lift"] if restart else 0)
    return {"power": joules / (run[1] + off) + STANDBY, "on_h": run[1] / 3600, "off_h": off / 3600}


def steady(leak, temperature, cooler, data):
    """A cooler that never stops. Its fan is not counted, in favour of this rival."""
    full, idle = lift(cooler, temperature - leak / data["contact"], data), data["idle"] * (WARM - temperature)
    if full < leak:
        return None
    top, least = COOLERS[cooler][2:]
    return max(least, top * (leak + idle) / (full + idle)) / SUPPLY + STANDBY


BOUNDS = [(3e-3, 90e-3), (8e-3, 150e-3), (0, 3), (15, 60), (0, 12), (30, 65), (1, 18)]


def evaluate(x, field, hole, data, kind, cooler):
    """x: build, half length, shells, layers, ice, coldest T, swing. Returns (power, detail).

    kind: "coast" takes the cooler away between runs, "cycle" leaves it joined,
    "steady" never stops, "leads" is steady with permanent current leads.
    """
    build, b, shells, layers, ice, t1, swing = map(float, x)
    shells = int(round(shells))
    still = kind in ("steady", "leads")
    hot = t1 if still else t1 + swing
    ice = 0.0 if still else ice
    c = coil((build, b, shells), field, hole, data, hot)
    bad = max(0, (hot - 50) / 10) if not still else max(0, (hot - 65) / 10)   # end of the tape data
    bad += max(0, c["current"] / c["allowed"] - 1) + max(0, c["stress"] / 400e6 - 1)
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


# --- one cooler that visits two bodies by turns: a cold shield and then the coil -----------
def blanket(layers, hot, cold, data):
    """W/m2 through 10 layers/cm. Modified Lockheed equation, times 3 to give the 1 W/m2 of the LHC."""
    mean = (hot + cold) / 2
    solid = 2.4e-4 * (0.017 + 7e-6 * (800 - mean) + 0.0228 * math.log(mean)) * 10**2.63 * (hot - cold)
    light = 5.39e-10 * 0.031 * (hot**4.67 - cold**4.67)
    return 3 * data["mli"] * (solid + light) / layers


VISIT_BOUNDS = [(3e-3, 90e-3), (8e-3, 150e-3), (15, 60), (3, 20), (0, 12), (0, 12), (30, 49), (1, 18), (80, 190), (0, 3)]


ARGON, NEON = 83.8, 24.6        # K, they freeze
NEON_TOP = 43.5                 # K, close to its critical point


def visit(x, field, hole, data, cooler, link="leaves"):
    """link: the cooler "leaves", is "parked" on the shield, or is joined by two "fluids".
    x: build, half length, outer layers, inner layers, ice of the coil, ice of the shield,
    coldest T of the coil, its swing, warmest T of the shield, floating shells in the hole. Returns (power, detail)."""
    build, b, outer, inner, ice, shield_ice, t1, swing, ts2, shells = map(float, x)
    shells = int(round(shells))
    hot = t1 + swing
    # hole: wall 1 mm, gap 1.5 for each floating shell and one more, shield 1, gap 1.5, former 1.5
    c = coil((build, b, 1 + shells), field, hole, data, hot)
    bad = max(0, (hot - 50) / 10) + max(0, c["current"] / c["allowed"] - 1) + max(0, c["stress"] / 400e6 - 1)
    if link == "fluids":
        bad += max(0, (hot - NEON_TOP) / 10)
    if bad:
        return 1e4 * (1 + bad), None
    joint = data["fluid"] if link == "fluids" else data["contact"]
    ice_length = ice / (920 * math.pi * (c["a2"] ** 2 - c["a1"] ** 2))
    length = 2 * b + ice_length + 0.01
    r1 = c["a2"] + 3e-3 + inner / 2000
    cold_area = 2 * math.pi * r1 * (length + inner / 1000) + 2 * math.pi * r1**2
    rs = c["a2"] + 5e-3 + inner / 1000
    ls = length + 2 * inner / 1000 + 4e-3
    ro = rs + outer / 2000
    warm_area = 2 * math.pi * ro * (ls + outer / 1000) + 2 * math.pi * ro**2
    shield_area = 2 * math.pi * rs * ls + 2 * math.pi * rs**2
    shield = 2700 * 1e-3 * shield_area
    mass = c["mass"] + 1.15 * ice + 0.5
    total = mass + shield + 1.15 * shield_ice
    fibre = 2 * 2 * 5 * 9.81 / 600e6 * data["fibre"] / 0.05       # half of the length on each side
    glow = (ts2 / WARM) ** 4
    cold = {
        "insulation": blanket(inner, ts2, t1, data) * cold_area,
        "hole": data["wall"] * glow * 2 * math.pi * (hole / 2 + 3.5e-3 + 1.5e-3 * shells) * length,
        "supports": fibre * mass * (ts2 - t1),
        "wires": 0.010 * (ts2 - t1) / 255 * 2,
        "joints": 4 * data["joint"] * c["pancakes"] * c["current"] ** 2,
        "cooler joint": {"leaves": 0.003 * data["wall"] / 5, "parked": 0.001 * data["wall"] / 5,
                         "fluids": data["tubes"] * 1.6e-6 * 7.4 * (ts2 - t1) / 0.10}[link],
    }
    leak = sum(cold.values())
    run = cooling_time(cooler, t1, hot, lambda t: (c["mass"] + 0.5) * interp(t, T_CU, C_CU) + ice * interp(t, T_ICE, C_ICE),
                       leak, data, 5, joint, NEON if link == "fluids" else 0.0)
    if run is None:
        return 5e3 + leak, None
    period = run[0] / leak + run[1]
    ts1 = ts2
    for _ in range(4):                            # the shield warms from ts1 to ts2 in one period
        warm = {
            "insulation": blanket(outer, WARM, ts1, data) * warm_area,
            "hole": data["wall"] / (1 + shells) * 2 * math.pi * (hole / 2 + 1e-3) * (ls + 2 * outer / 1000),
            "supports": fibre * total * (WARM - ts1),
            "wires": 0.010 * (WARM - ts1) / 255 * 2,
            "cooler joint": {"leaves": 0.015 * data["wall"] / 5, "parked": data["idle"] * (WARM - ts1),
                             "fluids": data["tubes"] * 3.5e-6 * 12.8 * (WARM - ts1) / 0.15}[link],
        }
        leak_s = sum(warm.values())
        mid = (ts1 + ts2) / 2
        capacity = shield * interp(mid, T_AL, C_AL) + shield_ice * interp(mid, T_ICE, C_ICE)
        ts1 = max(60.0, ts2 - leak_s * period / capacity)
    if ts2 - leak_s * period / capacity < 60:
        return 4e3 + leak_s * period / capacity, None
    first = cooling_time(cooler, ts1, ts2, lambda t: shield * interp(t, T_AL, C_AL) + shield_ice * interp(t, T_ICE, C_ICE),
                         leak_s, data, 5, joint, ARGON if link == "fluids" else 0.0)
    if first is None:
        return 5e3 + leak_s, None
    start = restart_energy(cooler, t1, start=ts1 if link == "parked" else WARM) / data["lift"]
    joules = (run[1] + first[1]) * wall(cooler) + start
    return joules / period + STANDBY, {
        **c, "power": joules / period + STANDBY, "leak": leak, "parts": cold, "shield_leak": leak_s,
        "shield_parts": warm, "period_h": period / 3600, "on_h": run[1] / 3600, "shield_on_h": first[1] / 3600,
        "start_share": start / joules, "cold_mass": mass, "mass_inside": total, "ice": ice, "shield_ice": shield_ice,
        "shells": shells, "outer": outer, "inner": inner, "t1": t1, "t2": hot, "ts1": ts1, "ts2": ts2, "cooler": cooler, "kind": "visit", "link": link,
        "outside": [ro + outer / 2000 + 5e-3, ls + 2 * outer / 1000 + 10e-3]}
