"""Development groups of AUTONOMY_PROTOCOL.md. Each function gives one version with random numbers.

Returns {problem, reference, published}. `reference` is the better solution of the literature, or None in a control.
"""
from __future__ import annotations

import math

INF = math.inf


def compressor(rng, control=False):
    ratio, a, loss = rng.uniform(4, 40), rng.uniform(0.2, 0.3), 0.0 if control else rng.uniform(0.01, 0.05)

    def score(d, mesh):
        total, heat, work = sum(v[0] for _, v in d), 1.0, 0.0
        for _, (share,) in d:
            rise = ratio ** (a * share / total)
            work += heat * (rise - 1) / a
            if control:
                heat *= rise  # the gas goes hot to the next stage
        return math.log(ratio) / (work + loss * len(d))
    problem = {"name": "compressor", "parts": {"stage": {"share": [0.05, 1]}}, "score": score, "rivals": [[["stage", {}]]], "ordered": True}
    many = [[("stage", [1.0])] * n for n in range(1, 7)]
    one = math.log(ratio) / ((ratio ** a - 1) / a + loss)
    return {"problem": problem, "reference": None if control else max(many, key=lambda d: score(d, 1)),
            "published": [{"name": "work of one adiabatic stage", "compute": lambda: score(many[0], 1), "value": one, "tolerance": 1e-9}]}


def rocket(rng, control=False):
    speed, dry = rng.uniform(1.2, 2.2), rng.uniform(0.06, 0.12)

    def score(d, mesh):
        total, out = sum(v[0] for _, v in d), 1.0
        for _, (share,) in d:
            left = (math.exp(-speed * share / total) - dry) / (1 - dry)
            if left <= 0:
                raise ValueError("the stage cannot lift itself")
            out *= left
        return out
    problem = {"name": "rocket", "parts": {"stage": {"share": [0.05, 1]}}, "score": score, "rivals": [[["stage", {}]]], "ordered": True, "most": 4}
    return {"problem": problem, "reference": [("stage", [1.0])] * 4,
            "published": [{"name": "rocket equation", "compute": lambda: score([("stage", [1.0])], 1), "value": (math.exp(-speed) - dry) / (1 - dry), "tolerance": 1e-9}]}


def cantilever(rng, control=False):
    power, spread = rng.choice([2, 3]), rng.uniform(0, 1)  # height only, or a scaled section; part of the load is distributed

    def moment(x):
        return (1 - spread) * (1 - x) + spread * (1 - x) ** 2 / 2

    def score(d, mesh):
        total, start, mass, sag, n = sum(v[0] for _, v in d), 0.0, 0.0, 0.0, 4 * mesh
        for _, (length, height) in d:
            length /= total
            mass += length * height
            for i in range(n):
                x = start + length * (i + 0.5) / n
                sag += length / n * moment(x) * (1 - x) / height ** power
            start += length
        return 1 / (sag * mass ** power)
    problem = {"name": "cantilever", "parts": {"segment": {"length": [0.05, 1], "height": [0.1, 1]}}, "score": score, "ordered": True,
               "rivals": [[["segment", {"length": 1}]]], "numbers": 4, "meshes": [1, 4, 16]}
    exact = 1 / ((1 - spread) / 3 + spread / 8)
    return {"problem": problem, "reference": "2 segments", "family": [["segment", {}], ["segment", {}]],
            "published": [{"name": "uniform beam", "compute": lambda: score([("segment", [1, 1])], 60), "value": exact, "tolerance": 1e-3}]}


def pulses(rng, control=False):
    error = rng.uniform(0.1, 0.35)

    def score(d, mesh):
        n, bad = 4 * mesh + 1, 0.0
        for i in range(n):
            scale, m = 1 + error * (2 * i / (n - 1) - 1), (0.0, 0.0, 1.0)
            for _, (angle, phase) in d:
                x, y, z = m
                c, s, cp, sp = math.cos(angle * scale), math.sin(angle * scale), math.cos(phase), math.sin(phase)
                along, across = x * cp + y * sp, -x * sp + y * cp
                across, z = across * c - z * s, across * s + z * c
                m = (along * cp - across * sp, along * sp + across * cp, z)
            bad += (1 + m[2]) / 2
        return 1 / (bad / n + 1e-3)
    problem = {"name": "pulses", "parts": {"pulse": {"angle": [0, 2 * math.pi], "phase": [0, 2 * math.pi]}}, "score": score, "ordered": True,
               "rivals": [[["pulse", {"phase": 0}]]], "numbers": 5, "most": 5, "meshes": [1, 4, 16]}
    half = math.pi / 2
    return {"problem": problem, "reference": [("pulse", [half, 0]), ("pulse", [math.pi, half]), ("pulse", [half, 0])],
            "published": [{"name": "inversion by one pulse", "compute": lambda: score([("pulse", [math.pi, 0])], 50),
                           "value": 1 / (0.5 - math.sin(math.pi * error) / (2 * math.pi * error) + 1e-3), "tolerance": 2e-2}]}


def doses(rng, control=False):
    decay, count = rng.uniform(0.2, 0.9), rng.choice([4, 5, 6])

    def score(d, mesh):
        if len(d) != count:
            raise ValueError("a dose is missing")
        level, low, high = 0.0, INF, 0.0
        for _, (amount,) in d:
            level += amount
            high = max(high, level)
            level *= math.exp(-decay)
            low = min(low, level)
        return low / high
    problem = {"name": "doses", "parts": {"dose": {"amount": [0, 1]}}, "score": score, "ordered": True, "most": count,
               "rivals": [[["dose", {}]] + [["dose", {"amount": "=1"}]] * (count - 1)]}
    keep = 1 - math.exp(-decay)
    return {"problem": problem, "reference": [("dose", [1.0])] + [("dose", [keep])] * (count - 1),
            "published": [{"name": "loading dose", "compute": lambda: score([("dose", [1.0])] + [("dose", [keep])] * (count - 1), 1),
                           "value": math.exp(-decay), "tolerance": 1e-9}]}


def shaper(rng, control=False):
    if control:
        reach = rng.uniform(1, 9)

        def score(d, mesh):  # pushes of a unit mass, then full brake. The time is scaled to cover the distance
            speed = place = time = 0.0
            for _, (force, length) in d:
                place += speed * length + force * length ** 2 / 2
                speed += force * length
                time += length
            place += speed * abs(speed) / 2
            time += abs(speed)
            if place <= 1e-9:
                raise ValueError("it never arrives")
            return 1 / (time * math.sqrt(reach / place))
        problem = {"name": "fastest move", "parts": {"push": {"force": [-1, 1], "time": [0.05, 1]}}, "score": score, "ordered": True,
                   "rivals": [[["push", {"time": 1}]]]}
        return {"problem": problem, "reference": None,
                "published": [{"name": "bang-bang time", "compute": lambda: score([("push", [1, 1])], 1), "value": 1 / (2 * math.sqrt(reach)), "tolerance": 1e-9}]}
    spread, price = rng.uniform(0.05, 0.3), rng.uniform(0.02, 0.1)

    def score(d, mesh):
        total, n, worst = sum(v[1] for _, v in d), 4 * mesh + 1, 0.0
        for i in range(n):
            w = 2 * math.pi * (1 + spread * (2 * i / (n - 1) - 1))
            c = sum(h * math.cos(w * t) for _, (t, h) in d) / total
            s = sum(h * math.sin(w * t) for _, (t, h) in d) / total
            worst = max(worst, math.hypot(c, s))
        times = [v[0] for _, v in d]
        return 1 / (worst + price * (1 + max(times) - min(times)))
    problem = {"name": "shaper", "parts": {"step": {"time": [0, 2], "height": [0.05, 1]}}, "score": score, "meshes": [1, 4, 16],
               "rivals": [[["step", {"height": 1}]]], "numbers": 4}
    shapes = [[("step", [0, 1]), ("step", [0.5, 1])], [("step", [0, 0.5]), ("step", [0.5, 1]), ("step", [1, 0.5])]]
    return {"problem": problem, "reference": max(shapes, key=lambda d: score(d, 4)),
            "published": [{"name": "two equal steps", "compute": lambda: score(shapes[0], 4), "value": 1 / (math.sin(math.pi / 2 * spread) + 1.5 * price), "tolerance": 1e-6}]}


def solar(rng, control=False):
    heat, loss = rng.uniform(4500, 6500) * 8.617e-5, rng.uniform(0.0, 0.02)

    def photons(gap):  # photons above the gap, in units of (kT)^3: the integral of x^2 / (e^x - 1)
        x = gap / heat
        return sum(math.exp(-k * x) * (x * x / k + 2 * x / k ** 2 + 2 / k ** 3) for k in range(1, 40))

    def score(d, mesh):
        gaps = sorted((v[0] for _, v in d), reverse=True)
        used = got = 0.0
        for g in gaps:
            n = photons(g)
            got += g / heat * (n - used)
            used = n
        return got / (math.pi ** 4 / 15) - loss * len(gaps)
    problem = {"name": "solar", "parts": {"junction": {"gap": [0.2, 4]}}, "score": score, "rivals": [[["junction", {}]]], "most": 4}
    return {"problem": problem, "reference": "3 junctions", "family": [["junction", {}]] * 3,
            "published": [{"name": "Shockley-Queisser ultimate efficiency", "compute": lambda: score([("junction", [2.17 * heat])], 1) + loss, "value": 0.44, "tolerance": 0.01}]}


def markdown(rng, control=False):
    shape = rng.uniform(1, 2.5) if control else rng.uniform(0.6, 2.5)  # share of customers above v: (1 - v)^shape

    if control:
        def score(d, mesh):  # one customer picks the lottery that suits them best, or none
            n, money = 400 * mesh, 0.0
            for i in range(n):
                v = 1 - ((i + 0.5) / n) ** (1 / shape)
                pick, pay = 0.0, 0.0
                for _, (chance, price) in d:
                    if chance * (v - price) > pick:
                        pick, pay = chance * (v - price), chance * price
                money += pay
            return money / n
        problem = {"name": "lotteries", "parts": {"offer": {"chance": [0, 1, 1], "price": [0, 1]}}, "score": score, "meshes": [1, 4, 16],
                   "rivals": [[["offer", {"chance": 1}]]], "most": 4}
    else:
        def score(d, mesh):
            money, sold = 0.0, 0.0
            for price in sorted((v[0] for _, v in d), reverse=True):
                buyers = (1 - price) ** shape
                money += price * (buyers - sold)
                sold = buyers
            return money
        problem = {"name": "markdown", "parts": {"price": {"level": [0, 1]}}, "score": score, "rivals": [[["price", {}]]], "most": 3}
    top = 1 / (1 + shape)
    one = [("offer", [1, top])] if control else [("price", [top])]
    return {"problem": problem, "reference": None if control else "3 prices", "family": [["price", {}]] * 3,
            "published": [{"name": "monopoly price", "compute": lambda: score(one, 4), "value": top * (1 - top) ** shape, "tolerance": 5e-3}]}


GROUPS = {"compressor": (compressor, True), "rocket": (rocket, False), "cantilever": (cantilever, False), "pulses": (pulses, False), "doses": (doses, False),
          "shaper": (shaper, True), "solar": (solar, False), "markdown": (markdown, True)}
