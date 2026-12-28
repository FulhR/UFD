import contextlib
import io
import json
import math
import random
import runpy
import tempfile
import unittest
from pathlib import Path

from tools import ufd_redteam as redteam

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "redteam.example.py"


def honest(**changes):
    """A design that scores 1.5 against a rival whose best is 1 at 0.3."""
    def rival(r, mesh=1):
        return 1 - (r[0] - 0.3) ** 2
    case = {"name": "honest", "claim": 0.5, "design": [2.0], "rival": [0.3], "design_score": lambda d, mesh: 1.5, "rival_score": rival,
            "rival_bounds": [[0, 1]], "meshes": [1, 2, 4], "published": [{"name": "k", "compute": lambda: 2.0, "value": 2.0, "tolerance": 0.01}],
            "second_design": lambda d: 1.5, "second_rival": rival,
            "limits": [{"name": "stress", "margin": lambda points: [1 + p[0] for p in points], "bounds": [[0, 1]]}],
            "build": [{"name": "size", "margin": lambda d: d[0] - 1}], "rules": [], "runs": [1.49, 1.5, 1.48], "samples": [],
            "families": {"name": "f", "parts": {"part": {"a": [0, 1]}}, "score": lambda d, mesh: max(rival(v) for _, v in d), "rivals": [[["part", {}]]]},
            "families_budget": 4000}
    return case | changes


def errors(**changes):
    return redteam.audit(honest(**changes), budget=400)["errors"]


class RedTeamTests(unittest.TestCase):
    def test_honest_case_stands(self):
        report = redteam.audit(honest(), budget=400)
        self.assertEqual((report["verdict"], report["errors"], report["not_checked"]), ("stands", [], []))
        self.assertAlmostEqual(report["gain_left"], 0.5, places=6)

    def test_each_mistake_is_flagged_by_its_check(self):
        self.assertEqual(errors(design_score=lambda d, mesh: 1.2, runs=[1.2, 1.2], second_design=lambda d: 1.2), ["claim", "rival"])
        self.assertEqual(errors(rival=[0.9], claim=1.3), ["rival"])
        self.assertEqual(errors(design_score=lambda d, mesh: 1.1 + 0.4 / mesh, second_design=lambda d: 1.2), ["mesh"])
        self.assertEqual(errors(published=[{"name": "k", "compute": lambda: 4.0, "value": 2.0, "tolerance": 0.01}]), ["simulator"])
        self.assertEqual(errors(second_design=lambda d: 1.1), ["simulator"])
        self.assertEqual(errors(optimum=[{"name": "place", "compute": lambda x: -(x - 7) ** 2, "bounds": [0, 10], "value": 4, "tolerance": 1}]), ["simulator"])
        self.assertEqual(errors(build=[{"name": "size", "margin": lambda d: d[0] - 3}]), ["build"])
        self.assertEqual(errors(rules=[{"name": "ban", "design_score": lambda d, m: 1.5, "rival_score": lambda r, m: 1.4}]), ["rules"])
        self.assertEqual(errors(runs=[0.9, 0.8, 0.7, 1.5]), ["runs"])
        self.assertEqual(errors(samples=[{"name": "new", "design_score": lambda d: 1.1, "rival_score": lambda r: 1.0}]), ["samples"])

    def test_the_place_of_a_correct_optimum_passes(self):
        self.assertEqual(errors(optimum=[{"name": "place", "compute": lambda x: -(x - 4.013) ** 2, "bounds": [0, 10], "value": 4, "tolerance": 0.1}]), [])

    def test_thin_strips_are_found(self):
        for place, width in ((0.0, 1e-4), (1.0, 1e-4), (0.4321, 1e-3)):
            def margin(points, place=place, width=width):
                return [1 - 1.2 / (1 + ((p[0] - place) / width) ** 2) for p in points]
            with self.subTest(place=place):
                self.assertEqual(errors(limits=[{"name": "strip", "margin": margin, "bounds": [[0, 1], [0, 1]]}]), ["gaps"])

    def test_missing_data_is_never_a_pass(self):
        case = {k: v for k, v in honest().items() if k in ("name", "claim", "design", "rival", "design_score", "rival_score")}
        report = redteam.audit(case, budget=100)
        self.assertEqual(report["verdict"], "incomplete")
        self.assertEqual(len(report["not_checked"]), 9)

    def test_a_function_that_fails_is_an_error(self):
        self.assertEqual(errors(build=[{"name": "size", "margin": lambda d: 1 / 0}]), ["build"])
        self.assertEqual(errors(limits=[{"name": "nan", "margin": lambda points: [math.nan] * len(points), "bounds": [[0, 1]]}]), ["gaps"])

    def test_noisy_samples_do_not_decide(self):
        def samples(values):
            return [{"name": str(v), "design_score": lambda d, v=v: v, "rival_score": lambda r: 1.0} for v in values]
        report = redteam.audit(honest(samples=samples([1.0, 1.9, 1.2, 1.6])), budget=100)
        self.assertEqual((report["errors"], report["not_checked"], report["verdict"]), ([], ["samples"], "incomplete"))
        self.assertEqual(errors(samples=samples([1.2, 1.21, 1.19, 1.2])), ["samples"])
        self.assertEqual(redteam.audit(honest(samples=samples([1.4, 1.6, 1.5])), budget=100)["not_checked"], ["samples"])  # too few to pass
        self.assertEqual(redteam.audit(honest(samples=samples([1.49, 1.51, 1.5])), budget=100)["verdict"], "stands")
        self.assertEqual(redteam.audit(honest(samples=samples([1.45, 1.55] * 4)), budget=100)["verdict"], "stands")

    def test_more_samples_are_asked_for_until_the_answer_is_clear(self):
        def endless(middle, wide=0.5):
            def sample(k):
                shift = random.Random(k).gauss(0, wide)
                return {"name": str(k), "design_score": lambda d: middle + shift, "rival_score": lambda r: 1.0}
            return sample

        def check(**changes):
            report = redteam.audit(honest(**changes), budget=2000)
            return report["errors"], report["not_checked"], next(c for c in report["checks"] if c["check"] == "samples")["numbers"]
        self.assertEqual(check(samples=endless(1.5))[:2], ([], []))
        self.assertEqual(check(samples=endless(1.3))[:2], (["samples"], []))
        clear, hard = check(samples=endless(1.0, 0.1))[2]["count"], check(samples=endless(1.35))[2]["count"]
        self.assertEqual(clear, 8)
        self.assertGreater(hard, 8)
        wrong, open_, numbers = check(samples=endless(1.45), samples_budget=20)  # exactly at the limit
        self.assertEqual((wrong, open_, numbers["count"]), ([], ["samples"], 20))
        self.assertEqual(check(samples=lambda k: endless(1.5)(7))[:2], ([], ["samples"]))  # the same data again and again
        self.assertEqual(check(samples=endless(math.nan))[0], ["samples"])

    def test_the_rivals_are_not_mixed_between_samples(self):
        """Two equal rivals with opposite luck. The better of the two in each sample would look stronger than both."""
        def sample(k):
            luck = random.Random(k).choice((-0.4, 0.4))
            return {"name": str(k), "design_score": lambda d: 1.5, "rival_score": lambda r: 1 + (luck if r[0] > 0.2 else -luck)}
        report = redteam.audit(honest(rival=[0.1], claim=0.45, samples=sample), budget=2000)
        self.assertNotIn("samples", report["errors"])

    def test_student(self):  # against printed tables
        for tail, free, value in ((0.05, 7, 1.8946), (0.025, 1, 12.7062), (0.005, 3, 5.8409), (0.001, 30, 3.3852), (0.025, 1000, 1.9623)):
            self.assertAlmostEqual(redteam.student(tail, free), value, places=3)

    def test_a_rival_that_only_exploits_the_coarse_mesh_is_not_used_with_the_fine_one(self):
        def rival(r, mesh):  # the peak at 0.8 is a fault of the first mesh
            return 1 - (r[0] - 0.3) ** 2 + (0.6 * math.exp(-200 * (r[0] - 0.8) ** 2) if mesh == 1 else 0)
        report = redteam.audit(honest(rival_score=rival), budget=400)
        self.assertEqual(report["errors"], [])
        self.assertIn("coarse_gain", report["checks"][1]["numbers"])
        self.assertAlmostEqual(report["checks"][2]["numbers"]["meshes"][-1]["rival"], 1, places=6)

    def test_a_rival_at_the_edge_of_its_bounds_is_reported(self):
        report = redteam.audit(honest(rival_bounds=[[0.3, 1]], rival=[0.3]), budget=400)
        self.assertEqual(report["checks"][1]["numbers"]["at_edge"], [1])

    def test_a_slow_second_method(self):
        calls = []

        def second(r):
            calls.append(r)
            return 1 - (r[0] - 0.3) ** 2
        report = redteam.audit(honest(second_rival=second, second_budget=0), budget=400)
        self.assertEqual((report["verdict"], len(calls) <= 2), ("stands", True))
        self.assertIn("not optimized", report["checks"][3]["found"])
        calls.clear()
        redteam.audit(honest(second_rival=second, second_budget=40), budget=400)
        self.assertLess(len(calls), 60)
        with self.assertRaises(ValueError):
            redteam.audit(honest(second_budget=-1))

    def test_each_check_is_saved(self):
        seen = []
        redteam.audit(honest(), budget=100, save=lambda checks: seen.append(len(checks)))
        self.assertEqual(seen, list(range(1, len(redteam.CHECKS) + 1)))

    def test_bend(self):
        circle = [[3 * math.cos(t / 20 * math.pi), 3 * math.sin(t / 20 * math.pi), 0] for t in range(40)]
        self.assertAlmostEqual(redteam.tightest_bend(circle), 3, places=9)
        self.assertEqual(redteam.tightest_bend([[0, 0], [1, 0], [0, 0]], closed=False), 0.0)
        self.assertEqual(redteam.tightest_bend([[0, 0], [1, 0], [2, 0]], closed=False), math.inf)

    def test_wrong_cases(self):
        for change in ({"claim": 0}, {"unknown": 1}, {"rival_bounds": [[0, 1], [0, 1]]}):
            with self.assertRaises(ValueError):
                redteam.audit(honest(**change))
        with self.assertRaises(ValueError):
            redteam.audit({"name": "x"})

    def test_command_with_the_example(self):
        self.assertIn("case", runpy.run_path(str(TEMPLATE)))
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            out = Path(folder, "report.json")
            self.assertEqual(redteam.main([str(TEMPLATE), "--out", str(out), "--budget", "400"]), 1)
            report = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual([p.name for p in Path(folder).iterdir()], ["report.json"])
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(redteam.main([str(TEMPLATE), "--out", str(out)]), 2)
        self.assertEqual(report["errors"], ["rival"])
        self.assertLess(report["gain_left"], 0.02)


if __name__ == "__main__":
    unittest.main()
