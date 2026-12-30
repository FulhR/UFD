import contextlib
import copy
import io
import json
import math
import tempfile
import unittest
from pathlib import Path

from tools import ufd_freeform as freeform
from tools import ufd_maxmin as maxmin

np = maxmin.np
TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "maxmin.example.json"


@unittest.skipIf(np is None, "NumPy is not installed")
class MaxMinTests(unittest.TestCase):
    def test_known_optimum(self):
        # Three directions at 120 degrees and |x| <= 1: the best minimum of |a.x| is 1/2.
        turns = [2 * math.pi * k / 3 for k in range(3)]
        strong = [[[math.cos(t), math.sin(t)]] for t in turns]
        found = maxmin.search(maxmin.Problem(strong, [[[[1, 0], [0, 1]]]]), solves=12)
        self.assertAlmostEqual(found["score"], 0.5, places=4)
        self.assertEqual(found["solves"], 12)

    def test_finds_the_best_signs(self):
        rng = np.random.default_rng(3)
        strong = rng.normal(size=(14, 1, 5))
        found = maxmin.search(maxmin.Problem(strong, [np.eye(5)[None]]), solves=150)
        best = 0.0  # every pattern of signs is a convex problem, and here the best point has five equal strengths
        from itertools import combinations, product
        for rows in combinations(range(14), 5):
            for signs in product((1, -1), repeat=4):
                x = np.linalg.solve(strong[list(rows), 0], np.array([1, *signs], float))
                best = max(best, np.abs(strong[:, 0] @ x).min() / np.linalg.norm(x))
        self.assertGreaterEqual(found["score"], best * (1 - 1e-4))

    def test_points_that_must_be_zero(self):
        rng = np.random.default_rng(1)
        zero = rng.normal(size=(1, 6))
        found = maxmin.search(maxmin.Problem(rng.normal(size=(8, 2, 6)), [rng.normal(size=(9, 3, 6))], zero), solves=10)
        self.assertLess(abs(float((zero @ found["coefficients"])[0])), 1e-9)
        self.assertGreater(found["score"], 0)

    def test_scaling_does_not_matter(self):
        rng = np.random.default_rng(2)
        strong, limit = rng.normal(size=(10, 2, 4)), rng.normal(size=(12, 2, 4))
        a = maxmin.search(maxmin.Problem(strong, [limit]), solves=20)["score"]
        b = maxmin.search(maxmin.Problem(strong * 1e6 * [1, 10, 100, 1e3], [limit * [1, 10, 100, 1e3]]), solves=20)["score"]
        self.assertAlmostEqual(b / a / 1e6, 1, places=3)

    def test_a_source_without_limit_is_rejected(self):
        with self.assertRaises(ValueError):
            maxmin.Problem([[[1.0, 1.0]]], [[[[1.0, 0.0]]]])

    def test_command_and_altered_artifact(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as text:
            out = Path(folder, "sound.json")
            self.assertEqual(maxmin.main(["run", str(TEMPLATE), "--out", str(out)]), 0)
            self.assertEqual(maxmin.main(["verify", str(out)]), 0)
            self.assertEqual(maxmin.main(["explain", str(out)]), 0)
            self.assertIn("The path", text.getvalue())
            artifact = json.loads(out.read_text(encoding="utf-8"))
            changed = copy.deepcopy(artifact)
            changed["design"]["score"] *= 1.01
            changed["sha256"] = freeform._digest({k: v for k, v in changed.items() if k != "sha256"})
            self.assertTrue(maxmin.verify(changed))
            changed = {**artifact, "limits": "Proven optimum."}
            changed["sha256"] = freeform._digest({k: v for k, v in changed.items() if k != "sha256"})
            self.assertEqual(maxmin.verify(changed), ["the stated limits were changed"])


class SpecificationTests(unittest.TestCase):
    def test_wrong_specifications(self):
        spec = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        self.assertEqual(maxmin.normalize_spec(spec)["solves"], 60)
        for change in ({"law": "vacuum"}, {"solves": 0}, {"unknown": 1}, {"strong": []}):
            with self.assertRaises(ValueError):
                maxmin.normalize_spec(spec | change)


if __name__ == "__main__":
    unittest.main()
