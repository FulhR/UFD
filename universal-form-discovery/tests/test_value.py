"""Exact worth of a sensor: known answers, tampering and binding to the input."""
from copy import deepcopy
from fractions import Fraction as Q
import unittest
from unittest.mock import patch

from tools import ufd_certify as cli, ufd_linear


class SensorValue(unittest.TestCase):
    def setUp(self):
        self.spec = cli.load(cli.EXAMPLE.with_name("sensor-value.example.json"))
        self.report = cli.analyze(self.spec)
        self.rows = self.report["results"]

    def test_known_errors(self):
        # Targets 3, 2, 1 for 4u. Two that share a reading cost half their distance.
        # In two_labels, u <= 4 cannot reach 9/2, so even full information leaves 1/2.
        expected = {"sharp_sensor": (1, 0, 0), "touching_readings": (1, Q(1, 2), 0), "blurred_sensor": (1, 1, 0),
                    "two_labels": (Q(9, 4), 1, Q(1, 2))}
        for name, values in expected.items():
            self.assertEqual(tuple(map(Q, self.rows[name]["audit"]["least_error"].values())), values, name)

    def test_verify_without_solver(self):
        with patch.object(ufd_linear, "solve", side_effect=AssertionError):
            self.assertTrue(cli.verify(self.spec, self.report))

    def test_agrees_with_the_decision_at_the_threshold(self):
        case = deepcopy(self.spec["cases"][1])
        case["tool"] = "ambiguous_control"
        for tolerance, state in (("1/2", "feasible"), ("49999999999999999999/100000000000000000000", "infeasible")):
            case["input"]["tolerance"] = tolerance
            row = cli.analyze({"cases": [case]})["results"][case["id"]]
            self.assertEqual(row["statuses"]["observed"], state)

    def test_tampering(self):
        def change(field, value):
            def edit(row):
                row["certificate"]["common"][field] = value
            return edit
        edits = [change("minimum", "2"), change("minimum", "1/2"), change("minimum", "-1"), change("witness", ["1"]),
                 change("multipliers", []), change("multipliers", ["0"]*8), change("status", "infeasible"),
                 lambda row: row["certificate"].pop("common"),
                 lambda row: row["certificate"].update(extra=row["certificate"]["common"]),
                 lambda row: row["audit"]["least_error"].update(observed="0")]
        for i, edit in enumerate(edits):
            forged = deepcopy(self.report)
            edit(forged["results"]["touching_readings"])
            with self.subTest(edit=i), self.assertRaises(ValueError):
                cli.verify(self.spec, forged)

    def test_bound_to_input_and_no_tolerance(self):
        other = deepcopy(self.spec)
        other["cases"][0]["input"]["reading_intervals"][0][0] = "-1"
        with self.assertRaises(ValueError):
            cli.verify(self.spec, cli.analyze(other))
        other["cases"][0]["input"]["tolerance"] = 0
        with self.assertRaises(ValueError):
            cli.analyze(other)

    def test_undecided_is_not_verified(self):
        with patch.object(ufd_linear, "solve", return_value=dict(status="inconclusive", reason="limit")):
            partial = cli.analyze(self.spec)
        self.assertFalse(cli.verify(self.spec, partial))
        self.assertIsNone(partial["results"]["two_labels"]["audit"]["least_error"]["common"])


if __name__ == "__main__":
    unittest.main()
