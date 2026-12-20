import unittest
from unittest.mock import patch

from tools import ufd_orchestrator as orch
from tools import ufd_search as search


class ContinuityTests(unittest.TestCase):
    def spec(self, **changes):
        return dict({"objective": "sphere", "bounds": [-3, 3], "dimension": 3,
                     "seed": 43, "population_size": 7, "pilot_budget": 11,
                     "allocation_chunk": 9, "total_budget": 83}, **changes)

    def test_split_equals_uninterrupted_even_mid_generation(self):
        for algorithm in search.ALGORITHMS:
            for direction in ("minimize", "maximize"):
                with self.subTest(algorithm=algorithm, direction=direction):
                    spec = self.spec(algorithm=algorithm, direction=direction, budget=83)
                    state = search.SearchState(spec)
                    for count in (7, 1, 10, 2, 44, 19):
                        result = state.advance(count)
                        self.assertEqual(result, search.optimize(dict(spec, budget=state.evaluations)))
                        result["best_vector"][0] = 999  # a snapshot cannot modify the state
                    self.assertEqual(state.evaluations, 83)
                    for invalid in (True, 0, -1, 1, 1.5):
                        with self.assertRaises(ValueError):
                            state.advance(invalid)

    def test_cost_and_each_trial_prefix(self):
        spec = self.spec(seed=2**63 - 1)
        with patch.object(search, "objective_value", wraps=search.objective_value) as fn:
            report = orch.run_portfolio(spec)
            self.assertEqual(fn.call_count, 83)
        self.assertEqual(report["evaluations_unused"], 0)
        self.assertEqual(sum(t["budget"] for t in report["trials"]), 83)
        spent = dict.fromkeys(search.ALGORITHMS, 0)
        for trial in report["trials"]:
            spent[trial["algorithm"]] += trial["budget"]
            self.assertEqual(trial["result"]["evaluations"], spent[trial["algorithm"]])
            self.assertEqual(search.optimize(trial["spec"]), trial["result"])
        self.assertEqual(orch.verify_portfolio(report), [])

    def test_single_arm_consumes_small_tail(self):
        spec = self.spec(algorithms=["differential_evolution"], allocation_chunk=1)
        report = orch.run_portfolio(spec)
        self.assertEqual(report["best_result"], search.optimize(dict(spec, budget=83)))
        self.assertEqual(report["evaluations_used"], 83)

    def test_restart_mode_uses_new_streams_and_preserves_legacy_remainder(self):
        report = orch.run_portfolio(self.spec(mode="restart", total_budget=78))
        self.assertEqual(report["evaluations_unused"], 2)
        trials = report["trials"]
        self.assertEqual(len(set(t["spec"]["seed"] for t in trials)), len(trials))
        for trial in trials:
            self.assertEqual(trial["result"], search.optimize(trial["spec"]))
            self.assertEqual(trial["budget"], trial["result"]["evaluations"])
        self.assertEqual(orch.verify_portfolio(report), [])

    def test_invalid_objective_counts_survive_chunk_boundary(self):
        spec = self.spec(objective="custom", expression={"op": "sqrt", "args": [{"var": 0}]},
                         budget=83)
        state = search.SearchState(spec)
        state.advance(11)
        result = state.advance(72)
        self.assertGreater(result["invalid_evaluations"], 0)
        self.assertEqual(result, search.optimize(spec))

    def test_mode_and_replay_validation(self):
        for config in (self.spec(mode="other"), self.spec(mode="restart", allocation_chunk=1),
                       self.spec(pilot_budget=6)):
            with self.assertRaises(ValueError):
                orch.run_portfolio(config)
        report = orch.run_portfolio(self.spec())
        report["trials"][-1]["budget"] += 1
        report["artifact_sha256"] = orch.sha256({k: v for k, v in report.items()
                                                  if k != "artifact_sha256"})
        self.assertIn("deterministic replay differs", orch.verify_portfolio(report))
        self.assertIn("original engine", orch.verify_portfolio({"schema": "ufd.autonomous-integration.v1"})[0])
