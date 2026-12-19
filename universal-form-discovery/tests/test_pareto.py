import json
import math
import tempfile
import unittest
from pathlib import Path

from tools.ufd_pareto import (
    normalize_spec, dominates, hypervolume_2d, optimize,
    make_run_artifact, make_compare_artifact, verify_artifact,
)


def spec(**overrides):
    result = {
        "dimension": 1, "bounds": [0.0, 2.0], "budget": 180,
        "population_size": 24, "seed": 11, "algorithm": "nsga2",
        "reference_point": [4.1, 4.1],
        "objectives": [
            {"name": "left_cost", "direction": "minimize",
             "expression": {"op": "pow", "args": [{"var": 0}, {"const": 2}]}},
            {"name": "right_cost", "direction": "minimize",
             "expression": {"op": "pow", "args": [{"op": "sub", "args": [{"var": 0}, {"const": 2}]}, {"const": 2}]}},
        ],
    }
    result.update(overrides)
    return result


class ParetoSearchTests(unittest.TestCase):
    def test_bootstrap_interval_is_deterministic(self):
        from tools.ufd_pareto import bootstrap_median_ci
        values = [0.4, -0.1, 0.2, 0.3, 0.0]
        self.assertEqual(bootstrap_median_ci(values), bootstrap_median_ci(values))
        interval = bootstrap_median_ci(values)
        self.assertEqual(len(interval), 2)
        self.assertLessEqual(interval[0], interval[1])

    def test_dominance_relation(self):
        self.assertTrue(dominates([1, 2], [2, 3]))
        self.assertFalse(dominates([1, 3], [2, 2]))
        self.assertFalse(dominates([2, 2], [2, 2]))

    def test_known_two_dimensional_hypervolume(self):
        self.assertAlmostEqual(hypervolume_2d([[1, 4], [2, 2]], [5, 5]), 10.0)
        self.assertEqual(hypervolume_2d([[5, 6], [6, 5]], [5, 5]), 0.0)

    def test_exact_budget_and_deterministic_nsga2(self):
        first = optimize(spec())
        second = optimize(spec())
        self.assertEqual(first, second)
        self.assertEqual(first["evaluations"], 180)
        self.assertEqual(first["front_size"], len(first["pareto_front"]))

    def test_front_contains_no_dominated_pairs(self):
        result = optimize(spec())
        scores = [entry["minimization_scores"] for entry in result["pareto_front"]]
        for i, a in enumerate(scores):
            for j, b in enumerate(scores):
                if i != j:
                    self.assertFalse(dominates(a, b))

    def test_vectors_respect_bounds(self):
        result = optimize(spec())
        self.assertTrue(all(0.0 <= x <= 2.0 for item in result["pareto_front"] for x in item["vector"]))

    def test_random_baseline_uses_exact_budget(self):
        result = optimize(spec(algorithm="random"))
        self.assertEqual(result["evaluations"], 180)

    def test_maximize_direction_is_normalized(self):
        config = spec(objectives=[
            {"name": "maximize_x", "direction": "maximize", "expression": {"var": 0}},
            {"name": "minimize_distance", "direction": "minimize", "expression": {"op": "abs", "args": [{"op": "sub", "args": [{"var": 0}, {"const": 1}]}]}}
        ])
        result = optimize(config)
        self.assertTrue(result["pareto_front"])

    def test_compare_pairs_seeds_and_replays(self):
        artifact = make_compare_artifact(spec(), [1, 2, 3], ["random", "nsga2"], "random")
        self.assertEqual(len(artifact["runs"]), 6)
        self.assertEqual(artifact["summary"]["paired_vs_baseline"]["nsga2"]["paired_runs"], 3)
        self.assertEqual(verify_artifact(artifact), [])

    def test_run_artifact_verifies_and_tampering_is_detected(self):
        artifact = make_run_artifact(spec())
        self.assertEqual(verify_artifact(artifact), [])
        artifact["result"]["hypervolume_2d"] += 1.0
        self.assertTrue(verify_artifact(artifact))

    def test_comparison_configuration_tampering_is_detected(self):
        artifact = make_compare_artifact(spec(), [1, 2], ["random", "nsga2"], "random")
        artifact["benchmark_spec"]["reference_point"] = [99.0, 99.0]
        errors = verify_artifact(artifact)
        self.assertTrue(any("complete artifact SHA-256 mismatch" in error for error in errors))

    def test_comparison_summary_tampering_is_detected(self):
        artifact = make_compare_artifact(spec(), [1, 2], ["random", "nsga2"], "random")
        artifact["summary"]["by_algorithm"]["nsga2"]["median_hypervolume_2d"] += 100
        errors = verify_artifact(artifact)
        self.assertTrue(any("complete artifact SHA-256 mismatch" in error for error in errors))

    def test_unhashable_algorithm_input_is_rejected_cleanly(self):
        with self.assertRaises(ValueError):
            make_compare_artifact(spec(), [1, 2], [["nsga2"], "random"], "random")

    def test_non_object_benchmark_spec_is_rejected_cleanly(self):
        with self.assertRaises(ValueError):
            make_compare_artifact([], [1, 2], ["random", "nsga2"], "random")

    def test_invalid_reference_dimension_rejected(self):
        with self.assertRaises(ValueError):
            normalize_spec(spec(reference_point=[1.0]))

    def test_invalid_expression_rejected(self):
        with self.assertRaises(ValueError):
            normalize_spec(spec(objectives=[
                {"name": "bad", "direction": "minimize", "expression": {"op": "eval", "args": [{"const": 1}]}},
                {"name": "ok", "direction": "minimize", "expression": {"var": 0}}
            ]))

    def test_budget_and_population_constraints(self):
        with self.assertRaises(ValueError):
            normalize_spec(spec(budget=10))
        with self.assertRaises(ValueError):
            normalize_spec(spec(objectives=[{"name":"a","direction":"minimize","expression":{"var":0}}]))

    def test_duplicate_objective_names_rejected(self):
        with self.assertRaises(ValueError):
            normalize_spec(spec(objectives=[
                {"name":"same","direction":"minimize","expression":{"var":0}},
                {"name":"same","direction":"maximize","expression":{"var":0}}
            ]))


    def test_nsga2_work_cap_rejects_extreme_sorting_load(self):
        with self.assertRaises(ValueError):
            normalize_spec(spec(budget=50_000, population_size=500))

    def test_zdt1_reference_front_and_nsga_convergence(self):
        dimension = 10
        tail_sum = {"op": "sum", "args": [{"var": i} for i in range(1, dimension)]}
        g_expr = {"op": "add", "args": [
            {"const": 1},
            {"op": "div", "args": [{"op": "mul", "args": [{"const": 9}, tail_sum]}, {"const": 9}]}
        ]}
        zdt1 = {
            "dimension": dimension, "bounds": [0.0, 1.0], "budget": 3000,
            "population_size": 64, "seed": 19, "algorithm": "nsga2",
            "reference_point": [1.1, 1.1],
            "objectives": [
                {"name": "f1", "direction": "minimize", "expression": {"var": 0}},
                {"name": "f2", "direction": "minimize", "expression": {
                    "op": "mul", "args": [
                        g_expr,
                        {"op": "sub", "args": [
                            {"const": 1},
                            {"op": "sqrt", "args": [{"op": "div", "args": [{"var": 0}, g_expr]}]}
                        ]}
                    ]
                }}
            ]
        }
        exact_front = [[i / 1000.0, 1.0 - math.sqrt(i / 1000.0)] for i in range(1001)]
        exact_hv = hypervolume_2d(exact_front, [1.1, 1.1])
        self.assertAlmostEqual(exact_hv, 0.8766667, delta=0.002)
        result = optimize(zdt1)
        self.assertEqual(result["evaluations"], 3000)
        self.assertGreater(result["front_size"], 20)
        self.assertGreater(result["hypervolume_2d"], 0.72)

if __name__ == "__main__":
    unittest.main()
