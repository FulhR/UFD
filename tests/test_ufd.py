import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from tools import ufd

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"


class EntryPointTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ufd.main([str(a) for a in args])
        return code, json.loads(out.getvalue())

    def test_every_tool_runs_its_example_and_verifies(self):
        listed = self.cli("list")[1]["tools"]
        self.assertEqual(set(listed), set(ufd.TOOLS))
        for name in listed:
            with self.subTest(tool=name):
                spec, saved = TEMPLATES / ufd.TOOLS[name].example, self.root / (name + ".json")
                code, result = self.cli("run", name, spec, "--out", saved)
                self.assertEqual((code, result["status"]), (0, "done"), result["error"])
                code, result = self.cli("verify", saved, "--spec", spec)
                self.assertEqual((code, result["tool"], result["verified"]), (0, name, True))

    def test_undecided_failed_and_altered_are_distinct(self):
        hard = self.root / "hard.json"
        hard.write_text(json.dumps({
            "question": "q", "domain": "d", "variables": {"x": [-2, 2], "y": [-2, 2]}, "budget": 8,
            "constraints": ["x**2 + y**2 <= 1", "x + y >= 1.4143"]}), encoding="utf-8")
        saved = self.root / "saved.json"
        code, result = self.cli("run", "solve", hard, "--out", saved, "--memory", self.root / "memory")
        self.assertEqual((code, result["status"]), (1, "undecided"))
        self.assertTrue((self.root / "memory" / "records").is_dir())
        self.assertEqual(self.cli("run", "solve", hard, "--out", saved)[0], 2)
        hard.write_text("{}", encoding="utf-8")
        code, result = self.cli("run", "solve", hard, "--out", self.root / "none.json")
        self.assertEqual((code, result["artifact"]), (2, None))
        data = json.loads(saved.read_text(encoding="utf-8"))
        data["status"] = "infeasible"
        saved.write_text(json.dumps(data), encoding="utf-8")
        code, result = self.cli("verify", saved)
        self.assertEqual((code, result["verified"]), (1, False))
        self.assertEqual(self.cli("verify", hard)[0], 2)


if __name__ == "__main__":
    unittest.main()
