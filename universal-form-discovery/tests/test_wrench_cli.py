"""Exercise the certificate interface with fixed force and changing torque."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import ufd_certify as cli, ufd_linear


def case(name, second_x):
    return {"id": name, "tool": "beam_wrench", "input": {
        "mass_kg": 1, "gravity_m_s2": 1, "power_cap_w": 299792458,
        "beams": [{"position_m": [x, 0, 0], "direction": [0, 0, -1]}
                  for x in (1, second_x)],
    }}


class WrenchCertificateTests(unittest.TestCase):
    def setUp(self):
        self.spec = {"cases": [case("opposite", -1), case("same", 2)]}
        self.report = cli.analyze(deepcopy(self.spec))

    def test_verify_without_elimination(self):
        rows = self.report["results"]
        self.assertEqual(rows["opposite"]["certificate"]["witness"], ["149896229"] * 2)
        self.assertEqual(rows["same"]["certificate"]["status"], "infeasible")
        with patch.object(ufd_linear, "solve", side_effect=AssertionError("called solver")):
            self.assertTrue(cli.verify(self.spec, self.report))

    def test_reject_force_only_witness(self):
        proof = self.report["results"]["opposite"]["certificate"]
        proof["witness"] = ["299792458", "0"]
        with self.assertRaisesRegex(ValueError, "witness violates"):
            cli.verify(self.spec, self.report)

    def test_reject_trivial_dual(self):
        proof = self.report["results"]["same"]["certificate"]
        proof["multipliers"] = ["0"] * len(proof["multipliers"])
        with self.assertRaisesRegex(ValueError, "not a contradiction"):
            cli.verify(self.spec, self.report)

    def test_reject_replacement_geometry_even_if_still_balanced(self):
        # Moving a source along its line of action leaves the equations unchanged.
        # A valid certificate for that input must still bind to its own template.
        modified = deepcopy(self.spec)
        modified["cases"][0]["input"]["beams"][0]["position_m"][2] = 3
        replacement = cli.analyze(modified)
        self.assertTrue(cli.verify(modified, replacement))
        with self.assertRaisesRegex(ValueError, "original problem differs"):
            cli.verify(self.spec, replacement)

    def test_example_exact_threshold(self):
        from fractions import Fraction
        template = cli.load(cli.EXAMPLE.with_name("wrench.example.json"))
        report = cli.analyze(template)
        self.assertTrue(cli.verify(template, report))
        rows = report["results"]
        L = 4 * 299792458
        for key, status in (("central", "feasible"), ("off_axis", "infeasible"),
                            ("three_threshold", "feasible"), ("three_minus_one", "infeasible")):
            self.assertEqual(rows[key]["certificate"]["status"], status)
        powers = list(map(Fraction, rows["three_threshold"]["certificate"]["witness"]))
        self.assertEqual(powers, [Fraction(L, 2), Fraction(5*L, 16), Fraction(5*L, 16)])
        self.assertEqual(sum(powers), Fraction(9*L, 8))
