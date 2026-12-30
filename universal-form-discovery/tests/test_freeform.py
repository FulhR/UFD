import copy
import json
import math
import random
import unittest
from pathlib import Path

from tools import ufd_freeform as free

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "freeform.example.json"


def ideal(**changes):
    return {"law": "vacuum", "source": 1.25, "max_degree": 4, "starts": 3, "families": ["rings", "two-fold"]} | changes


class FieldTests(unittest.TestCase):
    def test_modes_are_gradients_without_divergence(self):
        h, point = 1e-4, (0.3, -0.5, 0.7)
        for mode in [m for l in range(1, 6) for m in free.vacuum_modes("free", l)]:
            jacobian = []
            for axis in range(3):
                up, down = ([v + s * (i == axis) for i, v in enumerate(point)] for s in (h, -h))
                jacobian.append([(a - b) / (2 * h) for a, b in zip(free.harmonic_gradient(mode, up), free.harmonic_gradient(mode, down))])
            self.assertAlmostEqual(sum(jacobian[i][i] for i in range(3)), 0, places=5)
            for i in range(3):
                for j in range(i):
                    self.assertAlmostEqual(jacobian[i][j], jacobian[j][i], places=5)

    def test_smooth_score_has_the_right_gradient(self):
        rng = random.Random(1)
        goal = free.vacuum_goal(free.vacuum_modes("free", 2) + free.vacuum_modes("free", 3), 1.0, 1.2, 60)
        c = [rng.gauss(0, 1) for _ in range(goal.size)]
        slope = goal.smooth(c, 20)[1]
        for k in range(goal.size):
            up, down = ([v + s * (i == k) for i, v in enumerate(c)] for s in (1e-6, -1e-6))
            self.assertAlmostEqual((goal.smooth(up, 20)[0] - goal.smooth(down, 20)[0]) / 2e-6, slope[k], places=5)

    def test_winding_matches_the_formula_of_a_loop_on_its_axis(self):
        a, b, t, u = 1.2, 1.3, 1.0, 1.1
        winding = free.Winding([(a, b, t, u)], 80)
        for z in (0.0, 0.5, 1.0):
            expected, n = 0.0, 40
            for i in range(n):
                for j in range(n):
                    r, s = a + (b - a) * (i + 0.5) / n, t + (u - t) * (j + 0.5) / n
                    radius, height = r * math.sin(s), r * math.cos(s)
                    current = r * (b - a) * (u - t) / n ** 2
                    expected += current * radius ** 2 / (2 * (radius ** 2 + (z - height) ** 2) ** 1.5)
            self.assertAlmostEqual(winding.field(max(z, 1e-7), [0.0])[0][0][0], expected, places=5)

    def test_certificate_is_below_the_samples_and_the_ceiling(self):
        modes, c = [(2, 0, False), (4, 0, False)], [0.6, -0.1]
        bound = free.certify(modes, c, 1.0, 1.25)["at_least"]
        dense = free.vacuum_goal(modes, 1.0, 1.25, 5001).score(c)
        self.assertLess(bound, dense)
        self.assertGreater(bound, dense - 0.005)
        # A field with no symmetry uses the same rule in two dimensions.
        modes, c = [(2, 0, False), (2, 2, True)], [0.6, 0.02]
        bound = free.certify(modes, c, 1.0, 1.25)["at_least"]
        dense = free.vacuum_goal(modes, 1.0, 1.25, 5000).score(c)
        self.assertLess(bound, dense)
        self.assertGreater(bound, dense - 0.1)


class EngineTests(unittest.TestCase):
    def test_it_finds_rings_beats_the_quadrupole_and_stays_below_the_ceiling(self):
        artifact = free.run(ideal())
        design = artifact["design"]
        self.assertEqual([m[0] for m in design["modes"]], [2, 4])
        self.assertGreater(design["certificate"]["at_least"], 0.59)
        self.assertLess(design["score"], design["ceiling"])
        self.assertEqual(free.verify(artifact), [])
        text = free.story(artifact)
        self.assertIn("Abandon", text)
        changed = copy.deepcopy(artifact)
        changed["design"]["score"] = 0.9
        self.assertTrue(free.verify(changed))
        changed = copy.deepcopy(artifact)
        changed["design"]["certificate"]["at_least"] += 0.01
        changed["sha256"] = free._digest({k: v for k, v in changed.items() if k != "sha256"})
        self.assertTrue(any("certificate" in issue for issue in free.verify(changed)))
        changed = {**artifact, "limits": "Proven optimum."}
        changed["sha256"] = free._digest({k: v for k, v in changed.items() if k != "sha256"})
        self.assertEqual(free.verify(changed), ["the stated limits were changed"])

    def test_refinement_removes_peaks_hidden_between_mesh_points(self):
        build = free.normalize_spec(json.loads(TEMPLATE.read_text(encoding="utf-8")))["build"]
        blocks, rng = free.coil_blocks(build, True), random.Random(0)
        goal, fine = (free.coil_goal(blocks, build, 1.0, True, 60, k) for k in (1, 2))
        score, c = free.fit(goal, 3, rng, steps=100)
        self.assertLess(fine.score(c), 0.97 * score)
        goal, c, added = free.refine(goal, fine, c, rng)
        self.assertGreater(added, 0)
        self.assertGreater(fine.score(c), 0.99 * goal.score(c))

    def test_table_law_chooses_sources_of_another_domain(self):
        # Steady heat flow in a plane: the gradient of log(distance) for heaters on a circle. The last one only
        # heats a point of its own, so it is useless.
        places = [(2 * math.cos(math.pi * k / 3), 2 * math.sin(math.pi * k / 3)) for k in range(6)]

        def flow(place, point):
            dx, dy = point[0] - place[0], point[1] - place[1]
            return [dx / (dx * dx + dy * dy), dy / (dx * dx + dy * dy)]
        circle = [(math.cos(math.pi * k / 12), math.sin(math.pi * k / 12)) for k in range(24)]
        artifact = free.run({"law": "table", "sources": [f"heater {k}" for k in range(7)], "starts": 3, "min_gain": 0.01,
                             "strong": [[flow(p, x) for x in circle] for p in places] + [[[0, 0]] * 24],
                             "limit": [[flow(p, (1.5 * x, 1.5 * y)) for x, y in circle] + [[0, 0]] for p in places]
                             + [[[0, 0]] * 24 + [[1, 0]]]})
        self.assertNotIn("heater 6", artifact["design"]["sources"])
        self.assertGreater(artifact["design"]["score"], artifact["steps"][0]["score"])
        self.assertEqual(free.verify(artifact), [])

    def test_field_can_be_forced_to_vanish(self):
        artifact = free.run({"law": "table", "sources": ["a", "b", "c"], "starts": 2, "zero": [[[1]], [[1]], [[0]]],
                             "strong": [[[1, 0]], [[0, 1]], [[0.1, 0]]], "limit": [[[1, 0]], [[0, 1]], [[1, 0]]]})
        c = dict(zip(artifact["design"]["sources"], artifact["design"]["coefficients"]))
        self.assertAlmostEqual(c.get("a", 0) + c.get("b", 0), 0, places=8)

    def test_limit_that_can_vanish_is_reported(self):
        with self.assertRaisesRegex(ValueError, "limit points"):
            free.run({"law": "table", "sources": ["a", "b"], "starts": 1, "strong": [[[1]], [[0.5]]], "limit": [[[1]], [[1]]]})

    def test_invalid_specifications_are_rejected(self):
        for change in ({"law": "magic"}, {"source": 0.5}, {"max_degree": 99}, {"families": ["none"]}, {"extra": 1},
                       {"starts": True}, {"build": {"outer": 1.2}}, {"build": {"outer": 2, "rows": 3}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                free.run(ideal(**change))


if __name__ == "__main__":
    unittest.main()
