import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path

from tools import ufd_outcome as outcome

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "outcome.example.json"


def example():
    return json.loads(TEMPLATE.read_text(encoding="utf-8"))


def spec(*ideas, **metric):
    rows = [{"name": f"idea {n}", "how": "it works", "carrier": "heat"} | i for n, i in enumerate(ideas)]
    return {"outcome": {"want": "less heat", "gives": ["cooling"], "metric": {"name": "power", "unit": "W", "better": "max"} | metric}, "ideas": rows}


def result(*ideas, **metric):
    return outcome.run(spec(*ideas, **metric))["result"]


def number(value, **more):
    return {"measured": {"value": value, "by": "test"}} | more


class CatalogTests(unittest.TestCase):
    def test_every_effect_is_complete_and_different(self):
        rows = json.loads(outcome.EFFECTS_FILE.read_text(encoding="utf-8"))["effects"]
        self.assertEqual(len(rows), len(outcome.EFFECTS))
        for e in rows:
            self.assertEqual(set(e), {"id", "from", "to", "carrier", "law", "cap", "needs"})
            self.assertTrue(e["id"] and e["law"] and e["cap"] and e["from"] and e["to"], e["id"])

    def test_guide_gives_the_real_size(self):
        guide = (TEMPLATE.parents[1] / "references" / "OUTCOME.md").read_text(encoding="utf-8")
        self.assertIn(f"has {len(outcome.EFFECTS)} effects", guide)


class FormulaTests(unittest.TestCase):
    def test_units_follow_the_formula(self):
        value, dims = outcome.compute("m*g0*z/t", {"m": [2, "kg", "x"], "z": [100, "cm", "x"], "t": [1, "min", "x"]})
        self.assertAlmostEqual(value, 2 * 9.80665 / 60)
        self.assertEqual(dims, {"kg": 1, "m": 2, "s": -3})
        self.assertAlmostEqual(outcome.compute("sigma_sb*T^4", {"T": [15, "°C", "x"]})[0], 5.670374419e-8 * 288.15 ** 4)
        self.assertAlmostEqual(outcome.compute("sqrt(a*a)", {"a": [3, "m", "x"]})[0], 3)

    def test_wrong_formulas_are_refused(self):
        values = {"a": [1, "m", "x"], "b": [1, "s", "x"], "z": [0, "1", "x"]}
        for bad in ("a+b", "exp(a)", "a**b", "a/z", "c", "a if a else b", "__import__('os')", "a.real", "a +", "(-1)**0.5", "10.0**400", "max(a, b)"):
            with self.assertRaises(ValueError, msg=bad):
                outcome.compute(bad, values)


class RunTests(unittest.TestCase):
    def test_example(self):
        r = outcome.run(example())["result"]
        states = {i["name"]: i["state"] for i in r["ideas"]}
        self.assertEqual(states["crystal cooled by moonlight"], "impossible")
        self.assertEqual(states["wet cloth"], "short")
        self.assertEqual(r["everyone_assumes"], ["nothing is kept from other hours"])
        self.assertTrue(r["against_ordinary"]["ahead"])
        self.assertFalse(r["against_ordinary"]["tested"])

    def test_wrong_units_and_estimates_above_their_limit(self):
        a = {"values": {"p": [3, "W", "x"], "t": [1, "s", "x"]}}
        states = [i["state"] for i in result(a | {"estimate": "p*t"}, a | {"estimate": "2*p", "ideal": "p"}, a | {"estimate": "p", "ideal": "2*p"}, {})["ideas"]]
        self.assertEqual(states, ["wrong", "wrong", "open", "no numbers"])

    def test_number_asked_works_in_both_directions(self):
        ideas = [number(3), number(1), {"values": {"p": [1, "W", "x"]}, "ideal": "p", "estimate": "p"}]
        self.assertEqual([i["state"] for i in result(*ideas, need=2)["ideas"]], ["works", "short", "impossible"])
        self.assertEqual([i["state"] for i in result(*ideas, need=2, better="min")["ideas"]], ["short", "works", "works"])

    def test_largest_loss_and_things_that_are_not_losses(self):
        for better, without in (("max", {"small": 11, "large": 15, "none": 9}), ("min", {"small": 9, "large": 5, "none": 11})):
            r = result(number(10, without=without), better=better)["ideas"][0]
            self.assertEqual([c for c, _ in r["losses"]], ["large", "small", "none"])
            self.assertIn("without none it would be worse", " ".join(r["notes"]))
        text = outcome.explain(outcome.normalize(spec(number(10, without={"leak": 15}))), result(number(10, without={"leak": 15})))
        self.assertIn("ATTACK NOW: leak", text)

    def test_only_what_the_best_ideas_share_is_shown(self):
        r = result(number(5, assumes=["Steady.", "one piece"]), number(4, assumes=["steady"]), number(3, assumes=["steady", "rigid"]), number(1, assumes=["pulsed"]))
        self.assertEqual(r["everyone_assumes"], ["steady"])
        self.assertEqual(result(number(5, assumes=["steady"]))["everyone_assumes"], [])

    def test_ordinary_rival_counts_even_if_it_misses_the_number(self):
        low = {"values": {"p": [1, "W", "x"]}, "ideal": "p", "estimate": "p", "ordinary": True}
        r = result(low, number(3), need=2)
        self.assertTrue(r["has_ordinary_rival"])
        self.assertEqual(r["against_ordinary"]["gain"], 2)

    def test_same_principle_twice(self):
        r = result(number(1, effects=["evaporation"], carrier="phase"), number(2, effects=["evaporation"], carrier="phase"), number(3))
        self.assertEqual(r["same_principle"], [["idea 0", "idea 1"]])

    def test_floor(self):
        s = spec(number(10), better="min")
        s["outcome"]["floor"] = {"value": 2, "law": "test"}
        self.assertEqual(outcome.run(s)["result"]["times_from_floor"], 5)

    def test_every_bad_idea_is_named_at_once(self):
        with self.assertRaises(ValueError) as caught:
            outcome.normalize(spec({"how": ""}, {"lens": "other"}, {"values": {"a": [1, "zorks", "x"]}}, {"effects": ["magic"]}))
        for n in range(4):
            self.assertIn(f"idea {n}:", str(caught.exception))

    def test_bad_outcomes_are_refused(self):
        good = spec()
        for change in ({"gives": []}, {"gives": ["love"]}, {"want": ""}, {"extra": 1}, {"floor": 3}, {"metric": {"name": "a", "unit": "W"}},
                       {"metric": {"name": "a", "unit": "zorks", "better": "max"}}, {"metric": {"name": "a", "unit": "W", "better": "max", "need": float("nan")}}):
            with self.assertRaises(ValueError, msg=str(change)):
                outcome.normalize({"outcome": good["outcome"] | change})
        for bad in (None, [], {"ideas": []}, {"outcome": good["outcome"], "ideas": 3}):
            with self.assertRaises(ValueError):
                outcome.normalize(bad)


class CardTests(unittest.TestCase):
    def test_no_card_comes_twice_and_all_are_dealt(self):
        s = outcome.normalize(example() | {"ideas": []})
        dealt = [c["effect"] for n in range(1, 40) for c in outcome.cards(s, n)]
        allowed = [e for e in outcome.EFFECTS.values() if not set(e["needs"]) & {"power", "moving_parts"}]
        self.assertEqual(len(dealt), len(set(dealt)))
        self.assertEqual(set(dealt), {e["id"] for e in allowed})
        self.assertIn("No cards left", outcome.show(outcome.cards(s, 90)))

    def test_used_effects_are_left_out(self):
        self.assertFalse({"evaporation", "radiative_cooling"} & {c["effect"] for n in range(1, 9) for c in outcome.cards(outcome.normalize(example()), n)})

    def test_a_hand_mixes_kinds_and_repeats_with_the_same_seed(self):
        s = outcome.normalize(example())
        hand = outcome.cards(s, 1, 3)
        self.assertEqual(hand, outcome.cards(s, 1, 3))
        self.assertGreaterEqual(len({outcome.EFFECTS[c["effect"]]["carrier"] for c in hand}), 6)


class CommandTests(unittest.TestCase):
    def test_artifact_is_verified_and_a_changed_one_is_not(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as printed, contextlib.redirect_stderr(io.StringIO()):
            out = Path(folder, "ideas.json")
            self.assertEqual(outcome.main(["run", str(TEMPLATE), "--out", str(out)]), 0)
            self.assertEqual(outcome.main(["verify", str(out)]), 0)
            artifact = json.loads(out.read_text(encoding="utf-8"))
            changed = copy.deepcopy(artifact)
            changed["result"]["ranking"].reverse()
            out.write_text(json.dumps(changed), encoding="utf-8")
            self.assertEqual(outcome.main(["verify", str(out)]), 1)
            for command in ("look", "cards"):
                self.assertEqual(outcome.main([command, str(TEMPLATE)]), 0)
            self.assertEqual(outcome.main(["words"]), 0)
            self.assertEqual(outcome.main(["cards", str(TEMPLATE), "--hand", "0"]), 2)
        self.assertIn("TEST NEXT", printed.getvalue())


if __name__ == "__main__":
    unittest.main()
