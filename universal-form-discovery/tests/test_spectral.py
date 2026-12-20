import json
import math
import unittest

from tools.ufd_spectral import analyze


class SpectralTests(unittest.TestCase):
    def model(self, values, **changes):
        return analyze(dict({"power": 1, "noise_variance": 1, "singular_values": values}, **changes))

    def test_exact_half_and_strict_inequality(self):
        r = self.model([1, .5, 0], target_bits_per_use=.5)
        self.assertEqual(r["power_allocation"], [1, 0, 0])
        self.assertEqual((r["lower_bits_per_use"], r["upper_bits_per_use"]), (.5, .5))
        self.assertEqual(r["status"], "target_met")
        self.assertEqual(self.model([1], target_bits_per_use=.51)["status"], "below_target")

    def test_active_set_solution(self):
        r = self.model([2, 1, .5, 0], power=2)
        self.assertEqual(r["active_modes"], 2)
        self.assertEqual(r["power_allocation"], [1.375, .625, 0., 0.])
        self.assertAlmostEqual(r["lower_bits_per_use"], math.log2(3.25))
        self.assertAlmostEqual(r["upper_bits_per_use"], math.log2(3.25))

    def test_symmetric_and_zero(self):
        self.assertEqual(self.model([1, 1], power=2)["lower_bits_per_use"], 1.)
        for result in (self.model([0, 0]), self.model([1], power=0)):
            self.assertEqual(result["upper_bits_per_use"], 0)
            self.assertEqual(result["active_modes"], 0)
            self.assertEqual(result["status"], "bounds_only")

    def test_tail_ambiguity_and_extension(self):
        # The prefix alone fails but at least one admissible extension succeeds.
        r = self.model([1], tail={"amplitude": 2, "exponent": 1}, target_bits_per_use=.55)
        self.assertEqual(r["status"], "inconclusive")
        ext = self.model([1, 1, .5, .4], target_bits_per_use=.55)
        self.assertEqual(ext["status"], "target_met")
        self.assertLessEqual(ext["upper_bits_per_use"], r["upper_bits_per_use"])
        tight = self.model([1], tail={"amplitude": 1, "exponent": .75})
        self.assertEqual(tight["upper_bits_per_use"], .5)

    def test_decay_is_insufficient(self):
        for scale, status in ((1, "below_target"), (2, "target_met")):
            r = self.model([scale], tail={"amplitude": scale, "exponent": 1},
                           target_bits_per_use=1)
            self.assertEqual(r["status"], status)
            self.assertIn("first channel", r["exponent_only_counterexample"])

    def test_discrete_feasible_allocations(self):
        for mu in ([1, .9], [.8, .25], [1e-7, 1e-7], [2, 1]):
            r = self.model(mu)
            best = max(sum(.5 * math.log1p(m*m*p)/math.log(2)
                           for m, p in zip(mu, (i/1000, 1-i/1000))) for i in range(1001))
            self.assertLessEqual(best, r["upper_bits_per_use"] + 1e-15)
            self.assertAlmostEqual(sum(r["power_allocation"]), 1)
            self.assertLessEqual(r["lower_bits_per_use"], r["upper_bits_per_use"])

    def test_invalid_data(self):
        for config in ({"singular_values": []}, {"singular_values": [0, 1]},
                       {"singular_values": [math.nan]}, {"power": True}, {"power": -1},
                       {"noise_variance": 0}, {"target_bits_per_use": math.inf},
                       {"tail": {"amplitude": 1, "exponent": .5}}, {"tail": None},
                       {"tail": {"exponent": 1}}, {"target_bits_per_second": 5}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                self.model([1], **config)

    def test_finite_json_and_extremes(self):
        for mu in ([1e100, 1e-100], [1e-100], [5e-324, 5e-324]):
            r = self.model(mu)
            self.assertEqual(json.loads(json.dumps(r, allow_nan=False)), r)
            self.assertLessEqual(r["lower_bits_per_use"], r["upper_bits_per_use"])
