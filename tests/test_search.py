import json
import unittest

from tools.ufd_search import (
    make_compare_artifact,
    make_run_artifact,
    normalize_spec,
    objective_value,
    optimize,
    verify_artifact,
)


class SearchTests(unittest.TestCase):
    def spec(self, **overrides):
        value = {
            "objective": "sphere",
            "dimension": 3,
            "budget": 80,
            "algorithm": "differential_evolution",
            "seed": 17,
            "population_size": 12,
        }
        value.update(overrides)
        return value

    def test_known_benchmark_optima(self):
        self.assertEqual(objective_value("sphere", [0.0, 0.0]), 0.0)
        self.assertEqual(objective_value("rastrigin", [0.0, 0.0]), 0.0)
        self.assertEqual(objective_value("rosenbrock", [1.0, 1.0]), 0.0)
        self.assertAlmostEqual(objective_value("ackley", [0.0, 0.0]), 0.0, places=12)

    def test_expression_language_does_not_accept_code_execution(self):
        with self.assertRaises(ValueError):
            normalize_spec(self.spec(objective="custom", bounds=[-1, 1], expression={"op": "__import__", "args": [{"const": "os"}]}))

    def test_deterministic_replay_and_exact_budget(self):
        spec = self.spec()
        first = optimize(spec)
        second = optimize(spec)
        self.assertEqual(first, second)
        self.assertEqual(first["evaluations"], spec["budget"])
        self.assertEqual(first["budget"], spec["budget"])

    def test_result_respects_bounds(self):
        result = optimize(self.spec(bounds=[-1.25, 2.5]))
        self.assertTrue(all(-1.25 <= value <= 2.5 for value in result["best_vector"]))
        self.assertAlmostEqual(result["best_value"], objective_value("sphere", result["best_vector"]))

    def test_single_run_artifact_verifies(self):
        artifact = make_run_artifact(self.spec())
        self.assertEqual(verify_artifact(artifact), [])

    def test_tampered_result_is_detected(self):
        artifact = make_run_artifact(self.spec())
        artifact["result"]["best_value"] += 1.0
        self.assertTrue(verify_artifact(artifact))

    def test_malformed_result_is_rejected_without_crashing(self):
        artifact = make_run_artifact(self.spec())
        artifact["result"]["best_vector"] = "not-a-vector"
        self.assertTrue(verify_artifact(artifact))

    def test_comparison_pairs_seeded_runs_and_replays(self):
        artifact = make_compare_artifact(
            self.spec(algorithm="random"),
            seeds=[1, 2, 3],
            algorithms=["random", "differential_evolution"],
            baseline="random",
        )
        self.assertEqual(len(artifact["runs"]), 6)
        self.assertEqual(artifact["summary"]["paired_vs_baseline"]["differential_evolution"]["paired_runs"], 3)
        self.assertEqual(verify_artifact(artifact), [])

    def test_custom_expression_objective_is_safe_and_replayable(self):
        spec = self.spec(
            objective="custom",
            objective_name="shifted quadratic",
            bounds=[-4.0, 4.0],
            expression={"op": "add", "args": [
                {"op": "pow", "args": [{"op": "sub", "args": [{"var": 0}, {"const": 1.5}]}, {"const": 2}]},
                {"op": "pow", "args": [{"var": 1}, {"const": 2}]},
                {"op": "pow", "args": [{"var": 2}, {"const": 2}]}
            ]},
        )
        artifact = make_run_artifact(spec)
        self.assertEqual(verify_artifact(artifact), [])
        self.assertEqual(artifact["result"]["objective_name"], "shifted quadratic")

    def test_maximize_direction_is_handled(self):
        spec = self.spec(
            objective="custom", objective_name="maximize x0", direction="maximize",
            bounds=[-2.0, 2.0], expression={"var": 0},
        )
        result = optimize(spec)
        self.assertGreater(result["best_value"], 0.0)
        self.assertEqual(result["best_score"], -result["best_value"])

    def test_domain_errors_are_counted_not_hidden(self):
        spec = self.spec(
            dimension=1, objective="custom", objective_name="log x",
            bounds=[-1.0, 1.0], expression={"op": "log", "args": [{"var": 0}]},
        )
        result = optimize(spec)
        self.assertGreater(result["invalid_evaluations"], 0)
        self.assertEqual(result["evaluations"], spec["budget"])

    def test_expression_rejects_out_of_range_variable(self):
        with self.assertRaises(ValueError):
            normalize_spec(self.spec(objective="custom", bounds=[-1,1], expression={"var": 9}))

    def test_invalid_budget_bounds_and_seeds_are_rejected(self):
        with self.assertRaises(ValueError):
            normalize_spec(self.spec(budget=2))
        with self.assertRaises(ValueError):
            normalize_spec(self.spec(bounds=[2, 1]))
        with self.assertRaises(ValueError):
            make_compare_artifact(self.spec(), seeds=[True], algorithms=["random", "differential_evolution"], baseline="random")

    def test_comparison_enforces_total_evaluation_cap(self):
        with self.assertRaises(ValueError):
            make_compare_artifact(
                self.spec(budget=200_000), seeds=list(range(10)),
                algorithms=["random", "differential_evolution"], baseline="random",
            )

    def test_bootstrap_interval_is_deterministic(self):
        from tools.ufd_search import bootstrap_median_ci
        values = [-1.0, -0.5, 0.2, -0.8, -0.4]
        self.assertEqual(bootstrap_median_ci(values), bootstrap_median_ci(values))
        interval = bootstrap_median_ci(values)
        self.assertEqual(len(interval), 2)
        self.assertLessEqual(interval[0], interval[1])

    def test_json_output_is_reproducible(self):
        first = make_run_artifact(self.spec())
        second = make_run_artifact(self.spec())
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
