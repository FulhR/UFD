"""Reserved groups of AUTONOMY_PROTOCOL.md, written after both tools were committed (4ace115). Same form as autonomy_dev."""
from __future__ import annotations

import math

PI = math.pi


def _pack(problem, published, reference=None, family=None):
    return {"problem": problem, "published": published, "reference": reference, "family": family}


def coils(rng, control=False):
    reach = rng.uniform(0.2, 0.5)

    def field(d, z):
        return sum(turns * r * r / (r * r + (z - at) ** 2) ** 1.5 for _, (r, at, turns) in d)

    def score(d, mesh):  # digits of uniformity along the axis
        middle, n = field(d, 0.0), 6 * mesh
        if abs(middle) < 0.05:
            raise ValueError("no field")
        return -math.log10(max(abs(field(d, reach * i / n) / middle - 1) for k in (1, -1) for i in range(k, k * n + k, k)) + 1e-9)
    problem = {"name": "coils", "parts": {"loop": {"radius": [0.5, 1.5], "place": [-1.5, 1.5], "turns": [0.05, 1]}}, "score": score, "meshes": [1, 4, 16],
               "rivals": [[["loop", {"turns": 1}], ["loop", {"radius": "=1", "place": "~1", "turns": 1}]]], "numbers": 5, "most": 6}
    pair = [("loop", [1, 0.5, 1]), ("loop", [1, -0.5, 1])]
    return _pack(problem, [{"name": "field of the Helmholtz pair", "compute": lambda: field(pair, 0), "value": 2 * 0.8 ** 1.5, "tolerance": 1e-9}], "two pairs",
                 [["loop", {"turns": 1}], ["loop", {"radius": "=1", "place": "~1", "turns": 1}], ["loop", {}], ["loop", {"radius": "=3", "place": "~3", "turns": "=3"}]])


def coating(rng, control=False):
    glass, band = rng.uniform(1.5, 3.5), rng.uniform(0.15, 0.4)

    def reflect(d, wave):  # wave: centre wavelength over wavelength
        a, b, c, e = 1, 0, 0, 1
        for _, (n, thick) in d:
            x = 2 * PI * thick * wave
            p, q = math.cos(x), math.sin(x)
            a, b, c, e = a * p + b * 1j * n * q, a * 1j * q / n + b * p, c * p + e * 1j * n * q, c * 1j * q / n + e * p
        y, z = a + b * glass, c + e * glass
        return abs((y - z) / (y + z)) ** 2

    def score(d, mesh):
        n = 6 * mesh
        return 1 / (sum(reflect(d, 1 + band * (2 * i / n - 1)) for i in range(n + 1)) / (n + 1) + 1e-3)
    problem = {"name": "coating", "parts": {"layer": {"index": [1.3, 2.6], "thickness": [0.02, 0.6]}}, "score": score, "meshes": [1, 4, 16], "ordered": True,
               "rivals": [[["layer", {}]]], "numbers": 4}
    return _pack(problem, [{"name": "quarter-wave layer", "compute": lambda: reflect([("layer", [1.4, 0.25])], 1), "value": ((1.96 - glass) / (1.96 + glass)) ** 2, "tolerance": 1e-9}],
                 "two layers", [["layer", {}], ["layer", {}]])


def transformer(rng, control=False):
    load, band = rng.uniform(2, 10), 0.0 if control else rng.uniform(0.2, 0.6)

    def reflect(d, wave):
        z = load
        for _, (own, length) in d:  # from the load to the line
            t = 1j * math.tan(2 * PI * length * wave)
            z = own * (z + own * t) / (own + z * t)
        return abs((z - 1) / (z + 1))

    def score(d, mesh):
        n = 6 * mesh
        return 1 / (max(reflect(d, 1 + band * (2 * i / n - 1)) for i in range(n + 1)) + 0.01)
    problem = {"name": "transformer", "parts": {"section": {"impedance": [1, load], "length": [0.05, 0.45, 0.25]}}, "score": score, "meshes": [1, 4, 16], "ordered": True,
               "rivals": [[["section", {"length": 0.25}]]], "numbers": 4}
    return _pack(problem, [{"name": "matched at the centre", "compute": lambda: 1 + reflect([("section", [math.sqrt(load), 0.25])], 1), "value": 1, "tolerance": 1e-9}],
                 None if control else "two sections", [["section", {"length": 0.25}]] * 2)


def reactor(rng, control=False):
    seed, total = rng.uniform(0.01, 0.05), rng.uniform(2, 5)

    def score(d, mesh):  # 1 / part that does not react, for the same total volume
        whole, x = sum(v[0] for _, v in d), 0.0
        for kind, (share,) in d:
            t = total * share / whole
            if control:
                x = 1 - (1 - x) * math.exp(-t) if kind == "tube" else (x + t) / (1 + t)
            elif kind == "tube":
                g = (seed + x) / (1 - x) * math.exp((1 + seed) * t)
                x = (g - seed) / (1 + g)
            else:
                b = 1 - t * (1 - seed)
                x = (-b + math.sqrt(b * b + 4 * t * (x + t * seed))) / (2 * t)
        return 1 / (1 - x)
    problem = {"name": "reactor", "parts": {"tank": {"share": [0.05, 1]}, "tube": {"share": [0.05, 1]}}, "score": score, "ordered": True,
               "rivals": [[["tank", {}]], [["tube", {}]]]}

    def balance():  # what reacts in a tank equals its rate times its volume
        x = 1 - 1 / score([("tank", [1])], 1)
        return x / total / ((1 - x) * (1 if control else seed + x))
    return _pack(problem, [{"name": "mass balance of a tank", "compute": balance, "value": 1, "tolerance": 1e-9}], None if control else "tank and tube", [["tank", {}], ["tube", {}]])


def column(rng, control=False):
    power, top = rng.choice([1, 2, 3]), rng.uniform(0, 0.25)  # stiffness as area to a power. Part of the length hangs free of the optimum: a rigid head

    def score(d, mesh):  # buckling load of a column fixed at the base, for the same volume
        whole = sum(v[0] for _, v in d)
        volume = sum(length * area for _, (length, area) in d) / whole
        rows = [(length / whole, (area / volume) ** power) for _, (length, area) in d]  # from the head to the base

        def stands(load):
            before, phase = None, math.atan(math.sqrt(load / rows[0][1]) * top)
            for length, stiff in rows:
                k = math.sqrt(load / stiff)
                if before is not None:
                    phase = math.atan(math.tan(phase) * k / before)
                phase += k * length
                if phase >= PI / 2:
                    return False
                before = k
            return True
        low, high = 0.0, 40.0
        for _ in range(45):
            middle = (low + high) / 2
            low, high = (middle, high) if stands(middle) else (low, middle)
        return low
    problem = {"name": "column", "parts": {"segment": {"length": [0.05, 1], "area": [0.1, 1]}}, "score": score, "ordered": True, "rivals": [[["segment", {"length": 1}]]], "numbers": 4}

    def known():  # tan(k) = 1 / (k top) for a uniform column with a rigid head
        k = math.sqrt(score([("segment", [1, 1])], 1))
        return 1 + math.cos(k) - math.sin(k) * k * top
    return _pack(problem, [{"name": "uniform column", "compute": known, "value": 1, "tolerance": 1e-6}], "two segments", [["segment", {}], ["segment", {}]])


def dampers(rng, control=False):
    mass = rng.uniform(0.02, 0.1)

    def score(d, mesh):  # 1 / largest amplification
        whole, worst, n = sum(v[0] for _, v in d), 0.0, 40 * mesh
        for i in range(n + 1):
            w = 0.7 + 0.6 * i / n
            total = 1 - w * w
            for _, (share, tuning, damping) in d:
                spring = tuning * tuning + 2j * damping * tuning * w
                total -= w * w * mass * share / whole * spring / (spring - w * w)
            worst = max(worst, 1 / abs(total))
        return 1 / worst
    problem = {"name": "dampers", "parts": {"damper": {"share": [0.1, 1], "tuning": [0.75, 1.2], "damping": [0.01, 0.4]}}, "score": score, "meshes": [1, 4, 16],
               "rivals": [[["damper", {"share": 1}]]], "numbers": 4, "most": 5}
    best = [("damper", [1, 1 / (1 + mass), math.sqrt(3 * mass / (8 * (1 + mass)))])]
    return _pack(problem, [{"name": "Den Hartog's damper", "compute": lambda: score(best, 16), "value": 1 / math.sqrt(1 + 2 / mass), "tolerance": 0.02}],
                 "two dampers", [["damper", {"share": 1}], ["damper", {"share": 1}]])


def achromat(rng, control=False):
    crown, flint, weight = rng.uniform(55, 80), rng.uniform(25, 40), rng.uniform(0.01, 0.06)

    def score(d, mesh):  # thin lenses in contact, scaled to the same power. Strong lenses are punished for their other aberrations
        whole = sum(v[0] for _, v in d)
        if abs(whole) < 0.05:
            raise ValueError("no power")
        colour = sum(p / whole / (flint + (crown - flint) * g) for _, (p, g) in d)
        return 1 / (crown * abs(colour) + weight * sum((p / whole) ** 2 for _, (p, _) in d))
    problem = {"name": "achromat", "parts": {"lens": {"power": [-1, 1], "glass": [0, 1]}}, "score": score, "rivals": [[["lens", {"power": 1}]]], "most": 4}
    pair = [("lens", [1, 1]), ("lens", [-flint / crown, 0])]
    return _pack(problem, [{"name": "achromatic pair has no colour", "compute": lambda: 1 / score(pair, 1), "value": weight * (crown ** 2 + flint ** 2) / (crown - flint) ** 2, "tolerance": 1e-9}], pair)


def antennas(rng, control=False):
    pairs, edge = rng.choice([4, 5]), rng.uniform(1.0, 1.3)

    def beam(d, u):
        x, total = 0.0, 0.0
        for i, (_, (gap,)) in enumerate(d):
            x += gap / 2 if i == 0 else gap
            total += math.cos(2 * PI * x * u)
        return total / len(d)

    def score(d, mesh):  # 1 / highest side lobe. The main beam has a fixed width
        if len(d) != pairs:
            raise ValueError("an antenna is missing")
        n, first = 60 * mesh, edge / (pairs * 1.2)
        return 1 / max(abs(beam(d, first + (1 - first) * i / n)) for i in range(n + 1))
    problem = {"name": "antennas", "parts": {"gap": {"width": [0.3, 1.2]}}, "score": score, "meshes": [1, 4, 16], "ordered": True, "most": pairs, "numbers": pairs,
               "rivals": [[["gap", {}]] + [["gap", {"width": "=1"}]] * (pairs - 1)]}
    n, u = 2 * pairs, 0.17
    return _pack(problem, [{"name": "equally spaced antennas", "compute": lambda: beam([("gap", [0.5])] * pairs, u), "value": math.sin(n * PI * u / 2) / (n * math.sin(PI * u / 2)), "tolerance": 1e-9}],
                 "free gaps", [["gap", {}]] * pairs)


def tariff(rng, control=False):
    cost, low = rng.uniform(0.05, 0.3), 1.0 if control else rng.uniform(0.3, 0.7)

    def score(d, mesh):  # profit for each customer, who takes the best offer or none
        n, money = 1 if control else 30 * mesh, 0.0
        for i in range(n):
            want = low + (1 - low) * (i + 0.5) / n
            best, pay = -1e-12, 0.0
            for _, (fee, price) in d:
                units = max(0.0, want - price)
                if units ** 2 / 2 - fee > best:
                    best, pay = units ** 2 / 2 - fee, fee + (price - cost) * units if units else 0.0
            money += pay
        return money / n
    parts = {"offer": {"fee": [0, 0.5, 0], "price": [0, 1]}}
    problem = {"name": "tariff", "parts": parts, "score": score, "meshes": [1, 4, 16], "rivals": [[["offer", {}]] if control else [["offer", {"fee": 0}]]], "numbers": 4 if control else 3, "most": 4}
    top = (1 + cost) / 2
    known = {"name": "price per unit for one kind of customer", "compute": lambda: score([("offer", [0, top])], 1), "value": (1 - cost) ** 2 / 4, "tolerance": 1e-9}
    if not control:
        known = {"name": "price per unit when everybody buys", "compute": lambda: score([("offer", [0, low])], 16), "value": (low - cost) * (1 - low) / 2, "tolerance": 1e-2}
    return _pack(problem, [known], None if control else "fee and price", [["offer", {}]])


def network(rng, control=False):
    if control:  # a triangle with an angle above 120 degrees: straight links are the shortest network
        angle, side = math.radians(rng.uniform(122, 160)), rng.uniform(0.5, 1)
        towns = [(1, 0.2), (0, 0.2), (1 + side * math.cos(PI - angle), 0.2 + side * math.sin(PI - angle))]
        exact = 1 + side
    else:
        long = rng.uniform(1.0, 1.8)
        towns = [(0, 0), (long, 0), (0, 1), (long, 1)]
        exact = 2 + long

    def score(d, mesh):  # 1 / length of the shortest links that join every town and new point
        points = towns + [tuple(v) for _, v in d]
        far, total = [math.dist(points[0], p) for p in points], 0.0
        left = set(range(1, len(points)))
        while left:
            i = min(left, key=far.__getitem__)
            left.remove(i)
            total += far[i]
            for j in left:
                far[j] = min(far[j], math.dist(points[i], points[j]))
        return 1 / total
    problem = {"name": "network", "parts": {"point": {"x": [0, 2], "y": [0, 1.2]}}, "score": score, "rivals": [[]], "numbers": 4, "most": 4}
    third = math.sqrt(3) / 6
    known = [{"name": "straight links", "compute": lambda: 1 / score([], 1), "value": exact, "tolerance": 1e-9}]
    return _pack(problem, known, None if control else [("point", [third, 0.5]), ("point", [long - third, 0.5])])


def orbits(rng, control=False):
    ratio = rng.uniform(3, 11) if control else rng.uniform(20, 60)

    def cost(stops):  # impulses along the velocity, from the circle of radius 1 to that of `ratio`, turning at each stop
        speed, at, total = 1.0, 1.0, 0.0
        for to in stops:
            total += abs(math.sqrt(2 / at - 2 / (at + to)) - speed)
            speed, at = math.sqrt(2 / to - 2 / (at + to)), to
        return total + abs(math.sqrt(1 / at) - speed)

    def score(d, mesh):
        return 1 / cost([math.exp(v[0]) for _, v in d] + [ratio])
    far = math.log(40 * ratio)
    problem = {"name": "orbits", "parts": {"stop": {"log radius": [0, far]}}, "score": score, "ordered": True, "rivals": [[]], "most": 3}
    return _pack(problem, [{"name": "largest cost of Hohmann's transfer", "compute": lambda: cost([15.58172]), "value": 0.536258, "tolerance": 1e-5}], None if control else [("stop", [far])])


def mirror(rng, control=False):
    half = rng.uniform(0.25, 0.6)

    def score(d, mesh):  # 1 / blur of parallel light at a distance of 1
        if sum(kind == "surface" for kind, _ in d) != 1:
            raise ValueError("one surface")
        curve, conic = next(v for kind, v in d if kind == "surface")
        terms, n, blur = [v for kind, v in d if kind == "term"], 6 * mesh, 0.0
        for i in range(1, n + 1):
            r = half * i / n
            root = math.sqrt(1 - (1 + conic) * curve ** 2 * r * r)
            high = curve * r * r / (1 + root) + sum(a * r ** (4 + 2 * round(p)) for a, p in terms)
            slope = curve * r / root + sum(a * (4 + 2 * round(p)) * r ** (3 + 2 * round(p)) for a, p in terms)
            blur += r * (r - (1 - high) * 2 * slope / (1 - slope ** 2)) ** 2
        return 1 / (math.sqrt(blur / n) + 1e-3)
    problem = {"name": "mirror", "parts": {"surface": {"curvature": [0.4, 0.6], "conic": [-2, 1, 0]}, "term": {"size": [-0.1, 0.1], "power": [0, 2]}}, "score": score,
               "meshes": [1, 4, 16], "rivals": [[["surface", {"conic": -1 if control else 0}]]], "most": 4}
    return _pack(problem, [{"name": "a paraboloid has no blur", "compute": lambda: score([("surface", [0.5, -1])], 4), "value": 1000, "tolerance": 1e-6}], None if control else [("surface", [0.5, -1])])


def quadrature(rng, control=False):
    waves = [(rng.uniform(1.5, 6), rng.uniform(0, 2 * PI)) for _ in range(6)]

    def score(d, mesh):  # 1 / largest error of the mean of the functions between 0 and 1
        whole, worst = sum(v[1] for _, v in d), 0.0
        for w, a in waves:
            if control:
                worst = max(worst, abs(sum(k * (a + w * x) for _, (x, k) in d) / whole - a - w / 2))
            else:
                worst = max(worst, abs(sum(k * math.cos(w * x + a) for _, (x, k) in d) / whole - (math.sin(w + a) - math.sin(a)) / w))
        return 1 / (worst + 1e-3)
    problem = {"name": "quadrature", "parts": {"node": {"place": [0, 1], "weight": [0.05, 1]}}, "score": score, "rivals": [[["node", {"weight": 1}]]], "numbers": 4}
    g2, g3 = math.sqrt(1 / 12), math.sqrt(3 / 20)
    gauss = [[("node", [0.5 - g2, 1]), ("node", [0.5 + g2, 1])], [("node", [0.5 - g3, 5 / 8]), ("node", [0.5, 1]), ("node", [0.5 + g3, 5 / 8])]]

    def exact():  # three Gauss points integrate a polynomial of degree 5
        return sum(k * x ** 5 for _, (x, k) in gauss[1]) / sum(k for _, (_, k) in gauss[1])
    return _pack(problem, [{"name": "Gauss with three points", "compute": exact, "value": 1 / 6, "tolerance": 1e-9}], None if control else max(gauss, key=lambda d: score(d, 1)))


def cryogenics(rng, control=False):
    cold, loss, growth = rng.choice([4.2, 20.0]), rng.uniform(0.0, 0.03), rng.uniform(0, 0.8)  # conductivity as temperature to a power

    def flow(a, b):
        return (b ** (1 + growth) - a ** (1 + growth)) / (300 ** (1 + growth) - cold ** (1 + growth))

    def score(d, mesh):  # work of ideal coolers at every intercept and at the cold end, against no intercept at all
        rows = sorted((at, cold * (300 / cold) ** heat) for _, (at, heat) in d)
        place, warm, heats = 0.0, cold, []
        for at, t in rows + [(1.0, 300.0)]:
            if at - place < 1e-3 or t < warm:
                raise ValueError("heat would flow back")
            heats.append((flow(warm, t) / (at - place), warm))
            place, warm = at, t
        work, before = 0.0, 0.0
        for heat, t in heats:
            if heat < before - 1e-12:
                raise ValueError("an intercept would have to heat")
            work += (heat - before) * (300 / t - 1)
            before = heat
        return 1 / (work / (300 / cold - 1) + loss * len(d))
    problem = {"name": "cryogenics", "parts": {"intercept": {"place": [0, 1], "temperature": [0, 1]}}, "score": score, "rivals": [[]], "numbers": 4, "most": 5}
    return _pack(problem, [{"name": "no intercept", "compute": lambda: score([], 1), "value": 1, "tolerance": 1e-9}], "one intercept", [["intercept", {}]])


def slide(rng, control=False):
    long = rng.uniform(1, 3)

    def score(d, mesh):  # 1 / time to slide without friction, with g = 1 and a fall of 1
        x = y = time = speed = 0.0
        for along, down in sorted((v[0], v[1]) for _, v in d) + [(1.0, 1.0)]:
            now = math.sqrt(2 * down)
            if speed + now <= 0:
                raise ValueError("it does not move")
            time += 2 * math.hypot((along - x) * long, down - y) / (speed + now)
            x, y, speed = along, down, now
        return 1 / time
    problem = {"name": "slide", "parts": {"corner": {"along": [0, 1], "down": [0, 2]}}, "score": score, "rivals": [[]], "numbers": 4, "most": 6}
    return _pack(problem, [{"name": "straight ramp", "compute": lambda: 1 / score([], 1), "value": math.sqrt(2 * (long ** 2 + 1)), "tolerance": 1e-9}], "two corners", [["corner", {}], ["corner", {}]])


def insulation(rng, control=False):
    thick, better = rng.uniform(0.5, 3), rng.uniform(1.5, 4)  # total thickness over the radius of the pipe, and how much better the foam is

    def score(d, mesh):  # resistance to the flow of heat
        whole, r, total = sum(v[0] for _, v in d), 1.0, 0.0
        if not control and {kind for kind, _ in d} != {"foam", "wool"}:
            raise ValueError("both materials are needed")
        for kind, (share,) in d:
            out = r + thick * share / whole
            total += math.log(out / r) * (better if kind == "foam" else 1)
            r = out
        return total
    parts = {"wool": {"share": [0.3, 1]}} | ({} if control else {"foam": {"share": [0.3, 1]}})
    # The amounts of both materials are the same. Only the order is open.
    if not control:
        plain = score

        def score(d, mesh):
            amounts = {k: sum(v[0] for kind, v in d if kind == k) for k in ("foam", "wool")}
            if abs(amounts["foam"] - amounts["wool"]) > 1e-6 * amounts["foam"]:
                raise ValueError("the same amount of both")
            return plain(d, mesh)
        parts = {k: {"share": [0.3, 1, 1]} for k in ("wool", "foam")}
    problem = {"name": "insulation", "parts": parts, "score": score, "ordered": True, "numbers": 2,
               "rivals": [[["wool", {}]]] if control else [[["wool", {"share": 1}], ["foam", {"share": 1}]]]}
    known = [{"name": "two layers in series", "compute": lambda: score([("wool", [1]), ("wool" if control else "foam", [1])], 1),
              "value": math.log(1 + thick) if control else math.log(1 + thick / 2) + better * math.log((1 + thick) / (1 + thick / 2)), "tolerance": 1e-9}]
    return _pack(problem, known, None if control else [("foam", [1]), ("wool", [1])])


def warehouses(rng, control=False):
    fixed, wide = rng.uniform(0.6, 0.9) if control else rng.uniform(0.02, 0.1), rng.uniform(1, 1.6)

    def distance(d, n):
        total = 0.0
        for i in range(n):
            for j in range(n):
                x, y = wide * (i + 0.5) / n, (j + 0.5) / n
                total += min(math.hypot(x - a * wide, y - b) for _, (a, b) in d)
        return total / n ** 2

    def score(d, mesh):
        return 1 / (distance(d, 6 * mesh) + fixed * len(d)) if d else 0.0
    problem = {"name": "warehouses", "parts": {"site": {"x": [0, 1], "y": [0, 1]}}, "score": score, "meshes": [1, 2, 4], "rivals": [[["site", {}]]], "numbers": 4}
    a, b = wide / 2, 0.5
    c = math.hypot(a, b)  # mean distance from the centre of a rectangle
    exact = c / 3 + (a * a * math.log((b + c) / a) / b + b * b * math.log((a + c) / b) / a) / 6
    return _pack(problem, [{"name": "mean distance to the centre", "compute": lambda: distance([("site", [0.5, 0.5])], 24), "value": exact, "tolerance": 0.01}],
                 None if control else "two sites", [["site", {}], ["site", {}]])


def sampling(rng, control=False):
    good, bad = rng.uniform(0.01, 0.02), rng.uniform(0.06, 0.1)

    def plan(d, rate):
        """Chance of acceptance and mean number of pieces, with Poisson's law."""
        live, accepted, pieces = {0: 1.0}, 0.0, 0.0
        for i, (_, (size, accept, gap)) in enumerate(d):
            size, accept = round(size), round(accept)
            reject = accept + 1 if i == len(d) - 1 else accept + round(gap)
            pieces += size * sum(live.values())
            following: dict = {}
            p0 = math.exp(-size * rate)
            for had, chance in live.items():
                p = p0 * chance
                for new in range(reject - had):
                    if had + new <= accept:
                        accepted += p
                    else:
                        following[had + new] = following.get(had + new, 0.0) + p
                    p *= size * rate / (new + 1)
            live = following
        return accepted, pieces

    def score(d, mesh):  # 1 / mean pieces for good lots. Both risks are limited, 5 % and 10 %
        yes, pieces = plan(d, good)
        no, _ = plan(d, bad)
        return 1 / (pieces * (1 + 20 * max(0.0, 0.95 - yes) + 20 * max(0.0, no - 0.10)))
    problem = {"name": "sampling", "parts": {"sample": {"size": [5, 200], "accept": [0, 8], "gap": [1, 8, 1]}}, "score": score, "ordered": True,
               "rivals": [[["sample", {"gap": 1}]]], "numbers": 5, "most": 3}

    def double():  # plans with two equal samples, all of them
        best = max(((score([("sample", [n, a, g]), ("sample", [n, b, 1])], 1), n, a, g, b) for n in range(10, 120, 2) for a in range(4) for g in range(2, 7) for b in range(a, 9)))
        _, n, a, g, b = best
        return max(([("sample", [m, a, g]), ("sample", [m, b, 1])] for m in range(n - 2, n + 3)), key=lambda d: score(d, 1))
    return _pack(problem, [{"name": "accept with no defects", "compute": lambda: plan([("sample", [50, 0, 1])], good)[0], "value": math.exp(-50 * good), "tolerance": 1e-9}], double)


GROUPS = {f.__name__: (f, f.__name__ in ("transformer", "reactor", "tariff", "network", "orbits", "mirror", "quadrature", "insulation", "warehouses"))
          for f in (coils, coating, transformer, reactor, column, dampers, achromat, antennas, tariff, network, orbits, mirror, quadrature, cryogenics, slide,
                    insulation, warehouses, sampling)}
