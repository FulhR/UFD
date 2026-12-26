import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from tools import ufd_freeform as free
from tools import ufd_reality as reality

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "reality.example.json"


def case(kind, design, rival, error=0):
    return {"name": f"{kind} {design} {rival} {error}", "kind": kind, "design": design, "rival": rival, "design_error": error}


def label(*cases, threshold=None):
    return reality.run({"cases": list(cases), "threshold": threshold})["result"]["label"]


class RealityTests(unittest.TestCase):
    def test_shape_that_only_wins_in_the_ideal_model_is_marked(self):
        result = reality.run(json.loads(TEMPLATE.read_text(encoding="utf-8")))["result"]
        self.assertEqual(result["label"], "simple-only")
        self.assertEqual(result["cases"][0]["verdict"], "wins")

    def test_labels(self):
        ideal, real = case("simple", 3, 1), case("realistic", 2, 1)
        self.assertEqual(label(ideal, real, case("mesh", 2, 1), case("variation", 2, 1)), "robust")
        self.assertEqual(label(ideal, real, case("variation", 1, 2)), "fragile")
        self.assertEqual(label(ideal, case("realistic", 1, 2)), "simple-only")
        self.assertEqual(label(ideal, real, case("mesh", 1, 2)), "numerical")
        self.assertEqual(label(case("simple", 1, 2), case("realistic", 1, 2)), "not-an-advantage")
        self.assertEqual(label(case("simple", 1, 2)), "not-an-advantage")
        self.assertEqual(label(ideal), "undecided")
        self.assertEqual(label(ideal, case("realistic", 2, 1, 1.5)), "undecided")
        self.assertEqual(label(ideal, real, case("variation", 2, 1, 1.5)), "undecided")
        self.assertEqual(label(case("simple", 1, 2), real), "robust")
        self.assertEqual(label(ideal, case("realistic", 1, 1)), "simple-only")

    def test_threshold_must_also_be_reached(self):
        # Less attraction than the rival is not repulsion.
        self.assertEqual(label(case("simple", 3, 1), case("realistic", -1, -2)), "robust")
        self.assertEqual(label(case("simple", 3, 1), case("realistic", -1, -2), threshold=0), "simple-only")

    def test_command_verifies_and_rejects_a_changed_label(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            out = Path(folder, "label.json")
            self.assertEqual(reality.main([str(TEMPLATE), "--out", str(out)]), 0)
            self.assertEqual(reality.main([str(TEMPLATE), "--verify", str(out)]), 0)
            artifact = json.loads(out.read_text(encoding="utf-8"))
            artifact["result"]["label"] = "robust"
            out.write_text(json.dumps(artifact), encoding="utf-8")
            self.assertEqual(reality.main([str(TEMPLATE), "--verify", str(out)]), 1)

    def test_invalid_specifications_are_rejected(self):
        good = case("realistic", 2, 1)
        for bad in ({}, {"cases": []}, {"cases": [good, good]}, {"cases": [good | {"kind": "other"}]}, {"cases": [good | {"design": True}]},
                    {"cases": [good | {"rival": float("nan")}]}, {"cases": [good | {"design_error": -1}]}, {"cases": [good], "extra": 1},
                    {"cases": [good], "threshold": "0"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                reality.run(bad)

    def test_free_form_explanation_says_that_reality_is_not_checked(self):
        artifact = free.run({"law": "table", "sources": ["a", "b"], "starts": 1, "strong": [[[1]], [[0.5]]], "limit": [[[1], [0]], [[0], [1]]]})
        self.assertIn("undecided", free.story(artifact))


if __name__ == "__main__":
    unittest.main()
