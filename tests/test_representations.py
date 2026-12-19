import copy
import json
import tempfile
import unittest
from pathlib import Path

from tools import ufd_representations as rep


class RepresentationTests(unittest.TestCase):
    def spec(self, **overrides):
        value = {"objective": "sphere", "dimension": 2, "bounds": [-5.0, 5.0],
                 "budget_per_representation": 80, "seed": 31}
        value.update(overrides)
        return value

    def test_warps_are_endpoint_preserving_and_monotone(self):
        for name in ("affine", "quadratic_lower", "quadratic_upper",
                     "asymmetric_lower", "asymmetric_upper", "cosine"):
            values = [rep.warp(name, i / 100) for i in range(101)]
            self.assertAlmostEqual(values[0], 0.0)
            self.assertAlmostEqual(values[-1], 1.0)
            self.assertTrue(all(a <= b for a, b in zip(values, values[1:])), name)

    def test_log_and_reciprocal_preserve_positive_interval(self):
        bounds = [[0.1, 100.0]]
        for name in ("logarithmic", "reciprocal"):
            values = [rep.map_point(name, [i / 100], bounds)[0] for i in range(101)]
            self.assertAlmostEqual(values[0], 0.1)
            self.assertAlmostEqual(values[-1], 100.0)
            self.assertTrue(all(a <= b for a, b in zip(values, values[1:])))

    def test_positive_only_transforms_are_skipped_for_signed_domains(self):
        spec = rep.normalize_spec(self.spec(representations=["affine", "logarithmic", "reciprocal"]))
        self.assertEqual(rep.available_representations(spec), ["affine"])

    def test_same_seed_replays_exactly(self):
        first = rep.run_tournament(self.spec())
        self.assertEqual(first, rep.run_tournament(self.spec()))
        self.assertEqual(rep.verify_artifact(first), [])

    def test_all_representations_receive_same_budget(self):
        artifact = rep.run_tournament(self.spec(budget_per_representation=25))
        self.assertEqual(artifact["summary"]["total_evaluations"],
                         artifact["summary"]["representations_evaluated"] * 25)
        self.assertTrue(all(row["evaluations"] == 25 for row in artifact["results"]))
        self.assertTrue(all(row["valid_evaluations"] + row["invalid_evaluations"] == 25
                            for row in artifact["results"]))

    def test_custom_expression_uses_safe_search_ast(self):
        spec = self.spec(objective="custom", expression={"op": "add", "args": [
            {"op": "pow", "args": [{"var": 0}, {"const": 2}]},
            {"op": "pow", "args": [{"var": 1}, {"const": 2}]},
        ]})
        self.assertEqual(rep.verify_artifact(rep.run_tournament(spec)), [])

    def test_maximize_direction_is_oriented_correctly(self):
        artifact = rep.run_tournament(self.spec(
            objective="custom", direction="maximize", dimension=1,
            bounds=[-2.0, 2.0], expression={"var": 0}))
        self.assertGreater(artifact["summary"]["winner_objective_value"], 0.0)

    def test_tampering_is_detected(self):
        artifact = rep.run_tournament(self.spec())
        changed = copy.deepcopy(artifact)
        changed["results"][0]["objective_value"] = -999
        self.assertTrue(rep.verify_artifact(changed))

    def test_invalid_bounds_and_transform_names_are_rejected(self):
        with self.assertRaises(ValueError):
            rep.normalize_spec(self.spec(bounds=[2, 2]))
        with self.assertRaises(ValueError):
            rep.normalize_spec(self.spec(representations=["mystery"]))


if __name__ == "__main__":
    unittest.main()
