import copy
import json
from fractions import Fraction
from pathlib import Path
import tempfile
import unittest

from tools import ufd_inquiry as inquiry, ufd_regularity, ufd_spectral


class InquiryTests(unittest.TestCase):
    def setUp(self):
        self.spec = inquiry.load(inquiry.EXAMPLE)

    def test_conditional_pairs(self):
        report = inquiry.analyze(self.spec)
        expected = ["conditional_obstruction", "inconclusive", "below_target", "target_met",
                    "excluded_under_assumptions", "inconclusive", "inconclusive",
                    "locally_asymptotically_stable"]
        self.assertEqual([row["status"] for row in report["results"].values()], expected)
        self.assertIn("bits/uso", inquiry.summary(report))
        self.assertIn("2.93995971e+12 W", inquiry.summary(report))
        inquiry.verify(json.loads(json.dumps(report, sort_keys=True)))

    def test_hypotheses_are_not_assumed(self):
        spec = self.spec["cases"][0]["input"]
        for key in ufd_regularity.REQUIRED:
            altered = copy.deepcopy(spec)
            del altered["assumptions"][key]
            row = ufd_regularity.analyze(altered)
            self.assertEqual(row["status"], "inconclusive")
            self.assertIn(key, row["unmet_or_unconfirmed"])
        self.assertEqual(ufd_regularity.analyze(dict(spec, dimension=4))["status"], "inconclusive")
        with self.assertRaises(ValueError):
            ufd_regularity.analyze(dict(spec, assumptions={"common_history": 1}))

    def test_witness_scales(self):
        for radius in (1, .001, 1e-160):
            cfg = dict(self.spec["cases"][0]["input"], radius=radius)
            witness = ufd_regularity.analyze(cfg)["example"]
            distance = Fraction(witness["squared_l2_distance"])
            self.assertTrue(0 < distance < Fraction(str(radius))**2)
            self.assertEqual(Fraction(witness["derivative_jump"]), Fraction(str(radius))/4)

    def test_does_not_inflate_subnormal_budget(self):
        r = ufd_spectral.analyze(dict(power=5e-324, singular_values=[1, 1], noise_variance=1))
        self.assertLessEqual(sum(r["power_allocation"]), 5e-324)
        self.assertEqual(sum(r["allocation_ticks"]), r["ticks_per_budget"])
        r = ufd_spectral.analyze(dict(power=1, singular_values=[1e-120]*128, noise_variance=1))
        self.assertTrue(0 < r["lower_bits_per_use"] <= r["upper_bits_per_use"] < 1e-239)

    def test_replay_mismatch(self):
        report = inquiry.analyze(self.spec)
        report["results"]["curved-geometry"]["status"] = "excluded_under_assumptions"
        with self.assertRaises(ValueError):
            inquiry.verify(report)

    def test_invalid_inputs(self):
        first = self.spec["cases"][0]
        for spec in (None, {}, {"cases": []}, {"cases": [first, first]},
                     {"cases": [dict(first, tool="other")]}, {"cases": [dict(first, input={})]}):
            with self.assertRaises(ValueError):
                inquiry.analyze(spec)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"duplicate.json"
            path.write_text('{"cases": [], "cases": []}', encoding="utf8")
            with self.assertRaises(ValueError):
                inquiry.load(path)
