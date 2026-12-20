import copy
from fractions import Fraction as Q
import json
from random import Random
import unittest

from tools.ufd_reduce import reduce_rows, verify_reduction


class RowReductionTests(unittest.TestCase):
    def check(self, rows, bounds):
        A = [list(map(Q, row)) for row in rows]
        b = list(map(Q, bounds))
        cert = json.loads(json.dumps(reduce_rows(A, b)))
        self.assertTrue(verify_reduction(A, b, cert))
        for j, weights in cert["implied"].items():
            terms = list(zip(cert["kept"], map(Q, weights)))
            self.assertTrue(all(w >= 0 for _, w in terms))
            for c in range(len(A[0])):
                self.assertEqual(sum(A[k][c]*w for k, w in terms), A[int(j)][c])
            self.assertLessEqual(sum(b[k]*w for k, w in terms), b[int(j)])
        return cert

    def test_case_955(self):
        rng = Random(9876)
        for _ in range(956):
            n, m = rng.randint(1, 4), rng.randint(1, 13)
            A = [[Q(rng.randint(-5, 5), rng.randint(1, 5)) for _ in range(n)]
                 for _ in range(m)]
            b = [Q(rng.randint(-5, 5), rng.randint(1, 5)) for _ in range(m)]
        self.assertEqual(self.check(A, b)["kept"], [0, 3, 7, 8, 11])
        x = [Q(3, 2), Q(1, 4), Q(23, 4), Q(5, 4)]
        self.assertEqual(min(r - sum(a*t for a, t in zip(row, x))
                             for row, r in zip(A, b)), Q(3, 40))

    def test_chained_replacements(self):
        cert = self.check([[1], [2], [3], [1]], [2, 6, 3, 1])
        self.assertEqual(cert["kept"], [2])
        self.assertEqual(cert["implied"], {"0": ["1/3"], "1": ["2/3"], "3": ["1/3"]})

    def test_rank_deficient_and_degenerate(self):
        rows = [[1, 0, 1], [0, 1, 2], [1, 1, 3], [1, 1, 4]]
        self.assertEqual(self.check(rows, [1, 1, 2, 3])["kept"], [0, 1, 3])
        self.assertEqual(self.check([[0], [0], [0]], [0, 2, -1])["kept"], [2])
        self.assertEqual(len(self.check([[0], [0]], [0, 1])["kept"]), 1)
        self.assertEqual(self.check([[1], [-1]], [0, -1])["kept"], [0, 1])

    def test_fallback_preserves_every_row(self):
        for n, m in ((1, 128), (10, 3), (6, 20)):
            self.assertEqual(self.check([[1]*n]*m, [1]*m),
                             {"kept": list(range(m)), "implied": {}})
        self.assertEqual(self.check([[1 << 600], [1]], [0, 1])["kept"], [0, 1])
        self.assertEqual(self.check([[1]], [0])["kept"], [0])

    def test_reject_invalid_certificates(self):
        A = [[Q(1), Q(0)], [Q(0), Q(1)], [Q(1), Q(1)]]
        b = [Q(1), Q(1), Q(2)]
        cert = self.check(A, b)
        for values in (["1", "-1"], ["0", "1"], ["1/0", "1"], ["1"], ["1e9", "1"]):
            bad = copy.deepcopy(cert)
            bad["implied"]["2"] = values
            with self.assertRaises(ValueError):
                verify_reduction(A, b, bad)
        with self.assertRaises(ValueError):
            verify_reduction(A, [Q(1), Q(1), Q(1)], cert)
        for kept in ([0, 0], [False, 1], [0, 1, 2], [0, 3], [], [0]):
            with self.assertRaises(ValueError):
                verify_reduction(A, b, dict(cert, kept=kept))
        with self.assertRaises(ValueError):
            verify_reduction(A, b, dict(cert, implied={}))

    def test_input_validation(self):
        for A, b in (([], []), ([[1]], [Q(1)]), ([[Q(1)]], [False]),
                     ([[Q(1)], [Q(1), Q(2)]], [Q(0), Q(1)])):
            with self.assertRaises(ValueError):
                reduce_rows(A, b)
