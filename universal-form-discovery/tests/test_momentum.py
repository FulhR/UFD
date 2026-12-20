import json
import math
import unittest

from tools.ufd_momentum import C, analyze, dimensions


class MomentumTests(unittest.TestCase):
    def setUp(self):
        self.case = dict(regime="outgoing_maxwell", mass_kg=1, gravity_m_s2=1, power_cap_w=C)

    def test_strict_boundary(self):
        for cap in (C, C+1, math.nextafter(float(C), math.inf)):
            result = analyze(dict(self.case, power_cap_w=cap))
            self.assertEqual(result["status"], "inconclusive")
        for cap in (0, C-1, math.nextafter(float(C), 0.0)):
            result = analyze(dict(self.case, power_cap_w=cap))
            self.assertEqual(result["status"], "excluded_under_assumptions")
        # Decimal boundary multiplication must not introduce a false exclusion.
        result = analyze(dict(self.case, mass_kg=.1, gravity_m_s2=.2, power_cap_w=5995849.16))
        self.assertEqual(result["status"], "inconclusive")

    def test_recoil_and_efficiency(self):
        case = dict(self.case, mass_kg=2, gravity_m_s2=10, axial_efficiency_upper=.25)
        result = analyze(case)
        self.assertEqual(result["required_force_n"], 20)
        self.assertEqual(result["photon_power_floor_w"], 80*C)
        self.assertEqual(result["photon_recoil_ceiling_n"], .25)
        self.assertTrue(result["bound_applies"])
        self.assertEqual(analyze(dict(case, power_cap_w=80*C))["status"], "inconclusive")

    def test_zero_axial_fraction(self):
        result = analyze(dict(self.case, axial_efficiency_upper=0))
        self.assertEqual(result["status"], "excluded_under_assumptions")
        self.assertIsNone(result["photon_power_floor_w"])
        self.assertEqual(result["photon_recoil_ceiling_n"], 0)
        json.dumps(result, allow_nan=False)

    def test_no_general_exclusion(self):
        for cap in (0, C, 2*C):
            result = analyze(dict(self.case, regime="general_geometry", power_cap_w=cap))
            self.assertFalse(result["bound_applies"])
            self.assertEqual(result["status"], "inconclusive")

    def test_dimension_mismatch(self):
        check = analyze(self.case)["dimension_check"]
        self.assertFalse(check["compatible_with_power"])
        self.assertEqual(check["power_si"], {"kg": 1, "m": 2, "s": -3})
        self.assertEqual(check["correction_si"], {"kg": 1, "m": 1, "s": -1})
        self.assertEqual(dimensions({"M": 1, "c": 1}), check["correction_si"])
        for invalid in (None, {"X": 2}, {"g": .5}, {"c": False}):
            with self.assertRaises(ValueError):
                dimensions(invalid)

    def test_validation_and_numeric_range(self):
        invalid = [None, {}, self.case | {"typo": 0}]
        invalid.extend({k: v for k, v in self.case.items() if k != missing} for missing in self.case)
        for key, values in (("regime", ["unknown", None]), ("mass_kg", [0, True, "1", math.inf]),
                            ("power_cap_w", [-1, math.nan]), ("gravity_m_s2", [-1, False]),
                            ("axial_efficiency_upper", [True, -.1, 1.01, math.nan])):
            invalid.extend(dict(self.case, **{key: value}) for value in values)
        invalid.extend([dict(self.case, mass_kg=1e305),
                        dict(self.case, mass_kg=1e-300, gravity_m_s2=1e-300)])
        for case in invalid:
            with self.subTest(case=case), self.assertRaises(ValueError):
                analyze(case)
