import math
import unittest

from tools.ufd_symbolic import (
    infer_unit,
    make_compare_artifact,
    make_run_artifact,
    compare_summary,
    node_paths,
    normalize_unit,
    rmse,
    structure_family_id,
    update_family_archive,
    normalize_spec,
    run_search,
    verify_artifact,
)


def make_spec(**overrides):
    rows = [{"x": [round(-2.0 + index * 0.2, 8)], "y": round((-2.0 + index * 0.2) ** 2, 8)}
            for index in range(21)]
    spec = {
        "problem_id": "symbolic-square-recovery",
        "dimension": 1,
        "variable_names": ["x"],
        "rows": rows,
        "budget": 160,
        "population_size": 16,
        "max_depth": 2,
        "max_nodes": 15,
        "seed": 17,
        "algorithm": "genetic_programming",
        "operators": ["pow"],
        "constant_library": [{"value": 1.0, "unit": {}}, {"value": 2.0, "unit": {}}],
    }
    spec.update(overrides)
    return spec


class SymbolicDiscoveryTests(unittest.TestCase):
    def test_exact_square_equation_is_recovered_from_data(self):
        result = run_search(make_spec(algorithm="random", budget=240, max_depth=1))
        exact = [
            item for item in result["archive"]
            if item["train_rmse"] < 1e-12 and item["holdout_rmse"] < 1e-12
        ]
        self.assertTrue(exact, "the bounded grammar should rediscover y=x^2 on noiseless observations")
        self.assertIn("(x ** 2)", exact[0]["expression_text"])
        self.assertIn("holdout data is not used for selection", result["selection_rule"])


    def test_transcendental_sine_equation_is_recovered_from_data(self):
        rows = [
            {"x": [round(-2.0 + index * 0.2, 8)], "y": math.sin(-2.0 + index * 0.2)}
            for index in range(21)
        ]
        result = run_search(make_spec(
            rows=rows,
            operators=["sin"],
            algorithm="random",
            budget=360,
            max_depth=1,
            max_nodes=3,
        ))
        exact = [
            item for item in result["archive"]
            if item["train_rmse"] < 1e-12 and item["holdout_rmse"] is not None
            and item["holdout_rmse"] < 1e-12
        ]
        self.assertTrue(exact, "the grammar should rediscover y=sin(x) from noiseless dimensionless data")
        self.assertIn("sin(x)", exact[0]["expression_text"])

    def test_archive_respects_maximum_tree_size(self):
        result = run_search(make_spec(budget=60, population_size=8, max_nodes=3, max_depth=5))
        for item in result["archive"]:
            self.assertLessEqual(item["complexity_nodes"], 3)
            self.assertLessEqual(item["depth"], 5)


    def test_structural_family_archive_preserves_different_tree_forms(self):
        power = {"op": "pow", "args": [{"var": 0}, {"const": 2.0, "unit": {}}]}
        product = {"op": "mul", "args": [{"var": 0}, {"var": 0}]}
        power_family = structure_family_id(power)
        product_family = structure_family_id(product)
        self.assertNotEqual(power_family, product_family)
        family_archive = {}
        update_family_archive(family_archive, {
            "structure_family_id": power_family, "train_rmse": 0.1,
            "complexity_nodes": 3, "expression_sha256": "power"
        })
        update_family_archive(family_archive, {
            "structure_family_id": product_family, "train_rmse": 0.5,
            "complexity_nodes": 3, "expression_sha256": "product"
        })
        self.assertEqual(len(family_archive), 2)

    def test_run_exposes_family_representatives(self):
        result = run_search(make_spec(budget=80, population_size=8))
        families = result["structural_families"]
        ids = [item["structure_family_id"] for item in families]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(result["structural_family_count"], len(families))
        self.assertGreaterEqual(result["unique_structural_families_seen"], result["structural_family_count"])

    def test_genetic_search_injects_and_counts_random_candidates(self):
        spec = make_spec(budget=180, population_size=16, random_injection_probability=1.0)
        first = run_search(spec)
        second = run_search(spec)
        self.assertGreater(first["random_injected_candidates"], 0)
        self.assertEqual(first["random_injected_candidates"], second["random_injected_candidates"])
        self.assertEqual(first, second)

    def test_random_injection_probability_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "random_injection_probability"):
            normalize_spec(make_spec(random_injection_probability=1.01))
        with self.assertRaisesRegex(ValueError, "random_injection_probability"):
            normalize_spec(make_spec(random_injection_probability=-0.01))

    def test_replay_is_deterministic_and_sealed(self):
        artifact = make_run_artifact(make_spec())
        self.assertEqual(verify_artifact(artifact), [])
        self.assertEqual(artifact, make_run_artifact(make_spec()))

    def test_unit_aware_power_generates_squared_length(self):
        spec = make_spec(
            rows=[{"x": [float(value)], "y": float(value * value)} for value in range(-4, 5)],
            variable_units=[{"m": 1}],
            target_units={"m": 2},
            operators=["pow", "mul"],
        )
        normalized = normalize_spec(spec)
        result = run_search(normalized)
        self.assertTrue(result["archive"])
        for item in result["archive"]:
            self.assertEqual(infer_unit(item["expression"], normalized["variable_units"]), {"m": 2})

    def test_addition_of_incompatible_units_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "identical physical units"):
            infer_unit(
                {"op": "add", "args": [{"var": 0}, {"var": 1}]},
                [{"m": 1}, {"s": 1}],
            )

    def test_transcendental_operator_rejects_dimensional_input(self):
        with self.assertRaisesRegex(ValueError, "dimensionless"):
            infer_unit({"op": "sin", "args": [{"var": 0}]}, [{"m": 1}])

    def test_unit_symbols_match_schema_identifier_contract(self):
        self.assertEqual(normalize_unit({"m_per_s": 1}), {"m_per_s": 1})
        for invalid in ("bad unit", "1m", "m/s", "m-symbol"):
            with self.subTest(symbol=invalid):
                with self.assertRaises(ValueError):
                    normalize_unit({invalid: 1})

    def test_rmse_rejects_nonfinite_residual_and_squared_error(self):
        with self.assertRaisesRegex(ValueError, "residual is not finite"):
            rmse({"const": 1e308}, [{"x": [0.0], "y": -1e308}], [0])
        with self.assertRaisesRegex(ValueError, "squared prediction error overflowed"):
            rmse({"const": 1e200}, [{"x": [0.0], "y": 0.0}], [0])

    def test_unknown_operator_is_rejected(self):
        with self.assertRaises(ValueError):
            normalize_spec(make_spec(operators=["exec"]))

    def test_invalid_data_dimensions_are_rejected(self):
        with self.assertRaises(ValueError):
            normalize_spec(make_spec(rows=[{"x": [1.0, 2.0], "y": 1.0}] * 8))

    def test_target_unit_must_be_reachable_from_grammar(self):
        spec = make_spec(
            variable_units=[{"m": 1}],
            target_units={"s": 1},
            operators=["pow"],
        )
        with self.assertRaisesRegex(ValueError, "cannot produce"):
            run_search(spec)

    def test_paired_comparison_uses_same_holdout_split_for_each_algorithm(self):
        artifact = make_compare_artifact(make_spec(budget=40, population_size=8), [3, 7])
        self.assertEqual(len(artifact["runs"]), 4)
        for seed in (3, 7):
            pair = [run for run in artifact["runs"] if run["spec"]["seed"] == seed]
            self.assertEqual(pair[0]["result"]["train_indices"], pair[1]["result"]["train_indices"])
            self.assertEqual(pair[0]["result"]["holdout_indices"], pair[1]["result"]["holdout_indices"])
        paired = artifact["summary"]["paired_genetic_programming_minus_random"]
        self.assertEqual(paired["train_rmse"]["paired_runs"], 2)
        holdout = paired["holdout_rmse"]
        self.assertEqual(holdout["paired_runs"] + len(holdout["missing_or_undefined_seeds"]), 2)
        diversity = artifact["summary"]["paired_search_diversity"]
        self.assertEqual(diversity["unique_structural_families_seen"]["paired_runs"], 2)
        self.assertEqual(diversity["preserved_structural_families"]["paired_runs"], 2)
        self.assertIn("median_unique_structural_families_seen", artifact["summary"]["by_algorithm"]["genetic_programming"])
        self.assertEqual(verify_artifact(artifact), [])


    def test_pow_exponent_is_not_a_mutable_or_crossover_subtree(self):
        expression = {"op": "pow", "args": [{"var": 0}, {"const": 2.0, "unit": {}}]}
        paths = [path for path, _ in node_paths(expression, [{}])]
        self.assertEqual(paths, [(), (0,)])

    def test_comparison_reports_undefined_holdout_without_crashing(self):
        records = [
            {"spec": {"seed": 5, "algorithm": "random"},
             "result": {"archive": [{"train_rmse": 0.2, "holdout_rmse": None, "complexity_nodes": 3}], "unique_candidates": 1,
             "unique_structural_families_seen": 1, "structural_family_count": 1, "random_injected_candidates": 0}},
            {"spec": {"seed": 5, "algorithm": "genetic_programming"},
             "result": {"archive": [{"train_rmse": 0.1, "holdout_rmse": 0.12, "complexity_nodes": 3}], "unique_candidates": 1,
             "unique_structural_families_seen": 1, "structural_family_count": 1, "random_injected_candidates": 0}},
        ]
        summary = compare_summary(records)
        paired = summary["paired_genetic_programming_minus_random"]["holdout_rmse"]
        self.assertEqual(paired["paired_runs"], 0)
        self.assertEqual(paired["missing_or_undefined_seeds"], [5])
        self.assertIsNone(paired["median_delta"])

    def test_comparison_rejects_duplicate_seeds(self):
        with self.assertRaises(ValueError):
            make_compare_artifact(make_spec(budget=40, population_size=8), [2, 2])

    def test_artifact_tampering_is_detected(self):
        artifact = make_run_artifact(make_spec())
        artifact["result"]["archive"][0]["train_rmse"] = 999.0
        self.assertTrue(verify_artifact(artifact))


if __name__ == "__main__":
    unittest.main()
