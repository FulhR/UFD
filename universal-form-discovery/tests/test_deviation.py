import contextlib
import copy
import io
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError:
    np = None

from tools import ufd_deviation as tool

ROOT = Path(__file__).resolve().parent.parent


@unittest.skipUnless(np is not None, "needs NumPy and SciPy")
class DeviationTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(3)
        self.x = np.linspace(1, 10, 60)
        self.noise = 0.01 * self.rng.standard_normal(60)
        self.case = {"x": {"x": self.x}, "theory": "a*x", "parameters": {"a": [1, 0.1, 10]}, "error": 0.02 * self.x, "simulations": 200}

    def search(self, y, **more):
        return tool.search({**self.case, "y": y, **more})

    def test_the_fast_scan_agrees_with_ordinary_least_squares(self):
        case = tool.Case({**self.case, "y": 2 * self.x * (1 + self.noise)})
        f, slopes = case.predict(case.best[0]), case.slopes(case.best[0])
        library = tool.Library(case, tool.grammar(case), f, slopes)
        r = case.best[1][0]
        _, ones, pairs = library.scan(r, top=5)
        self.assertGreater(library.hypotheses, 50_000)
        for share, key in ones[:5] + pairs[:5]:
            a = case.whiten(np.hstack([slopes, tool._columns(tool._parts(library, key), case.x, f)]))
            a = a / np.linalg.norm(a, axis=0)
            left = r - a @ np.linalg.lstsq(a, r, rcond=None)[0]
            self.assertAlmostEqual(1 - float(left @ left) / float(r @ r), share, delta=2e-3)

    def test_silent_when_the_theory_is_enough(self):
        found = self.search(2 * self.x * (1 + self.noise))
        self.assertEqual(found["verdict"], "theory_enough")
        self.assertGreater(found["would_have_seen"]["smooth_correction"], 0)

    def test_finds_a_missing_term_and_says_how_to_refute_it(self):
        found = self.search(2 * self.x + 0.004 * self.x**3 + self.x * self.noise, reach={"x": [1, 20]})
        self.assertEqual(found["verdict"], "candidate")
        self.assertAlmostEqual(found["next_measurement"]["to_refute"]["at"]["x"], 20, delta=1)
        self.assertGreater(found["search"]["unseen_gain"], 0)
        self.assertIn("instrument", found["not_checked"][0])

    def test_an_instrument_is_not_new_physics(self):
        which = np.arange(60) % 3
        for wrong in (0.1 * (which == 1), 0.0015 * self.x**2 * (which == 1)):
            found = self.search(2 * self.x * (1 + self.noise + wrong), group=[f"lab {k}" for k in which])
            self.assertEqual(found["verdict"], "instrument_effect")

    def test_a_drift_and_too_much_scatter_have_their_own_names(self):
        order = self.rng.permutation(60).astype(float)
        self.assertEqual(self.search(2 * self.x * (1 + self.noise + 0.001 * order), order=order)["verdict"], "drift")
        self.assertEqual(self.search(2 * self.x * (1 + self.noise), error=0.003 * self.x)["verdict"], "unexplained_scatter")

    def test_one_or_two_rows_are_not_a_law(self):
        y = 2 * self.x * (1 + self.noise)
        y[[20, 21]] *= 1.15
        self.assertNotEqual(self.search(y)["verdict"], "candidate")

    def test_rounds_find_two_things_one_after_the_other(self):
        y = 2 * self.x * (1 + self.noise) + 0.6 * np.exp(-0.5 * ((self.x - 4) / 0.4) ** 2) + 0.05 * np.maximum(0, self.x - 7) ** 2
        found = self.search(y, rounds=4)
        self.assertEqual(found["verdict"], "candidate")
        self.assertEqual(found["next_rounds"][-1]["verdict"], "theory_enough")

    def test_a_covariance_replaces_the_errors(self):
        case = dict(self.case)
        errors = case.pop("error")
        y = 2 * self.x + 0.004 * self.x**3 + self.x * self.noise
        one, two = self.search(y), tool.search({**case, "y": y, "covariance": np.diag(errors**2)})
        self.assertEqual(one["form"]["law"], two["form"]["law"])

    def test_example_runs_and_verifies_and_a_change_is_noticed(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            out = Path(folder) / "a.json"
            self.assertEqual(tool.main(["run", str(ROOT / "templates" / "deviation.example.json"), "--out", str(out)]), 0)
            self.assertEqual(tool.main(["verify", str(out)]), 0)
            artifact = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(artifact["result"]["verdict"], "candidate")
            artifact["result"]["verdict"] = "theory_enough"
            self.assertTrue(tool.verify(artifact))

    def test_every_part_of_the_answer_is_checked(self):
        raw = json.loads((ROOT / "templates" / "deviation.example.json").read_text(encoding="utf-8"))
        result = json.loads(json.dumps(tool.search(raw)))
        artifact = {"schema": tool.SCHEMA, "case": raw, "case_sha256": tool._digest(raw), "result": result}
        # One repetition is enough: the changes are compared with the same answer.
        with mock.patch.object(tool, "search", return_value=copy.deepcopy(result)):
            self.assertEqual(tool.verify(artifact), [])
            for name in result:
                with self.subTest(removed=name):
                    self.assertEqual(tool.verify({**artifact, "result": {k: v for k, v in result.items() if k != name}}), [f"{name} differs"])
            changed = copy.deepcopy(artifact)
            changed["result"]["groups"]["chance_that_they_agree"] /= 2
            self.assertEqual(tool.verify(changed), ["groups differs"])
            self.assertEqual(tool.verify({**artifact, "result": {**result, "note": "confirmed"}}), ["note differs"])
        self.assertEqual(tool.verify({k: v for k, v in artifact.items() if k != "result"}), ["the artifact has no result"])

    def test_bad_input_gives_a_message(self):
        y = 2 * self.x
        for change in ({"error": -self.x}, {"theory": "a*z"}, {"parameters": {"a": [5, 6, 7]}}, {"y": y[:5]}, {"group": ["a"]},
                       {"alpha": 1e-4}, {"reach": {"q": [0, 1]}}, {"y": [math.nan] * 60}, {"extra": 1}):
            with self.subTest(change=list(change)), self.assertRaises(tool.core.Refused):
                tool.search({**self.case, "y": y, **change})


if __name__ == "__main__":
    unittest.main()
