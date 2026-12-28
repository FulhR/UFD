"""Random cases for the seven simulators, and their answers by programs of other people or by exact formulas.

Each generator receives a random.Random and the number of the case, and returns (kind, input, wanted, reference). `wanted` maps a
name to the values of UFD that add up to it, {"value": coefficient}. `reference` maps the same name to (value, its own error, size
against which an error is judged), where the error is what changes when the reference is calculated with more detail.
"""
from __future__ import annotations

import math

import numpy as np


def same(names):
    return {n: {n: 1.0} for n in names}


def between(coarse, fine, sizes=None):
    """The finer reference, with its distance to the coarser one as its error."""
    return {k: (float(fine[k]), abs(float(fine[k]) - float(coarse[k])) + 4e-16 * abs(float(fine[k])), float((sizes or {}).get(k, abs(fine[k])))) for k in fine}


# ------------------------------------------------------------------ motion, against SciPy

def motion(rng, i):
    from scipy.integrate import solve_ivp
    kind = ("oscillator", "projectile", "orbit", "populations", "stiff reactions", "double pendulum", "reactions", "relaxation")[i % 8]
    u, constants, stop, stiff = rng.uniform, {}, None, False
    if kind == "oscillator":
        constants = {"d": u(0.02, 0.6), "a": u(0.5, 6), "b": u(0, 2), "F": u(0, 1.5), "w": u(0.3, 4)}
        rates, start, until = {"x": "v", "v": "-d*v - a*x - b*x^3 + F*cos(w*t)"}, {"x": u(-2, 2), "v": u(-2, 2)}, u(3, 20)
    elif kind == "projectile":
        speed, angle = u(10, 300), u(0.2, 1.4)
        constants = {"g": 9.81, "k": 10 ** u(-4, -1.5), "w": u(-10, 10)}
        rates = {"x": "u", "y": "v", "u": "-k*(u - w)*hypot(u - w, v)", "v": "-g - k*v*hypot(u - w, v)"}
        start, until, stop = {"x": 0.0, "y": u(0, 50), "u": speed * math.cos(angle), "v": speed * math.sin(angle)}, 200.0, "y"
    elif kind == "orbit":
        e = u(0, 0.75)
        constants = {"m": 1.0, "j": u(0, 0.02)}
        pull = "(1 + j*(1 - 5*z^2/(x^2 + y^2 + z^2))/(x^2 + y^2 + z^2))/(x^2 + y^2 + z^2)^1.5"
        rates = {"x": "p", "y": "q", "z": "r", "p": f"-m*x*{pull}", "q": f"-m*y*{pull}", "r": f"-m*z*{pull}"}
        tilt, fast = u(0, 1.5), math.sqrt((1 + e) / (1 - e))
        start, until = {"x": 1 - e, "y": 0.0, "z": 0.0, "p": 0.0, "q": fast * math.cos(tilt), "r": fast * math.sin(tilt)}, u(2, 25)
    elif kind == "populations":
        constants = {"r": u(0.3, 2), "K": u(2, 20), "a": u(0.3, 2), "h": u(0.05, 0.6), "e": u(0.2, 0.9), "m": u(0.1, 0.6)}
        rates, start, until = {"x": "r*x*(1 - x/K) - a*x*y/(1 + a*h*x)", "y": "e*a*x*y/(1 + a*h*x) - m*y"}, {"x": u(0.5, 5), "y": u(0.2, 3)}, u(5, 40)
    elif kind == "stiff reactions":
        constants, stiff = {"k1": 10 ** u(-2, 0), "k2": 10 ** u(4, 7.5), "k3": 10 ** u(2, 4)}, True
        rates, start, until = {"A": "-k1*A + k3*B*C", "B": "k1*A - k3*B*C - k2*B^2", "C": "k2*B^2"}, {"A": 1.0, "B": 0.0, "C": 0.0}, 10 ** u(0, 4)
    elif kind == "double pendulum":
        constants = {"g": 9.81, "l": u(0.5, 1.5), "n": u(0.5, 1.5), "m": u(0.5, 2), "M": u(0.5, 2)}
        bottom = "(2*m + M - M*cos(2*a - 2*b))"
        rates = {"a": "p", "b": "q", "p": f"(-g*(2*m + M)*sin(a) - M*g*sin(a - 2*b) - 2*sin(a - b)*M*(q^2*n + p^2*l*cos(a - b)))/(l*{bottom})",
                 "q": f"2*sin(a - b)*(p^2*l*(m + M) + g*(m + M)*cos(a) + q^2*n*M*cos(a - b))/(n*{bottom})"}
        start, until = {"a": u(-1.2, 1.2), "b": u(-1.2, 1.2), "p": 0.0, "q": 0.0}, u(1, 6)
    elif kind == "reactions":
        names = "ABCDE"
        gain = {n: [] for n in names}
        for r in range(6):
            x, y = rng.sample(names, 2)
            z, w = rng.sample(names, 2)
            constants[f"k{r}"] = 10 ** u(-1.5, 0.7)
            for n, sign in ((x, "-"), (y, "-"), (z, "+"), (w, "+")):
                gain[n].append(f"{sign}k{r}*{x}*{y}")
        rates, start, until = {n: " ".join(gain[n]) or "0*A" for n in names}, {n: u(0.1, 2) for n in names}, u(1, 15)
    else:
        constants, stiff = {"m": 10 ** u(0, 2)}, True
        rates, start, until = {"x": "v", "v": "m*(1 - x^2)*v - x"}, {"x": 2.0, "v": 0.0}, u(0.3, 1.8) * max(6.0, 1.6 * constants["m"])
    given = {"start": start, "rates": rates, "constants": constants, "until": until, **({"stop": stop} if stop else {})}
    names = list(start)
    space = {k: getattr(math, k) for k in ("sin", "cos", "hypot")} | constants
    codes = [compile(rates[n].replace("^", "**").strip(), n, "eval") for n in names]

    def slope(t, y):
        here = dict(zip(names, map(float, y)), t=float(t))
        return [eval(c, space, here) for c in codes]
    watch = names[0]

    def turning(t, y):
        return slope(t, y)[0]

    def landed(t, y):
        return y[names.index(stop)]
    landed.terminal, landed.direction = True, -1
    found = []
    for tight in (1e-10, 1e-12) if stiff else (1e-11, 1e-13):
        s = solve_ivp(slope, (0, until), list(start.values()), method="Radau" if stiff else "DOP853", rtol=tight, atol=tight * 1e-3 if not stiff else tight * 1e-6, events=[turning, *([landed] if stop else [])])
        path = [start[watch], s.y[0, -1], *(e[0] for e in s.y_events[0])]
        found.append({**dict(zip(names, s.y[:, -1])), "end_time": s.t[-1], "largest_" + watch: max(path), "smallest_" + watch: min(path)})
        if stop:  # The height at the landing is zero by definition.
            found[-1].pop(stop)
    sizes = {n: max(abs(found[1][n]), 1e-3 * float(np.abs(s.y[names.index(n)]).max())) for n in names if n in found[1]}
    sizes["largest_" + watch] = sizes["smallest_" + watch] = max(map(abs, path))
    return kind, given, same(found[1]), between(*found, sizes)


# ------------------------------------------------------------------ coils and magnets, against magpylib

def _turned(axis):
    from scipy.spatial.transform import Rotation
    axis = np.array(axis, float)
    return Rotation.align_vectors([axis / np.linalg.norm(axis)], [[0, 0, 1]])[0]


def _theirs(p, fine):
    """The same part in magpylib. A thick winding is a sum of thin ones, each with the field of a magnet of its size."""
    import magpylib as mp
    from scipy.constants import mu_0
    place = {"position": p["at"], "orientation": _turned(p["axis"])} if p["kind"] != "wire" else {}
    if p["kind"] == "loop":
        return [mp.current.Circle(diameter=2 * p["radius"], current=p["current"] * p["turns"], **place)]
    if p["kind"] == "wire":
        return [mp.current.Polyline(vertices=p["points"], current=p["current"])]
    if p["kind"] == "magnet":
        return [mp.magnet.Cylinder(dimension=(2 * p["radius"], p["length"]), polarization=(0, 0, p["remanence"]), **place)]
    x, w = np.polynomial.legendre.leggauss(24 if fine else 16)
    middle, half = (p["outer"] + p["inner"]) / 2, (p["outer"] - p["inner"]) / 2
    sheet = mu_0 * p["current"] * p["turns"] / p["length"] / 2
    return [mp.magnet.Cylinder(dimension=(2 * (middle + half * a), p["length"]), polarization=(0, 0, sheet * b), **place) for a, b in zip(x, w)]


def _part(rng, kind, far=0.0):
    u = rng.uniform
    at = [u(-0.05, 0.05) + far, u(-0.05, 0.05), u(-0.05, 0.05)]
    axis = [rng.gauss(0, 1) for _ in range(3)]
    if kind == "loop":
        return {"kind": kind, "at": at, "axis": axis, "radius": u(0.01, 0.06), "current": u(-20, 20), "turns": rng.randint(1, 50)}
    if kind == "coil":
        inner = u(0.01, 0.04)
        return {"kind": kind, "at": at, "axis": axis, "inner": inner, "outer": inner + u(0.003, 0.03), "length": u(0.005, 0.08), "current": u(-10, 10), "turns": rng.randint(20, 800)}
    if kind == "magnet":
        return {"kind": kind, "at": at, "axis": axis, "radius": u(0.005, 0.03), "length": u(0.003, 0.05), "remanence": u(0.2, 1.45)}
    n, size = rng.randint(3, 9), u(0.02, 0.1)
    points = [[at[k] + size * rng.gauss(0, 1) for k in range(3)] for _ in range(n)]
    return {"kind": kind, "points": points, "current": u(-50, 50)}


def _reach(p):
    return math.hypot(p.get("radius", p.get("outer", 0)), p.get("length", 0) / 2)


def magnets(rng, i):
    import magpylib as mp
    kind = ("field of magnets", "field of coils", "field of wires", "force between magnets", "force on a loop", "inductance of loops", "inductance of coils", "field of a mixture")[i % 8]
    u = rng.uniform
    if kind.startswith("field"):
        sorts = {"field of magnets": ["magnet"], "field of coils": ["loop", "coil"], "field of wires": ["wire"], "field of a mixture": ["magnet", "loop", "coil", "wire"]}[kind]
        parts = {f"p{k}": _part(rng, rng.choice(sorts)) for k in range(rng.randint(1, 4))}
        points = {f"at{k}": [u(-0.15, 0.15) for _ in range(3)] for k in range(3)}
        rows = []
        for fine in (0, 1):
            B = sum(np.atleast_2d(s.getB(list(points.values()))) for p in parts.values() for s in _theirs(p, fine))
            rows.append({f"{n}_b{a}": b[k] for n, b in zip(points, B) for k, a in enumerate("xyz")})
        size = {f"{n}_b{a}": float(np.linalg.norm([rows[1][f"{n}_b{c}"] for c in "xyz"])) for n in points for a in "xyz"}
        # A closed formula has no detail to refine: its rounding is taken as 1e-12 of the field.
        got = {k: (v, e + 1e-12 * s, s) for k, (v, e, s) in between(*rows, size).items()}
        return kind, {"parts": parts, "field_at": points}, same(got), got
    if kind.startswith("force"):
        a = _part(rng, "magnet")
        b = _part(rng, "magnet" if "magnets" in kind else "loop")
        way = np.array([rng.gauss(0, 1) for _ in range(3)])
        b["at"] = (np.array(a["at"]) + way / np.linalg.norm(way) * (_reach(a) + _reach(b)) * u(1.1, 2.5)).tolist()
        rows = []
        for mesh in ((2000, 16000, 60000) if "magnets" in kind else (200, 800, 3200)):
            F, T = mp.getFT(_theirs(a, 1)[0], _theirs(b, 1)[0], meshing=mesh, eps=1e-5 * _reach(b))
            rows.append({**{f"b_f{c}": F[k] for k, c in enumerate("xyz")}, **{f"b_t{c}": T[k] for k, c in enumerate("xyz")}})
        size = {f"b_{s}{c}": float(np.linalg.norm([rows[-1][f"b_{s}{d}"] for d in "xyz"])) for s in "ft" for c in "xyz"}
        got = {k: (v, 2 * e + 1e-6 * size[k], size[k]) for k, (v, e, _) in between(rows[1], rows[2], size).items()}
        return kind, {"parts": {"a": a, "b": b}, "force_on": ["b"]}, same(got), got
    from scipy.constants import mu_0
    # Mutual inductance by the double integral of Neumann, which the rule of the trapezoid gives almost exactly for closed curves.
    sort = "loop" if "loops" in kind else "coil"
    a, b = _part(rng, sort), _part(rng, sort)
    way = np.array([rng.gauss(0, 1) for _ in range(3)])
    b["at"] = (np.array(a["at"]) + way / np.linalg.norm(way) * (_reach(a) + _reach(b)) * u(1.05, 2.5)).tolist()
    if sort == "loop" and rng.random() < 0.5:  # One inside the other.
        b["radius"], b["at"] = a["radius"] * u(0.2, 0.7), a["at"]

    def threads(p, n, m):
        if p["kind"] == "loop":
            return [(p["radius"], 0.0, p["turns"])]
        x, w = np.polynomial.legendre.leggauss(m)
        return [((p["outer"] + p["inner"]) / 2 + (p["outer"] - p["inner"]) / 2 * s, p["length"] / 2 * t, p["turns"] * v * q / 4) for s, v in zip(x, w) for t, q in zip(x, w)]
    rows = []
    for n, m in ((100, 4), (160, 6)) if sort == "coil" else ((400, 1), (800, 1)):
        turn = 2 * math.pi * np.arange(n) / n
        ring, along = np.stack([np.cos(turn), np.sin(turn), 0 * turn], 1), np.stack([-np.sin(turn), np.cos(turn), 0 * turn], 1)
        Ra, Rb = _turned(a["axis"]).as_matrix(), _turned(b["axis"]).as_matrix()
        dots, total = (along @ Ra.T) @ (along @ Rb.T).T, 0.0
        for ra, za, wa in threads(a, n, m):
            A = np.array(a["at"]) + (ring * ra + [0, 0, za]) @ Ra.T
            for rb, zb, wb in threads(b, n, m):
                B = np.array(b["at"]) + (ring * rb + [0, 0, zb]) @ Rb.T
                far = np.sqrt(np.maximum(0, (A * A).sum(1)[:, None] + (B * B).sum(1) - 2 * A @ B.T))
                total += wa * wb * ra * rb * float((dots / far).sum())
        rows.append({"m_a_b": mu_0 / 4 / math.pi * total * (2 * math.pi / n) ** 2})
    got = {k: (v, e + 1e-11 * abs(v), s) for k, (v, e, s) in between(*rows).items()}
    return kind, {"parts": {"a": a, "b": b}, "inductance": [["a", "b"]]}, same(got), got


# ------------------------------------------------------------------ light, against tmm and miepython

def optics(rng, i):
    kind = ("clear layers", "absorbing layers", "sphere", "band", "many layers")[i % 5]
    u = rng.uniform
    if kind == "sphere":
        import miepython
        from scipy.special import spherical_jn, spherical_yn
        m = [u(1.1, 3), rng.choice([0.0, 10 ** u(-4, 0.3)])]
        size, wave = 10 ** u(math.log10(0.2), 2.5), u(300, 2000)
        out = miepython.efficiencies_mx(complex(m[0], -m[1]), size)
        # The same series with the Bessel functions of SciPy, only to know how far miepython is from it.
        n = np.arange(1, int(size + 4.05 * size ** (1 / 3) + 12))
        z, mm = size, complex(*m)

        def both(f, x):
            return f(n, x), f(n, x, derivative=True)
        j, dj = both(spherical_jn, z)
        y, dy = both(spherical_yn, z)
        h, dh = j + 1j * y, dj + 1j * dy
        J, dJ = both(spherical_jn, mm * z)
        with np.errstate(all="ignore"):
            inner = dJ / J
            left = 1 + mm * z * inner
            a = (mm * mm * (j + z * dj) - j * left) / (mm * mm * (h + z * dh) - h * left)
            b = ((j + z * dj) - j * left) / ((h + z * dh) - h * left)
        k = 2 * n + 1
        ext, sca = 2 / z ** 2 * np.sum(k * (a + b).real), 2 / z ** 2 * np.sum(k * (abs(a) ** 2 + abs(b) ** 2))
        g = 4 / (sca * z ** 2) * (np.sum((n * (n + 2) / (n + 1))[:-1] * (a[:-1] * a[1:].conj() + b[:-1] * b[1:].conj()).real) + np.sum(k / (n * (n + 1)) * (a * b.conj()).real))
        rows = [dict(zip(("q_ext", "q_sca", "g"), r)) for r in ((ext, sca, g), (out[0], out[1], out[3]))]
        if not all(map(math.isfinite, rows[0].values())):
            rows[0] = rows[1]
        got = between(*rows, {"g": 1.0})
        return kind, {"sphere": {"index": m, "radius": f"{size * wave / 2 / math.pi!r} nm"}, "wavelength": f"{wave!r} nm"}, same(got), got
    import tmm
    count = rng.randint(20, 80) if kind == "many layers" else rng.randint(1, 8)
    absorb = kind == "absorbing layers"
    layers = [{"index": [u(1.2, 4) if not absorb or rng.random() < 0.6 else u(0.05, 3), (10 ** u(-3, 0.8) if absorb and rng.random() < 0.6 else 0.0)],
               "thickness": f"{(10 ** u(0.5, 2) if absorb else u(5, 600))!r} nm"} for _ in range(count)]
    before, after = rng.choice([1.0, u(1.3, 1.8)]), rng.choice([1.0, u(1.3, 4)])
    angle, way = rng.choice([0.0, u(0, 85)]), rng.choice(["s", "p"])
    wide = [float(d["thickness"].split()[0]) for d in layers]

    def ask(wave, split):
        n = [before, *(complex(*d["index"]) for d in layers for _ in range(split)), after]
        d = [math.inf, *(w / split for w in wide for _ in range(split)), math.inf]
        r = tmm.coh_tmm(way, n, d, math.radians(angle), wave)
        return np.array([r["R"], r["T"]])
    given = {"layers": layers, "from": before, "onto": after, "angle": angle, "polarization": way}
    if kind == "band":
        low = u(350, 900)
        high = low + u(20, 400)
        given["band"] = [f"{low!r} nm", f"{high!r} nm"]
        rows = []
        for m in (400, 800):
            x, w = np.polynomial.legendre.leggauss(m)
            rows.append(sum(b * ask((low + high) / 2 + (high - low) / 2 * a, 1) for a, b in zip(x, w)) / 2)
    else:
        wave = u(300, 2000)
        given["wavelength"] = f"{wave!r} nm"
        rows = [ask(wave, 2), ask(wave, 1)]
    got = between(*[{"reflected": r[0], "transmitted": r[1], "absorbed": 1 - r[0] - r[1]} for r in rows], {"reflected": 1.0, "transmitted": 1.0, "absorbed": 1.0})
    return kind, given, same(got), {k: (v, e + 1e-13, s) for k, (v, e, s) in got.items()}


# ------------------------------------------------------------------ frames, against PyNite

def frames(rng, i):
    from Pynite import FEModel3D
    kind = ("building", "trussed tower", "beams at odd angles", "natural frequencies")[i % 4]
    u = rng.uniform
    nodes, ends, supports = {}, [], {}
    if kind in ("building", "natural frequencies"):
        across, deep, high = rng.randint(1, 2), rng.randint(0, 1), rng.randint(1, 3 if kind == "building" else 2)
        xs = [0, *np.cumsum([u(3, 7) for _ in range(across)]).tolist()]
        ys, zs = [0, u(3, 7)][:deep + 1], [0, *np.cumsum([u(2.5, 4) for _ in range(high)]).tolist()]
        name = lambda a, b, c: f"n{a}{b}{c}"  # noqa: E731
        for a, x in enumerate(xs):
            for b, y in enumerate(ys):
                for c, z in enumerate(zs):
                    nodes[name(a, b, c)] = [x + u(-0.2, 0.2), y + u(-0.2, 0.2), float(z)]
                    if c:
                        ends.append((name(a, b, c - 1), name(a, b, c), "beam"))
                        if a:
                            ends.append((name(a - 1, b, c), name(a, b, c), "beam"))
                        if b:
                            ends.append((name(a, b - 1, c), name(a, b, c), "beam"))
                    else:
                        supports[name(a, b, c)] = "fixed" if kind == "natural frequencies" else rng.choice(["fixed", "fixed", "pinned"])
        supports[name(0, 0, 0)] = "fixed"
    elif kind == "trussed tower":
        high, wide = rng.randint(2, 5), u(1, 3)
        for c in range(high + 1):
            for a, (x, y) in enumerate(((0, 0), (1, 0), (0.5, 0.9))):
                part = wide * (1 - 0.5 * c / high)
                nodes[f"n{c}{a}"] = [x * part + u(-0.05, 0.05), y * part + u(-0.05, 0.05), c * u(1.8, 2.2)]
                if c:
                    ends += [(f"n{c - 1}{a}", f"n{c}{a}", "bar"), (f"n{c - 1}{a}", f"n{c}{(a + 1) % 3}", "bar")]
                else:
                    supports[f"n{c}{a}"] = "pinned"
            if c:
                ends += [(f"n{c}{a}", f"n{c}{(a + 1) % 3}", "bar") for a in range(3)]
    else:
        count = rng.randint(3, 7)
        nodes = {f"n{k}": [u(0, 6), u(0, 6), u(0, 6)] for k in range(count)}
        ends = [(f"n{rng.randrange(k)}", f"n{k}", "beam") for k in range(1, count)]
        ends += [(a, b, "bar") for a, b in (sorted(rng.sample(list(nodes), 2)) for _ in range(2)) if not any({a, b} == {p, q} for p, q, _ in ends)][:1]
        supports = {"n0": "fixed", f"n{count - 1}": "pinned"}
    E, nu = rng.choice([(210e9, 0.3), (70e9, 0.33), (12e9, 0.25)])
    rho = u(500, 8000)
    shapes = {}
    for s in ("one", "two"):
        w, h = u(0.05, 0.3), u(0.05, 0.3)
        # The torsion constant is given, so that both programs use the same number.
        shapes[s] = {"area": w * h, "iy": w * h ** 3 / 12, "iz": h * w ** 3 / 12, "j": u(0.5, 1) * 0.14 * min(w, h) ** 3 * max(w, h) * 2}
        if kind == "natural frequencies":  # PyNite takes the torsion constant as the inertia against turning, which is right when it equals iy + iz.
            shapes[s]["j"] = shapes[s]["iy"] + shapes[s]["iz"]
    members = []
    for a, b, joint in ends:
        d = np.array(nodes[b]) - nodes[a]
        up = [1.0, 0.0, 0.0] if math.hypot(d[0], d[1]) < 0.1 * np.linalg.norm(d) else [0.0, 0.0, 1.0]
        m = {"from": a, "to": b, "section": rng.choice(["one", "two"]), "material": "m", "up": up}
        if joint == "bar":
            m["joint"] = "bar"
        elif kind != "natural frequencies":
            if rng.random() < 0.5:
                m["load"] = [u(-3000, 3000) for _ in range(3)]
        members.append(m)
    if kind == "building" and rng.random() < 0.6:  # One hinge, which never leaves a building of rigid joints loose.
        rng.choice([m for m in members if m["from"] not in supports])["joint"] = rng.choice(["pin_from", "pin_to"])
        supports = dict.fromkeys(supports, "fixed")
    free = [n for n in nodes if n not in supports]
    loads = {n: [u(-2e4, 2e4) for _ in range(3)] + ([u(-5e3, 5e3) for _ in range(3)] if kind != "trussed tower" else []) for n in rng.sample(free, min(len(free), 3))} if kind != "natural frequencies" else {}  # PyNite would count them as mass.
    given = {"nodes": nodes, "members": members, "sections": shapes, "materials": {"m": {"young": E, "density": rho, "poisson": nu}}, "supports": supports, "loads": loads, "shear": False}
    modes = 4 if kind == "natural frequencies" else 0
    if modes:
        given["modes"] = modes

    def theirs(pieces):
        f = FEModel3D()
        f.add_material("m", E, E / 2 / (1 + nu), nu, rho)
        for s, v in shapes.items():
            f.add_section(s, v["area"], v["iy"], v["iz"], v["j"])
        for n, p in nodes.items():
            f.add_node(n, *p)
        for n, s in supports.items():
            f.def_support(n, True, True, True, *([s == "fixed"] * 3))
        only = {n for n in nodes if all(m.get("joint") == "bar" for m in members if n in (m["from"], m["to"]))}
        for n in only - set(supports):
            f.def_support(n, False, False, False, True, True, True)
        for n in only & set(supports):
            f.def_support(n, True, True, True, True, True, True)
        for k, m in enumerate(members):
            a, b = np.array(nodes[m["from"]]), np.array(nodes[m["to"]])
            x = (b - a) / np.linalg.norm(b - a)
            z = np.array(m["up"]) - np.dot(m["up"], x) * x
            z /= np.linalg.norm(z)
            row = [m["from"], *(f"i{k}_{q}" for q in range(1, pieces if m.get("joint") != "bar" else 1)), m["to"]]
            for q, n in enumerate(row[1:-1], 1):
                f.add_node(n, *(a + (b - a) * q / (len(row) - 1)))
            for q, (p, r) in enumerate(zip(row, row[1:])):
                key = f"m{k}_{q}"
                f.add_member(key, p, r, "m", m["section"])
                T = np.array(f.members[key].T())[:3, :3]
                # Turn their local axes until their z agrees with the direction called up.
                f.members[key].rotation = math.degrees(math.atan2(-np.dot(z, T[1]), np.dot(z, T[2])))
                T = np.array(f.members[key].T())[:3, :3]
                if np.dot(T[2], z) < 1 - 1e-9:
                    f.members[key].rotation *= -1
                    T = np.array(f.members[key].T())[:3, :3]
                assert np.dot(T[2], z) > 1 - 1e-9
                joint = m.get("joint")
                if joint == "bar":
                    f.def_releases(key, Ryi=True, Rzi=True, Rxi=True, Ryj=True, Rzj=True)
                elif joint == "pin_from" and q == 0:
                    f.def_releases(key, Rxi=True, Ryi=True, Rzi=True)
                elif joint == "pin_to" and q == len(row) - 2:
                    f.def_releases(key, Rxj=True, Ryj=True, Rzj=True)
                for way, v in zip(("FX", "FY", "FZ"), m.get("load", ())):
                    f.add_member_dist_load(key, way, v, v)
        for n, v in loads.items():
            for way, a in zip(("FX", "FY", "FZ", "MX", "MY", "MZ"), v):
                f.add_node_load(n, way, a)
        if modes:
            f.add_member_self_weight("FY", -1)  # It takes the mass from the loads, with a gravity of 1.
            f.analyze_modal(modes)
            return {f"frequency_{k + 1}": float(v) for k, v in enumerate(sorted(f.frequencies))}
        f.analyze(check_statics=False)
        out = {}
        for n in nodes:
            p = f.nodes[n]
            for a, v in zip("xyz", (p.DX, p.DY, p.DZ)):
                out[f"{n}_u{a}"] = v["Combo 1"]
            if n in supports:
                for a, v in zip("xyz", (p.RxnFX, p.RxnFY, p.RxnFZ)):
                    out[f"{n}_f{a}"] = v["Combo 1"]
        return {k: float(v) for k, v in out.items()}
    rows = [theirs(8), theirs(16)] if modes else [theirs(2), theirs(1)]
    big = {s: max((abs(v) for k, v in rows[1].items() if k.split("_")[1][0] == s), default=0) for s in "uf"}
    sizes = {} if modes else {k: big[k.split("_")[1][0]] for k in rows[1]}
    got = {k: (v, e + 1e-11 * s, s) for k, (v, e, s) in between(*rows, sizes).items()}
    return kind, given, same(got), got


# ------------------------------------------------------------------ steady fields, against scikit-fem

LAYERS, SHRINK = 7, 0.25


def _grid(stops, most):
    """A line with the places given, much finer next to each of them, where the corners are. No piece is longer than `most`."""
    side = np.concatenate([[0], 0.5 * SHRINK ** np.arange(LAYERS, -0.5, -1)])
    line = stops[:1] + [a + (b - a) * q for a, b in zip(stops, stops[1:]) for q in np.concatenate([side[1:], 1 - side[-2::-1]])]
    return np.array(line[:1] + [a + (b - a) * (k + 1) / n for a, b in zip(line, line[1:]) for n in [max(1, math.ceil((b - a) / most))] for k in range(n)])


def _tables(basis):
    """Values and slopes of the functions of each element, as [element, function, place], and the weight of each place."""
    shape = basis.dx.shape
    value = np.stack([np.broadcast_to(np.asarray(f[0]), shape) for f in basis.basis], 1)
    slope = [np.stack([np.broadcast_to(f[0].grad[k], shape) for f in basis.basis], 1) for k in (0, 1)]
    return value, slope, basis.dx


def _join(rows, left, right, weight):
    """The sparse matrix of the integral of left * right * weight. scikit-fem gives the functions and their numbers."""
    from scipy import sparse
    part = (left * weight[:, None]) @ right.transpose(0, 2, 1)
    i, j = rows
    return sparse.csr_matrix((part.ravel(), (np.repeat(i.element_dofs.T, part.shape[2], 1).ravel(), np.tile(j.element_dofs.T, part.shape[1]).ravel())), shape=(i.N, j.N))


def _blocks(rng, spots):
    """A random region made of rectangles, maybe with a cut corner and a hole, and a zone of another material in the upper left corner."""
    u = rng.uniform
    w, h = u(0.5, 3), u(0.5, 3)
    outer = [[0, 0], [w, 0], [w, h], [0, h]]
    cut = None
    if rng.random() < 0.6:
        cut = [w * u(0.55, 0.8), h * u(0.55, 0.8)]
        outer = [[0, 0], [w, 0], [w, cut[1]], cut, [cut[0], h], [0, h]]
    a, b = w * u(0.1, 0.2), h * u(0.1, 0.2)
    hole = [a, b, a + w * u(0.1, 0.25), b + h * u(0.1, 0.25)] if rng.random() < 0.6 else None
    zone = [0.0, cut[1] if cut else h * u(0.55, 0.8), hole[0] if hole else a, h]  # Its sides follow those of the rest, to keep the mesh of the reference small.
    points = {}
    while len(points) < spots:
        p = [u(0.05, 0.95) * w, u(0.05, 0.95) * h]
        near = lambda r: r and r[0] - 0.03 * w < p[0] < r[2] + 0.03 * w and r[1] - 0.03 * h < p[1] < r[3] + 0.03 * h  # noqa: E731, B023
        if not near(hole) and not (cut and p[0] > cut[0] - 0.03 * w and p[1] > cut[1] - 0.03 * h):
            points[f"a{len(points)}"] = p
    return w, h, outer, cut, hole, zone, points


def _their_mesh(w, h, cut, hole, zone, most=math.inf):
    """The mesh, and its map, which has to accept the rounding of very thin elements."""
    import functools

    import skfem
    xs = sorted({0.0, w, *([cut[0]] if cut else []), *([hole[0], hole[2]] if hole else []), *([zone[0], zone[2]] if zone else [])})
    ys = sorted({0.0, h, *([cut[1]] if cut else []), *([hole[1], hole[3]] if hole else []), *([zone[1], zone[3]] if zone else [])})
    m = skfem.MeshQuad.init_tensor(_grid(xs, most), _grid(ys, most))
    x, y = m.p[:, m.t].mean(1)
    out = np.zeros(len(x), bool)
    if cut:
        out |= (x > cut[0]) & (y > cut[1])
    if hole:
        out |= (x > hole[0]) & (x < hole[2]) & (y > hole[1]) & (y < hole[3])
    m = m.remove_elements(np.flatnonzero(out)) if out.any() else m
    way = m.mapping()
    way.invF = functools.partial(way.invF, newton_tol=1e-8)
    return m, way


def _imposed(basis, dofs, form):
    """Coefficients that give a function on part of the border. `basis` only covers that part."""
    from scipy.sparse.linalg import spsolve
    import skfem
    from skfem.helpers import dot
    M = skfem.BilinearForm(lambda u, v, q: dot(u, v) if u.value.ndim > 2 else u * v).assemble(basis)[dofs][:, dofs].tocsc()
    return spsolve(M, skfem.LinearForm(form).assemble(basis)[dofs])


def fields(rng, i):
    import skfem
    kind = ("steady field", "around an axis", "duct", "tones", "exact field")[i % 5]
    u = rng.uniform
    if kind == "exact field":  # Harmonic, with a source inside each hole, on an outline of any shape. Exact.
        n, turn = rng.randint(5, 9), u(0, 6)
        outer = [[(1 + u(-0.25, 0.25)) * math.cos(turn + 2 * math.pi * k / n), (1 + u(-0.25, 0.25)) * math.sin(turn + 2 * math.pi * k / n)] for k in range(n)]
        at, r, q = [u(-0.2, 0.2), u(-0.2, 0.2)], u(0.05, 0.25), u(-2, 2)
        c = [u(-1, 1) for _ in range(5)]
        k = u(0.2, 30)
        text = f"{c[0]!r} + {c[1]!r}*x + {c[2]!r}*(x^2 - y^2) + {c[3]!r}*x*y + {c[4]!r}*(x^3 - 3*x*y^2) + {q!r}*log(hypot(x - {at[0]!r}, y - {at[1]!r}))"
        points = {f"a{j}": [at[0] + (r + 0.12) * math.cos(j), at[1] + (r + 0.12) * math.sin(j)] for j in range(3)}
        if i % 2:  # A round piece of another material in a straight current, seen from far away: also exact.
            c, other = [0.0, u(-1, 1), u(-1, 1)], k * 10 ** u(-2, 2)
            pull = (other - k) / (other + k) * r * r
            X, Y = f"(x - {at[0]!r})", f"(y - {at[1]!r})"
            text = f"({c[1]!r}*{X} + {c[2]!r}*{Y})*(1 - {pull!r}/({X}^2 + {Y}^2))"
            within = f"({c[1]!r}*{X} + {c[2]!r}*{Y})*{2 * k / (other + k)!r}"
            points = {f"a{j}": [at[0] + s * math.cos(j), at[1] + s * math.sin(j)] for j, s in enumerate((r / 2, r + 0.12, r + 0.12))}
            given = {"outer": {"polygon": outer}, "zones": [{"circle": at, "radius": r, "conduct": other}], "conduct": k, "borders": {"outer": {"value": text}}, "points": points}
            value = lambda x, y, t: eval(t.replace("^", "**"), {"x": x, "y": y})  # noqa: E731
            got = {n: (value(*p, text if j else within), 1e-14, 1.0) for j, (n, p) in enumerate(points.items())}
            return kind, given, same(got), got
        given = {"outer": {"polygon": outer}, "holes": [{"circle": at, "radius": r, "name": "hole"}], "conduct": k, "borders": {"outer": {"value": text}, "hole": {"value": text}}, "points": points}
        value = lambda x, y: eval(text.replace("^", "**"), {"log": math.log, "hypot": math.hypot, "x": x, "y": y})  # noqa: E731
        got = {n: (value(*p), 1e-14, 1.0) for n, p in points.items()}
        got["through_hole"] = (-2 * math.pi * q * k, 1e-13 * k, abs(2 * math.pi * q * k))
        return kind, given, same(got), got
    w, h, outer, cut, hole, zone, points = _blocks(rng, 3)
    axis = kind == "around an axis"
    if kind in ("duct", "tones"):
        zone = None
    holes = [{"rect": hole, "name": "hole"}] if hole else []
    given = {"outer": {"polygon": outer}, "holes": holes}
    shift = u(0, 1) if axis and rng.random() < 0.5 else 0.0  # Some touch the axis and others do not.
    k1, k2, s1, s2, lose = 10 ** u(-1, 2), 10 ** u(-1, 2), u(-5, 5), u(-50, 50), rng.choice([0.0, 10 ** u(-1, 1)])
    c, exchange, flux = [u(-3, 3) for _ in range(3)], 10 ** u(-1, 2), u(-10, 10)
    kinds = ["value", "exchange", "flux"]
    here = kinds[i // 5 % 3]
    if kind in ("steady field", "around an axis"):
        move = lambda p: [p[0] + shift, p[1]]  # noqa: E731
        given = {"outer": {"polygon": [move(p) for p in outer]}, "conduct": k1, "source": s1, "absorb": lose,
                 "zones": [{"rect": [zone[0] + shift, zone[1], zone[2] + shift, zone[3]], "conduct": k2, "source": s2}], "points": {n: move(p) for n, p in points.items()},
                 "borders": {"outer.1": {"value": f"{c[0]!r} + {c[1]!r}*x"},
                             "outer.2": {"flux": flux} if here == "flux" else {"exchange": exchange, "outside": c[2]}}}
        if hole:
            given["holes"] = [{"rect": [hole[0] + shift, hole[1], hole[2] + shift, hole[3]], "name": "hole"}]
            given["borders"]["hole"] = {"value": c[2]}
        if axis:
            given["around_axis"] = True
    elif kind == "duct":
        given["duct"] = True
    else:
        given |= {"tones": 3, "borders": {"outer": {"value": 0}, **({"hole": {"value": 0}} if hole and here == "value" else {})}}

    def theirs(degree):
        m, way = _their_mesh(w, h, cut, hole, zone, max(w, h) / 8)
        e = skfem.ElementQuadP(degree)
        b = skfem.Basis(m, e, mapping=way, intorder=2 * degree + 1)
        one = np.zeros(b.N)  # The function 1, whose only coefficients are those of the corners.
        one[b.nodal_dofs[0]] = 1
        x, y = m.p[:, m.t].mean(1)
        inside = (x > zone[0]) & (x < zone[2]) & (y > zone[1]) & (y < zone[3]) if zone else np.zeros(len(x), bool)
        cond, src = np.where(inside, k2, k1)[:, None], np.where(inside, s2, s1)[:, None]
        tiny = 1e-9 * (w + h)
        bottom = m.facets_satisfying(lambda p: p[1] < tiny, boundaries_only=True)
        right = m.facets_satisfying(lambda p: p[0] > w - tiny, boundaries_only=True)
        edge = m.boundary_facets()
        mid = m.p[:, m.facets[:, edge]].mean(1)
        rim = edge[(mid[0] > hole[0] - tiny) & (mid[0] < hole[2] + tiny) & (mid[1] > hole[1] - tiny) & (mid[1] < hole[3] + tiny)] if hole else edge[:0]
        ring = (lambda p: 2 * math.pi * (p[0] + shift)) if axis else (lambda p: 0 * p[0] + 1)
        value, slope, dx = _tables(b)
        dx = dx * ring(np.asarray(b.global_coordinates()))
        stiff = lambda k: sum(_join((b, b), g, g, dx * k) for g in slope)  # noqa: E731
        mass = skfem.BilinearForm(lambda u, v, q: ring(q.x) * u * v)
        if kind == "duct":
            A, f = stiff(1.0), skfem.LinearForm(lambda v, q: v).assemble(b)
            sol = skfem.solve(*skfem.condense(A, f, D=b.get_dofs(edge).all()))
            around = 2 * (w + h) + (2 * (hole[2] - hole[0] + hole[3] - hole[1]) if hole else 0)
            area = f @ one
            return {"friction_reynolds": (4 * area / around) ** 2 / (2 * (f @ sol) / area)}
        if kind == "tones":
            dirichlet = np.setdiff1d(edge, rim) if not (hole and here == "value") else edge
            got, _ = skfem.solve(*skfem.condense(stiff(1.0), _join((b, b), value, value, dx), D=b.get_dofs(dirichlet).all()), solver=skfem.solver_eigen_scipy_sym(k=3, sigma=0.0))
            return {f"tone_{j + 1}": float(v) for j, v in enumerate(np.sort(got))}
        A = stiff(cond) + lose * _join((b, b), value, value, dx)
        f = skfem.LinearForm(lambda v, q: ring(q.x) * q.s * v).assemble(b, s=np.broadcast_to(src, b.dx.shape))
        side = skfem.FacetBasis(m, e, mapping=way, facets=right, intorder=2 * degree + 1)
        rule = given["borders"]["outer.2"]
        if "exchange" in rule:
            A = A + exchange * mass.assemble(side)
            f = f + exchange * c[2] * skfem.LinearForm(lambda v, q: ring(q.x) * v).assemble(side)
        else:
            f = f + flux * skfem.LinearForm(lambda v, q: ring(q.x) * v).assemble(side)
        sol = np.zeros(b.N)
        base, around = b.get_dofs(bottom).all(), b.get_dofs(rim).all() if hole else np.zeros(0, int)
        sol[base] = _imposed(skfem.FacetBasis(m, e, mapping=way, facets=bottom, intorder=2 * degree + 1), base, lambda v, q: (c[0] + c[1] * (q.x[0] + shift)) * v)
        if hole:
            sol[around] = _imposed(skfem.FacetBasis(m, e, mapping=way, facets=rim, intorder=2 * degree + 1), around, lambda v, q: c[2] * v)
        sol = skfem.solve(*skfem.condense(A, f, x=sol, D=np.union1d(base, around)))
        back = A @ sol - f
        out = dict(zip(points, b.probes(np.array(list(points.values())).T) @ sol))
        whole = skfem.LinearForm(lambda v, q: ring(q.x) * v).assemble(b)
        out |= {"mean": whole @ sol / (whole @ one), "through_outer.1": back[base] @ one[base]}
        if hole:
            out["through_hole"] = back[around] @ one[around]
        return {k: float(v) for k, v in out.items()}
    rows = [theirs(5), theirs(6)]
    reach = max(map(abs, (v for k, v in rows[1].items() if not k.startswith("through"))), default=1)
    flows = max((abs(v) for k, v in rows[1].items() if k.startswith("through")), default=1)
    sizes = {} if kind in ("duct", "tones") else {k: flows if k.startswith("through") else reach for k in rows[1]}
    return kind, given, same(rows[1]), between(*rows, sizes)


# ------------------------------------------------------------------ flow, against exact solutions and scikit-fem

def flow(rng, i):
    kind = ("Kovasznay", "without rotation", "between turning cylinders", "wedge", "channel with a block")[i % 5]
    u = rng.uniform
    rho, speed, size = 10 ** u(0, 3), 10 ** u(-3, 0), 10 ** u(-2.5, 0)
    re = 10 ** u(0, 2) if kind != "channel with a block" else 10 ** u(-0.5, 1.5)
    mu = rho * speed * size / re
    if kind == "channel with a block":
        return _channel(rng, kind, rho, speed, size, mu)
    if kind == "between turning cylinders":
        r1, r2, w1, w2 = u(0.2, 0.7) * size, size, u(-1, 1) * speed / size, u(-1, 1) * speed / size
        a, b = (w2 * r2 ** 2 - w1 * r1 ** 2) / (r2 ** 2 - r1 ** 2), (w1 - w2) * r1 ** 2 * r2 ** 2 / (r2 ** 2 - r1 ** 2)
        given = {"outer": {"circle": [0, 0], "radius": r2}, "holes": [{"circle": [0, 0], "radius": r1, "name": "hole"}],
                 "borders": {"outer": {"velocity": [f"-{w2!r}*y".replace("--", ""), f"{w2!r}*x"]}, "hole": {"velocity": [f"-{w1!r}*y".replace("--", ""), f"{w1!r}*x"]}}}
        pressure = lambda r: rho * (a * a * r * r / 2 + 2 * a * b * math.log(r) - b * b / (2 * r * r))  # noqa: E731
        points, exact = {}, {}
        for k in range(3):
            r, t = r1 + (r2 - r1) * u(0.1, 0.9), u(0, 6.28)
            points[f"a{k}"] = [r * math.cos(t), r * math.sin(t)]
            turn = a * r + b / r
            exact[f"a{k}"] = (-turn * math.sin(t), turn * math.cos(t), pressure(r))
        return _asked(kind, given, points, exact, rho, mu, max(abs(w1) * r1, abs(w2) * r2))
    if kind == "wedge":  # Flow towards or from the edge of a wedge (Jeffery and Hamel), by the equation of its profile.
        from scipy.integrate import solve_ivp
        from scipy.optimize import brentq
        half, sign = u(0.2, 0.9), rng.choice([-1, 1])
        peak = sign * min(re, 60) * (0.2 / half if sign > 0 else 1)  # Speed times distance over viscosity at the centre.
        r1, r2 = size, size * u(1.5, 3)
        run = lambda c, dense=False: solve_ivp(lambda t, y: [y[1], c - y[0] ** 2 - 4 * y[0]], (0, half), [peak, 0.0], method="DOP853", rtol=1e-12, atol=1e-12, dense_output=dense)  # noqa: E731
        edge = lambda c: run(c).y[0, -1]  # noqa: E731
        lo, hi = peak * peak + 4 * peak - 1, peak * peak + 4 * peak + 1  # F'' at the centre near zero gives a flat profile; move away until the wall speed changes sign.
        if peak > 0:
            while edge(lo) > 0:
                lo -= 0.5 * abs(lo) + 5
            hi = peak * peak + 4 * peak
        else:
            lo = peak * peak + 4 * peak
            while edge(hi) < 0:
                hi += 0.3 * abs(hi) + 5
        c = brentq(edge, lo, hi, xtol=1e-13, rtol=1e-14)
        profile = run(c, True).sol
        nu = mu / rho
        grid = 14  # The speed on the arcs is given as a polynomial of the squared angle, exact to about 1e-10.
        t = half * np.cos(np.pi * (np.arange(200) + 0.5) / 400)
        fit = np.polynomial.chebyshev.Chebyshev.fit(t * t, profile(t)[0] / (1 - (t / half) ** 2), grid, domain=[0, half ** 2]).convert(kind=np.polynomial.Polynomial, domain=[-1, 1], window=[-1, 1])
        angle = "atan2(y, x)"
        shape = "0"
        for v in fit.coef[::-1]:
            shape = f"({shape})*{angle}^2 + {float(v)!r}"
        shape = f"(({shape})*(1 - ({angle}/{half!r})^2)*{nu!r}/(x*x + y*y))"
        arc = lambda r, a, b, n: [[r * math.cos(q), r * math.sin(q)] for q in np.linspace(a, b, n)]  # noqa: E731
        # The arcs are cut by straight sides, where the exact flow is imposed.
        outline = arc(r1, half, -half, 7) + arc(r2, -half, half, 9)
        given = {"outer": {"polygon": outline}, "borders": {f"outer.{k}": {"velocity": [f"{shape}*x", f"{shape}*y"]} for k in [*range(1, 7), *range(8, 16)]}}
        points, exact = {}, {}
        for k in range(3):
            r, q = r1 + (r2 - r1) * u(0.15, 0.8), half * u(-0.8, 0.8)
            f = float(profile(abs(q))[0])
            points[f"a{k}"] = [r * math.cos(q), r * math.sin(q)]
            # p/rho = nu^2 (2 F - c/2)/r^2 with F = u r/nu.
            exact[f"a{k}"] = (nu * f / r * math.cos(q), nu * f / r * math.sin(q), rho * nu * nu * (2 * f - c / 2) / r ** 2)
        return _asked(kind, given, points, exact, rho, mu, abs(peak) * nu / r1, 1e-9)
    # An outline of any shape with a hole, and the exact speeds given on all of it.
    n, turn = rng.randint(4, 8), u(0, 6)
    outline = [[(1 + u(-0.2, 0.2)) * math.cos(turn + 2 * math.pi * k / n), (1 + u(-0.2, 0.2)) * math.sin(turn + 2 * math.pi * k / n)] for k in range(n)]
    at, r = [u(-0.15, 0.15), u(-0.15, 0.15)], u(0.1, 0.25)
    if kind == "Kovasznay":
        lam = re / 2 - math.sqrt(re * re / 4 + 4 * math.pi ** 2)
        lead = f"exp({lam!r}*(x/{size!r} + 1))"
        text = [f"{speed!r}*(1 - {lead}*cos(2*pi*y/{size!r}))", f"{speed!r}*{lam / 2 / math.pi!r}*{lead}*sin(2*pi*y/{size!r})"]

        def exact_at(x, y):
            e = math.exp(lam * (x / size + 1))
            return speed * (1 - e * math.cos(2 * math.pi * y / size)), speed * lam / 2 / math.pi * e * math.sin(2 * math.pi * y / size), -rho * speed ** 2 * e * e / 2
        top = speed * (1 + math.exp(lam * -0.3))
    else:  # The gradient of a harmonic function, with a source and a whirl inside the hole.
        q, g, c = u(-0.3, 0.3), u(-0.3, 0.3), [u(-0.7, 0.7) for _ in range(4)]
        X, Y = f"(x/{size!r} - {at[0]!r})", f"(y/{size!r} - {at[1]!r})"
        text = [f"{speed!r}*({c[0]!r} + {c[2]!r}*x/{size!r} + {c[3]!r}*y/{size!r} + ({q!r}*{X} - {g!r}*{Y})/({X}^2 + {Y}^2))",
                f"{speed!r}*({c[1]!r} - {c[2]!r}*y/{size!r} + {c[3]!r}*x/{size!r} + ({q!r}*{Y} + {g!r}*{X})/({X}^2 + {Y}^2))"]

        def exact_at(x, y):
            x, y = x / size, y / size
            a, b = x - at[0], y - at[1]
            d = a * a + b * b
            v = speed * (c[0] + c[2] * x + c[3] * y + (q * a - g * b) / d), speed * (c[1] - c[2] * y + c[3] * x + (q * b + g * a) / d)
            return *v, -rho * (v[0] ** 2 + v[1] ** 2) / 2
        top = speed * (1.5 + (abs(q) + abs(g)) / r)
    given = {"outer": {"polygon": [[size * a, size * b] for a, b in outline]}, "holes": [{"circle": [size * at[0], size * at[1]], "radius": size * r, "name": "hole"}],
             "borders": {"outer": {"velocity": text}, "hole": {"velocity": text}}}
    points = {}
    for k in range(3):
        t = u(0, 6.28)
        points[f"a{k}"] = [size * (at[0] + (r + 0.15) * math.cos(t)), size * (at[1] + (r + 0.15) * math.sin(t))]
    # The force on the hole: pressure and friction of the exact flow around it.
    push = []
    for m in (128, 256):
        total, d = np.zeros(2), 1e-4 * size * r
        for t in 2 * math.pi * np.arange(m) / m:
            nx, ny = math.cos(t), math.sin(t)
            x, y = size * (at[0] + r * nx), size * (at[1] + r * ny)
            diff = lambda dx, dy: (8 * (np.array(exact_at(x + dx, y + dy)) - exact_at(x - dx, y - dy)) - (np.array(exact_at(x + 2 * dx, y + 2 * dy)) - exact_at(x - 2 * dx, y - 2 * dy))) / (12 * d)  # noqa: E731, B023
            (ux, vx, _), (uy, vy, _), p = diff(d, 0), diff(0, d), exact_at(x, y)[2]
            total += np.array([-p * nx + mu * (2 * ux * nx + (uy + vx) * ny), -p * ny + mu * ((uy + vx) * nx + 2 * vy * ny)]) * size * r * 2 * math.pi / m
        push.append(total)
    # UFD leaves the level of the pressure free in a closed region, and a constant pressure does not push a hole.
    kind_, given, wanted, got = _asked(kind, given, points, {k: exact_at(*p) for k, p in points.items()}, rho, mu, top)
    wide = max(abs(push[1]).max(), rho * top * top * size * r * 1e-2)
    for a, name in enumerate("xy"):
        wanted["hole_f" + name] = {"hole_f" + name: 1.0}
        got["hole_f" + name] = (float(push[1][a]), float(abs(push[1][a] - push[0][a])) + 1e-9 * wide, float(wide))
    return kind_, given, wanted, got


def _asked(kind, given, points, exact, rho, mu, top, own=1e-13):
    """Speeds at the points, and the pressure of each one less that of the first."""
    given = {**given, "density": rho, "viscosity": mu, "points": points}
    wanted, got = {}, {}
    names = list(points)
    press = max(rho * top * top / 2, *(abs(exact[n][2] - exact[names[0]][2]) for n in names))
    for n in names:
        for a, k in enumerate("uv"):
            wanted[f"{n}_{k}"] = {f"{n}_{k}": 1.0}
            got[f"{n}_{k}"] = (exact[n][a], own * top, math.hypot(*exact[n][:2]))
        if n != names[0]:
            wanted[f"{n}_p"] = {f"{n}_p": 1.0, f"{names[0]}_p": -1.0}
            got[f"{n}_p"] = (exact[n][2] - exact[names[0]][2], own * rho * top * top, press)
    return kind, given, wanted, got


def _channel(rng, kind, rho, speed, size, mu):
    """A channel with a rectangular block, that enters with a parabola and leaves freely."""
    import skfem
    from scipy import sparse
    from scipy.sparse.linalg import splu
    u = rng.uniform
    w, h = 6.0, 2.0
    a, b = u(1.2, 2), u(0.4, 1)
    hole = [a, b, a + u(0.3, 0.8), b + u(0.3, 0.6)]
    points = {"a0": [u(0.3, 1), u(0.3, 1.7)], "a1": [hole[2] + u(0.2, 1), u(b, b + 0.5)], "a2": [u(4, 5), u(0.3, 1.7)]}
    nu = mu / rho / speed / size

    def theirs(degree):
        m, way = _their_mesh(w, h, None, hole, None, 0.4)
        V, Q = (skfem.Basis(m, skfem.ElementQuadP(d), mapping=way, intorder=3 * degree) for d in (degree, degree - 1))
        value, slope, dx = _tables(V)
        press = _tables(Q)[0]
        stiff = nu * sum(_join((V, V), g, g, dx) for g in slope)
        div = [-_join((Q, V), press, g, dx) for g in slope]
        tiny, edge = 1e-9, m.boundary_facets()
        left = m.facets_satisfying(lambda p: p[0] < tiny, boundaries_only=True)
        walls = np.setdiff1d(edge, m.facets_satisfying(lambda p: p[0] > w - tiny, boundaries_only=True))
        mid = m.p[:, m.facets[:, edge]].mean(1)
        block = np.unique(m.facets[:, edge[(mid[0] > tiny) & (mid[0] < w - tiny) & (mid[1] > tiny) & (mid[1] < h - tiny)]])
        n, known, enter = V.N, V.get_dofs(walls).all(), V.get_dofs(left).all()
        x = np.zeros(2 * n + Q.N)
        x[enter] = _imposed(skfem.FacetBasis(m, V.elem, mapping=way, facets=left, intorder=3 * degree), enter, lambda v, q: 4 * q.x[1] * (h - q.x[1]) / h ** 2 * v)
        free = np.setdiff1d(np.arange(len(x)), np.concatenate([known, known + n]))

        def equations(x, carried):
            """What is left of the equations with this flow, and their slope."""
            here = [x[k * n:(k + 1) * n][V.element_dofs.T] for k in (0, 1)]
            at = [np.einsum("ci,ciq->cq", u, value) for u in here]
            grad = [[np.einsum("ci,ciq->cq", u, g) for g in slope] for u in here]
            along = _join((V, V), value, at[0][:, None] * slope[0] + at[1][:, None] * slope[1], dx) * carried
            turn = [[_join((V, V), value, value, dx * grad[a][b]) * carried for b in (0, 1)] for a in (0, 1)]
            rest = [(stiff + along) @ x[k * n:(k + 1) * n] + div[k].T @ x[2 * n:] for k in (0, 1)]
            J = sparse.bmat([[stiff + along + turn[0][0], turn[0][1], div[0].T], [turn[1][0], stiff + along + turn[1][1], div[1].T], [div[0], div[1], None]], format="csc")
            return np.concatenate([*rest, div[0] @ x[:n] + div[1] @ x[n:2 * n]]), J
        for turn in range(30):
            rest, J = equations(x, float(turn > 0))
            step = splu(J[free][:, free]).solve(-rest[free])
            x[free] += step
            if turn and np.abs(step[:len(free) - Q.N]).max() < 1e-10:
                break
        else:
            raise RuntimeError("the reference did not arrive")
        rest = equations(x, 1.0)[0]
        unit, out = rho * speed ** 2, {}
        for k, name in enumerate("xy"):
            out["block_f" + name] = -rest[k * n + V.nodal_dofs[0, block]].sum() * unit * size
        spots = np.array(list(points.values())).T
        at, p = V.probes(spots), Q.probes(spots) @ x[2 * n:]
        for k, name in enumerate(points):
            out[name + "_u"], out[name + "_v"] = (at @ x[:n])[k] * speed, (at @ x[n:2 * n])[k] * speed
            out[name + "_p"] = p[k] * unit
        return {k: float(v) for k, v in out.items()}
    rows = [theirs(3), theirs(4)]
    fine, sizes = rows[1], {}
    for n in points:
        sizes[n + "_u"] = sizes[n + "_v"] = math.hypot(fine[n + "_u"], fine[n + "_v"])
        sizes[n + "_p"] = max(abs(fine[k + "_p"]) for k in points)
    sizes["block_fx"] = sizes["block_fy"] = math.hypot(fine["block_fx"], fine["block_fy"])
    scale = lambda v: [size * q for q in v]  # noqa: E731
    given = {"outer": {"rect": [0, 0, w * size, h * size]}, "holes": [{"rect": scale(hole), "name": "block"}], "density": rho, "viscosity": mu, "points": {n: scale(p) for n, p in points.items()},
             "borders": {"outer.left": {"velocity": [f"4*{speed!r}*y*({h * size!r} - y)/{(h * size) ** 2!r}", 0]}, "outer.right": "open"}}
    return kind, given, same(fine), between(*rows, sizes)


# ------------------------------------------------------------------ quantum states, against exact formulas and SciPy

def quantum(rng, i):
    kind = ("oscillator", "molecule", "atom", "square well", "smooth well", "any potential", "two layers", "any potential")[i % 8]
    u = rng.uniform
    mass = 10 ** u(-1.2, 0.5)
    from scipy.constants import e, epsilon_0, hbar, m_e
    unit = hbar ** 2 / (2 * m_e) / e * 1e18 / mass  # hbar^2/2m in eV nm^2
    states = rng.randint(1, 5)
    if kind == "oscillator":
        gap = 10 ** u(-2, 0.5)
        k = gap ** 2 / (4 * unit)
        wide = math.sqrt(2 * unit / gap)
        given = {"potential": f"{k!r}*(x - {wide!r})^2", "between": [-12 * wide, 14 * wide]}
        got = {f"energy_{n + 1}": gap * (n + 0.5) for n in range(states)} | {f"spread_{n + 1}": wide * math.sqrt(n + 0.5) for n in range(states)}
    elif kind == "molecule":
        mass = 10 ** u(2.9, 4.6)
        unit = hbar ** 2 / (2 * m_e) / e * 1e18 / mass
        depth, a, r = u(1, 8), u(10, 30), u(0.07, 0.25)
        given = {"potential": f"{depth!r}*((1 - exp(-{a!r}*(x - {r!r})))^2 - 1)", "between": [0.0, r + 25 / a]}
        s = math.sqrt(depth / unit) / a
        states = min(states, int(0.6 * s) or 1)
        got = {f"energy_{n + 1}": -unit * a * a * (s - n - 0.5) ** 2 for n in range(states)}
    elif kind == "atom":
        z, l = rng.randint(1, 4), rng.randint(0, 2)  # noqa: E741
        coulomb = e / (4 * math.pi * epsilon_0) * 1e9
        radius, last = 2 * unit / (z * coulomb), states + l
        given = {"potential": f"-{z}*coulomb/x", "between": [0, 6 * radius * last * (last + 4)], "around_centre": l}
        got = {f"energy_{n + 1}": -(z * coulomb) ** 2 / (4 * unit) / (n + 1 + l) ** 2 for n in range(states)}
        got |= {f"middle_{n + 1}": radius / 2 * (3 * (n + 1 + l) ** 2 - l * (l + 1)) for n in range(states)}
    elif kind in ("square well", "two layers"):
        from scipy.optimize import brentq
        d, v1 = u(1, 12), u(0.1, 1.5)
        v2 = v1 if kind == "square well" else v1 * u(1.1, 3)
        # Each state solves k d = n pi - asin(k/k1) - asin(k/k2).
        k1, k2 = math.sqrt(v1 / unit), math.sqrt(v2 / unit)
        f = lambda k, n: k * d - n * math.pi + math.asin(min(1, k / k1)) + math.asin(min(1, k / k2))  # noqa: E731
        ks = [brentq(f, 0, k1, args=(n,), xtol=1e-15, rtol=1e-14) for n in range(1, states + 1) if f(k1 * 0.98, n) > 0]
        if not ks:
            ks = [brentq(f, 0, k1, args=(1,), xtol=1e-15, rtol=1e-14)]
        got = {f"energy_{n + 1}": unit * k * k for n, k in enumerate(ks)}
        states = len(ks)
        tail = 18 / math.sqrt(max(v1 - unit * ks[-1] ** 2, 1e-4 * v1) / unit)
        given = {"potential": [{"from": -tail, "to": 0, "potential": v1}, {"from": 0, "to": d, "potential": 0}, {"from": d, "to": d + tail, "potential": v2}], "between": [-tail, d + tail]}
    elif kind == "smooth well":
        a, lam = u(0.3, 3), u(1.2, 7)
        states = min(states, max(1, math.ceil(lam - 0.3)))
        given = {"potential": f"-{unit * a * a * lam * (lam + 1)!r}/cosh({a!r}*x)^2", "between": [-20 / a / min(1, lam - states + 1), 20 / a / min(1, lam - states + 1)]}
        got = {f"energy_{n + 1}": -unit * a * a * (lam - n) ** 2 for n in range(states)}
    else:
        from scipy.linalg import eigvalsh
        c, w = [u(-3, 3) for _ in range(3)] + [10 ** u(-0.5, 1)], u(1, 6)
        dips = [(u(-5, 5), u(-0.6, 0.6), u(0.1, 0.4)) for _ in range(3)]
        V = lambda x: unit / w ** 2 * (sum(k * (x / w) ** (n + 1) for n, k in enumerate(c)) + sum(p * np.exp(-((x / w - q) / s) ** 2) for p, q, s in dips))  # noqa: E731
        text = f"{unit / w ** 2!r}*(" + " + ".join([f"{k!r}*(x/{w!r})^{n + 1}" for n, k in enumerate(c)] + [f"{p!r}*exp(-((x/{w!r} - {q!r})/{s!r})^2)" for p, q, s in dips]) + ")"
        far = w * (80 / c[3]) ** 0.25 * 2.2 + w
        given = {"potential": text, "between": [-far, far]}
        rows = []
        for n in (400, 600):  # Sine basis on even points (Colbert and Miller, 1992), whose error falls exponentially.
            x = np.linspace(-far, far, n + 1)[1:-1]
            j = np.arange(len(x))[:, None] - np.arange(len(x))
            with np.errstate(divide="ignore"):
                T = np.where(j == 0, math.pi ** 2 / 3, 2.0 * (-1.0) ** j / np.where(j == 0, 1, j) ** 2)
            vals = eigvalsh(unit * T / (2 * far / n) ** 2 + np.diag(V(x)), subset_by_index=[0, states - 1])
            rows.append({f"energy_{k + 1}": v for k, v in enumerate(vals)})
        got = between(*rows, {k: max(abs(v), unit / w ** 2) for k, v in rows[1].items()})
        given |= {"mass": mass, "states": states}
        return kind, given, same(got), got
    given |= {"mass": mass, "states": states}
    return kind, given, same(got), {k: (float(v), 1e-14 * abs(float(v)), abs(float(v))) for k, v in got.items()}


MAKE = {"motion": motion, "magnets": magnets, "optics": optics, "frames": frames, "fields": fields, "flow": flow, "quantum": quantum}
