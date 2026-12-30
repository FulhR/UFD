"""The new name works, the old commands still work, and results sealed under the old name still verify."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def command(script, *args):
    return subprocess.run([sys.executable, str(ROOT / "tools" / script), *map(str, args)], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", check=False)


class NameTests(unittest.TestCase):
    def test_both_entry_points_give_the_same_catalog(self):
        new, old = command("arje.py", "list"), command("ufd.py", "list")
        self.assertEqual((new.returncode, old.returncode), (0, 0), new.stderr + old.stderr)
        self.assertEqual(json.loads(new.stdout), json.loads(old.stdout))

    def test_a_result_made_with_one_name_verifies_with_the_other(self):
        example = ROOT / "templates" / "optimization.example.json"
        with tempfile.TemporaryDirectory() as folder:
            for i, (first, second) in enumerate(((["ufd_search.py"], ["arje.py", "search"]),
                                                 (["arje.py", "search"], ["ufd_search.py"]))):
                with self.subTest(made_with=first):
                    out = Path(folder) / f"{i}.json"
                    made = command(*first, "run", example, "--out", out)
                    self.assertEqual(made.returncode, 0, made.stderr)
                    self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["engine"], "ufd_search.py")
                    for checker in ([*second, "verify", out], ["arje.py", "verify", out], ["ufd.py", "verify", out]):
                        checked = command(*checker)
                        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)

    def test_every_tool_file_has_a_short_name(self):
        from tools import arje
        for path in (ROOT / "tools").glob("ufd_*.py"):
            self.assertIsNotNone(arje.script(path.stem[4:]), path.name)
        self.assertEqual(arje.script("diversity").name, "ufd_qd.py")

    def test_a_terminal_without_accents_is_enough(self):
        for args in (["arje.py", "--help"], ["arje.py", "list"], ["ufd.py", "--help"], ["ufd_check.py"]):
            done = subprocess.run([sys.executable, str(ROOT / "tools" / args[0]), *args[1:]], capture_output=True,
                                  env={**os.environ, "PYTHONIOENCODING": "ascii"}, check=False)
            self.assertEqual(done.returncode, 0, done.stderr)

    def test_the_exit_code_of_the_tool_is_kept(self):
        self.assertEqual(command("arje.py", "check").returncode, 0)
        self.assertNotEqual(command("arje.py", "search", "verify", "missing.json").returncode, 0)
        self.assertEqual(command("arje.py", "nothing").returncode, 2)
        self.assertEqual(command("arje.py").returncode, 2)


if __name__ == "__main__":
    unittest.main()
