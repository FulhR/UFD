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
        for wrong in (tall | {"low": 5, "high": 10, "unit": "mm"}, heavy | {"high": 4, "unit": "kg"}, heavy | {"low": 3, "unit": "kg"}, heavy | {"high": 4}, heavy | {"high": 3, "unit": "g"},
                      heavy | {"high": 3, "unit": "kg", "quote": "no more than 3 kg"}, heavy | {"unit": "kg"}, heavy | {"of": "guess", "high": 3}):
            self.assertFalse(ok(wrong), wrong)


    def test_a_reading_with_its_reason(self):
        text = "No pile further than 4 m on either side, at most 30 milliohm, and 12 furlongs."
        side = {"of": "property", "name": "x", "low": "-4 m", "high": "4 m", "quote": "No pile further than 4 m on either side"}
        self.assertFalse(reader.verify([side], text)[0])
        good, _ = reader.verify([side | {"why": "either side"}], text)
        self.assertEqual((good[0]["low"], good[0]["high"], good[0]["unit"]), (-4, 4, "m"))
        self.assertEqual(reader.convert(30, "milliohm", "ohm")[0], 0.03)
        _, bad = reader.verify([{"of": "result", "name": "z", "high": "12 furlongs", "quote": "12 furlongs"}], text)
        self.assertIn("not known", bad[0]["why"])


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
        self.assertEqual(result["plan"]["same"], [{"name": "mass", "power": 2.0, "scaled": "radius"}])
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

    def test_a_kind_that_needs_another_one(self):
        path = self.simulator("""
            def mount(layers, mass):
                soft = weight = 0.0
                for layer in layers:
                    if layer["type"] == "rubber":
                        soft += layer["thickness"]
                    elif layer["type"] == "steel":
                        weight += layer["thickness"]
                    else:
                        raise ValueError("unknown layer")
                if not soft:
                    raise ValueError("at least one rubber layer")
                return {"shake": 1 / (soft * (mass + weight))}
            """)
        sim = begin.Simulator(path)
        self.assertTrue(begin.adopt_shape(sim, begin.Probe(sim, 0), {}))
        self.assertEqual(set(sim.kinds), {"rubber", "steel"})

    def test_the_documentation_names_the_numbers_of_each_kind(self):
        path = self.simulator("""
            def trace(elements):
                \"\"\"elements: ("lens", P) a lens of power P, ("gap", d) d mm of air\"\"\"
                total = 0.0
                for what, value in elements:
                    if what == "lens":
                        total += value ** 2
                    elif what == "gap":
                        total += 3 * value
                    else:
                        raise ValueError("unknown")
                return {"total": total}
            """)
        sim = begin.Simulator(path)
        self.assertTrue(begin.adopt_shape(sim, begin.Probe(sim, 0), {}))
        self.assertEqual(sim.kinds, {"lens": ["P"], "gap": ["d"]})

    def test_a_tuple_unpacked_inside_the_loop(self):
        path = self.simulator("""
            def line(zones, speed):
                total = 0.0
                for zone in zones:
                    length, flow = zone
                    total += length * flow / speed
                return {"total": total}
            """)
        sim = begin.Simulator(path)
        self.assertTrue(begin.adopt_shape(sim, begin.Probe(sim, 0), {}))
        self.assertEqual(list(sim.kinds.values()), [["length", "flow"]])

    def test_a_share_keeps_the_limits_of_each_part(self):
        path = self.simulator("""
            def wall(courses):
                \"\"\"courses: list of (width, height)\"\"\"
                volume = push = 0.0
                for width, height in courses:
                    if width <= 0 or height <= 0:
                        raise ValueError("no size")
                    volume += width * height
                    push += width ** 2 * height ** 2
                return {"volume": volume, "hold": push}
            """)
        text = "Least volume, hold at least 3, 4 high in all, each course between 0.5 and 1 high and between 0.5 and 4 wide, at most 6 courses."
        claims = [{"of": "goal", "name": "volume", "way": "min", "quote": "Least volume"}, {"of": "result", "name": "hold", "low": "3", "quote": "hold at least 3"},
                  {"of": "total", "name": "height", "low": "4", "high": "4", "quote": "4 high in all"}, {"of": "property", "name": "height", "low": "0.5", "high": "1", "quote": "between 0.5 and 1 high"},
                  {"of": "property", "name": "width", "low": "0.5", "high": "4", "quote": "between 0.5 and 4 wide"}, {"of": "count", "name": "count", "high": "6", "quote": "at most 6 courses"}]
        result = begin.begin(path, text, budget=20000, claims=claims)
        self.assertTrue(result["ready"], result["missing"])
        with tempfile.TemporaryDirectory() as folder:
            begin.write(result, Path(folder) / "out")
            design = begin.real_design(Path(folder) / "out" / "plan.json", result["first_look"]["design"])
        heights = [v[1] for _, v in design]
        self.assertAlmostEqual(sum(heights), 4)
        self.assertTrue(all(0.499 <= h <= 1.001 for h in heights), heights)

    def test_objects_named_two_calls_away(self):
        path = self.simulator("""
            from dataclasses import dataclass

            @dataclass
            class Hole:
                width: float

            @dataclass
            class Sill:
                length: float

            def _flow(openings):
                out = 0.0
                for o in openings:
                    out += o.width ** 2 if isinstance(o, Hole) else 3 * o.length
                return out

            def _route(openings):
                return _flow(openings) / 2

            def basin(openings):
                return {"flow": _route(openings)}
            """)
        sim = begin.Simulator(path)
        self.assertTrue(begin.adopt_shape(sim, begin.Probe(sim, 0), {}))
        self.assertEqual(sim.kinds, {"hole": ["width"], "sill": ["length"]})

    def test_an_exact_result_is_reached_by_scaling(self):
        path = self.simulator("""
            def train(ratios, sizes):
                \"\"\"ratios: of each stage; sizes: of each stage [mm]\"\"\"
                total, mass = 1.0, 0.0
                for u, d in zip(ratios, sizes):
                    if u < 1 or d <= 0:
                        raise ValueError("bad stage")
                    total *= u
                    mass += d * (1 + u ** 2)
                return {"mass": mass, "ratio": total}
            """)
        claims = [{"of": "goal", "name": "mass", "way": "min", "quote": "as light as possible"},
                  {"of": "result", "name": "ratio", "low": "25", "high": "25", "quote": "reduction of exactly 25"},
                  {"of": "count", "name": "count", "high": "3", "quote": "at most 3 stages"},
                  {"of": "property", "name": "sizes", "low": "10", "high": "50", "quote": "sizes between 10 and 50"}]
        result = begin.begin(path, "It must be as light as possible, with a reduction of exactly 25, at most 3 stages and sizes between 10 and 50.", budget=6000, claims=claims)
        self.assertTrue(result["ready"], result["missing"])
        self.assertEqual(result["plan"]["reach"]["power"], {"1": 1.0, "2": 2.0, "3": 3.0})
        with tempfile.TemporaryDirectory() as folder:
            begin.write(result, Path(folder) / "out")
            kind = next(iter(result["plan"]["parts"]))
            design = begin.real_design(Path(folder) / "out" / "plan.json", [(kind, [2.0, 10.0]), (kind, [2.0, 10.0])])
        self.assertAlmostEqual(design[0][1][0] * design[1][1][0], 25)

    BED = """
        def bed(layers):
            \"\"\"layers: list of (depth, pellet)\"\"\"
            drop = reacted = 0.0
            for depth, pellet in layers:
                if depth <= 0 or pellet <= 0:
                    raise ValueError("must be positive")
                drop += depth / pellet ** 2 + 0.2 * depth / pellet
                reacted += depth / (1 + pellet)
            return {"drop": drop, "reacted": reacted}
        """

    def test_a_goal_that_improves_a_little_for_ever_needs_a_limit(self):
        text = "Smallest drop, and the reacted part at least 3."
        claims = [{"of": "goal", "name": "drop", "way": "min", "quote": "Smallest drop"}, {"of": "result", "name": "reacted", "low": "3", "quote": "reacted part at least 3"}]
        path = self.simulator(self.BED)
        result = begin.begin(path, text, budget=20000, claims=claims)
        self.assertFalse(result["ready"])
        self.assertTrue({"depth", "pellet"} & {n for m in result["missing"] for n in m["names"]}, result["missing"])
        result = begin.begin(path, text + " Each layer is at most 9 deep.", budget=20000, claims=claims + [{"of": "property", "name": "depth", "high": "9", "quote": "Each layer is at most 9 deep"}])
        self.assertTrue(result["ready"], result["missing"])

    def test_the_rest_of_the_design_can_move_the_lower_end(self):
        path = self.simulator("""
            def bed(layers):
                \"\"\"layers: list of (depth, pellet)\"\"\"
                drop = 0.0
                for depth, pellet in layers:
                    if depth <= 0 or pellet <= 0:
                        raise ValueError("must be positive")
                    drop += depth / pellet
                if drop > 5:
                    raise ValueError("no pressure left")
                return {"drop": drop}
            """)
        sim = begin.Simulator(path)
        probe = begin.Probe(sim, 0)
        self.assertTrue(begin.adopt_shape(sim, probe, {}))
        (low, _), zero, joint = begin.edges(sim, probe, (next(iter(sim.kinds)), "pellet"), probe.some(8))
        self.assertEqual((low, zero, joint), (0.0, False, True))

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
