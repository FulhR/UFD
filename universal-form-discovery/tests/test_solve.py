import contextlib
import copy
import io
import json
import random
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

from tools import ufd_memory as memory, ufd_solve as engine

ROOT = Path(__file__).resolve().parents[1]


def spec(variables, constraints=(), **changes):
    return {"question": "Does a solution exist?", "domain": "test", "variables": variables,
            "constraints": list(constraints), "budget": 1024, **changes}


SQUARE = {"x": [-2, 2], "y": [-2, 2]}
DISK = "x**2 + y**2 <= 1"


def reseal(artifact):
    body = {k: v for k, v in artifact.items() if k != "artifact_sha256"}
    return dict(body, artifact_sha256=engine.sha256(body))


class SolveTests(unittest.TestCase):
    def solve(self, *args, **changes):
        artifact = engine.solve(spec(*args, **changes))
        engine.verify(artifact)
        return artifact

    def test_decisions_close_to_the_boundary(self):
        # On the unit disk the largest value of x+y is sqrt(2) = 1.41421...
        self.assertEqual(self.solve(SQUARE, [DISK, "x + y >= 1.4"])["status"], "feasible")
        found = self.solve(SQUARE, [DISK, "x + y >= 1.42"])
        self.assertEqual((found["status"], found["outcome"]), ("infeasible", "refuted"))

    def test_affine_contradiction_costs_no_search(self):
        found = self.solve(SQUARE, ["x*y <= 1", "x + y <= 1", "x >= 1", "y > 0.5"])
        self.assertEqual(found["status"], "infeasible")
        self.assertEqual((found["evaluations"]["search"], found["evaluations"]["proof"]), (0, 0))

    def test_irrational_solution_is_proved_by_a_sign_change(self):
        found = self.solve({"x": [0, 2]}, ["x**2 == 2"])
        self.assertEqual(found["status"], "feasible")
        self.assertIsNone(found["certificate"]["witness"])
        low, high = sorted(Q(p[0]) for p in found["certificate"]["segment"])
        self.assertTrue(low**2 < 2 < high**2)

    def test_segment_needs_continuity_and_the_other_constraints(self):
        pole = engine.Problem(spec({"x": [-1, 1]}, ["1/x == 0"]))
        self.assertIsNone(pole.crosses([Q(-1)], [Q(1)]))
        blocked = engine.Problem(spec({"x": [-1, 1]}, ["x == 0", "x**2 >= 0.01"]))
        self.assertIsNone(blocked.crosses([Q(-1)], [Q(1)]))
        double = engine.Problem(spec(SQUARE, ["x == 0", "y == 0"]))
        self.assertIsNone(double.crosses([Q(-1), Q(-1)], [Q(1), Q(1)]))

    def test_strict_and_undefined_boundaries(self):
        self.assertEqual(self.solve({"x": [0, 1]}, ["x**2 < 0"])["status"], "infeasible")
        self.assertEqual(self.solve({"x": [0, 0]}, ["1/x >= 1"])["status"], "infeasible")
        self.assertEqual(self.solve({"x": [3, 3]}, ["x**2 == 9"])["status"], "feasible")

    def test_optimum_is_enclosed(self):
        for changes, optimum in (
                ({"constraints": ["x + 2*y <= 2"], "maximize": "3*x + 4*y"}, 6),
                ({"minimize": "(1-x)**2 + 100*(y-x**2)**2"}, 0),
                ({"constraints": ["x*y >= 1", "x >= 0"], "minimize": "x + y"}, 2)):
            with self.subTest(changes=changes):
                found = self.solve(SQUARE, tolerance=0.1, budget=4096, **changes) \
                    if "constraints" not in changes else self.solve(
                        SQUARE, changes["constraints"], tolerance=0.1, budget=4096,
                        **{k: v for k, v in changes.items() if k != "constraints"})
                low, high = map(Q, found["objective_bounds"])
                self.assertEqual(found["status"], "optimal")
                self.assertTrue(low <= optimum <= high and high - low <= Q(1, 10))

    def test_small_budget_is_undecided_not_refuted(self):
        found = self.solve(SQUARE, [DISK, "x + y >= 1.4143"], budget=8)
        self.assertEqual((found["status"], found["outcome"]), ("undecided", "inconclusive"))

    def test_enclosures_contain_sampled_values(self):
        names = ["x", "y"]
        box = [(Q(-1), Q(3, 2)), (Q(1, 2), Q(2))]
        for text in ("x*x - x*y", "(x - 1)**3 / y", "abs(x) - abs(y - 1)", "-x**2 + 2*x", "x**0 + x/y**2"):
            node = engine.parse(text, names)
            low, high = engine.tight(node, box)
            for i in range(11):
                for j in range(11):
                    point = [lo + (hi - lo) * Q(k, 10) for k, (lo, hi) in zip((i, j), box)]
                    self.assertTrue(low <= engine.value(node, point) <= high, text)

    def test_long_fractions_are_rounded_outward(self):
        third = Q(1, 3**200)
        low, high = engine._outward(third, third)
        self.assertTrue(low < third < high)
        low, high = engine._outward(-third, -third)
        self.assertTrue(low < -third < high)

    def test_forged_certificates_are_rejected(self):
        feasible = self.solve(SQUARE, [DISK, "x + y >= 1.4"])
        refuted = self.solve(SQUARE, [DISK, "x + y >= 1.5"])
        forged = []
        bad = copy.deepcopy(feasible)
        bad["certificate"]["witness"] = ["1", "1"]
        forged.append(bad)
        for tree in ([0, -1], [-1, -1], [5, -1, -1], [-1], [True, -1, -1]):
            bad = copy.deepcopy(refuted)
            bad["certificate"]["tree"] = tree
            forged.append(bad)
        weighted = self.solve(SQUARE, [DISK, "x + y >= 1.415"])
        leaves = weighted["certificate"]["weights"]
        for change in ({k: {"1": "-1"} for k in leaves}, {k: {"5": "1"} for k in leaves}, {"999": {"0": "1"}}):
            bad = copy.deepcopy(weighted)
            bad["certificate"]["weights"] = change
            forged.append(bad)
        forged.append(dict(refuted, status="feasible", outcome="supported"))
        bad = copy.deepcopy(refuted)
        bad["spec"]["constraints"][1] = "x + y >= 1.4"
        forged.append(bad)
        for artifact in forged:
            with self.assertRaises(ValueError):
                engine.verify(reseal(artifact))
        with self.assertRaises(ValueError):
            engine.verify(dict(refuted, status="undecided"))

    def test_weights_never_exclude_a_solution_or_exceed_the_objective(self):
        rng = random.Random(3)
        used = excluded = 0
        for _ in range(150):
            names = ["x", "y", "z"][:rng.choice((2, 3))]
            terms = [f"({rng.randint(-9, 9)}/4)*{v}**{rng.randint(1, 2)}" for v in names * 2]
            problem = engine.Problem(spec(
                {v: [-2, 2] for v in names},
                [" + ".join(terms[:3]) + " <= 0.5", f"x*y - {names[-1]} == {rng.randint(-2, 2)}"],
                minimize=" + ".join(terms[2:]), tolerance=0.1))
            box = [tuple(sorted(Q(rng.randint(-16, 16), 8) for _ in "ab")) for _ in names]
            gone, low, weights = problem.weigh(box)
            if weights is None:
                continue
            used += 1
            excluded += gone
            again = problem.weighted(box, weights)
            self.assertEqual(again, (gone, low))
            # Any point has goal + weights*residuals above the bound, solution or not.
            for _ in range(20):
                point = [lo + (hi - lo) * Q(rng.randint(0, 8), 8) for lo, hi in box]
                total = sum(Q(w) * engine.value(problem.residuals[int(i)][0], point) for i, w in weights.items())
                if gone:
                    self.assertGreater(total, 0)
                else:
                    self.assertGreaterEqual(total + engine.value(problem.objective, point), low)
        self.assertGreater(min(used - excluded, excluded), 10)

    def test_artifacts_without_weights_still_verify(self):
        old = self.solve(SQUARE, [DISK, "x + y >= 1.4"])
        del old["certificate"]["weights"]
        engine.verify(reseal(old))

    def test_invalid_problems_are_rejected(self):
        for bad in (
                spec({}, ["1 <= 2"]), spec({"x": [1, 0]}, ["x <= 1"]), spec({"x": [0, 1]}),
                spec({"x": [0, 1]}, ["x <= z"]), spec({"x": [0, 1]}, ["x"]), spec({"x": [0, 1]}, ["0 <= x <= 1"]),
                spec({"x": [0, 1]}, ["x**x <= 1"]), spec({"x": [0, 1]}, ["x**99 <= 1"]),
                spec({"x": [0, 1]}, ["__import__('os') <= 1"]), spec({"x": [0, 1]}, ["x.real <= 1"]),
                spec({"x": [0, 1]}, minimize="x"), spec({"x": [0, 1]}, ["x <= 1"], tolerance=1),
                spec({"x": [0, 1]}, minimize="x", maximize="x", tolerance=1),
                spec({"x": [0, 1]}, ["x <= 1"], budget=True), spec({"x": [0, 1]}, ["x <= 1"], extra=1)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                engine.solve(bad)


class SolveMemoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = self.root / "memory"

    def test_decisions_are_reused_for_the_same_mathematics(self):
        problem = spec(SQUARE, [DISK, "x + y >= 1.5"])
        first = engine.run(problem, self.store)
        again = engine.run(dict(problem, question="Same model, new words?", budget=7), self.store)
        self.assertEqual((first["source"], again["source"]), ("computed", "memory"))
        self.assertEqual(first["artifact"], again["artifact"])
        other = engine.run(spec(SQUARE, [DISK, "x + y >= 1.6"]), self.store)
        self.assertEqual(other["source"], "computed")

    def test_unfinished_proof_is_resumed(self):
        problem = spec(SQUARE, [DISK, "x + y >= 1.4143"], budget=2)
        spent, sources = 0, []
        for _ in range(60):
            report = engine.run(problem, self.store)
            engine.verify(report["artifact"])
            sources.append(report["source"])
            if report["artifact"]["status"] != "undecided":
                break
        self.assertEqual(report["artifact"]["status"], "infeasible")
        self.assertEqual(sources[0], "computed")
        self.assertEqual(set(sources[1:]), {"resumed"})
        self.assertEqual(memory.audit(self.store)[1], [])

    def test_opposite_answers_to_one_question_are_reported(self):
        engine.run(spec(SQUARE, [DISK, "x + y >= 1.5"]), self.store)
        report = engine.run(spec(SQUARE, [DISK, "x + y >= 1"]), self.store)
        self.assertEqual([c["category"] for c in report["conflicts"]], ["different_conditions"])

    def test_altered_artifact_is_not_reused(self):
        problem = spec(SQUARE, [DISK, "x + y >= 1.5"])
        engine.run(problem, self.store)
        path = next((self.store / "artifacts").glob("*.json"))
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaises(ValueError):
            engine.run(problem, self.store)

    def test_command_line_contract(self):
        def cli(*args):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                return engine.main([str(a) for a in args]), out.getvalue(), err.getvalue()

        example = ROOT / "templates/solve.example.json"
        saved = self.root / "artifact.json"
        code, output, _ = cli("run", example, "--memory", self.store, "--out", saved)
        self.assertEqual((code, json.loads(output)["status"]), (0, "optimal"))
        self.assertEqual(cli("verify", saved)[:2], (0, "VERIFIED\n"))
        self.assertEqual(json.loads(cli("run", example, "--memory", self.store)[1])["source"], "memory")
        self.assertEqual(cli("run", example, "--out", saved)[0], 2)
        hard = self.root / "hard.json"
        hard.write_text(json.dumps(spec(SQUARE, [DISK, "x + y >= 1.4143"], budget=8)), encoding="utf-8")
        self.assertEqual(cli("run", hard)[0], 1)


if __name__ == "__main__":
    unittest.main()
