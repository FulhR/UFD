import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from tools.ufd_qd import (bootstrap_median_ci, descriptor_cell, make_compare_artifact, make_run_artifact, normalize_spec, run_search, verify_artifact)


def spec(**overrides):
    value = {
        "problem_id": "test-sphere-2d", "dimension": 2, "bounds": [-2.0, 2.0],
        "budget": 300, "seed": 41, "algorithm": "map_elites", "objective_name": "sphere",
        "objective_direction": "minimize",
        "objective_expression": {"op": "sum", "args": [
            {"op": "pow", "args": [{"var": 0}, {"const": 2}]},
            {"op": "pow", "args": [{"var": 1}, {"const": 2}]},
        ]},
        "descriptors": [
            {"name": "x0", "expression": {"var": 0}, "minimum": -2.0, "maximum": 2.0, "bins": 10},
            {"name": "x1", "expression": {"var": 1}, "minimum": -2.0, "maximum": 2.0, "bins": 10},
        ],
        "mutation_sigma": 0.1, "random_injection_probability": 0.1, "initial_random_fraction": 0.2,
    }
    value.update(overrides)
    return value


class QualityDiversityTests(unittest.TestCase):
    def test_map_elites_uses_exact_budget_and_populates_archive(self):
        result = run_search(spec())
        self.assertEqual(result["evaluations"], 300)
        self.assertGreater(result["archive_size"], 1)
        self.assertEqual(result["grid_cells"], 100)
        self.assertGreater(result["coverage"], 0.0)
        self.assertLessEqual(result["coverage"], 1.0)

    def test_archive_contains_one_elite_per_unique_cell(self):
        result = run_search(spec(budget=1000))
        cells = [tuple(item["cell"]) for item in result["elites"]]
        self.assertEqual(len(cells), len(set(cells)))
        self.assertEqual(len(cells), result["archive_size"])
        self.assertEqual(result["coverage"], result["archive_size"] / result["grid_cells"])

    def test_random_baseline_uses_same_archive_contract(self):
        result = run_search(spec(algorithm="random"))
        self.assertEqual(result["evaluations"], 300)
        self.assertGreater(result["archive_size"], 1)
        self.assertEqual(result["algorithm"], "random")

    def test_replay_is_deterministic_and_artifact_is_sealed(self):
        artifact = make_run_artifact(spec())
        self.assertEqual(verify_artifact(artifact), [])
        self.assertEqual(artifact, make_run_artifact(spec()))

    def test_tampering_is_detected(self):
        artifact = make_run_artifact(spec())
        artifact["result"]["coverage"] = 1.0
        self.assertTrue(any("artifact SHA-256 mismatch" in item for item in verify_artifact(artifact)))

    def test_problem_identity_is_bound_into_spec_hash(self):
        first = make_run_artifact(spec(problem_id="problem-A"))
        second = make_run_artifact(spec(problem_id="problem-B"))
        self.assertNotEqual(first["spec_sha256"], second["spec_sha256"])

    def test_maximum_descriptor_value_maps_to_last_bin(self):
        normalized = normalize_spec(spec())
        self.assertEqual(descriptor_cell([2.0, -2.0], normalized["descriptors"]), (9, 0))

    def test_values_outside_descriptor_domain_are_not_clamped_into_archive(self):
        normalized = normalize_spec(spec())
        self.assertIsNone(descriptor_cell([2.000001, 0.0], normalized["descriptors"]))

    def test_dimension_mismatch_is_rejected(self):
        with self.assertRaises(ValueError):
            normalize_spec(spec(dimension=1))

    def test_unknown_fields_are_rejected(self):
        with self.assertRaises(ValueError):
            normalize_spec(spec(unreviewed_bonus=100))

    def test_duplicate_descriptor_names_are_rejected(self):
        data = spec()
        data["descriptors"][1]["name"] = data["descriptors"][0]["name"]
        with self.assertRaises(ValueError):
            normalize_spec(data)

    def test_grid_cell_cap_is_enforced(self):
        data = spec()
        data["descriptors"][0]["bins"] = 1000
        data["descriptors"][1]["bins"] = 1000
        with self.assertRaises(ValueError):
            normalize_spec(data)

    def test_unsupported_expression_operator_is_rejected(self):
        data = spec()
        data["objective_expression"] = {"op": "exec", "args": [{"const": 1}]}
        with self.assertRaises(ValueError):
            normalize_spec(data)

    def test_nonfinite_descriptor_bounds_are_rejected(self):
        data = spec()
        data["descriptors"][0]["maximum"] = float("inf")
        with self.assertRaises(ValueError):
            normalize_spec(data)

    def test_empty_archive_is_an_explicit_result_not_a_fake_success(self):
        data = spec()
        data["descriptors"][0]["minimum"] = 10.0
        data["descriptors"][0]["maximum"] = 11.0
        result = run_search(data)
        self.assertEqual(result["archive_size"], 0)
        self.assertIsNone(result["best_value"])
        self.assertEqual(result["out_of_map_domain"], result["evaluations"])


    def test_qd_score_is_direction_oriented_sum_of_elite_qualities(self):
        result = run_search(spec())
        expected = sum(-item["objective_value"] for item in result["elites"])
        self.assertAlmostEqual(result["qd_score"], expected)

    def test_bootstrap_interval_is_deterministic(self):
        values = [0.4, -0.1, 0.2, 0.3, 0.0]
        self.assertEqual(bootstrap_median_ci(values), bootstrap_median_ci(values))
        interval = bootstrap_median_ci(values)
        self.assertEqual(len(interval), 2)
        self.assertLessEqual(interval[0], interval[1])

    def test_compare_pairs_map_elites_and_random_by_seed_and_replays(self):
        artifact = make_compare_artifact(spec(budget=120), [1, 2, 3])
        self.assertEqual(len(artifact["runs"]), 6)
        paired = artifact["summary"]["paired_map_elites_minus_random"]
        self.assertEqual(paired["coverage"]["paired_runs"], 3)
        self.assertEqual(paired["qd_score"]["paired_runs"], 3)
        self.assertEqual(artifact["algorithms"], ["random", "map_elites"])
        self.assertEqual(artifact["baseline"], "random")
        self.assertEqual(verify_artifact(artifact), [])
        self.assertEqual(artifact, make_compare_artifact(spec(budget=120), [1, 2, 3]))

    def test_comparison_rejects_duplicate_seeds(self):
        with self.assertRaises(ValueError):
            make_compare_artifact(spec(budget=100), [1, 1])

    def test_comparison_tampering_is_detected(self):
        artifact = make_compare_artifact(spec(budget=100), [1, 2])
        artifact["summary"]["paired_map_elites_minus_random"]["coverage"]["median_delta"] += 1
        self.assertTrue(any("artifact SHA-256 mismatch" in error for error in verify_artifact(artifact)))

    def test_cli_refuses_to_overwrite_an_existing_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "spec.json"
            output_path = Path(directory) / "artifact.json"
            input_path.write_text(json.dumps(spec()), encoding="utf-8")
            output_path.write_text("preserve me", encoding="utf-8")
            script = Path(__file__).resolve().parents[1] / "tools" / "ufd_qd.py"
            result = subprocess.run(
                [sys.executable, str(script), "run", str(input_path), "--out", str(output_path)],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertEqual(output_path.read_text(encoding="utf-8"), "preserve me")


if __name__ == "__main__":
    unittest.main()
