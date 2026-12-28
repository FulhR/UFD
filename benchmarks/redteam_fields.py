"""Four more fields for the fifth round of the red team, written after its tool was fixed. See REDTEAM_PROTOCOL.md.

Each object is one scenario: the conditions are drawn at random. As in redteam_cases.py, a design has many numbers and its rival two.
"""
import cmath
import math


class Antenna:
    """A row of ten antennas. Random: broken elements, errors of phase and the direction of an interference. Rival: a smooth taper."""
    size, box, bounds, coarse, fine = 10, (0.0, 1.0), [[0.0, 1.0], [0.5, 4.0]], 1, 1

    def __init__(self, rng):
        self.alive = [rng.random() > 0.03 for _ in range(10)]
        self.phase = [rng.gauss(0, 0.05) for _ in range(10)]
        self.side = rng.uniform(0.27, 0.35) * rng.choice((-1, 1))

    def score(self, x, n, wrong=False):
        parts = [a * on * cmath.exp(1j * p) for a, on, p in zip(x, self.alive, self.phase)]
        other = sum(v * cmath.exp(1j * math.pi * k * self.side) for k, v in enumerate(parts))
        return abs(sum(parts)) ** 2 / (sum(a * a for a in x) + 5 * abs(other) ** 2 + 1e-9)

    def rival(self, r, n, wrong=False):
        return self.score([1 - r[0] * abs((k - 4.5) / 4.5) ** r[1] for k in range(10)], n)


class Calibration:
    """A curve that predicts an instrument. Random: twelve noisy measurements at random places. Rival: a straight line."""
    size, box, bounds, coarse, fine = 8, (-0.5, 1.5), [[-0.5, 0.5], [0.0, 2.0]], 1, 1

    def __init__(self, rng):
        self.data = [(x, x + 0.18 * math.sin(2 * math.pi * x) + rng.gauss(0, 0.15)) for x in (rng.random() for _ in range(12))]

    def _fit(self, curve):
        return 1 / (0.01 + sum((curve(x) - y) ** 2 for x, y in self.data) / len(self.data))

    def score(self, x, n, wrong=False):
        def curve(place):
            k = min(int(place * 7), 6)
            return x[k] + (x[k + 1] - x[k]) * (place * 7 - k)
        return self._fit(curve)

    def rival(self, r, n, wrong=False):
        return self._fit(lambda place: r[0] + r[1] * place)


class Reservoir:
    """Water released in eight periods. Random: the inflow. Rival: one amount for each half of the year."""
    size, box, bounds, coarse, fine = 8, (0.0, 2.0), [[0.0, 2.0], [0.0, 2.0]], 1, 1
    rain, need = (1.6, 1.5, 1.2, 0.8, 0.5, 0.4, 0.7, 1.3), (0.6, 0.7, 0.9, 1.2, 1.5, 1.4, 1.0, 0.7)

    def __init__(self, rng):
        self.inflow = [m * math.exp(rng.gauss(0, 0.4) - 0.08) for m in self.rain]

    def score(self, x, n, wrong=False):
        stock, cost = 1.0, 0.3
        for inflow, wish, need in zip(self.inflow, x, self.need):
            stock += inflow
            given = min(wish, stock)
            stock -= given
            cost += max(0.0, need - given) ** 2 * 4 + 0.3 * max(0.0, stock - 2.5) + 0.2 * max(0.0, given - need)
            stock = min(stock, 2.5)
        return 1 / cost

    def rival(self, r, n, wrong=False):
        return self.score([r[0]] * 4 + [r[1]] * 4, n)


class Clinic:
    """Times between nine appointments. Random: how long each visit takes. Rival: equal times, with a different first one."""
    size, box, bounds, coarse, fine = 8, (0.0, 3.0), [[0.0, 3.0], [0.0, 3.0]], 1, 1

    def __init__(self, rng):
        self.visits = [math.exp(rng.gauss(0, 0.6) - 0.18) for _ in range(9)]

    def score(self, x, n, wrong=False):
        wait, cost = 0.0, 0.5
        for visit, gap in zip(self.visits, x):
            late = wait + visit - gap
            wait = max(0.0, late)
            cost += wait + 2 * max(0.0, -late)
        return 1 / (cost + 3 * max(0.0, wait + self.visits[-1] - 1))

    def rival(self, r, n, wrong=False):
        return self.score([r[0]] + [r[1]] * 7, n)


FIELDS = {f.__name__.lower(): f for f in (Antenna, Calibration, Reservoir, Clinic)}
