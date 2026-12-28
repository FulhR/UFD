import copy
import importlib.util
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools import ufd_sim_core as core
from tools import ufd_simulate

ROOT = Path(__file__).resolve().parents[1]
PLAIN = ("motion", "magnets", "optics")
PACKAGES = importlib.util.find_spec("scipy") is not None and importlib.util.find_spec("numpy") is not None
needs = unittest.skipUnless(PACKAGES, "needs NumPy and SciPy")


def example(name):
    return json.loads((ROOT / "templates" / f"simulate-{name}.example.json").read_text(encoding="utf-8"))


class Core(unittest.TestCase):
    def test_the_bar_covers_what_is_left(self):
        for power in (0.6, 1, 2, 4):  # An error that falls as a power of the detail.
            levels = [1 + (1 / n) ** power for n in (4, 8, 16)]
            value, bar, settled = core.settle(levels)
            self.assertTrue(settled)
            self.assertLessEqual(abs(value - 1), bar)

    def test_three_values_that_do_not_approach_are_not_settled(self):
        self.assertFalse(core.settle([1.0, 1.1, 1.2])[2])

    def test_formulas_are_only_arithmetic(self):
        for text in ("__import__('os')", "x.real", "[x]", "x if x else 1", "lambda: 1", "'a'", "x == 1"):
            with self.assertRaises(core.Refused):
                core.parse(text, ["x"])


class Published(unittest.TestCase):
    """The comparisons that take seconds. `ufd_simulate.py check` makes them all."""

    def right(self, name, cases=None):
        model = ufd_simulate.model(name)
        rows = [r for r in ufd_simulate.published(name) if not r["measured"]] if cases is None else []
        if cases is not None:
            whole = model.CHECKS
            try:
                model.CHECKS = [whole[i] for i in cases]
                rows = [r for r in ufd_simulate.published(name) if not r["measured"]]
            finally:
                model.CHECKS = whole
        self.assertTrue(rows)
        for r in rows:
            self.assertTrue(r["right"], r)

    def test_without_packages(self):
        for name in PLAIN:
            with self.subTest(name):
                self.right(name)

    @needs
    def test_with_packages(self):
        self.right("quantum")
        self.right("frames")
        self.right("fields", [0, 1])


class Physics(unittest.TestCase):
    def test_action_is_reaction(self):
        given = {"parts": {"a": {"kind": "magnet", "radius": 0.01, "length": 0.01, "remanence": 1.2}, "b": {"kind": "loop", "radius": 0.02, "current": 100, "at": [0.01, 0, 0.03], "axis": [0.3, 0, 1]}}, "force_on": ["a", "b"]}
        v = ufd_simulate._simulate("magnets", given)["values"]
        for axis in "xyz":
            self.assertAlmostEqual(v[f"a_f{axis}"]["value"], -v[f"b_f{axis}"]["value"], delta=v[f"a_f{axis}"]["error"] + v[f"b_f{axis}"]["error"])

    def test_a_turn_between_steps_is_found(self):
        v = ufd_simulate._simulate("motion", {"start": {"x": 0, "v": 1}, "rates": {"x": "v", "v": "-x"}, "until": 7})["values"]
        self.assertAlmostEqual(v["largest_x"]["value"], 1, delta=1e-9)
        self.assertAlmostEqual(v["smallest_x"]["value"], -1, delta=1e-9)

    def test_light_is_not_lost(self):
        v = ufd_simulate._simulate("optics", {"layers": [{"index": [2.0, 0.3], "thickness": "50 nm"}, {"index": 1.4, "thickness": "90 nm"}], "wavelength": "500 nm", "angle": 40})["values"]
        self.assertAlmostEqual(sum(v[k]["value"] for k in ("reflected", "transmitted", "absorbed")), 1, places=12)
        self.assertGreater(v["absorbed"]["value"], 0)

    def test_what_it_cannot_calculate_is_marked(self):
        loop = {"kind": "loop", "radius": 0.1, "current": 1}
        magnet = {"kind": "magnet", "radius": 0.01, "length": 0.01, "remanence": 1.3}
        for name, given in (("motion", {"start": {"x": 1}, "rates": {"x": "x^2"}, "until": 2}), ("magnets", {"parts": {"a": loop, "b": loop}, "inductance": [["a", "b"]]}),
                            ("magnets", {"parts": {"a": magnet, "b": {**magnet, "at": [0, 0, 0.005]}}, "force_on": ["b"]}),
                            ("optics", {"layers": [{"index": "silica", "thickness": "100 nm"}], "wavelength": "20 um"}),
                            ("motion", {"start": {"x": 1, "y": 1, "z": 1}, "rates": {"x": "10*(y - x)", "y": "x*(28 - z) - y", "z": "x*y - 8*z/3"}, "until": 60})):
            with self.subTest(name), self.assertRaises(core.Refused):
                ufd_simulate.value(name, given, "none")

    def test_units_are_checked(self):
        with self.assertRaisesRegex(core.Refused, "units"):
            ufd_simulate._simulate("motion", {"start": {"x": "0 m", "v": "1 m/s"}, "constants": {"g": "9.8 m/s^2"}, "rates": {"x": "g", "v": "-g"}, "until": "1 s"})

    @needs
    def test_flow_between_cylinders(self):
        w = 0.01
        given = {"outer": {"circle": [0, 0], "radius": 0.02}, "holes": [{"circle": [0, 0], "radius": 0.01, "name": "shaft"}], "density": 1000, "viscosity": 0.01,
                 "borders": {"shaft": {"velocity": [f"-{w}*y", f"{w}*x"]}}, "points": {"p": [0.015, 0]}}
        got = ufd_simulate._simulate("flow", given)["values"]["p_v"]
        exact = w * 0.01 ** 2 / (0.02 ** 2 - 0.01 ** 2) * (0.02 ** 2 / 0.015 - 0.015)
        self.assertLessEqual(abs(got["value"] - exact), got["error"])
        self.assertLess(got["error"], 0.01 * exact)

    @needs
    def test_more_marked_cases(self):
        square = {"outer": {"rect": [0, 0, 1, 1]}}
        for name, given in (("flow", {**square, "density": 1, "viscosity": 1, "borders": {"outer.left": {"velocity": ["4*y*(1 - y)", 0]}}}), ("fields", {**square, "source": 1}),
                            ("quantum", {"potential": "-80*coulomb/x", "between": [0, 0.1], "around_centre": 0})):
            with self.subTest(name), self.assertRaises(core.Refused):
                ufd_simulate.value(name, given, "none")


class Tool(unittest.TestCase):
    def test_every_example_verifies(self):
        for name in PLAIN + (("frames", "fields", "quantum") if PACKAGES else ()):  # That of flow takes 20 seconds.
            with self.subTest(name):
                artifact = json.loads(json.dumps(ufd_simulate.run(example(name)), allow_nan=False))
                self.assertTrue(artifact["result"]["inside"])
                self.assertEqual(ufd_simulate.verify(artifact), [])

    def test_a_changed_artifact_is_noticed(self):
        good = ufd_simulate.run(example("motion"))

        def change(a):
            a["result"]["values"]["x"]["value"] *= 1.001

        def narrow(a):
            a["result"]["values"]["largest_y"]["error"] /= 1e3
            a["result"]["values"]["largest_y"]["value"] *= 1.00001

        def hide(a):
            a["result"]["values"].pop("x")

        def soften(a):
            a["limits"] = "none"
        for edit in (change, narrow, hide, soften):
            bad = copy.deepcopy(good)
            edit(bad)
            bad["sha256"] = ufd_simulate._digest(bad)
            self.assertTrue(ufd_simulate.verify(bad), edit.__name__)

    def test_inputs_and_measurements(self):
        spec = {"model": "motion", "input": {"start": {"x": 1.0}, "rates": {"x": "-k*x"}, "constants": {"k": 1.0}, "until": 1.0}, "uncertain": {"constants.k": "10%"}, "measured": {"x": {"value": 0.36, "error": 0.01}}}
        got = ufd_simulate.run(spec)["result"]
        self.assertAlmostEqual(got["values"]["x"]["from_inputs"], math.exp(-0.9) - math.exp(-1), places=8)
        self.assertTrue(got["against_measurements"]["x"]["agrees"])
        spec["measured"]["x"] = {"value": 0.5, "error": 0.01}
        self.assertFalse(ufd_simulate.run(spec)["result"]["against_measurements"]["x"]["agrees"])

    def test_the_search_can_use_it(self):
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([sys.executable, "tools/ufd_begin.py", "templates/simulate-design.example.py", "--about", "templates/simulate-design.example.txt", "--out", str(Path(folder) / "begun")],
                                  cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertTrue((Path(folder) / "begun" / "field.py").is_file())

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "ball.json"
            for command, code in ((["run", "templates/simulate-motion.example.json", "--out", str(out)], 0), (["verify", str(out)], 0), (["list"], 0), (["list", "optics"], 0), (["run", str(out), "--out", str(out)], 2)):
                done = subprocess.run([sys.executable, "tools/ufd_simulate.py", *command], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(done.returncode, code, done.stderr)
                self.assertNotIn("Traceback", done.stderr)


if __name__ == "__main__":
    unittest.main()
