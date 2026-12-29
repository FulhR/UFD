import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path

from tools import ufd_uses as tool

ROOT = Path(__file__).resolve().parent.parent


class UsesTests(unittest.TestCase):
    def setUp(self):
        self.use = {"name": "A", "phenomenon": "p", "better": "max", "gives": "a", "rivals": {"weak": "b/2", "strong": "b"},
                    "values": {"a": [10, 9, 11, "made up"], "b": [1, 0.9, 1.1, "made up"]}, "searched": ["x"],
                    "refute": {"measure": "a", "fails_if": "a < 2"}}

    def verdict(self, **change):
        return tool.run({"uses": [{**self.use, **change}], "draws": 500})["uses"][0]

    def test_the_strongest_rival_decides(self):
        found = self.verdict()
        self.assertEqual((found["verdict"], found["best_rival"], found["gain"]), ("worth_testing", "strong", 10))
        self.assertEqual(self.verdict(better="min")["verdict"], "rival_wins")
        self.assertEqual(self.verdict(better="min")["best_rival"], "weak")

    def test_uncertain_data_can_take_the_advantage_away(self):
        found = self.verdict(values={"a": [3, 0.3, 30, "guess"], "b": [1, 0.9, 1.1, "made up"]})
        self.assertEqual((found["verdict"], found["decided_by"][0]), ("uncertain", "a"))

    def test_an_old_proposal_is_not_new(self):
        self.assertEqual(self.verdict(proposed_by="somebody, 1990")["verdict"], "already_proposed")

    def test_a_use_needs_a_rival_a_search_and_a_way_to_fail(self):
        for change in ({"rivals": {}}, {"searched": []}, {"refute": {"measure": "a"}}, {"values": {"a": [1, 2, 3, "x"]}}, {"gives": "a-a"},
                       {"values": {"a": [1, 0, 3, ""], "b": [1, 1, 1, "x"]}}, {"gives": "c"}):
            with self.subTest(change=change), self.assertRaises(tool.core.Refused):
                self.verdict(**change)

    def test_chains_join_what_one_gives_with_what_the_next_needs(self):
        found = tool.chains("radiative_cooling", 2)
        self.assertIn(["radiative_cooling", "freeze_expansion"], [c["path"] for c in found])
        for c in found:
            for a, b in zip(c["path"], c["path"][1:]):
                self.assertEqual(tool.EFFECTS[a]["to"], tool.EFFECTS[b]["from"])
        with self.assertRaises(tool.core.Refused):
            tool.chains("magic")

    def test_example_runs_and_a_change_is_noticed(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            out = Path(folder) / "a.json"
            self.assertEqual(tool.main(["run", str(ROOT / "templates" / "uses.example.json"), "--out", str(out)]), 0)
            self.assertEqual(tool.main(["verify", str(out)]), 0)
            saved = json.loads(out.read_text(encoding="utf-8"))
            changed = copy.deepcopy(saved)
            changed["uses"][0]["gain"] *= 2
            out.write_text(json.dumps(changed), encoding="utf-8")
            self.assertEqual(tool.main(["verify", str(out)]), 1)


if __name__ == "__main__":
    unittest.main()
