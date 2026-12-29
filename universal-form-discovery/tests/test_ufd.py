import contextlib
import importlib.util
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
            if (name == "maxmin" and importlib.util.find_spec("numpy") is None) or (name == "deviation" and importlib.util.find_spec("scipy") is None):
                continue  # the only tool of the list that needs NumPy
            with self.subTest(tool=name):
                spec, saved = TEMPLATES / ufd.TOOLS[name].example, self.root / (name + ".json")
                code, result = self.cli("run", name, spec, "--out", saved)
                self.assertEqual((code, result["status"]), (0, "done"), result["error"])
                code, result = self.cli("verify", saved, "--spec", spec)
                self.assertEqual((code, result["tool"], result["verified"]), (0, name, True))
                self.assertEqual(result["independently_verified"], True if name == "solve" else None)

    def test_every_tool_reuses_only_the_same_verified_work(self):
        memory = self.root / "memory"
        for name in ("search", "certify", "solve"):
            with self.subTest(tool=name):
                spec = self.root / (name + "-spec.json")
                spec.write_bytes((TEMPLATES / ufd.TOOLS[name].example).read_bytes())
                saved = [self.root / f"{name}-{i}.json" for i in range(3)]
                for path in saved[:2]:
                    code, result = self.cli("run", name, spec, "--out", path, "--memory", memory)
                    self.assertEqual(code, 0, result)
                self.assertEqual(*(json.loads(path.read_text(encoding="utf-8")) for path in saved[:2]))
                if name == "solve":
                    continue
                self.assertEqual(result["source"], "memory")
                spec.write_bytes(spec.read_bytes() + b" ")
                self.assertEqual(self.cli("run", name, spec, "--out", saved[2], "--memory", memory)[1]["source"],
                                 "computed")
                stored = memory / "artifacts" / (ufd.ufd_memory.file_sha256(saved[2]) + ".json")
                stored.write_text("{}", encoding="utf-8")
                self.assertEqual(self.cli("run", name, spec, "--out", self.root / "bad.json", "--memory", memory)[0], 2)
                stored.write_bytes(saved[2].read_bytes())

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
