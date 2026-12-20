import json
import math
import unittest
from pathlib import Path

from tools.ufd_profile import fit


class ProfileTests(unittest.TestCase):
    def setUp(self):
        data = Path(__file__).resolve().parents[1] / "templates" / "misra1a.example.json"
        self.spec = json.loads(data.read_text(encoding="utf-8"))

    def test_nist(self):
        result = fit(self.spec)
        self.assertAlmostEqual(result["rss"], 0.12455138894, delta=1e-8)
        self.assertAlmostEqual(result["a"], 238.94212918, delta=1e-4)
        self.assertAlmostEqual(result["b"], .00055015643181, delta=1e-9)
        self.assertEqual(result["evaluations"], 62)

    def test_exact_recovery_and_boundary(self):
        rows = [[x, 2*(1-math.exp(-.5*x))] for x in range(8)]
        for limits in ([.1, .8], [.5, 1], [0, .5]):
            result = fit(dict(rows=rows, a_bounds=[0, 3], b_bounds=limits))
            self.assertLess(result["rss"], 1e-18)
        result = fit(dict(rows=rows, a_bounds=[0, 1], b_bounds=[0, 1]))
        self.assertEqual(result["a"], 1)

    def test_invalid_or_unidentifiable_data(self):
        for rows in ([], [[0, 1], [1, 1]], [[1, 2], [1, 3]], [[1, 2], [2, math.inf]],
                     [[1, 2], [2, True]], [[1, 2], [-1, 3]]):
            with self.assertRaises(ValueError):
                fit(dict(self.spec, rows=rows))
        for box in ([1, 1], [-1, 2], [1], [2, math.nan]):
            with self.assertRaises(ValueError):
                fit(dict(self.spec, b_bounds=box))
