"""End-to-end checks for adversarial readings and certificate binding."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import unittest

from tools import ufd_certify as cli, ufd_linear


class AmbiguityTests(unittest.TestCase):
    def setUp(self):
        self.spec = cli.load(cli.EXAMPLE.with_name("ambiguity.example.json"))
        self.report = cli.analyze(self.spec)
        self.rows = self.report["results"]

    def test_thresholds_and_independent_check(self):
        with patch.object(ufd_linear, "solve", side_effect=AssertionError("solver called")):
            self.assertTrue(cli.verify(self.spec, self.report))
        self.assertEqual([r["statuses"]["observed"] == "feasible" for r in self.rows.values()],
                         [True, False, True, True, False, True, True, False, True])
        row = self.rows["contact_limit"]
        self.assertEqual(row["statuses"]["common"], "infeasible")
        for key, point, witness in (("observed[2]", "1/2", "5/8"),
                                    ("observed[4]", "3/2", "3/8")):
            self.assertEqual(row["groups"][key]["reading"], {"point": point})
            self.assertEqual(row["certificate"][key]["witness"], [witness])

    def test_altered_cell_or_missing_evidence(self):
        for attack in ("missing", "reading", "action", "support", "reference"):
            with self.subTest(attack=attack):
                forged = deepcopy(self.report)
                row = forged["results"]["contact_limit"]
                key = "observed[2]"
                if attack == "missing":
                    del row["certificate"][key]
                elif attack == "action":
                    row["certificate"][key]["witness"] = ["3/4"]
                elif attack == "reading":
                    row["groups"][key]["reading"] = {"point": "1/3"}
                elif attack == "reference":
                    row["groups"][key]["source"] = "observed[0]"
                else:
                    row["groups"][key]["indices"] = [0]
                with self.assertRaises(ValueError):
                    cli.verify(self.spec, forged)

    def test_new_template_same_active_sets(self):
        changed = deepcopy(self.spec)
        changed["cases"][0]["input"]["reading_intervals"][0][0] = "-1"
        other = cli.analyze(changed)
        self.assertTrue(cli.verify(changed, other))
        with self.assertRaises(ValueError):
            cli.verify(self.spec, other)

    def test_json_decimal_cannot_impersonate_signal(self):
        case = deepcopy(self.spec["cases"][6])
        data = case["input"]
        data["possible_signals"][0] = ["1.0"]
        with TemporaryDirectory() as tmp:
            p = Path(tmp)/"check.json"
            report = cli.analyze({"cases": [case]})
            p.write_text(json.dumps(report), encoding="utf-8")
            self.assertTrue(cli.verify({"cases": [case]}, cli.load(p)))
            group = report["results"]["perfect"]["groups"]["observed[0]"]
            group["reading"]["signal"] = 1.0
            p.write_text(json.dumps(report), encoding="utf-8")
            with self.assertRaises(ValueError):
                cli.load(p)
            data["possible_signals"][0] = [1.0]
            p.write_text(json.dumps({"cases": [case]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                cli.load(p)

    def test_incomplete(self):
        with patch.object(ufd_linear, "solve", return_value=dict(status="inconclusive", reason="limit")):
            partial = cli.analyze(self.spec)
        self.assertFalse(cli.verify(self.spec, partial))
        self.assertTrue(all(r["diagnosis"] == "inconclusive" for r in partial["results"].values()))
