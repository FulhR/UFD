import copy
import json
import math
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from tools import ufd_evolve as E, ufd_loading as L

ROOT = Path(__file__).resolve().parent.parent


def table(function, ranges, rows=48, seed=3):
    rng = random.Random(seed)
    points = [[rng.uniform(*r) for r in ranges] for _ in range(rows)]
    return [[*x, function(*x)] for x in points]


def law(function, ranges, names, budget=400, **extra):
    return {"variables": names, "rows": table(function, ranges), "budget": budget, **extra}


class CoreTests(unittest.TestCase):
    class Bits:
        """Count ones; genealogy and duplicates are easy to audit."""
        def founder(self, rng): return tuple(rng.randint(0, 1) for _ in range(12))
        def score(self, genome): return -sum(genome)
        def mutate(self, rng, genome):
            i = rng.randrange(12)
            return genome[:i] + (1 - genome[i],) + genome[i + 1:], f"flip {i}"
        def crossover(self, rng, a, b):
            i = rng.randrange(12)
            return a[:i] + b[i:], f"join at {i}"
        def ablate(self, genome): return []
        describe = encode = staticmethod(str)

    def test_genealogy_is_complete_and_repeatable(self):
        run = E.evolve(self.Bits(), 400, seed=5, population=10)
        self.assertEqual(run["records"], E.evolve(self.Bits(), 400, seed=5, population=10)["records"])
        self.assertEqual(run["records"][run["best"]]["score"], -12)
        genomes = [r["genome"] for r in run["records"]]
        self.assertEqual(len(genomes), len(set(genomes)))
        self.assertTrue(all(p < i for i, r in enumerate(run["records"]) for p in r["parents"]))
        chain = E.lineage(run)
        self.assertEqual(chain[-1], run["best"])
        self.assertFalse(run["records"][chain[0]]["parents"])
        steps = E.explain(self.Bits(), run)["genealogy"]
        self.assertEqual(steps[0]["score"] - sum(s["gain"] for s in steps[1:]), steps[-1]["score"])

    def test_target_stops_the_search(self):
        self.assertLess(E.evolve(self.Bits(), 4000, target=-9)["evaluations"], 4000)

    def test_nothing_computable_is_an_error(self):
        problem = self.Bits()
        problem.score = lambda genome: math.inf
        with self.assertRaises(ValueError):
            E.evolve(problem, 20)


class LawTests(unittest.TestCase):
    def recover(self, function, ranges, names, text, **extra):
        artifact = E.run_law(law(function, ranges, names, **extra))
        self.assertLess(artifact["holdout_nmse"], 1e-15)
        self.assertEqual(artifact["law"], text)
        self.assertTrue(artifact["explanation"]["every_part_needed"])
        return artifact

    def test_change_of_variable_makes_laws_simple(self):
        self.recover(math.hypot, [(1, 5)] * 2, ["a", "b"], "y^2 = 1*b^2 + 1*a^2")
        self.recover(lambda p, q: p * q / (p + q), [(1, 5)] * 2, ["p", "q"], "1/y = 1*p^(-1) + 1*q^(-1)")

    def test_inner_constant_is_tuned(self):
        artifact = E.run_law(law(lambda a, t: a * math.sin(1.7 * t), [(1, 5), (0, 4)], ["a", "t"]))
        self.assertLess(artifact["holdout_nmse"], 1e-12)
        self.assertAlmostEqual(artifact["genome"]["terms"][0]["scale"], 1.7, places=6)

    def test_planets_give_kepler(self):
        artifact = E.run_law(json.loads((ROOT / "templates/evolve-law.example.json").read_text()))
        self.assertEqual(artifact["genome"]["terms"], [{"function": None, "scale": 1.0, "powers": ["3/2"], "outside": ["0"],
                                                        "below": False}])

    def test_noise_does_not_buy_terms(self):
        rng = random.Random(1)
        rows = [[x, 3 * x * x * (1 + 0.02 * rng.gauss(0, 1))] for x in (rng.uniform(1, 4) for _ in range(80))]
        artifact = E.run_law({"variables": ["x"], "rows": rows, "budget": 600})
        self.assertLessEqual(len(artifact["genome"]["terms"]), 2)
        self.assertLess(artifact["holdout_nmse"], 0.01)

    def test_best_pair_matches_brute_force(self):
        rows = table(lambda a, b: a + 1 / b + 0.1 * a * b, [(1, 3)] * 2, 24)
        problem = E.LawProblem(rows, ["a", "b"], nested=False)
        simple = problem._directions("identity")
        rest = problem._remaining("identity", [])
        (i, j), *_ = problem._best_pairs([sum(x * y for x, y in zip(c, rest)) for _, c in simple])[0]
        def error(a, b):
            genome = ("identity", (simple[a][0], simple[b][0]))
            coefficients = problem.fit(genome)
            return math.inf if coefficients is None else problem.nmse(genome, coefficients)
        self.assertAlmostEqual(error(i, j), min(error(a, b) for a in range(len(simple)) for b in range(a)), places=9)

    def test_nested_formulas(self):
        self.recover(lambda u, v: (u + v) / (1 + u * v), [(0.1, 0.9)] * 2, ["u", "v"],
                     "y = (1*(u+v)) / (1 + 1*u*v)", budget=1600)
        self.recover(lambda n, t: math.asin(n * math.sin(t)), [(0.1, 0.9), (0.1, 1.5)], ["n", "t"], "sin(y) = 1*n*sin(t)", budget=1600)
        self.recover(lambda a, b, c: math.hypot(a - b, c), [(1, 5)] * 3, ["a", "b", "c"], "y^2 = 1*(a-b)^2 + 1*c^2",
                     budget=1600)

    def test_a_simple_law_is_not_lost_to_a_quotient(self):
        spec = law(lambda r, f, t: r * f * math.sin(t), [(1, 5)] * 3, ["r", "f", "t"], budget=4000)
        artifact = E.run_law(spec)
        self.assertLess(artifact["holdout_nmse"], 1e-15)
        self.assertFalse(artifact["nested"])
        self.assertEqual(E.verify_law(artifact, replay=False), [])

    def test_grown_sets_report_the_true_error(self):
        """The closed form that ranks sets must agree with an explicit least-squares fit."""
        rows = table(lambda a, b: (a + b) / (1 + a * b) + 0.01 * math.sin(9 * a), [(1, 3)] * 2, 40)
        problem = E.LawProblem(rows, ["a", "b"])
        directions = problem._directions("identity")
        rest = problem._remaining("identity", [])
        sets, compared = problem._grow_sets("identity", [sum(x * y for x, y in zip(c, rest)) for _, c in directions])
        def left(chosen):
            rest = problem._remaining("identity", [directions[i][0] for i in chosen])
            return math.inf if rest is None else sum(v * v for v in rest)
        for size in (3, 4):
            errors = [left(c) for c in sets if len(c) == size]
            self.assertTrue(errors)
            for earlier, later in zip(errors, errors[1:]):
                self.assertLessEqual(earlier, later * (1 + 1e-3) + 1e-12)
        self.assertGreater(compared, 10_000)

    def test_verify_detects_changes(self):
        artifact = E.run_law(law(lambda a: 2 * a * a, [(1, 3)], ["a"], 60))
        self.assertEqual(E.verify_law(artifact), [])
        changed = copy.deepcopy(artifact)
        changed["explanation"]["genealogy"][-1]["score"] -= 5
        changed["sha256"] = E._digest({k: v for k, v in changed.items() if k not in ("sha256", "microseconds_per_candidate")})
        self.assertTrue(E.verify_law(changed, replay=False))
        changed = copy.deepcopy(artifact)
        changed["law"] = "y = magic"
        self.assertTrue(E.verify_law(changed, replay=False))
        self.assertTrue(E.verify_law({"sha256": "x"}))

    def test_encoding(self):
        genome = E.LawProblem._make("log", [("exp", -1.0, (Fraction(3, 2),), (Fraction(0),), False)])
        self.assertEqual(E.LawProblem.decode(json.loads(json.dumps(E.LawProblem.encode(genome)))), genome)

    def test_bad_input(self):
        good = law(lambda a: a, [(1, 3)], ["a"], 10)
        for change in ({"rows": good["rows"][:4]}, {"rows": [[1.0, 2.0]] * 20}, {"budget": 0}, {"budget": True},
                       {"variables": ["a", "a"]}, {"extra": 1}, {"rows": [[1.0, math.nan]] * 20}):
            with self.assertRaises(ValueError):
                E.run_law({**good, **change})


class LoadingTests(unittest.TestCase):
    BOXES = [(60, 40, 40, 20, (1, 1, 1), 10.0), (50, 30, 20, 30, (0, 0, 1), 4.0), (80, 60, 50, 6, (0, 1, 1), 20.0)]

    def load(self, **extra):
        return L.Load((240, 160, 150), self.BOXES, **extra)

    def test_plans_are_valid(self):
        for support in (True, False):
            for rule in (L.HAND_RULE, *L.BRED_RULES):
                load = self.load(support=support)
                for exceptions in ({}, {0: 3, 2: 5}):
                    plan = load.place(L.compile_rule(rule), exceptions)
                    self.assertEqual(L.check_plan(load, plan["steps"]), [])
                    self.assertGreater(plan["fill"], 0.5)

    def test_random_loads_are_valid(self):
        rng = random.Random(8)
        for case in range(25):
            boxes = [(rng.randint(10, 60), rng.randint(10, 60), rng.randint(10, 60), rng.randint(1, 9),
                      (rng.random() < 0.5, rng.random() < 0.5, True), rng.uniform(0, 9)) for _ in range(5)]
            load = L.Load((rng.randint(60, 150), rng.randint(60, 150), rng.randint(60, 150)), boxes, case % 2 == 0, 90.0)
            self.assertEqual(L.check_plan(load, load.place(L.compile_rule(L.BRED_RULES[case % 3]), {1: 2})["steps"]), [])

    def test_checker_rejects_bad_plans(self):
        load = self.load(payload=100.0)
        step = lambda t, at, box, count=(1, 1, 1): {"type": t, "at": at, "box": box, "count": count}
        for plan, words in (([step(0, (0, 0, 0), (60, 40, 40)), step(0, (30, 0, 0), (60, 40, 40))], "overlap"),
                            ([step(0, (200, 0, 0), (60, 40, 40))], "outside"),
                            ([step(0, (0, 0, 10), (60, 40, 40))], "supported"),
                            ([step(1, (0, 0, 0), (30, 20, 50))], "orientation"),
                            ([step(2, (0, 0, 0), (80, 60, 50), (3, 2, 2))], "more boxes"),
                            ([step(2, (0, 0, 0), (80, 60, 50), (3, 2, 1))], "payload")):
            self.assertTrue(any(words in issue for issue in L.check_plan(load, plan)), words)

    def test_perfect_load_is_proved(self):
        spec = {"vehicle": [100, 60, 50], "boxes": [{"size": [50, 30, 25], "quantity": 9}], "budget": 20}
        artifact = L.run_loading(spec)
        self.assertEqual(artifact["fill"], 1.0)
        self.assertTrue(artifact["proved_optimal"])
        self.assertEqual(L.verify_loading(artifact), [])
        moved = copy.deepcopy(artifact)
        moved["plan"][0]["at"][0] += 1
        self.assertTrue(L.verify_loading(moved, replay=False))

    def test_search_improves_and_explains(self):
        load = self.load()
        problem = L.PlanProblem(load, L.BRED_RULES, sweep=100)
        run = E.evolve(problem, 160, 0, 16)
        best = run["records"][run["best"]]
        self.assertLessEqual(best["score"], min(r["score"] for r in run["records"][:3]))
        explanation = E.explain(problem, run)
        self.assertEqual(len(explanation["anatomy"]), len(best["genome"][1]))
        for parent, child in zip(explanation["genealogy"], explanation["genealogy"][1:]):
            self.assertIn(parent["id"], child["parents"])

    def test_rules_evolve_and_are_safe(self):
        problem = L.RuleProblem([self.load()])
        run = E.evolve(problem, 40, 1, 8)
        self.assertLessEqual(run["records"][run["best"]]["score"], problem.score("unit"))
        E.explain(problem, run)
        for bad in ("__import__('os')", ["pow", "fill", "size"], ["add", "fill"], math.nan, True):
            with self.assertRaises(ValueError):
                L.compile_rule(bad)

    def test_bad_input(self):
        for vehicle, boxes in (((0, 1, 1), self.BOXES), ((10, 10, 10), []), ((10, 10, 10), [(1, 1, 1, 1, (0, 0, 0))]),
                               ((10, 10.5, 10), self.BOXES)):
            with self.assertRaises(ValueError):
                L.Load(vehicle, boxes)


class CommandTests(unittest.TestCase):
    def test_commands(self):
        with tempfile.TemporaryDirectory() as folder:
            for tool, template in (("ufd_evolve", "evolve-law"), ("ufd_loading", "vehicle-loading")):
                out = str(Path(folder) / f"{tool}.json")
                call = lambda *a: subprocess.run([sys.executable, str(ROOT / "tools" / f"{tool}.py"), *a],
                                                 capture_output=True, text=True)
                self.assertEqual(call("run", str(ROOT / "templates" / f"{template}.example.json"), "--out", out).returncode, 0)
                self.assertEqual(call("verify", out).returncode, 0)
                self.assertIn("reached", call("explain", out).stdout)
                self.assertEqual(call("verify", str(ROOT / "README.md")).returncode, 2)


if __name__ == "__main__":
    unittest.main()
