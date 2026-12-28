"""Exact thresholds and adversarial certificates for minimum_rate."""
from copy import deepcopy
from fractions import Fraction as Q
from itertools import combinations
import unittest
from unittest.mock import patch

from tools import ufd_certify as cli, ufd_linear


def problem(rows, tolerance=0):
    spec = dict(bounds=[[0, 4], [0, 4]], tolerance=tolerance,
                reading_intervals=[[lo, hi] for lo, hi, _, _ in rows],
                scenarios=[dict(matrix=[a], target=[b]) for _, _, a, b in rows])
    return dict(cases=[dict(id="rate", tool="minimum_rate", input=spec)])


RAMP = [(0, 0, [1, 1], 0), (1, 1, [1, 1], 1)]
TRIPLE = [(0, 0, [1, 0], 0), (1, 1, [1, 1], 1), (2, 2, [0, 1], 0)]


def certificate(report):
    return report["results"]["rate"]["certificate"]


class CoupledMinimum(unittest.TestCase):
    def verified(self, spec, expected):
        report = cli.analyze(spec)
        proof = certificate(report)
        with patch.object(ufd_linear, "solve", side_effect=AssertionError):
            self.assertTrue(cli.verify(spec, report))
        if expected is None:
            self.assertEqual(proof["status"], "infeasible")
        else:
            self.assertEqual(proof["status"], "optimal")
            self.assertEqual(proof["minimum"], str(Q(expected)))
            self.assertEqual(bool(proof["multipliers"]), bool(Q(expected)))
        return report

    def test_every_pair_has_zero_rate_but_triple_does_not(self):
        for pair in combinations(TRIPLE, 2):
            self.verified(problem(pair), 0)
        self.verified(problem(TRIPLE), "1/2")
        self.verified(problem(TRIPLE[::-1]), "1/2")

    def test_width_changes_the_bound(self):
        # At x=2, 2u+v <= (4+3)L. Equality holds for L=3/7,
        # u=2L+(x-2)L/2 and v=(5-x)L on [2,4].
        rows = [(0, 0, [1, 0], 0), (2, 4, [2, 1], 3), (5, 5, [0, 1], 0)]
        self.verified(problem(rows), "3/7")

    def test_tolerance_reduces_the_required_rate(self):
        self.verified(problem(RAMP, "1/7"), "5/14")
        self.verified(problem(RAMP, "1/2"), 0)

    def test_coincident_and_interior_conflicts(self):
        self.verified(problem([(0, 2, [1, 1], 1), (1, 1, [1, 1], 2)]), None)
        self.verified(problem([(0, "1/2", [1, 1], 1), ("0.5", 2, [1, 1], 2)]), None)
        self.verified(problem([(0, 0, [0, 0], 1)]), None)

    def test_constant_solution_with_one_reading(self):
        self.verified(problem([(1, 1, [1, -1], -2), (1, 1, [1, 1], 2)]), 0)

    def test_derived_rate_can_exceed_input_size(self):
        # Both inputs fit 64 digits. The quotient needs 81.
        rows = [(0, 0, [1, 0], 0), ("1e-40", "1e-40", [1, 0], "1e40")]
        spec = problem(rows)
        spec["cases"][0]["input"]["bounds"][0][1] = "1e40"
        self.verified(spec, 10**80)

    def test_exact_gap_beyond_float_resolution(self):
        rows = [(0, 1, [1, 0], 0),
                ("100000000000000000001/100000000000000000000", 2, [1, 0], 1)]
        self.verified(problem(rows), 10**20)

    def test_primal_and_dual_tampering(self):
        spec = problem(RAMP)
        original = self.verified(spec, "1/2")
        for key, bad in [("minimum", "2/3"), ("minimum", "1/3"), ("minimum", "-1"),
                         ("minimum", True), ("multipliers", []), ("witness", ["0"]*4)]:
            report = deepcopy(original)
            certificate(report)[key] = bad
            with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                cli.verify(spec, report)
        for bad in ("0", "-1"):
            report = deepcopy(original)
            weights = certificate(report)["multipliers"]
            weights[:] = [bad]*len(weights)
            with self.assertRaises(ValueError):
                cli.verify(spec, report)

    def test_finite_lower_bound_cannot_prove_impossibility(self):
        spec = problem(TRIPLE)
        report = self.verified(spec, "1/2")
        weights = certificate(report)["multipliers"]
        report["results"]["rate"]["certificate"] = dict(status="infeasible", multipliers=weights)
        with self.assertRaises(ValueError):
            cli.verify(spec, report)

    def test_mutation_of_original_problem(self):
        spec = problem(TRIPLE)
        report = self.verified(spec, "1/2")
        spec["cases"][0]["input"]["reading_intervals"][1] = ["3/2", "3/2"]
        with self.assertRaises(ValueError):
            cli.verify(spec, report)

    def test_reject_unexpected_fixed_cap(self):
        spec = problem(TRIPLE)
        spec["cases"][0]["input"]["lipschitz"] = 1
        with self.assertRaises(ValueError):
            cli.analyze(spec)

    def test_exhaustion_does_not_prove_optimality(self):
        spec = problem(TRIPLE)
        with patch.object(ufd_linear, "_MAX_PAIRS", 0):
            report = cli.analyze(spec)
        self.assertEqual(certificate(report)["status"], "inconclusive")
        self.assertFalse(cli.verify(spec, report))

    def test_bounded_search_and_no_compiler_on_verify(self):
        from tools import ufd_rate
        spec = problem(TRIPLE)
        with patch.object(ufd_rate, "_MAX_CALLS", 1):
            limited = cli.analyze(spec)
        self.assertEqual(certificate(limited)["status"], "inconclusive")
        self.assertFalse(cli.verify(spec, limited))
        report = self.verified(spec, "1/2")
        with patch.object(ufd_rate, "build", side_effect=AssertionError), \
                patch.object(ufd_rate, "solve", side_effect=AssertionError):
            self.assertTrue(cli.verify(spec, report))

    def test_incompatible_proof_rejects_zero_multipliers(self):
        spec = problem([(0, 1, [1, 1], 1), (1, 2, [1, 1], 2)])
        report = self.verified(spec, None)
        y = certificate(report)["multipliers"]
        y[:] = ["0"]*len(y)
        with self.assertRaises(ValueError):
            cli.verify(spec, report)

    def test_evaluator_and_report_metadata(self):
        from tools import ufd_rate_check as checker
        spec = problem(RAMP)
        report = self.verified(spec, "1/2")
        data, proof = spec["cases"][0]["input"], certificate(report)
        self.assertEqual(checker.evaluate(data, proof, -3), (0, 0))
        self.assertEqual(checker.evaluate(data, proof, 3), (Q(1, 2), Q(1, 2)))
        self.assertEqual(checker.evaluate(data, proof, "1/2"), (Q(1, 4), Q(1, 4)))
        report["results"]["rate"]["audit"]["lower_bound"] = "0"
        with self.assertRaises(ValueError):
            cli.verify(spec, report)

    def test_ten_variables_need_no_extra_column(self):
        spec = problem([(i, i, [1, 1], i) for i in range(5)])
        self.verified(spec, "1/2")
        spec = problem([(i, i, [1, 1], i) for i in range(6)])
        with self.assertRaises(ValueError):
            cli.analyze(spec)
