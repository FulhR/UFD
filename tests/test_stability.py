import json
import unittest
from itertools import product

from tools.ufd_stability import analyze


class StabilityTests(unittest.TestCase):
    def test_stationarity_and_damping_are_separate(self):
        spec = {"hessian": [[2, 1], [1, 2]]}
        self.assertEqual(analyze(spec)["status"], "equilibrium_unknown")
        spec["gradient"] = [0, 0]
        self.assertEqual(analyze(spec)["status"], "strict_local_minimum")
        spec["positive_damping"] = True
        result = analyze(spec)
        self.assertEqual(result["status"], "locally_asymptotically_stable")
        self.assertEqual(result["leading_principal_minors"], ["2", "3"])
        self.assertEqual(result["congruence_pivots"][1]["block"], [["3/2"]])
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        spec["gradient"] = [0, "1e-50"]
        self.assertEqual(analyze(spec)["status"], "not_equilibrium")

    def test_exact_near_singularity(self):
        spec = {"hessian": [[1, 1], [1, "1.00000000000000000001"]]}
        result = analyze(spec)
        self.assertEqual(result["classification"], "positive_definite")
        self.assertEqual(result["leading_principal_minors"][-1], f"1/{10**20}")
        result = analyze({"hessian": [[0.1, "1/10"], ["0.1", "1/10"]]})
        self.assertEqual(result["classification"], "positive_semidefinite")

    def test_flat_and_negative_directions(self):
        for diag in ([0]*6, [0, 1, 1, 1, 1, 1], [0, -1, -1, -1, -1, -1], [-1]*6):
            matrix = [[v if i == j else 0 for j in range(6)] for i, v in enumerate(diag)]
            report = analyze(dict(hessian=matrix, gradient=[0]*6, positive_damping=True))
            self.assertEqual(report["inertia"]["zero"], diag.count(0))
            self.assertEqual(report["status"], "negative_curvature" if -1 in diag else "inconclusive")
            self.assertIn("x^4", report["counterexample"]["argument"])

    def test_zero_diagonal_block_with_couplings(self):
        result = analyze({"hessian": [[0, 1, 2], [1, 0, 3], [2, 3, 0]]})
        self.assertEqual(result["classification"], "indefinite")
        self.assertEqual(result["inertia"], dict(positive=1, negative=2, zero=0))
        self.assertEqual(result["leading_principal_minors"], ["0", "-1", "12"])

    def test_inertia_under_invertible_congruence(self):
        # A is unit upper triangular, so A^T diag(signs) A has known inertia.
        a = [[1, 1, -3, 2], [0, 1, 1, 2], [0, 0, 1, 0], [0, 0, 0, 1]]
        for signs in product((-1, 0, 1), repeat=4):
            h = [[sum(s*r[i]*r[j] for s, r in zip(signs, a)) for j in range(4)] for i in range(4)]
            self.assertEqual(analyze({"hessian": h})["inertia"],
                             dict(positive=signs.count(1), negative=signs.count(-1), zero=signs.count(0)))

    def test_invalid_inputs(self):
        for matrix in ([], [[1, 2]], [[1, 2], [1, 2]], [[True]], [[float("inf")]], [["1/0"]],
                       [["1e99999999"]], [["5e-999"]], [[1]*9]*9):
            with self.assertRaises(ValueError):
                analyze({"hessian": matrix})
        for invalid in ({"gradient": []}, {"positive_damping": 1}, {"positive_damping": None},
                        {"gradient": [1, "invalid"]}, {"damping": True}):
            with self.assertRaises(ValueError):
                analyze(dict(invalid, hessian=[[1, 0], [0, 1]]))
