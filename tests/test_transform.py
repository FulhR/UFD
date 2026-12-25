import copy
import itertools
import json
import math
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools import ufd_search, ufd_transform as T

ROOT = Path(__file__).resolve().parent.parent


def v(i): return {"var": i}
def c(x): return {"const": x}
def op(name, *args): return {"op": name, "args": list(args)}
def sq(x): return op("pow", x, c(2))


def spec(expression, bounds, **extra):
    return dict(expression=expression, dimension=len(bounds), bounds=bounds, budget=128, **extra)


VALLEY = op("add", op("mul", c(100), sq(op("sub", v(1), op("mul", v(0), v(0))))), sq(op("sub", c(1), v(0))))


class StructureTests(unittest.TestCase):
    def test_blocks_reproduce_the_objective_up_to_a_constant(self):
        e = op("sub", op("mul", c(-2), op("add", sq(v(0)), op("sin", v(2)), c(4))),
               op("neg", op("mul", v(1), v(2))))
        blocks = T.separable_blocks(e)
        self.assertEqual([b[0] for b in blocks], [[0], [1, 2]])
        rng = random.Random(1)
        gaps = []
        for _ in range(20):
            x = [rng.uniform(-3, 3) for _ in range(3)]
            gaps.append(ufd_search.evaluate_expression(e, x)
                        - sum(ufd_search.evaluate_expression(b, x) for _, b in blocks))
        for gap in gaps:
            self.assertAlmostEqual(gap, -8, places=9)

    def test_coupling_inside_a_nonlinear_term_is_not_split(self):
        self.assertEqual(len(T.separable_blocks(sq(op("add", v(0), v(1))))), 1)
        self.assertEqual(len(T.separable_blocks(op("max", v(0), v(1)))), 1)

    def test_quadratic_detection_is_conservative(self):
        self.assertEqual(T.quadratic_groups(VALLEY, [0, 1]), [[1]])
        self.assertEqual(T.quadratic_groups(sq(op("add", v(0), v(1))), [0, 1]), [[0, 1]])
        for bad in (op("abs", v(0)), op("pow", v(0), c(3)), op("div", c(1), v(0)),
                    op("mul", v(0), v(0), v(0)), op("pow", c(2), v(0)), op("max", v(0), c(1))):
            self.assertEqual(T.quadratic_groups(bad, [0]), [], bad)
        big = sq(op("sum", *[v(i) for i in range(6)]))
        self.assertEqual(len(T.quadratic_groups(big, list(range(6)))[0]), T.MAX_GROUP)

    def test_box_quadratic_beats_a_dense_grid(self):
        rng = random.Random(4)
        ticks = [i/10 - 1 for i in range(21)]
        for trial in range(60):
            k = rng.randint(1, 3)
            q = [[0.0]*k for _ in range(k)]
            for i in range(k):
                for j in range(i+1):
                    q[i][j] = q[j][i] = rng.choice([0.0, rng.uniform(-3, 3)])
            s = [rng.uniform(-3, 3) for _ in range(k)]

            def f(t):
                return sum(s[i]*t[i] for i in range(k)) + sum(
                    q[i][j]*t[i]*t[j] for i in range(k) for j in range(i+1))
            t = T.box_quadratic(q, s)
            self.assertTrue(all(-1 <= x <= 1 for x in t))
            self.assertLessEqual(f(t), min(map(f, itertools.product(ticks, repeat=k))) + 1e-12)


class RunTests(unittest.TestCase):
    def test_every_form_stays_in_the_box_and_reports_the_original_objective(self):
        e = op("add", VALLEY, op("abs", op("log", v(2))))
        s = T.normalize_spec(spec(e, [[-2, 2], [0.5, 3], [0.1, 10]]))
        arms = T.propose(s)
        self.assertEqual(arms[0]["name"], "identity")
        self.assertIn("split+project+log", [a["name"] for a in arms])
        for arm in arms:
            run = T.ArmRun(s, arm, 3)
            value = run.advance_to(128)
            self.assertEqual(value, ufd_search.objective_value("custom", run.vector, e))
            self.assertTrue(all(lo <= x <= hi for x, (lo, hi) in zip(run.vector, s["bounds"])))
            self.assertLessEqual(run.evaluations, 128)

    def test_pausing_does_not_change_the_trajectory(self):
        s = T.normalize_spec(spec(VALLEY, [[-2, 2], [-1, 4]]))
        for arm in T.propose(s):
            a, b = T.ArmRun(s, arm, 5), T.ArmRun(s, arm, 5)
            a.advance_to(17), a.advance_to(60)
            self.assertLessEqual(a.advance_to(128), b.advance_to(128))
            self.assertEqual(a.parts[0]["best"], b.parts[0]["best"])

    def test_a_fully_quadratic_objective_needs_no_search(self):
        e = op("add", sq(op("sub", v(0), v(1))), sq(op("sub", v(1), c(2))))
        for direction, best in (("minimize", 0.0), ("maximize", 50.0)):
            s = T.normalize_spec(spec(e, [[-1, 5], [-3, 4]], direction=direction))
            arm = next(a for a in T.propose(s) if a["name"] == "project")
            run = T.ArmRun(s, arm, 0)
            self.assertAlmostEqual(abs(run.advance_to(128)), 89.0 if direction == "maximize" else best)
            self.assertLess(run.evaluations, 10)

    def test_unused_and_undefined_inputs(self):
        s = T.normalize_spec(spec(op("log", v(0)), [[-2, -1], [0, 1]]))
        run = T.ArmRun(s, T.propose(s)[0], 0)
        self.assertEqual(run.advance_to(128), math.inf)
        artifact = T.discover(spec(op("log", v(0)), [[-2, -1], [0, 1]]))
        self.assertIsNone(artifact["result"]["best_value"])
        self.assertEqual(artifact["result"]["recommended"], "identity")
        self.assertEqual(T.verify(artifact), [])
        constant = T.discover(spec(c(3), [[0, 1]]))
        self.assertEqual(constant["result"]["best_value"], 3.0)


class DecisionTests(unittest.TestCase):
    def test_sign_test_and_tolerance(self):
        self.assertEqual(T.sign_test([1]*5, [2]*5, 0)["p_one_sided"], 1/32)
        self.assertFalse(T.sign_test([1]*4, [2]*4, 0)["better"])
        self.assertFalse(T.sign_test([1]*9, [1]*9, 0)["better"])
        self.assertEqual(T.compare(1.0, 1.0 + 1e-12, 1e-9), 0)
        self.assertEqual(T.compare(1.0, math.inf, 1e-9), -1)
        self.assertEqual(T.compare(math.inf, math.inf, 1e-9), 0)

    def test_control_without_structure_keeps_the_original(self):
        e = op("abs", op("sin", op("add", v(0), v(1))))
        artifact = T.discover(spec(e, [[-1, 1]]*2))
        self.assertEqual([f["name"] for f in artifact["forms"]], ["identity"])
        self.assertEqual(artifact["result"]["status"], "keep_original")
        self.assertEqual(artifact["result"]["selection_evaluations"], 0)

    def test_example_abandons_forms_and_confirms_on_fresh_seeds(self):
        raw = json.loads((ROOT/"templates/transform-discovery.example.json").read_text(encoding="utf-8"))
        artifact = T.discover(raw)
        self.assertEqual(artifact["result"]["status"], "advantage_confirmed")
        self.assertEqual(artifact["result"]["recommended"], "split+project")
        self.assertTrue(artifact["race"]["abandoned"])
        self.assertNotIn("identity", [a["name"] for a in artifact["race"]["abandoned"]])
        s = artifact["spec"]
        self.assertFalse(set(s["race_seeds"]) & set(s["confirm_seeds"]))
        self.assertEqual(artifact, T.discover(raw))

    def test_tampering_is_rejected_even_with_a_new_hash(self):
        artifact = T.discover(spec(VALLEY, [[-2, 2], [-1, 4]]))
        self.assertEqual(T.verify(artifact), [])
        forged = copy.deepcopy(artifact)
        forged["result"]["recommended"] = "log"
        self.assertIn("artifact hash mismatch", T.verify(forged))
        forged["artifact_sha256"] = T.digest({k: x for k, x in forged.items() if k != "artifact_sha256"})
        self.assertEqual(T.verify(forged), ["deterministic replay differs"])
        self.assertTrue(T.verify({"schema": T.SCHEMA}))
        self.assertTrue(T.verify([]))

    def test_invalid_specs(self):
        good = spec(VALLEY, [[-2, 2], [-1, 4]])
        for change in ({"bounds": [[0, 1]]}, {"bounds": [[1, 0], [0, 1]]}, {"budget": 10}, {"budget": True},
                       {"race_runs": 1}, {"tolerance": float("nan")}, {"direction": "up"}, {"typo": 1},
                       {"mutation": 0}, {"expression": {"op": "eval", "args": []}}, {"seed": -1},
                       {"budget": 100_000}):
            with self.assertRaises(ValueError, msg=change):
                T.discover(dict(good, **change))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            tool, out = str(ROOT/"tools/ufd_transform.py"), str(Path(folder)/"run.json")
            run = [sys.executable, tool, "run", str(ROOT/"templates/transform-discovery.example.json"), "--out", out]
            self.assertEqual(subprocess.run(run, capture_output=True).returncode, 0)
            self.assertEqual(subprocess.run(run, capture_output=True).returncode, 2)  # never overwrites
            done = subprocess.run([sys.executable, tool, "verify", out], capture_output=True, text=True)
            self.assertEqual((done.returncode, done.stdout.strip()), (0, "VERIFIED"))


if __name__ == "__main__":
    unittest.main()
