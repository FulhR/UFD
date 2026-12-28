import contextlib
import io
import json
import math
import os
import tempfile
import unittest
from pathlib import Path

from tools import ufd_cancel
from tools import ufd_investigate as investigate
from tools import ufd_redteam as redteam
from tools import ufd_rivals as rivals

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"


def prices(d, mesh):
    """Revenue from falling prices with customers spread evenly from 0 to 1. The best n prices give n / (2n + 2)."""
    money = sold = 0.0
    for price in sorted((v[0] for _, v in d), reverse=True):
        money += price * (1 - price - sold)
        sold = 1 - price
    return money


def problem(**changes):
    return {"name": "prices", "parts": {"price": {"level": [0, 1]}}, "score": prices, "rivals": [[["price", {}]]], "most": 3} | changes


def lens(d, mesh):
    """Best with a = 0.9, b = 0.4 and c = 0.7. The usual c = 0 hides it."""
    if len(d) != 1:
        raise ValueError("one lens")
    a, b, c = d[0][1]
    return 2 - (a - 0.9) ** 2 - (b - 0.4) ** 2 - (c - 0.7) ** 2


try:
    import scipy  # noqa: F401
except ImportError:
    scipy = None


def corner(d, mesh):
    """Largest min(x + y, 2 x) inside a disc and below a line: the summit is where three limits meet, at x = y = 0.6."""
    values, rules = corner_terms(d, mesh)
    return min(values) / (1 + 1000 * sum(max(0.0, -r) for r in rules))


def corner_terms(d, mesh):
    if len(d) != 1:
        raise ValueError("one point")
    x, y = d[0][1]
    return [x + y, 2 * x], [0.72 - x * x - y * y, 1.8 - 2 * x - y]


def ring_errors(d, mesh):
    """Relative error of the field of some rings at points of their axis."""
    def field(z):
        return sum(r * r / (r * r + (z - at) ** 2) ** 1.5 for _, (r, at) in d)
    middle = field(0.0)
    return [field(side * 0.3 * i / (4 * mesh)) / middle - 1 for side in (1, -1) for i in range(1, 4 * mesh + 1)]


def rings(**changes):
    return {"name": "rings", "parts": {"ring": {"radius": [0.5, 1.5], "place": [-1.5, 1.5]}}, "errors": ring_errors, "most": 4, "numbers": 3,
            "score": lambda d, mesh: -math.log10(max(map(abs, ring_errors(d, mesh))) + 1e-9), "rivals": [[["ring", {}], ["ring", {"radius": "=1", "place": "~1"}]]]} | changes


class ErrorsTests(unittest.TestCase):
    def test_the_errors_lead_to_the_helmholtz_pair(self):
        space = rivals.Space(rings(meshes=[8]), 1)
        value, u = space.patrol(space.rivals[0], None, 1500, 1.0)
        (_, (radius, place)), _ = space.place(space.rivals[0], u)
        self.assertAlmostEqual(abs(place) / radius, 0.5, delta=0.02)
        self.assertLessEqual(space.used, 1500)

    def test_many_errors_are_cancelled_from_random_points(self):
        space = rivals.Space(rings(meshes=[4]), 1)
        value, _ = space.patrol(space.read([["ring", {}]] * 4), None, 8000, 1.0)
        self.assertGreater(value, 4.5)

    def test_errors_and_terms_exclude_each_other(self):
        with self.assertRaises(ValueError):
            rivals.Space(rings(terms=corner_terms))

    def test_errors_that_fail_leave_the_point_as_it_was(self):
        def broken(d, mesh):
            raise ValueError("not allowed")
        space = rivals.Space(rings(errors=broken), 1)
        start = [0.5, 0.9]
        self.assertEqual(space.ridge(space.rivals[0], start, 100)[1], start)

    def test_the_largest_error_gets_smaller_than_with_least_squares(self):
        # A line against x squared at 0, 0.1 ... 1: the largest error of the best line is 1/8, and least squares leaves more
        def errors(u):
            return [u[0] * x + (u[1] - 0.5) - x * x for x in (i / 10 for i in range(11))]
        seen = []
        ufd_cancel.cancel(errors, [0.2, 0.9], 400, seen.append)
        self.assertAlmostEqual(min(max(map(abs, errors(u))) for u in seen), 0.12, delta=0.006)


class RepeatTests(unittest.TestCase):
    def test_a_pair_is_repeated_with_its_own_ties(self):
        space = rivals.Space(rings(), 1)
        found = {space.tidy(c)[0] for name, c in space.changes(space.rivals[0]) if name.startswith("repeat")}
        two = space.read([["ring", {}], ["ring", {"radius": "=1", "place": "~1"}], ["ring", {"radius": "=1"}], ["ring", {"radius": "=1", "place": "~3"}]])
        apart = space.read([["ring", {}], ["ring", {"radius": "=1", "place": "~1"}], ["ring", {}], ["ring", {"radius": "=3", "place": "~3"}]])
        self.assertIn(two, found)
        self.assertIn(apart, found)

    def test_two_pairs_of_one_radius_are_also_two_groups(self):
        space = rivals.Space(rings(most=6), 1)
        two = space.read([["ring", {}], ["ring", {"radius": "=1", "place": "~1"}], ["ring", {"radius": "=1"}], ["ring", {"radius": "=1", "place": "~3"}]])
        self.assertEqual(sorted(map(len, rivals._groups(list(two)))), [2, 2, 4])


@unittest.skipUnless(scipy, "needs SciPy")
class TermsTests(unittest.TestCase):
    def problem(self, **changes):
        return {"name": "corner", "parts": {"point": {"x": [0, 1], "y": [0, 1, 0]}}, "score": corner, "terms": corner_terms, "rivals": [[["point", {"y": 0}]]]} | changes

    def test_the_corner_of_the_rules_is_reached(self):
        found = rivals.hunt(self.problem(), 5000)
        self.assertAlmostEqual(found["strongest"]["score"], 1.2, places=5)

    def test_terms_that_do_not_match_the_score_are_refused(self):
        with self.assertRaises(ValueError):
            rivals.hunt(self.problem(terms=lambda d, mesh: ([1.0], [1.0])), 5000)

    def test_terms_that_fail_are_not_hidden(self):
        def broken(d, mesh):
            raise ValueError("a mistake in the terms")
        with self.assertRaises(ValueError):
            rivals.hunt(self.problem(terms=broken), 5000)

    def test_a_broken_rule_is_repaired(self):
        space = rivals.Space(self.problem(), 1)
        layout = space.read([["point", {}]])
        value, _ = space.ridge(layout, [0.99, 0.99], 400)
        self.assertGreater(value, 1.19)

    @unittest.skipUnless(hasattr(os, "fork"), "a copy of the process needs fork")
    def test_a_crash_of_the_library_loses_only_one_trip(self):
        space = rivals.Space(self.problem(), 1)
        layout = space.rivals[0]
        space.guard, space._minimize = True, lambda *a, **k: os._exit(139)
        value, u = space.ridge(layout, [0.5], 50)
        self.assertEqual((u, space.crashes, space.used), ([0.5], 1, 50))
        self.assertEqual(value, space.score(space.place(layout, u)))

    @unittest.skipUnless(hasattr(os, "fork"), "a copy of the process needs fork")
    def test_a_copy_of_the_process_gives_the_same(self):
        found = []
        for guard in (False, True):
            space = rivals.Space(self.problem(), 1)
            space.guard = guard
            found.append((*space.ridge(space.rivals[0], [0.5], 200), space.used))
        self.assertEqual(*found)
        with self.assertRaises(rivals.TermsError):
            rivals.apart(lambda: (_ for _ in ()).throw(rivals.TermsError("wrong")))

    def test_the_versions_that_can_crash(self):
        self.assertEqual([rivals.guarded(v) for v in ("1.15.3", "1.16.0", "1.18.1", "1.19.0")], [False, hasattr(os, "fork"), hasattr(os, "fork"), False])


class OppositePartsTests(unittest.TestCase):
    """The best simple design has a number shared by two kinds of part."""
    PARTS = {"up": {"size": [0, 1], "place": [-1, 1]}, "down": {"size": [0, 1], "place": [-1, 1]}}

    @staticmethod
    def score(d, mesh):
        up, down = [v for k, v in d if k == "up"], [v for k, v in d if k == "down"]
        if len(up) != 1 or len(down) != 1:
            return 0.0
        return 1 - (up[0][0] - 0.37) ** 2 - (down[0][0] - 0.37) ** 2 - (up[0][1] - 0.61) ** 2 - (down[0][1] + 0.61) ** 2

    def test_two_kinds_share_and_mirror_their_numbers(self):
        found = rivals.hunt({"name": "opposite", "parts": self.PARTS, "score": self.score, "numbers": 2, "rivals": [[["up", {}]]],
                              "design": [("up", [0.4, 0.6]), ("down", [0.3, -0.7])]}, 20_000)
        self.assertAlmostEqual(found["strongest"]["score"], 1, places=6)

    def test_different_bounds_are_not_shared(self):
        parts = {"up": self.PARTS["up"], "down": {"size": [0, 2], "place": [-1, 1]}}
        space = rivals.Space({"name": "opposite", "parts": parts, "score": self.score, "rivals": [[["up", {}]]]})
        self.assertEqual(space.twins["up", "down"], [None, 1])

    def test_a_chain_of_ties_gives_the_family_that_it_says(self):
        space = rivals.Space({"name": "opposite", "parts": self.PARTS, "score": self.score, "rivals": [[["up", {}]]]}, 1)
        for _ in range(50):
            layout, u = rivals._chain(space, [("up", [0.37, 0.805]), ("down", [0.37, 0.195])], 2)
            self.assertEqual((rivals.size(layout), len(u)), (2, 2))
            self.assertTrue(all(0 <= v <= 1 for v in u))


class RivalTests(unittest.TestCase):
    def test_a_missing_count_of_parts_is_found(self):
        found = rivals.hunt(problem(), 20_000)
        self.assertTrue(found["missing"])
        self.assertAlmostEqual(found["given"]["score"], 1 / 4, places=6)
        self.assertAlmostEqual(found["strongest"]["score"], 3 / 8, places=6)
        self.assertTrue(found["closed"])

    def test_numbers_left_at_their_usual_value_are_freed(self):
        parts = {"lens": {"a": [0, 1], "b": [0, 1], "c": [-1, 1, 0]}}
        found = rivals.hunt({"name": "lens", "parts": parts, "score": lens, "rivals": [[["lens", {"c": 0}]]]}, 5000)
        self.assertTrue(found["missing"])
        self.assertAlmostEqual(found["strongest"]["score"], 2, places=6)
        self.assertEqual([row["numbers"] for row in found["front"]][-1], 3)

    def test_nothing_is_reported_when_nothing_is_missing(self):
        found = rivals.hunt(problem(score=lambda d, mesh: max(prices([p], mesh) for p in d)), 5000)
        self.assertFalse(found["missing"])
        self.assertIsNone(found["simplest"])

    def test_the_limit_of_free_numbers_is_kept(self):
        found = rivals.hunt(problem(most=5, numbers=2), 6000)
        self.assertTrue(all(row["numbers"] <= 2 for row in found["front"]))
        self.assertLess(found["strongest"]["score"], 5 / 12 + 1e-9)

    def test_a_design_is_simplified_into_a_rival(self):
        design = [("price", [v]) for v in (0.8, 0.6, 0.4, 0.2)]
        found = rivals.hunt(problem(most=4, numbers=2, design=design), 6000)
        self.assertEqual(found["simplified"][0]["numbers"], 4)
        self.assertAlmostEqual(found["simplified"][0]["score"], 0.4, places=9)
        self.assertAlmostEqual(found["strongest"]["score"], 0.4, places=5)  # two pairs of mirrored prices are enough

    def test_a_design_that_breaks_a_rule_is_not_simplified(self):
        def score(d, mesh):
            if len(d) > 3:
                raise ValueError("three prices at most")
            return prices(d, mesh)
        found = rivals.hunt(problem(score=score, design=[("price", [v]) for v in (0.8, 0.6, 0.4, 0.2)]), 5000)
        self.assertEqual(found["simplified"], [])
        self.assertTrue(found["missing"])

    def test_an_advantage_of_a_coarse_mesh_is_not_a_better_rival(self):
        def score(d, mesh):
            return prices(d[:1], mesh) + (0.5 * (len(d) - 1) if mesh == 1 else 0)
        self.assertFalse(rivals.hunt(problem(score=score, meshes=[1, 4]), 5000)["missing"])

    def test_equal_families_have_one_form(self):
        space = rivals.Space({"name": "x", "parts": {"p": {"a": [0, 1], "b": [0, 1]}}, "score": lambda d, m: 1.0, "rivals": [[["p", {}]]]})
        one = space.read([["p", {}], ["p", {"a": "~1", "b": "=1"}]])
        other = space.read([["p", {"b": 0.5}], ["p", {}]])
        self.assertEqual(rivals.canonical(one, False), rivals.canonical(tuple(reversed(one)), False))
        self.assertEqual((rivals.size(one), rivals.size(other)), (2, 3))
        parts = space.place(one, [0.2, 0.7])
        self.assertAlmostEqual(parts[0][1][0] + parts[1][1][0], 1)
        for layout in (one, other):
            self.assertEqual(space.read(investigate.space_spec(space, layout)), layout)

    def test_new_numbers_start_from_the_part_that_they_come_from(self):
        space = rivals.Space(problem(most=4))
        layout = space.read([["price", {}], ["price", {"level": "~1"}]])
        for name, changed in space.changes(layout):
            new, origin = space.tidy(changed)
            if name == "split price":
                values = space.place(new, space.starts(new, layout, [0.2], origin, 1)[0])
                self.assertEqual(sorted(round(v[0], 6) for _, v in values) in ([0.2, 0.2, 0.8], [0.2, 0.8, 0.8]), True)

    def test_wrong_problems_are_rejected(self):
        for change in ({"extra": 1}, {"rivals": [[["cost", {}]]]}, {"rivals": [[["price", {"level": 7}]]]}, {"rivals": [[["price", {"level": "=1"}]]]},
                       {"parts": {"price": {"level": [1, 1]}}}, {"score": lambda d, mesh: math.nan}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                rivals.hunt(problem(**change), 2000)
        with self.assertRaises(ValueError):
            rivals.hunt(problem(), 10)

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as text, contextlib.redirect_stderr(io.StringIO()):
            out, path = Path(folder) / "r.json", str(TEMPLATES / "rivals.example.py")
            self.assertEqual(rivals.main([path, "--out", str(out), "--budget", "20000"]), 1)
            self.assertTrue(json.loads(out.read_text(encoding="utf-8"))["missing"])
            self.assertIn("a kind of rival was missing", text.getvalue())
            self.assertEqual(rivals.main([path, "--out", str(out)]), 2)


class RedTeamFamilyTests(unittest.TestCase):
    def test_the_red_team_reports_a_missing_kind(self):
        case = {"name": "three prices", "claim": 0.5, "design": [0.75, 0.5, 0.25], "rival": [0.5], "rival_bounds": [[0, 1]],
                "design_score": lambda d, mesh: prices([("price", [v]) for v in d], mesh), "rival_score": lambda r, mesh: prices([("price", r)], mesh)}
        self.assertIn("families", redteam.audit(case, budget=400)["not_checked"])
        report = redteam.audit(case | {"families": problem(), "families_budget": 5000}, budget=400)
        self.assertEqual((report["errors"], report["verdict"]), (["families"], "refuted"))
        self.assertAlmostEqual(report["gain_left"], 0, places=5)


class InvestigationTests(unittest.TestCase):
    def field(self, **changes):
        known = [{"name": "one price", "compute": lambda: prices([("price", [0.5])], 1), "value": 0.25, "tolerance": 1e-9}]
        return {"name": "shop", "questions": [
            {"name": "wrong program", "problem": problem(), "published": [known[0] | {"value": 0.3}]},
            {"name": "nothing to win", "problem": problem(score=lambda d, mesh: max(prices([p], mesh) for p in d)), "published": known},
            {"name": "five prices", "problem": problem(most=5, numbers=1), "published": known, "samples": [], "rules": []} | changes]}

    def test_it_chooses_searches_audits_and_concludes(self):
        saved = {}
        r = investigate.investigate(self.field(), 40_000, 0, lambda name, value: saved.update({name: value}))
        self.assertEqual((r["question"], r["conclusion"]), ("five prices", "advantage"))
        # Five prices give 5/12. The best with one free number, two mirrored ones, gives 1/3.
        self.assertGreater(r["gain"], 0.01)
        self.assertLessEqual(r["gain"], 0.25 + 1e-6)
        self.assertEqual(r["protocol"], saved["protocol"])
        self.assertFalse(next(e for e in r["log"] if e["question"] == "wrong program")["kept"])
        self.assertIn("Conclusion: advantage", investigate.explain(r))

    def test_no_advantage_when_a_simple_rival_is_as_good(self):
        r = investigate.investigate({"name": "shop", "questions": self.field()["questions"][1:2]}, 30_000)
        self.assertEqual((r["conclusion"], r["gain"]), ("no advantage", 0.0))

    def test_new_data_can_come_from_a_function(self):
        asked = []

        def samples(k):
            asked.append(k)
            return {"name": f"day {k}", "score": lambda d: prices(d, 1) * (1 + 0.01 * math.sin(k + 1))}
        r = investigate.investigate(self.field(samples=samples, samples_budget=16), 40_000)
        self.assertEqual(r["conclusion"], "advantage")
        self.assertGreaterEqual(len(set(asked)), 8)
        self.assertLess(max(asked), 16)

    def test_a_search_that_does_not_reach_the_rival_decides_nothing(self):
        def needle(d, mesh):  # a hidden summit that only the given rival knows
            return 2.0 if any(abs(v[0] - 0.123456789) < 1e-9 for _, v in d) else prices(d, mesh)
        only = [{"name": "needle", "problem": problem(score=needle, rivals=[[["price", {"level": 0.123456789}]]], numbers=1)}]
        r = investigate.investigate({"name": "shop", "questions": only}, 20_000)
        self.assertEqual(r["conclusion"], "undecided")
        self.assertIn("from nothing", r["why"])

    def test_a_coarse_mesh_that_is_fooled_is_left(self):
        question = {"name": "prices", "problem": problem(meshes=[1, 4, 16], score=lambda d, mesh: prices(d, mesh) + (0.1 if mesh == 1 and len(d) > 2 else 0))}
        fair, poor = [("price", [0.5])], [("price", [level]) for level in (0.2, 0.5, 0.7)]
        self.assertIsNone(investigate._finer(question, [fair]))
        self.assertEqual(investigate._finer(question, [poor])["problem"]["meshes"], [4, 4, 16])
        self.assertEqual(question["problem"]["meshes"], [1, 4, 16])

    def test_an_impossible_design_leaves_the_question_open(self):
        r = investigate.investigate(self.field(build=[{"name": "two labels", "margin": lambda d: 2 - len(d)}]), 40_000)
        self.assertEqual(r["conclusion"], "undecided")
        self.assertIn("build", r["why"])

    def test_a_gain_that_changes_with_the_mesh_is_measured_on_the_finest(self):
        def score(d, mesh):  # each different price beyond the second scores more on coarse meshes than on the finest one
            return prices(d, mesh) + max(0, len({round(v[0], 6) for _, v in d}) - 2) * (0.05 if mesh < 16 else 0.01)
        r = investigate.investigate(self.field(problem=problem(most=5, numbers=1, score=score, meshes=[1, 4, 16])), 60_000)
        self.assertTrue(any(e["step"] == "mesh" for e in r["log"]))
        self.assertNotEqual(r["conclusion"], "undecided")
        design = [("price", v) for _, v in r["design"]]
        self.assertAlmostEqual(r["gain"], score(design, 16) / r["rival"]["score"] - 1, places=6)

    def test_wrong_programs_stop_it(self):
        r = investigate.investigate({"name": "shop", "questions": self.field()["questions"][:1]}, 30_000)
        self.assertEqual(r["conclusion"], "undecided")
        self.assertIn("Undecided", investigate.explain(r))
        for wrong in ({"name": "x"}, {"name": "x", "questions": []}, {"name": "x", "questions": [{"name": "y"}]}):
            with self.assertRaises(ValueError):
                investigate.investigate(wrong)

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            out, path = Path(folder) / "study", str(TEMPLATES / "investigate.example.py")
            self.assertEqual(investigate.main([path, "--out", str(out), "--budget", "40000"]), 0)
            protocol, report = (json.loads((out / f"{n}.json").read_text(encoding="utf-8")) for n in ("protocol", "report"))
            self.assertEqual(protocol, report["protocol"])
            self.assertIn("Conclusion", (out / "report.md").read_text(encoding="utf-8"))
            self.assertEqual(investigate.main([path, "--out", str(out)]), 2)

class SymmetricFamiliesTests(unittest.TestCase):
    def problem(self, score):
        numbers = {"place": [-1, 1], "size": [0, 1]}
        return {"name": "pairs", "parts": {"plus": numbers, "minus": numbers}, "rivals": [[["plus", {}]]], "numbers": 2, "most": 4, "score": score}

    def test_the_list_has_repeated_and_opposite_pairs_and_respects_the_limits(self):
        space = rivals.Space(self.problem(lambda design, mesh: 0.0))
        found = rivals.orbits(space, 2)
        self.assertEqual(len(found), len(set(found)))
        self.assertTrue(all(rivals.size(f) <= 2 and len(f) <= 4 for f in found))
        slots, turned = (("free", 0), ("free", 1)), (("mirror", 0), ("free", 1))
        self.assertIn(rivals.canonical((("plus", slots),) * 2 + (("minus", turned),) * 2, False), found)

    def test_it_finds_two_copies_facing_two_opposite_ones(self):
        def score(design, mesh):
            wanted = {"plus": 0.4, "minus": -0.4}
            count = {k: sum(kind == k for kind, _ in design) for k in wanted}
            return -sum(abs(count[k] - 2) for k in wanted) - sum((v[0] - wanted[k]) ** 2 + (v[1] - 0.3) ** 2 for k, v in design)
        row = rivals.symmetric(rivals.Space(self.problem(score), 1), 20_000)
        self.assertGreater(row["score"], -1e-3)
        self.assertEqual(row["numbers"], 2)


if __name__ == "__main__":
    unittest.main()
