import copy
import itertools
import json
import random
import unittest
from fractions import Fraction
from pathlib import Path

from tools import ufd_matter as tool

ROOT = Path(__file__).resolve().parent.parent


def case(own=-2.0, **more):
    return {"candidate": {"formula": "NaCl", "energies": {"a": own}}, "margin": 0.01,
            "rivals": [{"formula": "Na", "energies": {"a": -1}}, {"formula": "Cl2", "energies": {"a": -1.5}}], **more}


class MatterTests(unittest.TestCase):
    def test_formulas(self):
        self.assertEqual(tool.atoms("Ba4Ca(IO6)2"), {"Ba": 4, "Ca": 1, "I": 2, "O": 12})
        self.assertEqual(tool.atoms("Ca3(Al(OH)4)2"), {"Ca": 3, "Al": 2, "O": 8, "H": 8})
        self.assertEqual(tool.reduced("Na2Cl2"), tool.reduced("ClNa"))
        for bad in ("", "Na(", "Na)", "2Na", "()", "na", "Na0", "Na1.5", "(Na))", None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                tool.atoms(bad)

    def test_verdicts(self):
        self.assertAlmostEqual(tool.run(case())["methods"]["a"]["ev_per_atom_against_best_mixture"], -0.75)
        for own, verdict in ((-2.0, "stable, tests missing"), (-1.255, "weak"), (-1.25, "refuted"), (-1.0, "refuted")):
            self.assertEqual(tool.run(case(own))["verdict"], verdict)
        passed = dict.fromkeys(("other_structures", "vibrations", "heat", "second_method", "novelty"), {"passed": True})
        self.assertEqual(tool.run(case(tests=passed))["verdict"], "candidate")
        self.assertEqual(tool.run(case(tests={**passed, "heat": {"passed": False}}))["verdict"], "refuted")
        self.assertEqual(tool.run({**case(), "rivals": [{"formula": "Na", "energies": {"a": -1}}]})["verdict"], "undecided")

    def test_one_method_is_enough_to_refute(self):
        c = case()
        c["candidate"]["energies"]["b"] = -1.0
        for r in c["rivals"]:
            r["energies"]["b"] = -1.2
        self.assertEqual(tool.run(c)["verdict"], "refuted")

    def test_another_structure_of_the_same_formula(self):
        c = case()
        c["rivals"].append({"formula": "ClNa", "energies": {"a": -2.1}})
        with self.assertRaises(ValueError):
            tool.run(c)
        c["rivals"][-1]["structure"] = "cubic"
        self.assertEqual(tool.run(c)["verdict"], "refuted")
        c["rivals"][-1]["energies"]["a"] = -1.9
        self.assertEqual(tool.run(c)["verdict"], "stable, tests missing")

    def test_lowest_mixture_against_every_vertex(self):
        """The best mixture is a vertex, so trying every set of phases by hand must give the same energy."""
        rng = random.Random(5)
        for _ in range(60):
            target = {e: rng.randint(1, 5) for e in "ABC"}
            phases = [({e: 1}, Fraction(-rng.randint(0, 9))) for e in "ABC"]
            for _ in range(7):
                p = {e: rng.randint(0, 4) for e in "ABC"}
                p = {e: k for e, k in p.items() if k} or {"A": 1}
                phases.append((p, Fraction(-rng.randint(0, 60), rng.randint(1, 3))))
            best = min(e for e in (self.vertex(target, trio) for trio in itertools.combinations(phases, 3)) if e is not None)
            energy, amounts, prices = tool.lowest(target, phases)
            self.assertEqual(energy, best)
            self.assertTrue(all(sum(prices[x] * k for x, k in p.items()) <= e for p, e in phases))
            self.assertEqual(sum(prices[x] * k for x, k in target.items()), energy)

    @staticmethod
    def vertex(target, trio):
        def det(m):
            return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                    + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
        A = [[Fraction(p.get(e, 0)) for p, _ in trio] for e in "ABC"]
        whole = det(A)
        if not whole:
            return None
        x = [det([[target[e] if k == j else A[i][k] for k in range(3)] for i, e in enumerate("ABC")]) / whole for j in range(3)]
        return sum(v * e for v, (_, e) in zip(x, trio)) if min(x) >= 0 else None

    def test_mixture_without_every_pure_element(self):
        """No price can be read for an element alone, and the proof must still hold."""
        c = {"candidate": {"formula": "ABC2".replace("A", "Na").replace("B", "K").replace("C", "Cl"), "energies": {"a": -1.6}},
             "rivals": [{"formula": "NaCl", "energies": {"a": -1.5}}, {"formula": "KCl", "energies": {"a": -1.5}}, {"formula": "K", "energies": {"a": -9}}]}
        found = tool.run(c)
        self.assertEqual(found["methods"]["a"]["verdict"], "stable")
        artifact = {"schema": tool.SCHEMA, "case": c, "case_sha256": tool._digest(c), "result": found}
        self.assertEqual(tool.verify(artifact), [])

    def test_verify_finds_changes(self):
        raw = json.loads((ROOT / "templates" / "matter.example.json").read_text(encoding="utf-8"))
        good = {"schema": tool.SCHEMA, "case": raw, "case_sha256": tool._digest(raw), "result": tool.run(raw)}
        self.assertEqual(tool.verify(json.loads(json.dumps(good))), [])
        name = next(iter(good["result"]["methods"]))
        changes = {"exact": "-1", "best_mixture": [], "prices": {e: "0" for e in good["result"]["methods"][name]["prices"]}}
        for key, value in changes.items():
            bad = copy.deepcopy(good)
            bad["result"]["methods"][name][key] = value
            with self.subTest(key=key):
                self.assertTrue(tool.verify(bad))
        bad = copy.deepcopy(good)
        bad["case"]["candidate"]["energies"][name] -= 1
        self.assertTrue(tool.verify(bad))
        bad = copy.deepcopy(good)
        bad["result"]["verdict"] = "discovery"
        self.assertTrue(tool.verify(bad))

    def test_swaps(self):
        raw = {"ions": {"1": ["Na", "K"], "-1": ["Cl", "Br"]}, "known": ["NaCl", "BrK"], "templates": [{"formula": "NaCl", "charges": {"Na": 1, "Cl": -1}}]}
        found = tool.swaps(raw)
        self.assertEqual([x["formula"] for x in found["new"]], ["KCl", "NaBr"])
        self.assertEqual((found["tried"], found["already_known"]), (4, 1))
        raw["templates"][0]["charges"]["Na"] = 2
        with self.assertRaises(ValueError):
            tool.swaps(raw)


if __name__ == "__main__":
    unittest.main()
