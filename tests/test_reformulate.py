from fractions import Fraction as Q
from pathlib import Path
from random import Random
import unittest
from unittest.mock import patch

from tools import ufd_certify as cli, ufd_reformulate as reform, ufd_linear, ufd_reduce
from tools.ufd_certificate import check


def decide(rows, params):
    return cli._evaluate({"tool": "auto", "input": {
        "variables": ["u"], "constraints": rows, "parameters": params}})


class ReformulationTests(unittest.TestCase):
    def test_original_panel_and_independent_point(self):
        rng = Random(9876)
        for _ in range(956):
            n, m = rng.randint(1, 4), rng.randint(1, 13)
            A = [[Q(rng.randint(-5, 5), rng.randint(1, 5)) for _ in range(n)] for _ in range(m)]
            b = [Q(rng.randint(-5, 5), rng.randint(1, 5)) for _ in range(m)]
        spec = cli.load(Path(__file__).resolve().parents[1]/"templates"/"reformulate.example.json")
        self.assertEqual(reform.build(spec["cases"][0]["input"])[:2], (A, b))
        audit = check(A, b, {"status": "feasible", "witness": ["3/2", "1/4", "23/4", "5/4"]})
        self.assertEqual(min(map(Q, audit["slacks"])), Q(3, 40))
        report = cli.analyze(spec)
        row = report["results"]["case-955"]
        self.assertEqual(len(row["reduction"]["kept"]), 5)
        self.assertEqual(len(row["audit"]["slacks"]), 13)
        with patch.object(ufd_linear, "solve", side_effect=AssertionError), \
             patch.object(ufd_reduce, "reduce_rows", side_effect=AssertionError):
            self.assertTrue(cli.verify(spec, report))
        row["reduction"]["implied"]["1"] = ["0"]*5
        with self.assertRaises(ValueError):
            cli.verify(spec, report)

    def test_corners_and_shared_control(self):
        params = {"k": [1, 3]}
        r = decide(["abs(k*u-1) <= 1/2"], params)
        self.assertEqual(r["certificate"]["witness"], ["1/2"])
        for p in (params, {"k": [-1, 1]}):
            self.assertEqual(decide(["k*u == 1"], p)["certificate"]["status"], "infeasible")
        self.assertEqual(decide(["u==1", "a*u==a"], {"a":[0,1]})["certificate"]["status"], "feasible")
        mixed = decide(["u==1", "abs(a*u-b)<=0"], {"a":[0,1], "b":[0,1]})
        self.assertEqual(mixed["certificate"]["status"], "infeasible")
        self.assertEqual(len(mixed["certificate"]["multipliers"]), 10)

    def test_reject_unsafe_endpoint_shortcuts(self):
        for expr in ["a*(1-a)*u<=0", "u/a<=1", "u*u==1", "abs(u)>=1", "a*u<0",
                     "0<=u<=1", "b*u==0", "abs(u)==0", "abs(u)+1<=2"]:
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                decide([expr], {"a":[-1,1]})

    def test_bounds_on_expansion(self):
        with self.assertRaises(ValueError):
            decide(["abs(a+b+c+d+e+f+g)<=1"], {k:[0,1] for k in "abcdefg"})
        for params in ({"u":[0,1]}, {"a":[2,1]}, {"a":[1]}, {"abs":[0,1]}):
            with self.assertRaises(ValueError):
                decide(["u == 0"], params)

    def test_full_rows_even_for_redundant_constraints(self):
        r = decide(["u>=0", "u>=1", "u<=-2"], {})
        self.assertEqual(r["certificate"]["status"], "infeasible")
        self.assertEqual(len(r["certificate"]["multipliers"]), 3)
        self.assertTrue(r["audit"]["checked"])
