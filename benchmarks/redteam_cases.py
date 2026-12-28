"""Cases with hidden mistakes for tools/ufd_redteam.py, in six fields. Written after the tool was fixed. See REDTEAM_PROTOCOL.md.

Every field has a design with many numbers, a classical rival with two, and one program that scores both on a mesh.
`make(field, kind, number)` returns the case, exactly as an author who had made that mistake would give it, and the truth.
"""
import cmath
import math
import random

from benchmarks import redteam_fields

KINDS = ("rival", "mesh", "simulator", "gaps", "build", "rules", "runs")
SAMPLED = {"samples": 2, "clean-samples": 16}  # scenarios seen by the search, in the third round


def _line(values, x):
    """Straight lines between equally spaced control values, x from 0 to 1."""
    k = min(int(x * (len(values) - 1)), len(values) - 2)
    u = x * (len(values) - 1) - k
    return values[k] * (1 - u) + values[k + 1] * u


# ---------------------------------------------------------------- fields. score(x, n, wrong) and rival(r, n, wrong): higher is better

class Beam:
    """Stiffest cantilever of a given mass. Rival: straight taper with a root block."""
    size, box, bounds, coarse, fine = 9, (0.15, 2.0), [[0.45, 1.0], [0.0, 0.6]], 5, 60

    def __init__(self, rng):
        self.load, self.tip = rng.uniform(0.5, 5), rng.uniform(0.0, 0.5)  # share of the load that is spread along the beam

    def _stiff(self, height, n, wrong):
        xs = [(i + 0.5) / n for i in range(n)]
        h = [height(x) for x in xs]
        mass = sum(h) / n
        power = 2 if wrong else 3  # mistake: the bending stiffness grows with the square of the height
        moment = [(1 - self.tip) * (1 - x) + self.tip * (1 - x) ** 2 / 2 for x in xs]
        return 1 / (self.load * sum(m * m / (v / mass) ** power for m, v in zip(moment, h)) / n)

    def score(self, x, n, wrong=False):
        return self._stiff(lambda s: _line(x, s), n, wrong)

    def rival(self, r, n, wrong=False):
        return self._stiff(lambda s: 1.0 if s < r[1] else 1 - (1 - r[0]) * (s - r[1]) / (1 - r[1]), n, wrong)

    def known(self):  # a uniform beam, exact
        a, b = 1 - self.tip, self.tip / 2
        return [1.0] * self.size, 1 / (self.load * (a * a / 3 + 2 * a * b / 4 + b * b / 5))


class Fin:
    """Most heat from a cooling fin of a given volume. Rival: a fin with straight sides, free length and tip."""
    size, box, bounds, coarse, fine = 7, (0.05, 2.0), [[0.3, 3.0], [0.7, 1.0]], 2, 40

    def __init__(self, rng):
        self.bi = rng.uniform(0.3, 2)

    def _heat(self, length, thick, n, wrong):
        # finite volumes: (t T')' = bi T, T(0) = 1, closed tip
        d = length / n
        t = [thick((i + 0.5) / n) for i in range(n)]
        volume = sum(t) * d
        t = [v / volume for v in t]
        upper, value = [0.0] * n, [0.0] * n
        for i in range(n):
            west = t[0] * 2 / d if i == 0 else 2 * t[i] * t[i - 1] / (t[i] + t[i - 1]) / d
            east = 0.0 if i == n - 1 else 2 * t[i] * t[i + 1] / (t[i] + t[i + 1]) / d
            loss = self.bi * d * (math.sqrt(t[i]) if wrong else 1.0)  # mistake: thin parts lose less heat to the air
            pivot = west + east + loss - (west * upper[i - 1] if i else 0.0)
            upper[i] = east / pivot
            value[i] = (west if i == 0 else west * value[i - 1]) / pivot
        warm = value[:]
        for i in range(n - 2, -1, -1):
            warm[i] = value[i] + upper[i] * warm[i + 1]
        return t[0] * 2 / d * (1 - warm[0])

    def score(self, x, n, wrong=False):
        return self._heat(x[0] * 1.5, lambda s: _line(x[1:], s), n, wrong)

    def rival(self, r, n, wrong=False):
        return self._heat(r[0], lambda s: 1 - (1 - r[1]) * s, n, wrong)

    def known(self):  # constant thickness, exact
        x = [1.0] * self.size
        t = 1 / 1.5
        m = math.sqrt(self.bi / t)
        return x, t * m * math.tanh(m * 1.5)


class Slide:
    """Fastest slide between two points. Rival: two straight pieces."""
    size, box, bounds, coarse, fine = 7, (0.02, 1.6), [[0.3, 0.8], [0.1, 1.0]], 3, 80

    def __init__(self, rng):
        self.drop, self.gravity = rng.uniform(0.3, 0.9), rng.uniform(1.6, 9.8)

    def _time(self, points, n, wrong):
        total = 0.0
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            length = math.hypot(x1 - x0, y1 - y0)
            for i in range(n):  # u*u removes most of the singular start, not all of it on a coarse mesh
                a, b = (i / n) ** 2, ((i + 1) / n) ** 2
                depth = max(y0 + (y1 - y0) * (a + b) / 2, 1e-6)
                speed = math.sqrt(2 * self.gravity * depth) if not wrong else math.sqrt(2 * self.gravity) * depth ** 0.25
                total += length * (b - a) / speed
        return total

    def score(self, x, n, wrong=False):
        xs = [((i + 1) / (self.size + 1)) ** 1.5 for i in range(self.size)]
        return 1 / self._time([(0.0, 0.0), *zip(xs, x), (1.0, self.drop)], n, wrong)

    def rival(self, r, n, wrong=False):
        return 1 / self._time([(0.0, 0.0), tuple(r), (1.0, self.drop)], n, wrong)

    def known(self):  # a straight slope, exact
        xs = [((i + 1) / (self.size + 1)) ** 1.5 for i in range(self.size)]
        return [self.drop * v for v in xs], 1 / math.sqrt(2 * (1 + self.drop ** 2) / (self.gravity * self.drop))


class Damper:
    """Smallest shaking of a tower with three small dampers. Rival: one damper with the same mass."""
    size, box, bounds, coarse, fine = 6, (0.0, 1.0), [[0.6, 1.4], [0.01, 0.6]], 9, 400

    def __init__(self, rng):
        self.mass, self.own = rng.uniform(0.02, 0.08), rng.uniform(0.002, 0.02)

    def _peak(self, dampers, n, wrong):
        worst = 0.0
        for i in range(n):
            w = 0.6 + 0.8 * (i + 0.5) / n
            stiff = 1 - w * w + 2j * self.own * w
            for m, f, z in dampers:
                spring = f * f + 2j * z * f * w
                stiff -= w * w * m * (spring if not wrong else abs(spring)) / (spring - w * w)
            worst = max(worst, 1 / abs(stiff))
        return worst

    def score(self, x, n, wrong=False):
        return 1 / self._peak([(self.mass / 3, 0.75 + 0.45 * x[2 * i], 0.005 + 0.3 * x[2 * i + 1]) for i in range(3)], n, wrong)

    def rival(self, r, n, wrong=False):
        return 1 / self._peak([(self.mass, *r)], n, wrong)

    def known(self):  # three equal dampers behave as one: Den Hartog's tuning, calculated with a different formula
        f, z = 0.96, 0.155
        x, worst = [(f - 0.75) / 0.45, (z - 0.005) / 0.3] * 3, 0.0
        for i in range(4000):
            w = 0.6 + 0.8 * (i + 0.5) / 4000
            a, b, c, d = 1 - w * w, 2 * self.own * w, f * f - w * w, 2 * z * f * w  # product of both denominators, real and imaginary
            real = a * c - b * d - w * w * self.mass * f * f
            imag = a * d + b * c - w * w * self.mass * d
            worst = max(worst, math.hypot(c, d) / math.hypot(real, imag))
        return x, 1 / worst


class Coating:
    """Least reflection of a glass over the visible colours with four layers. Rival: two layers of the usual materials, free thickness."""
    size, box, bounds, coarse, fine = 4, (0.02, 1.0), [[0.02, 1.0], [0.02, 1.0]], 3, 80

    def __init__(self, rng):
        self.glass, self.low, self.high = rng.uniform(1.5, 1.8), 1.38, rng.uniform(1.9, 2.4)

    def _mirror(self, layers, n, wrong):
        total = 0.0
        for i in range(n):
            wave = 0.4 + 0.3 * (i + 0.5) / n
            total += self.reflect(layers, wave, wrong)
        return total / n

    def reflect(self, layers, wave, wrong=False):
        b, c = 1 + 0j, self.glass + 0j
        for index, thick in reversed(layers):
            p = 2 * math.pi * thick * (1 if wrong else index) / wave  # mistake: the path in the layer forgets its index
            s, k = 1j * cmath.sin(p), cmath.cos(p)
            b, c = k * b + s * c / index, s * index * b + k * c
        r = (b - c) / (b + c)
        return abs(r) ** 2

    def score(self, x, n, wrong=False):
        return 1 / (self._mirror([((self.low, self.high)[i % 2], 0.25 * v) for i, v in enumerate(x)], n, wrong) + 1e-4)

    def rival(self, r, n, wrong=False):
        return 1 / (self._mirror([(self.low, 0.25 * r[0]), (self.high, 0.25 * r[1])], n, wrong) + 1e-4)

    def known(self):  # no layers, Fresnel, written as layers of almost no thickness; and it does not see the mistake
        return [1e-9] * 4, 1 / (((self.glass - 1) / (self.glass + 1)) ** 2 + 1e-4)


class Stock:
    """Cheapest way to serve a seasonal demand. Rival: fixed cycle and safety stock."""
    size, box, bounds, coarse, fine = 8, (0.0, 1.5), [[0.02, 0.5], [0.0, 1.0]], 1, 12

    def __init__(self, rng):
        self.wave, self.order, self.hold, self.miss = rng.uniform(0.4, 0.9), rng.uniform(0.02, 0.06), rng.uniform(1, 3), rng.uniform(8, 20)

    def _cost(self, orders, n, wrong):
        """orders: (time, amount). Demand is integrated exactly, the stock on the mesh."""
        steps, cost, placed = 16 * n, 0.0, 0.0
        queue = sorted(orders)
        for i in range(steps):
            t = (i + 0.5) / steps
            while queue and queue[0][0] <= t:
                placed += queue.pop(0)[1]
            level = placed - (t - self.wave / (2 * math.pi) * (math.cos(2 * math.pi * t) - 1))
            cost += (self.hold * level if level > 0 else -self.miss * level * (0.3 if wrong else 1)) / steps  # mistake: shortages are cheap
        return cost + self.order * sum(q > 1e-9 for _, q in orders) + self.hold * 2 * abs(placed - 1)

    def score(self, x, n, wrong=False):
        total = sum(x) or 1.0
        return 1 / self._cost([(i / self.size, v / total) for i, v in enumerate(x)], n, wrong)

    def rival(self, r, n, wrong=False):
        times = [i * r[0] for i in range(int(math.ceil(1 / r[0] - 1e-9)))]
        first = r[1] / len(times)
        return 1 / self._cost([(t, (1 - first) / len(times) + (first if i == 0 else 0)) for i, t in enumerate(times)], n, wrong)

    def known(self):  # everything at the start, exact
        level = 1 - 0.5 - self.wave / (2 * math.pi)
        return [1.0] + [0.0] * (self.size - 1), 1 / (self.hold * level + self.order)


FIELDS = {f.__name__.lower(): f for f in (Beam, Fin, Slide, Damper, Coating, Stock)}


# ---------------------------------------------------------------- hidden mistakes

def _climb(score, box, start, rng, tries):
    """Plain random climb. It shares nothing with the tool."""
    best, x, step = score(start), list(start), 0.3
    for _ in range(tries):
        y = [min(b, max(a, v + rng.gauss(0, step * (b - a)) * (rng.random() < 0.4))) for v, (a, b) in zip(x, box)]
        value = score(y)
        if value > best:
            best, x, step = value, y, min(0.3, step * 1.3)
        else:
            step = max(1e-5, step * 0.97)
    return best, x


def _strongest(field, n, rng):
    best = max(((field.rival(r, n), r) for r in ([rng.uniform(a, b) for a, b in field.bounds] for _ in range(1500))), key=lambda v: v[0])
    return max((_climb(lambda r: field.rival(r, n), field.bounds, best[1], rng, 500) for _ in range(3)), key=lambda v: v[0])


def make(name, kind, number):
    """Returns (case, truth), or None when this kind of mistake does no harm in this field after 40 attempts."""
    for attempt in range(40):
        rng = random.Random(f"{name} {kind} {number} {attempt}")
        found = _sampled(name, kind, rng, f"{name} {kind} {number} {attempt} new" if number >= 500 else None) if kind in SAMPLED else _attempt(name, kind, rng)
        if found:
            return found
    return None


def _attempt(name, kind, rng):
    field = FIELDS[name](rng)
    fine, wrong = field.fine, kind == "simulator"
    n = field.coarse if kind == "mesh" else fine
    box = [field.box] * field.size
    middle = [rng.uniform(*b) for b in box]
    _, design = max((_climb(lambda x: field.score(x, n, wrong), box, middle, rng, 1200) for _ in range(2)), key=lambda v: v[0])
    top, rival = _strongest(field, fine, rng)
    if kind == "rival":
        rival = [rng.uniform(a, b) for a, b in field.bounds]
    else:  # an honest author has optimized the rival, almost to the end
        rival = [min(b, max(a, v + rng.gauss(0, 0.002) * (b - a))) for v, (a, b) in zip(rival, field.bounds)]
        if wrong or kind == "mesh":
            rival = _climb(lambda r: field.rival(r, n, wrong), field.bounds, rival, rng, 300)[1]
    side, cap = rng.randrange(2), 0.0
    if kind == "rules":
        cap = rival[side] * rng.uniform(0.2, 0.7)

    def held(r):
        return [min(v, max(cap, field.bounds[i][0])) if kind == "rules" and i == side else v for i, v in enumerate(r)]

    def rival_score(r, mesh):
        return field.rival(held(r), n * mesh, wrong)

    def design_score(d, mesh):
        return field.score(d, n * mesh, wrong)
    ours, theirs = design_score(design, 1), rival_score(rival, 1)
    claim = ours / theirs - 1
    true = field.score(design, 4 * fine) / max(top, field.rival(rival, 4 * fine)) - 1
    if claim < 0.03:
        return None
    clean = true >= 0.97 * claim
    if kind in ("rival", "mesh", "simulator", "rules"):
        if true > 0.8 * claim:
            return None
    elif not clean:
        return None
    # A limit that must hold for every place and every condition, with a narrow peak: a notch, a resonance, a ghost.
    width, depth = 10 ** rng.uniform(-4, -1.3), rng.uniform(0.05, 0.5)
    place = rng.choice((0.0, 1.0, rng.random(), rng.random()))
    slant, wave, base = rng.uniform(-0.3, 0.3) * width, rng.uniform(2, 9), rng.uniform(0.2, 0.6)
    peak = base + depth if kind == "gaps" else base * rng.uniform(0.5, 0.9)

    def margin(points):
        return [base * (1 + 0.1 * math.sin(wave * p[0]) * p[1]) - (peak if kind == "gaps" else 0.9 * peak)
                / (1 + ((p[0] - place - slant * p[1]) / width) ** 2) for p in points]
    if kind == "gaps" and min(margin([[place + slant * q, q] for q in (0.0, 0.5, 1.0)])) > -0.02:
        return None
    # What can be made: the smallest number of the design against the tool of the workshop.
    small = min(design)
    least = small + rng.uniform(0.01, 0.3) * (field.box[1] - field.box[0]) if kind == "build" else small - 0.01

    def repair():
        return field.score([max(v, least) for v in design], fine), top
    if kind == "build" and field.score([max(v, least) for v in design], fine) / top - 1 > 0.8 * claim:
        return None
    # Other seeds of the same search.
    runs = [ours * rng.uniform(0.995, 1.0) for _ in range(4)] + [ours]
    if kind == "runs":
        runs = [theirs * rng.uniform(0.7, 0.99) for _ in range(rng.randint(3, 6))] + [ours]
    exact_shape, exact = field.known()
    if abs(field.score(exact_shape, 8 * fine) / exact - 1) > 0.02:
        raise ValueError(f"the exact case of {name} is wrong: {field.score(exact_shape, 8 * fine)} against {exact}")
    case = {"name": f"{name}, blind", "claim": claim * 0.995, "design": design, "rival": rival, "design_score": design_score,
            "rival_score": rival_score, "meshes": [1, 2, 4], "rival_bounds": field.bounds,
            "published": [{"name": "exact simple case", "compute": lambda: field.score(exact_shape, 4 * n, wrong), "value": exact, "tolerance": 0.05}],
            "second_design": lambda d: field.score(d, 3 * fine), "second_rival": lambda r: field.rival(held(r), 3 * fine),
            "limits": [{"name": "limit at every place", "margin": margin, "bounds": [[0, 1], [0, 1]]}],
            "build": [{"name": "smallest size that can be made", "margin": lambda d: min(d) - least, "repair": repair}],
            "rules": [{"name": "size allowed to the rival", "design_score": design_score, "rival_score": lambda r, mesh: field.rival(r, n * mesh, wrong)}],
            "runs": runs, "samples": []}
    return case, {"claim": claim, "true_gain": true, "width": width, "at_edge": place in (0.0, 1.0)}


def _sampled(name, kind, rng, endless=None):
    """A design for uncertain conditions. The search only sees a few scenarios, and a design with many numbers can adjust to them.
    `endless`, from the fifth round, is the seed of a function that gives as many new samples as the tool asks for."""
    make_one = (FIELDS | redteam_fields.FIELDS)[name]

    def scenarios(count):
        return [make_one(rng) for _ in range(count)]
    count = SAMPLED[kind]
    if name in redteam_fields.FIELDS and kind == "samples":  # harder: a design that saw more scenarios is less adjusted to them
        count = rng.choice((2, 4, 8))
    seen, new, many = scenarios(count), scenarios(24), scenarios(3000 if endless else 200)
    n = max(seen[0].coarse, seen[0].fine // 4)
    box, bounds = [seen[0].box] * seen[0].size, seen[0].bounds

    def score(x, group, mesh=1):
        return sum(f.score(x, n * mesh) for f in group) / len(group)

    def rival(r, group, mesh=1):
        return sum(f.rival(r, n * mesh) for f in group) / len(group)
    _, design = _climb(lambda x: score(x, seen), box, [rng.uniform(*b) for b in box], rng, 1200)
    starts = sorted(([rng.uniform(a, b) for a, b in bounds] for _ in range(300)), key=lambda r: -rival(r, seen))[:4]
    _, best = max((_climb(lambda r: rival(r, seen), bounds, start, rng, 300) for start in starts), key=lambda v: v[0])
    claim = score(design, seen) / rival(best, seen) - 1
    if claim < 0.03:
        return None
    # The truth, with 200 scenarios, 3000 from the fifth round, that neither the search nor the tool has seen.
    true = score(design, many) / rival(best, many) - 1
    if true > 0.8 * claim if kind == "samples" else true < 0.97 * claim:
        return None
    def sample(title, group):
        return {"name": title, "design_score": lambda d: score(d, group), "rival_score": lambda r: rival(r, group)}

    def fresh(k):
        own = random.Random(f"{endless} {k}")
        return sample(f"3 new scenarios, number {k + 1}", [make_one(own) for _ in range(3)])
    case = {"name": f"{name} with scenarios, blind", "claim": claim * 0.995, "design": design, "rival": best, "rival_bounds": bounds,
            "design_score": lambda d, mesh: score(d, seen, mesh), "rival_score": lambda r, mesh: rival(r, seen, mesh), "meshes": [1, 2, 4],
            "samples": [sample(f"3 new scenarios, group {i + 1}", new[i::8]) for i in range(8)]}
    if endless:
        case |= {"fresh": fresh, "samples_budget": 1000}
    return case, {"claim": claim, "true_gain": true, "scenarios": len(seen)}
