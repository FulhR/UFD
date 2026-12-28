import contextlib
import io
import json
import tempfile
import textwrap
import unittest
from pathlib import Path

from tools import ufd_begin as begin
from tools import ufd_investigate as investigate
from tools import ufd_reader as reader
from tools import ufd_rivals as rivals

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
TEXT = (TEMPLATES / "begin.example.txt").read_text(encoding="utf-8")
CLAIMS = json.loads((TEMPLATES / "begin.example.json").read_text(encoding="utf-8"))


def names(**units):
    return reader.Names({n: {"role": r, "name": n, "words": None, "unit": u} for n, (r, u) in units.items()})


class ReaderTests(unittest.TestCase):
    NAMES = names(mass=("output", "kg"), stiffness=("output", None), thickness=("number", "mm"), load=("setting", "N"), layer=("kind", None))

    def limits(self, text):
        return [(f["name"], f["low"], f["high"]) for f in reader.plain(text, self.NAMES)["limits"]]

    def test_plain_form(self):
        self.assertEqual(self.limits("The mass is at most 3 kg. The load is 500 N."), [("mass", None, 3), ("load", 500, 500)])
        self.assertEqual(self.limits("Each layer has a thickness between 1 and 5 mm."), [("thickness", 1, 5)])
        self.assertEqual(self.limits("The design has at most four layers."), [("layer", None, 4)])
        self.assertEqual(self.limits("The mass must not exceed 3 kg."), [("mass", None, 3)])
        self.assertEqual(self.limits("The stiffness must not be below 7."), [("stiffness", 7, None)])

    def test_goal(self):
        read = reader.plain("Maximize the stiffness for the same mass.", self.NAMES)
        self.assertEqual((read["goals"][0]["names"], read["goals"][0]["way"], read["same"][0]["names"]), (["stiffness"], "max", ["mass"]))

    def test_prose_is_not_guessed(self):
        text = "The old bracket weighed about 3 kg and cracked under 500 N."
        read = reader.plain(text, self.NAMES)
        self.assertEqual((read["limits"], len(read["prose"])), ([], 1))

    def test_units(self):
        self.assertEqual(reader.convert(5, "cm", "m")[0], 0.05)
        self.assertEqual(reader.convert(20, "degrees Celsius", "K")[0], 293.15)
        self.assertAlmostEqual(reader.convert(95, "litres per second", "m3/s")[0], 0.095)
        self.assertIsNone(reader.convert(3, "kg", "m")[0])
        self.assertIsNone(reader.convert(3, "mm", None)[0])

    def test_claims_are_checked(self):
        text = "Heights go from 5 mm to 10 cm. It must weigh at most 3 kg."
        tall = {"of": "property", "name": "height", "quote": "from 5 mm to 10 cm"}
        heavy = {"of": "result", "name": "mass", "quote": "at most 3 kg"}

        def ok(claim):
            return not reader.verify([claim], text)[1]
        good, _ = reader.verify([tall | {"low": "5 mm", "high": "10 cm"}], text)
        self.assertEqual((good[0]["low"], good[0]["high"], good[0]["unit"]), (5, 100, "mm"))
        self.assertTrue(ok(heavy | {"high": 3, "unit": "kg"}))
        for wrong in (tall | {"low": 5, "high": 10, "unit": "mm"}, heavy | {"high": 4, "unit": "kg"}, heavy | {"low": 3, "unit": "kg"}, heavy | {"high": 3}, heavy | {"high": 3, "unit": "g"},
                      heavy | {"high": 3, "unit": "kg", "quote": "no more than 3 kg"}, heavy | {"unit": "kg"}, heavy | {"of": "guess", "high": 3}):
            self.assertFalse(ok(wrong), wrong)


class BeginTests(unittest.TestCase):
    def simulator(self, code):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "sim.py"
        path.write_text(textwrap.dedent(code), encoding="utf-8")
        return path

    SHAFT = """
        def shaft(lengths, radii):
            '''Shaft in steps from the wall.'''
            whole, start, sag, mass = sum(lengths), 0.0, 0.0, 0.0
            for length, radius in zip(lengths, radii):
                if length <= 0 or radius <= 0:
                    raise ValueError("sizes must be positive")
                a, b = whole - start, whole - start - length
                sag += (a ** 3 - b ** 3) / 3 / radius ** 4
                mass += length * radius ** 2
                start += length
            return {"stiffness": 1 / sag, "mass": mass}
        """

    def test_example(self):
        result = begin.begin(TEMPLATES / "begin.example.py", TEXT, claims=CLAIMS, budget=8000)
        self.assertTrue(result["ready"], result["missing"])
        plan = result["plan"]
        self.assertEqual((plan["count"], plan["shares"], plan["ordered"], plan["mesh"]["name"]), ([1, 4], {"length": 1}, True, "steps"))
        self.assertEqual(plan["parts"]["part"]["height"], [0.005, 0.1])
        with tempfile.TemporaryDirectory() as folder:
            begin.write(result, Path(folder) / "out")
            field = begin.load(Path(folder) / "out" / "plan.json")
            self.assertTrue((Path(folder) / "out" / "field.py").exists())
        question = field["questions"][0]
        self.assertEqual(investigate._known(question), [])
        self.assertGreater(rivals.hunt(question["problem"] | {"terms": None}, 3000)["strongest"]["score"], 0)

    def test_missing_condition_and_goal(self):
        less = [c for c in CLAIMS["claims"] if c.get("name") != "stress" and c["of"] != "goal"]
        result = begin.begin(TEMPLATES / "begin.example.py", TEXT, claims=less, budget=4000)
        self.assertFalse(result["ready"])
        self.assertIn("goal", {m["topic"] for m in result["missing"]})
        self.assertTrue(any("200 MPa" in m["text"] for m in result["missing"]))  # a number that no claim explains

    def test_proposes_the_comparison_that_is_missing(self):
        path = self.simulator(self.SHAFT)
        result = begin.begin(path, "Maximize the stiffness. The total length is 1. The design has at most 3 parts.", budget=8000)
        self.assertTrue(result["ready"], result["missing"])
        self.assertEqual(result["plan"]["same"], [{"name": "mass", "power": 2.0}])
        self.assertTrue(any(f["label"] == "proposed" and "same mass" in f["text"] for f in result["facts"]))

    def test_names_what_never_stops(self):
        path = self.simulator("""
            def tank(volume, flow=1.0):
                if volume <= 0:
                    raise ValueError("no volume")
                return {"conversion": volume / (volume + flow)}
            """)
        result = begin.begin(path, "Maximize the conversion.", budget=8000)
        self.assertFalse(result["ready"])
        self.assertIn("volume", {n for m in result["missing"] for n in m["names"]})

    def test_kinds(self):
        path = self.simulator("""
            from dataclasses import dataclass

            @dataclass
            class Tank:
                volume: float

            @dataclass
            class HeatPipe:
                area: float

            def plant(units):
                total = 0
                for u in units:
                    total += u.volume if isinstance(u, Tank) else u.area ** 2 if isinstance(u, HeatPipe) else 0
                return total
            """)
        sim = begin.Simulator(path)
        self.assertTrue(begin.adopt_shape(sim, begin.Probe(sim, 0), {}))
        self.assertEqual(sim.kinds, {"tank": ["volume"], "heat_pipe": ["area"]})
        path = self.simulator("""
            def duct(elements):
                loss = 0
                for e in elements:
                    if e["type"] == "pipe":
                        loss += e["length"]
                    elif e["type"] == "bend":
                        loss += _bend(e)
                    else:
                        raise ValueError("unknown")
                return {"loss": loss}

            def _bend(e):
                return e["angle"] / e["radius"]
            """)
        sim = begin.Simulator(path)
        self.assertTrue(begin.adopt_shape(sim, begin.Probe(sim, 0), {}))
        self.assertEqual({k: sorted(v) for k, v in sim.kinds.items()}, {"pipe": ["length"], "bend": ["angle", "radius"]})

    def test_a_changed_simulator_is_refused(self):
        path = self.simulator(self.SHAFT)
        result = begin.begin(path, "Maximize the stiffness for the same mass. The total length is 1.", budget=4000)
        with tempfile.TemporaryDirectory() as folder:
            begin.write(result, Path(folder) / "out")
            path.write_text(path.read_text() + "\n# changed\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "changed"):
                begin.load(Path(folder) / "out" / "plan.json")

    def test_only_a_description(self):
        result = begin.outline("Maximize the stiffness. The design is made of layers, each with a thickness and a density. The mass must be at most 3 kg.")
        self.assertFalse(result["ready"])
        self.assertIn("thickness: list[float], density: list[float]", result["code"])
        self.assertIn("simulator", {m["topic"] for m in result["missing"]})

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            out = str(Path(folder) / "out")
            self.assertEqual(begin.main(["--about", str(TEMPLATES / "begin.example.txt"), "--out", out]), 1)
            self.assertEqual(begin.main(["--about", str(TEMPLATES / "begin.example.txt"), "--out", out]), 2)


if __name__ == "__main__":
    unittest.main()
