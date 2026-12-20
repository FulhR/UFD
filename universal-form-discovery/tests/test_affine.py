import itertools
import unittest
from fractions import Fraction as Q

from tools.ufd_affine import parse, parse_box, validate_variables


class AffineTests(unittest.TestCase):
    def test_order_and_exact_decimals(self):
        row, offset = parse(" -2*(y - x/3) + .01*X - 1.2e-3 + 0.000000000000000001 ",
                            ["X", "x", "y", "_unused"])
        self.assertEqual(row, [Q(1, 100), Q(2, 3), Q(-2), Q(0)])
        self.assertEqual(offset, Q(-12, 10000) + Q(1, 10**18))
        self.assertTrue(all(type(x) is Q for x in row + [offset]))

    def test_associativity_and_signs(self):
        self.assertEqual(parse("x/2/3 - (1 - 2) + -(-x)", ["x"]), ([Q(7, 6)], Q(1)))
        self.assertEqual(parse("3*-x/(-2) + x*0 + 2/3*3", ["x"]), ([Q(3, 2)], Q(2)))
        self.assertEqual(parse("2.*(.5+1e+1)", ["x"]), ([Q(0)], Q(21)))
        self.assertEqual(parse("x - x + y - y", ["x", "y"]), ([Q(0), Q(0)], Q(0)))

    def test_invalid_identifiers(self):
        validate_variables(["_1", "_", "x", "X", "a"*64])
        for names in ([], ["x"]*2, "x", ["a"*65], [1], ["2a"], ["x.y"], ["a "],
                      ["\u03b1"], [f"x{i}" for i in range(11)], [["x"]]):
            with self.subTest(names=names), self.assertRaises(ValueError):
                validate_variables(names)

    def test_grammar_rejections(self):
        for expr in ("", " ", None, 1, "z", "x +", "+", "3..5", "2x", "x(y)", "(x)y",
                     "x + )", "()", "((x)", "x)", "x +@", "x**2", "x^2", "2//x",
                     "x/0", "x/(2-2)", "x/(2+y)", "1/x", "x*(y+2)", "x*y-x*y",
                     "abs(x)", "x.attr", "x[0]", "x=2", "x #comment", "__import__('os')",
                     "x\u2212y", "1_000", "2 e3", "1e9999"):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                parse(expr, ["x", "y"])

    def test_limits(self):
        self.assertEqual(parse("("*32 + "x" + ")"*32, ["x"]), ([Q(1)], Q(0)))
        for expr in ("("*33 + "x" + ")"*33, "x" + " "*4096, "+"*512 + "1",
                     "0"*81, "1e64", "1e-64", "1e50*1e50", "x/(1e-40*1e-40)"):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                parse(expr, ["x"])

    def test_multiaffine_endpoint_evaluation(self):
        for k, m in itertools.product([Q(-2), Q(0), Q(1, 3)], repeat=2):
            row, offset = parse_box("(k+1)*(m-2)*(x-3*y+1)/2 + y*m - k",
                                    ["x", "y"], {"k": k, "m": m})
            for x, y in itertools.product([Q(-5), Q(0), Q(2, 7)], repeat=2):
                self.assertEqual(row[0]*x + row[1]*y + offset,
                                 (k+1)*(m-2)*(x-3*y+1)/2 + y*m - k)

    def test_zeros_cannot_disguise_nonlinearity(self):
        for expr in ("k*x*k", "(k+1)*(k-1)", "(k-k)*k", "(k+1)*x*x",
                     "k*x*y", "(x-x)*y", "x/(k+2)", "x/(1+k-k)", "k/x", "k/(x-x+1)"):
            for k in (Q(0), Q(1), Q(-1)):
                with self.subTest(expr=expr, k=k), self.assertRaises(ValueError):
                    parse_box(expr, ["x", "y"], {"k": k})

    def test_invalid_parameters(self):
        for values in (None, {"k": 1}, {"k": .5}, {"k": Q(10**65)},
                       {"bad k": Q(1)}, {"x": Q(2)}, {1: Q(0)}):
            with self.assertRaises(ValueError):
                parse_box("x", ["x"], values)
