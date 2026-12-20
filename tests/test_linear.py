import json
import random
import unittest
from fractions import Fraction as Q
from unittest.mock import patch

from tools import ufd_linear as linear
from tools.ufd_certificate import check as audit


class LinearTests(unittest.TestCase):
    def check(self, rows, bounds, expected=None):
        A = [[Q(x) for x in row] for row in rows]
        b = [Q(x) for x in bounds]
        result = json.loads(json.dumps(linear.solve(A, b)))
        if expected:
            self.assertEqual(result["status"], expected)
        if result["status"] == "feasible":
            x = list(map(Q, result["witness"]))
            self.assertEqual(len(x), len(rows[0]))
            for row, rhs in zip(A, b):
                self.assertLessEqual(sum(c*v for c, v in zip(row, x)), rhs)
        else:
            self.assertEqual(result["status"], "infeasible")
            y = list(map(Q, result["multipliers"]))
            self.assertEqual(len(y), len(b))
            self.assertTrue(all(k >= 0 for k in y))
            for column in zip(*A):
                self.assertEqual(sum(k*v for k, v in zip(y, column)), 0)
            self.assertLess(sum(k*v for k, v in zip(y, b)), 0)
        return result

    def test_fractional_equalities(self):
        # x+y=1, x-2y=0 with a redundant upper bound.
        result = self.check([[1, 1], [-1, -1], [1, -2], [-1, 2], [3, 3]],
                            [1, -1, 0, 0, 4], "feasible")
        self.assertEqual(result["witness"], ["2/3", "1/3"])

    def test_multistep_contradiction(self):
        self.check([[2, -2, 0], [0, 3, -3], [0, 0, 5], [-1, 0, 0]],
                   [0, 0, 0, "-1/100000000000000000001"], "infeasible")

    def test_unbounded_and_free_coordinates(self):
        result = self.check([[-1, 0, 0], [1, 1, 0]], [Q(-1, 3), -5], "feasible")
        self.assertEqual(result["witness"][2], "0")

    def test_zero_and_parallel_constraints(self):
        self.check([[0, 0], [0, 0]], [0, 1], "feasible")
        self.check([[0], [0]], [1, -1], "infeasible")
        self.check([[1], [2], [-1]], [4, 5, -3], "infeasible")
        self.check([[1]*10 for _ in range(128)], [0]*128, "feasible")

    def test_generated_systems_have_checkable_answers(self):
        rng = random.Random(7321)
        for _ in range(100):
            n, m = rng.randrange(1, 4), rng.randrange(1, 9)
            rows = [[rng.randint(-4, 4) for _ in range(n)] for _ in range(m)]
            self.check(rows, [rng.randint(-5, 5) for _ in range(m)])

    def test_opposite_rows_close_projection_before_second_pair(self):
        # x <= 0, -x + y <= -1, -y <= 0. Projecting x gives y <= -1.
        with patch.object(linear, "_MAX_PAIRS", 1):
            self.check([[1, 0], [-1, 1], [0, -1]], [0, -1, 0], "infeasible")
        self.check([[1, 0], [-1, 1], [0, -1]], [0, 0, 0], "feasible")

    def test_limits_do_not_claim_a_decision(self):
        for key, limit in (("_MAX_PAIRS", 0), ("_MAX_ROWS", 1)):
            with patch.object(linear, key, limit):
                result = linear.solve([[Q(1)], [Q(-1)]], [Q(0), Q(-1)])
                self.assertEqual(result["status"], "inconclusive")
                self.assertTrue(result["reason"])
        self.assertEqual(linear.solve([[Q(1 << 1600)]], [Q(0)])["status"], "inconclusive")
        # Coefficients fit separately but normalizing the row exceeds the cap.
        self.assertEqual(linear.solve([[Q(1, 1 << 1000)]], [Q(1 << 1000)])["status"],
                         "inconclusive")

    def test_held_out_case_955_lifts_exactly_within_budget(self):
        # benchmarks/feasibility.py, seed 9876, zero-based index 955.
        rng = random.Random(9876)
        for _ in range(956):
            n, m = rng.randint(1, 4), rng.randint(1, 13)
            A = [[Q(rng.randint(-5, 5), rng.randint(1, 5)) for _ in range(n)]
                 for _ in range(m)]
            b = [Q(rng.randint(-5, 5), rng.randint(1, 5)) for _ in range(m)]
        stats = {}
        result = linear.solve(A, b, stats=stats)
        self.assertEqual(result["status"], "feasible")
        self.assertTrue(audit(A, b, result)["checked"])
        self.assertLess(stats["pairs"], 512)
        self.assertGreater(stats["lazy_steps"], 0)
        self.assertGreater(stats["bound_checks"], 0)
        self.assertEqual(sorted(stats["order"]), list(range(n)))

    def test_lazy_separation_with_existing_interval_and_negative_projection(self):
        # x must satisfy y + 1 <= x <= -y - 1, so y <= -1.
        # Other rows are slack near the solution and force a dense projection.
        A = [[Q(x), Q(y)] for x,y in [(-1, 1), (1, 1), (-1, -1), (1, -1),
                                        (-1, 2), (1, 2), (0, -1), (0, 1)]]
        for cap, outcome in [(1, "feasible"), (Q(99,100), "infeasible"),
                             (-1, "infeasible")]:
            b = list(map(Q, [-1, -1, 5, 5, 5, 5, cap, 0]))
            stats = {}
            result = linear.solve(A, b, stats=stats)
            self.assertEqual(result["status"], outcome)
            self.assertTrue(audit(A, b, result)["checked"])
            if cap >= 0:
                self.assertGreater(stats["lazy_steps"], 0)
        with patch.object(linear, "_MAX_PAIRS", 0):
            stats = {"pairs": 1000, "order": [1]}
            result = linear.solve(A, list(map(Q, [-1, -1, 5, 5, 5, 5, 1, 0])), stats=stats)
            self.assertEqual(result["status"], "inconclusive")
            self.assertEqual(stats["pairs"], 0)
            self.assertEqual(stats["order"], [0])

    def test_lazy_zero_pair_lift(self):
        A = [[Q(x), Q(y)] for x in (-1, 1) for y in (-1, 1, 2)]
        stats = {}
        result = linear.solve(A, [Q(0)]*6, stats=stats)
        self.assertEqual(result["witness"], ["0", "0"])
        self.assertEqual(stats["pairs"], 0)
        self.assertGreater(stats["bound_checks"], 0)
        with self.assertRaises(ValueError):
            linear.solve(A, [Q(0)]*6, stats=[])

    def test_invalid_inputs(self):
        for A, b in (([], []), ([[]], [Q(0)]), ([[Q(1)]*11], [Q(0)]),
                     ([[Q(1)]]*129, [Q(1)]*129), ([[Q(1)]], []),
                     ([[Q(0)], [Q(1), Q(1)]], [Q(0), Q(0)]),
                     ([[Q(0)]], [True]), ([[.5]], [Q(0)]), ([[0]], [Q(0)])):
            with self.assertRaises(ValueError):
                linear.solve(A, b)
