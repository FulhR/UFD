"""Adversarial coverage checks independent of the feasibility solver."""
from copy import deepcopy
import unittest

from tools.ufd_ambiguity import cover


def model(n, **sensing):
    return dict(bounds=[[0, 4]], tolerance=0,
                scenarios=[dict(matrix=[[1]], target=[i]) for i in range(n)],
                **sensing)


class AmbiguityCoverTests(unittest.TestCase):
    def test_chain_is_not_a_partition_or_transitive_closure(self):
        spec = model(3, possible_signals=[["z", "z "], ["a", "z"], ["a", "Z"]])
        original = deepcopy(spec)
        self.assertEqual(cover(spec), [
            ({"signal": "z"}, [0, 1]), ({"signal": "z "}, [0]),
            ({"signal": "a"}, [1, 2]), ({"signal": "Z"}, [2])])
        self.assertEqual(spec, original)

    def test_equal_support_does_not_hide_a_signal(self):
        spec = model(2, possible_signals=[["common", "point"], ["point", "common"]])
        self.assertEqual(cover(spec), [({"signal": x}, [0, 1]) for x in ("common", "point")])

    def test_incidence_budget_counts_repeated_support(self):
        labels = ["x" * 80] + [str(i) for i in range(63)]
        self.assertEqual(len(cover(model(2, possible_signals=[labels, labels]))), 64)
        with self.assertRaises(ValueError):
            cover(model(2, possible_signals=[labels, labels + ["extra"]]))

    def test_closed_contact_including_singleton(self):
        spec = model(3, reading_intervals=[["0.5", 2], [-1, "1/2"], ["2/4", "5e-1"]])
        self.assertEqual(cover(spec), [
            ({"point": "-1"}, [1]), ({"open": ["-1", "1/2"]}, [1]),
            ({"point": "1/2"}, [0, 1, 2]), ({"open": ["1/2", "2"]}, [0]),
            ({"point": "2"}, [0])])

    def test_nearly_touching_is_disjoint(self):
        spec = model(2, reading_intervals=[[0, 1], ["1.00000000000000000001", 2]])
        near = "100000000000000000001/100000000000000000000"
        self.assertEqual(cover(spec), [
            ({"point": "0"}, [0]), ({"open": ["0", "1"]}, [0]),
            ({"point": "1"}, [0]), ({"point": near}, [1]),
            ({"open": [near, "2"]}, [1]), ({"point": "2"}, [1])])

    def test_interior_and_endpoint_support(self):
        spec = model(3, reading_intervals=[[1, 3], [0, 2], [1, 2]])
        self.assertEqual(cover(spec), [
            ({"point": "0"}, [1]), ({"open": ["0", "1"]}, [1]),
            ({"point": "1"}, [0, 1, 2]), ({"open": ["1", "2"]}, [0, 1, 2]),
            ({"point": "2"}, [0, 1, 2]), ({"open": ["2", "3"]}, [0]),
            ({"point": "3"}, [0])])

    def test_missing_competing_and_unknown_fields(self):
        for spec in (model(1), model(1, reading_intervals=[[1, 1]], possible_signals=[["a"]]),
                     model(1, possible_signals=[["a"]], future=True)):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                cover(spec)

    def test_malformed_signal_sets(self):
        for labels in (None, [], ["a"], [["a"], ["b"]], [[]], [["a", "a"]],
                       [[True]], [[{}]], [[""]], [["  "]], [["a\nb"]], [["x" * 81]]):
            with self.subTest(labels=labels), self.assertRaises(ValueError):
                cover(model(1, possible_signals=labels))

    def test_invalid_interval_sets(self):
        for intervals in (None, [], [[1]], [[1, 2], [3, 4]], [[0, 1, 2]], [[2, 1]],
                          [[0, True]], [[0, "1/0"]], [["nan", 1]], [[0, "1e80"]]):
            with self.subTest(intervals=intervals), self.assertRaises(ValueError):
                cover(model(1, reading_intervals=intervals))

    def test_disjoint_groups_cannot_evade_total_row_limit(self):
        spec = model(2, reading_intervals=[[0, 0], [1, 1]])
        for scenario in spec["scenarios"]:
            scenario.update(matrix=[[1]] * 32, target=[0] * 32)
        with self.assertRaises(ValueError):
            cover(spec)
