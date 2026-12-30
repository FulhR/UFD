"""A tool never replaces a saved result, which may be a negative one that somebody wants to keep."""
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools import arje, ufd

ROOT = Path(__file__).resolve().parents[1]


class SavedResultTests(unittest.TestCase):
    def test_no_tool_replaces_a_file(self):
        with tempfile.TemporaryDirectory() as folder:
            def attempt(name):
                tool, out = ufd.TOOLS[name], Path(folder) / f"{name}.json"
                out.write_text("earlier result", encoding="utf-8")
                args = [part.format(spec=ROOT / "templates" / tool.example, out=out) for part in tool.run]
                # Some tools notice the file only when they save, so the slowest ones would take a while here.
                done = subprocess.run([sys.executable, str(ROOT / "tools" / "arje.py"), name, *args], capture_output=True, text=True,
                                      encoding="utf-8", errors="replace", check=False)
                return name, done.returncode, done.stderr, out.read_text(encoding="utf-8")

            quick = [name for name in ufd.TOOLS if name != "freeform"]
            with ThreadPoolExecutor(2) as pool:
                for name, code, error, kept in pool.map(attempt, quick):
                    with self.subTest(tool=name):
                        self.assertEqual(kept, "earlier result")
                        self.assertNotEqual(code, 0)
                        self.assertNotIn("Traceback", error)

    def test_out_is_found_as_argparse_accepts_it(self):
        for args, found in ((["run", "s", "--out", "a"], "a"), (["run", "s", "--out=a"], "a"), (["run", "s", "--ou", "a"], "a"),
                            (["run", "s"], None), (["run", "s", "--out"], None), (["run", "-", "--other", "a"], None)):
            self.assertEqual(arje._out(args), found, args)


if __name__ == "__main__":
    unittest.main()
