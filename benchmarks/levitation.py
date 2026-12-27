"""A body that floats at room temperature without power, air or cooling, as far as possible from everything that holds it.

Fixed magnets carry a small magnet inside the floating body. Magnets alone cannot hold it (Earnshaw), so the body also has a disc of
pyrolytic graphite, which every field pushes away weakly. Everything has the same vertical axis.

  python -m benchmarks.levitation check

Lengths in mm, fields in tesla, masses in grams, stiffness in N/m.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit

MU0 = 4e-7 * math.pi
G = 9.81
BR = 1.45               # T, N52
RECOIL = 0.05           # susceptibility of the fixed magnets: they attract the floating magnet
MAGNET = 7.5e-3         # g/mm3
GRAPHITE = 2.2e-3
ROD = 1.6e-3            # carbon fibre, radius of 1 mm
CHI_Z, CHI_R = 45e-5, 8.5e-5  # pyrolytic graphite across and along its layers (Simon and Geim, 2001)
PAYLOAD = 1.0           # g
RADIUS, HALF = 50.0, 75.0  # the whole device fits in a cylinder of 100 mm by 150 mm
STIFF_Z, STIFF_X = 5.0, 2.5  # least stiffness for each newton of weight, 1/m
ORDER = 8
STEP = 0.5              # mm, for derivatives in height


@njit(cache=True)
def _loops(rings, n, gx, gw):
    """Fixed magnets as loops of magnetic charge: radius, height, charge (T mm2, the 2 pi r included).

    A magnet: inner and outer radius, lower and upper height, and its magnetization along the axis (T).
    """
    out = []
    for i in range(rings.shape[0]):
        r1, r2, z1, z2, ax = rings[i]
        for a in range(n):
            r = (r1 + r2) / 2 + (r2 - r1) / 2 * gx[a]
            w = gw[a] * (r2 - r1) / 2 * 2 * math.pi
            out.append((r, z2, ax * w * r))
            out.append((r, z1, -ax * w * r))
    return out


@njit(cache=True)
def _field(loops, r, z):
    """Br and Bz (T) of the loops at a point off the axis."""
    br = bz = 0.0
    for a, h, q in loops:
        d = z - h
        p2 = (a + r) ** 2 + d * d
        m2 = (a - r) ** 2 + d * d
        x, y, c, s, f = 1.0, math.sqrt(m2 / p2), 0.0, 1 - m2 / p2, 0.5
        s *= 0.5
        while abs(x - y) > 1e-9:
            x, y, c = (x + y) / 2, math.sqrt(x * y), (x - y) / 2
            f *= 2
            s += f * c * c
        k = math.pi / 2 / x
        e = k * (1 - s)
        g = q / (2 * math.pi ** 2 * math.sqrt(p2))
        bz += g * d * e / m2
        br += g / (2 * r) * (k - (a * a - r * r + d * d) / m2 * e)
    return br, bz


@njit(cache=True)
def _axis(loops, z, order):
    """Coefficients of the potential (T mm) around a point of the axis: sum of a_n r^n Pn."""
    out = np.zeros(order + 1)
    for a, h, q in loops:
        d = h - z
        s = math.sqrt(a * a + d * d)
        c, p0, p1, f = d / s, 1.0, d / s, q / (4 * math.pi * s)
        for n in range(order + 1):
            out[n] += p0 * f
            f /= s
            p0, p1 = p1, ((2 * n + 3) * c * p1 - (n + 1) * p0) / (n + 2)
    return out


@njit(cache=True)
def _samples(loops, a, t, n, gx):
    """Field of one magnet in the disc, with its first three derivatives in height."""
    out = np.zeros((n, n, 2, 4))
    f = np.zeros((2, 5))
    for i in range(n):
        for j in range(n):
            for k in range(5):
                f[0, k], f[1, k] = _field(loops, a / 2 * (1 + gx[i]), t / 2 * gx[j] + (k - 2) * STEP)
            for c in range(2):
                out[i, j, c, 0] = f[c, 2]
                out[i, j, c, 1] = (f[c, 0] - 8 * f[c, 1] + 8 * f[c, 3] - f[c, 4]) / (12 * STEP)
                out[i, j, c, 2] = (-f[c, 0] + 16 * f[c, 1] - 30 * f[c, 2] + 16 * f[c, 3] - f[c, 4]) / (12 * STEP ** 2)
                out[i, j, c, 3] = (-f[c, 0] + 2 * f[c, 1] - 2 * f[c, 3] + f[c, 4]) / (2 * STEP ** 3)
    return out


@njit(cache=True)
def _graphite(field, a, t, n, gx, gw):
    """Force up (N), stiffness in height and sideways (N/m), of tilt (N m) and the crossed one (N) of a disc centred at the origin."""
    force = kz = kx = tilt = cross = 0.0
    more = CHI_Z - CHI_R
    for i in range(n):
        r = a / 2 * (1 + gx[i])
        for j in range(n):
            z = t / 2 * gx[j]
            w = gw[i] * a / 2 * gw[j] * t / 2 * 2 * math.pi * r
            br, r_z, r_zz = field[i, j, 0, 0], field[i, j, 0, 1], field[i, j, 0, 2]
            bz, z_z, z_zz = field[i, j, 1, 0], field[i, j, 1, 1], field[i, j, 1, 2]
            force -= w * (CHI_Z * bz * z_z + CHI_R * br * r_z)
            kz += w * (CHI_Z * (z_z * z_z + bz * z_zz) + CHI_R * (r_z * r_z + br * r_zz))
            # the field has no divergence and no curl, which gives the derivatives in the radius
            z_r, z_rz, r_r = r_z, r_zz, -z_z - br / r
            z_rr = -z_zz - z_r / r
            r_rz, r_rr = z_rr, -z_rz - r_r / r + br / r ** 2
            p, p_r = br / r, r_r / r - br / r ** 2  # Bx = x p, By = y p
            p_rr = r_rr / r - 2 * r_r / r ** 2 + 2 * br / r ** 3
            p_z, p_zz, p_rz = r_z / r, r_zz / r, r_rz / r - r_z / r ** 2
            for m in range(3):  # enough angles to be exact
                x, y = r * math.cos((m + 0.5) * math.pi / 6), r * math.sin((m + 0.5) * math.pi / 6)
                v = w / 3
                u, u2 = x / r, 1 / r - x * x / r ** 3
                q_x, q_xx, q_xz = p_r * u, p_rr * u * u + p_r * u2, p_rz * u
                rows = ((x * p, p + x * q_x, 2 * q_x + x * q_xx, x * p_z, p_z + x * q_xz, x * p_zz),
                        (y * p, y * q_x, y * q_xx, y * p_z, y * q_xz, y * p_zz),
                        (bz, z_r * u, z_rr * u * u + z_r * u2, z_z, z_rz * u, z_zz))
                turned = 0.0
                for k in range(3):
                    g, g_x, g_xx, g_z, g_xz, g_zz = rows[k]
                    l1 = z * g_x - x * g_z  # turning the point around the origin
                    l2 = z * z * g_xx - 2 * x * z * g_xz + x * x * g_zz - x * g_x - z * g_z
                    l_x = z * g_xx - x * g_xz  # turned first, then moved
                    kx += v * CHI_R * (g_x * g_x + g * g_xx)
                    tilt += v * CHI_R * (l1 * l1 + g * l2)
                    cross += v * CHI_R * (g_x * l1 + g * l_x)
                    if k == 0:
                        first, first_x, first_l = g, g_x, l1
                    if k == 2:  # the layers turn too
                        turned = first + l1
                        kx += v * more * (g_x * g_x + g * g_xx)
                        tilt += v * more * (turned * turned + g * (2 * first_l + l2 - g))
                        cross += v * more * (g_x * turned + g * (first_x + l_x))
    return force * 1e-6 / MU0, kz * 1e-3 / MU0, kx * 1e-3 / MU0, tilt * 1e-9 / MU0, cross * 1e-6 / MU0


@njit(cache=True)
def _recoil(rings, z, n, gx, gw):
    """The same for a vertical dipole of 1 A m2 at a point of the axis, because the fixed magnets are slightly permeable and attract it."""
    out = np.zeros(5)
    for i in range(rings.shape[0]):
        r1, r2, z1, z2 = rings[i, :4]
        for a in range(n):
            r = (r1 + r2) / 2 + (r2 - r1) / 2 * gx[a]
            for b in range(n):
                d = (z1 + z2) / 2 + (z2 - z1) / 2 * gx[b] - z
                w = gw[a] * (r2 - r1) / 2 * gw[b] * (z2 - z1) / 2 * 2 * math.pi * r
                s = r * r + d * d
                f = 4 * d * d + r * r  # the square of the field is f / s^4
                zz = 8 / s ** 4 - 128 * d * d / s ** 5 - 8 * f / s ** 5 + 80 * d * d * f / s ** 6
                out[0] -= w * (8 * d / s ** 4 - 8 * d * f / s ** 5)
                out[1] -= w * zz
                out[2] -= w * (36 / s ** 4 + 72 * d * d / s ** 5 - zz) / 2
                out[3] -= w * 6 * (r * r / 2 - d * d) / s ** 4
                out[4] += w * 6 * d * (1 / s ** 4 - 4 * r * r / s ** 5)
    return out * RECOIL * MU0 / (32 * math.pi ** 2) * np.array([1e12, 1e15, 1e15, 1e9, 1e12])


@njit(cache=True)
def _moments(r, h, order, gx, gw):
    """Multipoles (T mm3 and up) of an axial magnet of 1 T around its centre."""
    out = np.zeros(order + 1)
    for a in range(gx.size):
        x = r / 2 * (1 + gx[a])
        w = gw[a] * r / 2 * 2 * math.pi * x
        s = math.sqrt(x * x + h * h / 4)
        c, p0, p1, f = h / 2 / s, 1.0, h / 2 / s, 1.0
        for n in range(order + 1):
            if n % 2:
                out[n] += 2 * w * p0 * f
            f *= s
            p0, p1 = p1, ((2 * n + 3) * c * p1 - (n + 1) * p0) / (n + 2)
    return out


@njit(cache=True)
def _distance(a, b):
    dr = max(a[0] - b[1], b[0] - a[1], 0.0)
    dz = max(a[2] - b[3], b[2] - a[3], 0.0)
    return math.sqrt(dr * dr + dz * dz)


@njit(cache=True)
def _parts(floater, rings, n, gx, gw, m, hx):
    """What each fixed magnet gives: its field in the disc, its potential around the small magnet and its pull on it."""
    a, t, zm, slim = floater
    count = rings.shape[0]
    fields, pots, pulls = np.zeros((count, m, m, 2, 4)), np.zeros((count, ORDER + 4)), np.zeros((count, 5))
    for i in range(count):
        one = rings[i:i + 1]
        loops = _loops(one, n, gx, gw)
        fields[i] = _samples(loops, a, t, m, hx)
        pots[i] = _axis(loops, zm, ORDER + 3)
        pulls[i] = _recoil(one, zm, n, gx, gw)
    return fields, pots, pulls


@njit(cache=True)
def _study(floater, rings, total, pot, pull, m, hx, hw, fx, fw, br, payload, fixed):
    """floater: radius and thickness of the graphite, height of the small magnet, its height divided by its diameter.

    Returns: gap, volume of the small magnet, weight (N), stiffness in height, sideways with free tilt, of tilt, field at the magnet, overlap.
    A volume of zero means that nothing can carry the weight. With a fixed volume, the ballast is changed instead until the body balances.
    """
    a, t, zm, slim = floater
    out = np.zeros(8)
    for i in range(rings.shape[0]):
        for j in range(i):
            p, q = rings[i], rings[j]
            u, v = max(p[0], q[0]), min(p[1], q[1])
            hh = min(p[3], q[3]) - max(p[2], q[2])
            if v > u and hh > 0:
                out[7] += math.pi * (v * v - u * u) * hh
    fg, kz, kx, kt, kc = _graphite(total, a, t, m, hx, hw)
    graphite, rod = math.pi * a * a * t * GRAPHITE, math.pi * max(0.0, abs(zm) - t / 2) * ROD
    base = (graphite + rod + payload) * 1e-3 * G - fg
    sign = -1.0 if pot[2] > 0 else 1.0  # polarity that is pushed up
    vol = fixed
    q = np.zeros(ORDER + 1)
    for _ in range(12):  # volume of the small magnet that carries everything
        r = (max(vol, 1.0) / (2 * math.pi * slim)) ** (1 / 3)
        q = _moments(r, 2 * r * slim, ORDER, fx, fw)
        lift = 0.0
        for k in range(ORDER + 1):
            lift -= sign * br * (k + 1) * pot[k + 1] * q[k] * 1e-6 / MU0
        per = lift / max(vol, 1.0) + pull[0] * max(vol, 1.0) * (br / MU0 * 1e-9) ** 2 - MAGNET * 1e-3 * G
        if per <= 0:
            return out
        if fixed > 0:
            payload += (per * vol - base) / G * 1e3
            break
        new = base / per
        if abs(new - vol) < 1e-7 * new:
            break
        vol = new
    if vol <= 0:
        return out
    r = (vol / (2 * math.pi * slim)) ** (1 / 3)
    zz = tilt = cross = lift = 0.0
    for k in range(ORDER + 1):
        c = sign * br * q[k] / MU0
        lift -= c * (k + 1) * pot[k + 1] * 1e-6
        zz += c * (k + 1) * (k + 2) * pot[k + 2] * 1e-3
        tilt -= c * k * (k + 1) / 2 * pot[k] * 1e-9
        cross -= c * k * (k + 1) / 2 * pot[k + 1] * 1e-6
    xx = -zz / 2
    m = br / MU0 * vol * 1e-9
    lift += pull[0] * m * m
    zz += pull[1] * m * m
    xx += pull[2] * m * m
    tilt += pull[3] * m * m
    cross += pull[4] * m * m
    mass = graphite + rod + payload + MAGNET * vol
    com = (rod * zm / 2 + MAGNET * vol * zm) / mass
    d, e = (zm - com) * 1e-3, -com * 1e-3
    total = xx + kx
    mixed = cross + d * xx + kc + e * kx
    turn = tilt + 2 * d * cross + d * d * xx + lift * d + kt + 2 * e * kc + e * e * kx + fg * e
    gap = 1e9
    parts = ((0.0, a, -t / 2, t / 2), (0.0, 1.0, min(0.0, zm), max(0.0, zm)), (0.0, r, zm - r * slim, zm + r * slim))
    for i in range(rings.shape[0]):
        w = (rings[i, 0], rings[i, 1], rings[i, 2], rings[i, 3])
        for p in parts:
            gap = min(gap, _distance(p, w))
    out[7] += 100 * max(0.0, abs(zm) + r * slim - HALF, r - RADIUS)
    out[0], out[1], out[2], out[3] = gap, vol, mass * 1e-3 * G, zz + kz
    out[4] = total - mixed * mixed / turn if turn > 0 else -1e3
    out[5], out[6] = turn, -pot[1] * sign
    return out


_G = {n: np.polynomial.legendre.leggauss(n) for n in (4, 6, 8, 10, 12, 16, 24)}


def _prepare(floater, rings, mesh):
    nodes = min(_G, key=lambda k: (k < mesh - 2, k))
    return np.asarray(floater, float), np.asarray(rings, float), mesh, *_G[mesh], nodes, *_G[nodes], *_G[8]


@njit(cache=True)
def _all(floater, rings, n, gx, gw, m, hx, hw, fx, fw, br, payload, fixed):
    fields, pots, pulls = _parts(floater, rings, n, gx, gw, m, hx)
    return _study(floater, rings, fields.sum(0), pots.sum(0), pulls.sum(0), m, hx, hw, fx, fw, br, payload, fixed)


def study(floater, rings, mesh=6, br=BR, payload=PAYLOAD, fixed=0.0):
    return _all(*_prepare(floater, rings, mesh), br, payload, fixed)


@njit(cache=True)
def _score(floater, rings, n, gx, gw, m, hx, hw, fx, fw, br, payload, strength, place):
    fields, pots, pulls = _parts(floater, rings, n, gx, gw, m, hx)
    total, pot, pull = fields.sum(0), pots.sum(0), pulls.sum(0)
    s = _study(floater, rings, total, pot, pull, m, hx, hw, fx, fw, br, payload, 0.0)
    if s[1] <= 0 or s[0] <= 0:  # nothing carries it, or it touches
        return 0.0, 0.0, 0.0
    z = x = 0.0
    moved_field, moved_pot = np.zeros_like(total), np.zeros_like(pot)
    for i in range(rings.shape[0] if strength + place > 0 else 0):  # each magnet a little stronger, or a little higher
        e = _study(floater, rings, total + strength * fields[i], pot + strength * pots[i], pull, m, hx, hw, fx, fw, br, payload, s[1])
        moved_field[..., :3] = total[..., :3] - place * fields[i][..., 1:]
        for k in range(ORDER + 3):
            moved_pot[k] = pot[k] - place * (k + 1) * pots[i, k + 1]
        h = _study(floater, rings, moved_field, moved_pot, pull, m, hx, hw, fx, fw, br, payload, s[1])
        if e[1] <= 0 or h[1] <= 0:
            return 0.0, 0.0, 0.0
        z += (e[3] / e[2] - s[3] / s[2]) ** 2 + (h[3] / h[2] - s[3] / s[2]) ** 2
        x += (e[4] / e[2] - s[4] / s[2]) ** 2 + (h[4] / h[2] - s[4] / s[2]) ** 2
    z, x = s[3] / s[2] - 2 * math.sqrt(z), s[4] / s[2] - 2 * math.sqrt(x)
    missing = max(0.0, STIFF_Z - z) + max(0.0, STIFF_X - x) + s[7] / 100
    return s[0] / (1 + 20 * missing), z, x


def score(floater, rings, mesh=6, br=BR, payload=PAYLOAD, errors=(0.01, 0.2), full=False):
    """The free gap (mm), reduced for each broken rule so strongly that breaking one never pays.

    The stiffness must remain after errors in the strength (part of one) and in the height (mm) of each fixed magnet, at two standard
    deviations, once the ballast has been adjusted.
    """
    out = _score(*_prepare(floater, rings, mesh), br, payload, *errors)
    return out if full else out[0]


# ------------------------------------------------------------ what UFD receives

NUMBERS = 12  # a simple rival: the body and two fixed magnets with every number free, or anything else with 12 numbers


def build(parts):
    """The body and the fixed magnets of a list of parts."""
    bodies = [v for k, v in parts if k == "body"]
    if len(bodies) != 1 or len(parts) < 2:
        raise ValueError("one body and at least one fixed magnet")
    rings = []
    for kind, v in parts:
        if kind != "body":
            outer, hole, middle, height = v
            low, high = max(-HALF, middle - height / 2), min(HALF, middle + height / 2)
            if outer * (1 - hole) < 2 or high - low < 2:
                raise ValueError("magnets need walls of 2 mm")
            rings.append([outer * hole, outer, low, high, BR if kind == "up" else -BR])
    return bodies[0], rings


def question(payload):
    ring = {"outer": [4, RADIUS], "hole": [0, 0.95, 0], "middle": [-HALF, HALF], "height": [2, 2 * HALF]}

    def on_axis():
        loops = _loops(np.array([[0, 20, -10, 10, BR]]), 12, *_G[12])
        return -_axis(loops, 30.0, 2)[1]
    exact = BR / 2 * (40 / math.hypot(40, 20) - 20 / math.hypot(20, 20))

    def score_of(parts, mesh, **k):
        return score(*build(parts), mesh=int(mesh), payload=payload, **k)
    def terms(parts, mesh, errors=(0.01, 0.2)):
        """The same score as distances whose minimum counts, and rules as constraints. Written after the nine runs of LEVITATION.md."""
        from . import levitation_settle as settle
        body, rings = build(parts)
        signs = np.array([1.0 if r[4] > 0 else -1.0 for r in rings])
        rows = settle.rules(np.array([0.0, *body] + [v for r in rings for v in r[:4]]), signs, payload, int(mesh), errors)
        gaps, rest, at = [], list(rows[:4]), 4
        for i in range(len(rings)):
            rest.extend(rows[at:at + 2])
            gaps.extend(rows[at + 2:at + 5])
            rest.extend(rows[at + 5:at + 5 + i])
            at += 5 + i
        return gaps, [v / 10 for v in rest]
    return {
        "name": f"payload of {payload:g} g",
        "problem": {"name": f"free gap with a payload of {payload:g} g", "score": score_of, "terms": terms, "meshes": [6, 8, 12],
                    "parts": {"body": {"radius": [2, 48], "thickness": [0.3, 30], "stick": [-HALF, HALF], "slenderness": [0.2, 3, 1]}, "up": ring, "down": ring},
                    "rivals": [[["body", {"slenderness": 1}], ["up", {}]], [["body", {"slenderness": 1}], ["up", {}], ["down", {}]],
                               [["body", {"slenderness": 1}], ["up", {}], ["up", {}]]],
                    "numbers": NUMBERS, "most": 6},
        "published": [{"name": "field of a cylindrical magnet on its axis", "compute": on_axis, "value": exact, "tolerance": 1e-5}],
        "rules": [{"name": "without errors in the magnets", "score": lambda d, mesh: score_of(d, mesh, errors=(0.0, 0.0)),
                   "terms": lambda d, mesh: terms(d, mesh, (0.0, 0.0))}],
    }


def check():
    """A known field, and this program against the second one on every stored design."""
    import json
    from pathlib import Path

    from . import levitation_second as second
    for known in question(PAYLOAD)["published"]:
        assert abs(known["compute"]() / known["value"] - 1) < known["tolerance"], known["name"]
    worst = 0.0
    for row in json.loads((Path(__file__).parent / "levitation" / "designs.json").read_text()):
        body, rings = build(row["design"])
        s = study(body, rings, 12, payload=row["payload"])
        weight, kz, kx = second.study(body, rings, s[1], row["payload"])
        worst = max(worst, abs(weight / s[2] - 1), abs(kz / s[3] - 1), abs(kx / s[4] - 1))
        assert s[7] < 0.1 and min(kz / weight - STIFF_Z, kx / weight - STIFF_X) > 0
    print(f"known field: correct. Largest difference between both programs: {worst:.2%}")


if __name__ == "__main__":
    check()
