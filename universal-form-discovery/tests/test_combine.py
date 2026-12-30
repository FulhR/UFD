"""The laws against published devices, the balances, and a changed file."""
import copy
import importlib.util
import json
import random
import unittest
from pathlib import Path

from tools import ufd_combine as tool

ROOT = Path(__file__).resolve().parent.parent
ready = importlib.util.find_spec("scipy")


def case(want, more=None, **values):
    base = {"air_day": 298, "air_night": 298, "humidity_day": 0.5, "humidity_night": 0.5}
    return tool.normalize({"case": base | values, "want": {"products": want} | (more or {})})


class LawTests(unittest.TestCase):
    def test_modules_give_the_efficiency_of_their_data_sheets(self):
        for hot, cold, measured in ((473, 303, 0.054), (423, 323, 0.034), (831, 290, 0.12)):
            self.assertAlmostEqual(tool.thermoelectric(hot, cold, 0.70) / measured, 1, delta=0.05)

    def test_no_part_makes_energy_or_order(self):
        rng = random.Random(3)
        for _ in range(6):
            spec = case({"electricity": 1}, sun=rng.uniform(200, 1000), direct=rng.random(), air_day=rng.uniform(270, 318), air_night=rng.uniform(262, 300),
                        humidity_day=rng.uniform(0.1, 0.95), sky_window=rng.uniform(0.1, 0.7), salt_water=True, sea=290)
            for numbers in (tool.nominal(), tool.drawn(rng)):
                self.assertEqual(tool.broken_laws(spec, numbers), [])

    def test_the_check_notices_a_part_that_makes_energy(self):
        spec = case({"electricity": 1}, waste=100, waste_from=500)
        numbers = tool.nominal() | {"orc_carnot": 1.2}
        self.assertTrue(tool.broken_laws(spec, numbers))

    def test_bad_files_are_refused(self):
        good = {"case": {"air_day": 300, "air_night": 290, "humidity_day": 0.5, "humidity_night": 0.5}, "want": {"products": {"electricity": 1}}}
        tool.normalize(good)
        for path, value in ((("case", "air_day"), 100), (("case", "sun"), "a"), (("want", "products"), {}), (("want", "products"), {"gold": 1}), (("want", "products"), {"cooling": 1}), (("parts",), 0)):
            bad = copy.deepcopy(good)
            place = bad
            for key in path[:-1]:
                place = place[key]
            place[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(tool.Refused):
                tool.normalize(bad)


@unittest.skipUnless(ready, "needs SciPy")
class DeviceTests(unittest.TestCase):
    def test_published_devices(self):
        n = tool.nominal() | {"battery": 1.0}
        dish = tool.solve(case({"electricity": 1}, sun=1080, direct=1, air_day=273, air_night=273), n, ["dish", "stirling", "battery"])["value"] * 2 / 1080
        self.assertAlmostEqual(dish / 0.3125, 1, delta=0.06)  # Sandia, 2008
        still = tool.solve(case({"water": 1}, sun=1000, salt_water=True), n, ["still"])["value"] / 12
        self.assertAlmostEqual(still / 5.78, 1, delta=0.05)  # ten stages, MIT, 2020

    def test_run_verify_and_changes(self):
        raw = json.loads((ROOT / "templates" / "combine.example.json").read_text(encoding="utf-8"))
        artifact = json.loads(json.dumps(tool.run(raw)))
        self.assertEqual(tool.verify(artifact), [])
        best = artifact["result"]["best"]
        self.assertLessEqual(len(best["parts"]), raw["parts"])
        self.assertLessEqual(best["value"], artifact["result"]["any_number_of_parts"]["value"] * (1 + 1e-6))
        for change in ("value", "use", "prices"):
            bad = copy.deepcopy(artifact)
            if change == "value":
                bad["result"]["best"]["value"] *= 1.01
            elif change == "use":
                next(u for u in bad["result"]["best"]["use"] if u[0] == "compressor")[2] *= 1.01
            else:
                prices = bad["result"]["any_number_of_parts"]["prices"]
                prices['["E", "day"]'] *= 1.1
            bad["sha256"] = tool._digest({k: v for k, v in bad.items() if k != "sha256"})
            with self.subTest(change=change):
                self.assertTrue(tool.verify(bad))


if __name__ == "__main__":
    unittest.main()
