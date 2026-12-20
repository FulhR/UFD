import math
import unittest
from fractions import Fraction as F
from itertools import product

from tools.ufd_models import build


def accepts(compiled, point):
    matrix, rhs, _, _ = compiled
    return all(sum(a*x for a, x in zip(row, point)) <= b for row, b in zip(matrix, rhs))


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.control = dict(bounds=[[-2, 2]], tolerance=0, scenarios=[
            dict(matrix=[[1]], target=[1]), dict(matrix=[[2]], target=[1])])
        self.beams = dict(mass_kg=1, gravity_m_s2=10, power_cap_w=3747405725,
                          directions=[["3/5", "-4/5"], ["-3/5", "-4/5"]])

    def test_contract(self):
        for tool, spec in (("shared_control", self.control), ("beam_balance", self.beams)):
            matrix, rhs, names, labels = build(tool, spec)
            self.assertEqual(len(matrix), len(labels))
            self.assertEqual(len(matrix), len(rhs))
            self.assertTrue(all(len(row) == len(names) for row in matrix))
            self.assertEqual(len(set(labels)), len(labels))
            self.assertEqual(len(set(names)), len(names))
            self.assertTrue(all(isinstance(k, str) for k in names + labels))
            self.assertTrue(all(type(x) is F for row in matrix + [rhs] for x in row))

    def test_controls_individually_feasible_but_conflicting(self):
        common = build("shared_control", self.control)
        for item, x in zip(self.control["scenarios"], [1, F(1, 2)]):
            single = build("shared_control", dict(self.control, scenarios=[item]))
            self.assertTrue(accepts(single, [x]))
            self.assertFalse(accepts(common, [x]))
        relaxed = build("shared_control", dict(self.control, tolerance="1/3"))
        self.assertTrue(accepts(relaxed, [F(2, 3)]))
        for delta in [-1, 1]:
            self.assertFalse(accepts(relaxed, [F(2, 3) + delta*F(1, 10**30)]))

    def test_direct_componentwise_comparison(self):
        spec = dict(bounds=[[-1, 2], [0, "1/2"]], tolerance="1/2",
                    scenarios=[dict(matrix=[[1, -2], [0, 1]], target=[-1, 0]),
                               dict(matrix=[[0, 2]], target=[1])])
        model = build("shared_control", spec)
        for i, j in product(range(-8, 9), repeat=2):
            x, y = F(i, 4), F(j, 4)
            expected = (-1 <= x <= 2 and 0 <= y <= F(1, 2)
                        and max(abs(x-2*y+1), abs(y), abs(2*y-1)) <= F(1, 2))
            self.assertEqual(accepts(model, [x, y]), expected)

    def test_power_cap_and_horizontal_reaction(self):
        cap = self.beams["power_cap_w"]
        point = [F(cap, 2)]*2
        model = build("beam_balance", self.beams)
        self.assertTrue(accepts(model, point))
        self.assertFalse(accepts(model, [cap, 0]))  # vertical balance alone
        self.assertFalse(accepts(build("beam_balance", dict(self.beams, power_cap_w=cap-1)), point))

    def test_vertical_sign_and_nonnegative_powers(self):
        cap = 299792458 * 10
        cfg = dict(self.beams, power_cap_w=cap)
        down = build("beam_balance", dict(cfg, directions=[[0, -1]]))
        up = build("beam_balance", dict(cfg, directions=[[0, 1]]))
        self.assertTrue(accepts(down, [cap]))
        self.assertFalse(accepts(up, [cap]))
        self.assertFalse(accepts(up, [-cap]))
        self.assertFalse(accepts(down, [cap-1]))
        decimal = build("beam_balance", dict(cfg, directions=[[0, -1]],
                                             mass_kg=.1, gravity_m_s2=.2))
        self.assertTrue(accepts(decimal, [F("5995849.16")]))

    def test_exact_limits(self):
        scenario = dict(matrix=[[0]*10]*54, target=[0]*54)
        cfg = dict(bounds=[[0, 0]]*10, tolerance=0, scenarios=[scenario])
        system = build("shared_control", cfg)
        self.assertEqual(len(system[0]), 128)
        self.assertTrue(accepts(system, [0]*10))
        with self.assertRaises(ValueError):
            build("shared_control", dict(cfg, scenarios=[scenario, scenario]))
        with self.assertRaises(ValueError):
            build("shared_control", dict(cfg, bounds=[[0, 0]]*11))

    def test_invalid_inputs(self):
        for value in [True, None, math.nan, math.inf, -1, "1/0", "1e100000", 10**1000,
                      "1"*81, "0x02", "1e-99", "2_3", []]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                build("shared_control", dict(self.control, tolerance=value))
        for changes in [dict(bounds=[]), dict(bounds=[[2, 1]]), dict(scenarios=[]),
                        dict(scenarios=[{}]), dict(scenarios=[dict(matrix=[], target=[])]),
                        dict(scenarios=[dict(matrix=[[1, 0]], target=[1])]),
                        dict(scenarios=[dict(matrix=[[1]], target=[1, 2])]), dict(extra=0)]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                build("shared_control", dict(self.control, **changes))
        for changes in [dict(directions=[]), dict(directions=[[1, 1]]),
                        dict(directions=[[0, -1]]*11), dict(directions=[[1, 0, 0]]),
                        dict(directions=[[0, "0.9999999999999999999999"]]),
                        dict(mass_kg=0), dict(gravity_m_s2=0), dict(power_cap_w=-1),
                        dict(regime="general_geometry")]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                build("beam_balance", dict(self.beams, **changes))
        for tool, spec in (("other", {}), ("shared_control", None), ("beam_balance", {})):
            with self.assertRaises(ValueError):
                build(tool, spec)
