import copy
from fractions import Fraction as Q
from itertools import combinations
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import ufd_certify as cli, ufd_linear, ufd_certificate


class CertificateTests(unittest.TestCase):
    def setUp(self):
        self.spec = cli.load(cli.EXAMPLE)

    def test_separate_verifier_and_boundaries(self):
        report = cli.analyze(self.spec)
        cases = list(report["results"].values())
        self.assertEqual([c["certificate"]["status"] for c in cases],
                         ["feasible", "infeasible"]*3 + ["infeasible"])
        self.assertEqual(cases[0]["certificate"]["witness"], ["1/3", "1/3"])
        self.assertEqual(cases[2]["interval"]["witness_slope"], "1/4")
        self.assertEqual(cases[2]["interval"]["minimum_error"], "3/2")
        self.assertEqual(cases[4]["certificate"]["witness"], ["1199169832/5", "899377374/5"])
        with patch.object(ufd_linear, "solve", side_effect=AssertionError("called solver")):
            self.assertTrue(cli.verify(self.spec, report))

    def test_scenario_pairs_are_not_enough(self):
        case = copy.deepcopy(self.spec["cases"][0])
        case["input"]["tolerance"] = 0
        scenarios = case["input"]["scenarios"]
        for subset in combinations(scenarios, 2):
            case["input"]["scenarios"] = list(subset)
            self.assertEqual(cli._evaluate(case)["certificate"]["status"], "feasible")
        case["input"]["scenarios"] = scenarios
        self.assertEqual(cli._evaluate(case)["certificate"]["status"], "infeasible")

    def test_inconclusive_is_never_a_certificate(self):
        with patch.object(ufd_linear, "_MAX_PAIRS", 0):
            report = cli.analyze(self.spec)
        self.assertFalse(cli.verify(self.spec, report))

    def test_tampering(self):
        for index, field, replacement in [
                (0, "witness", ["0", "0"]), (0, "witness", ["1/3"]),
                (1, "multipliers", ["0"]*10), (1, "multipliers", ["-1"]*10),
                (3, "multipliers", ["1/0"]*6), (6, "status", "feasible")]:
            report = cli.analyze(self.spec)
            row = list(report["results"].values())[index]
            row["certificate"][field] = replacement
            with self.assertRaises(ValueError):
                cli.verify(self.spec, report)
        report = cli.analyze(self.spec)
        altered = copy.deepcopy(self.spec)
        altered["cases"][0]["input"]["tolerance"] = "2/3"
        with self.assertRaises(ValueError):
            cli.verify(altered, report)
        report["results"]["ganancia-continua"]["interval"]["minimum_error"] = "0"
        with self.assertRaises(ValueError):
            cli.verify(self.spec, report)

    def test_nonzero_left_side_and_invalid_negative_multiplier(self):
        A, b = [[Q(1)], [Q(-1)]], [Q(1), Q(-2)]
        for y in [["0", "1"], ["-1", "-1"], ["0", "0"], ["1e5", "1e5"]]:
            with self.assertRaises(ValueError):
                ufd_certificate.check(A, b, {"status": "infeasible", "multipliers": y})

    def test_continuum(self):
        case = copy.deepcopy(self.spec["cases"][2])
        for a, b in [(1, 1), (1, 3), (2, 7)]:
            for t in (1, 2, 7):
                for u in (0, 1, 3, 8):
                    error = max(Q(t*(b-a), a+b), Q(t-a*u))
                    case["input"].update(gain_min=a, gain_max=b, target_radius=t,
                                         control_limit=u, tolerance=str(error))
                    row = cli._evaluate(case)
                    self.assertEqual(row["certificate"]["status"], "feasible")
                    slope = Q(row["interval"]["witness_slope"])
                    for gain in (a, Q(a+b, 2), b):
                        for target in (-t, Q(-t, 3), 0, Q(t, 5), t):
                            self.assertLessEqual(abs(slope*target), u)
                            self.assertLessEqual(abs(gain*slope*target-target), error)
                    if error:
                        case["input"]["tolerance"] = str(error-Q(1, 10**20))
                        self.assertEqual(cli._evaluate(case)["certificate"]["status"], "infeasible")

    def test_signed_bound_does_not_grow_past_lexical_limit(self):
        case = self.spec["cases"][2]
        case["input"]["control_limit"] = "0"*79 + "1"
        self.assertEqual(cli._evaluate(case)["certificate"]["status"], "feasible")

    def test_input_integrity(self):
        case = self.spec["cases"][2]
        for key, value in (("gain_min", 0), ("gain_max", -1), ("target_radius", 0),
                           ("control_limit", -1), ("tolerance", -1), ("gain_min", True)):
            with self.assertRaises(ValueError):
                cli._evaluate(dict(case, input={**case["input"], key:value}))
        for cases in ([case, case], [dict(case, id="")], [dict(case, tool="unknown")], []):
            with self.assertRaises(ValueError):
                cli.analyze({"cases": cases})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"input.json"
            for data in ('{"x":1,"x":2}', '{"x":NaN}', '{"id":1.5}'):
                path.write_text(data, encoding="utf8")
                with self.assertRaises(ValueError):
                    cli.load(path)
            path.write_text('{"x":0.333333333333333333}', encoding="utf8")
            self.assertEqual(cli.load(path)["x"], "0.333333333333333333")
