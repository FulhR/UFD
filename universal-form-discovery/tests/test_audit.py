import ast
import contextlib
import copy
import io
import json
import random
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path
from unittest import mock

from tools import ufd_audit as audit, ufd_solve as engine

SQUARE = {"x": [-2, 2], "y": [-2, 2]}
DISK = "x**2 + y**2 <= 1"


def spec(variables, constraints=(), **changes):
    return {"question": "Does a solution exist?", "domain": "test", "variables": variables,
            "constraints": list(constraints), "budget": 1024, **changes}


CASES = {
    "witness": spec(SQUARE, [DISK, "x + y >= 1.4"]),
    "tree": spec(SQUARE, [DISK, "x + y >= 1.42"]),
    "segment": spec({"x": [0, 2]}, ["x**2 == 2", "x < 1.5"]),
    "affine": spec(SQUARE, ["abs(x - y) <= 1", "x >= 1.5", "y < 0.25", "x*y <= 9"]),
    "linear optimum": spec(SQUARE, ["x + 2*y <= 2", "x == y"], maximize="3*x + y/2 - 1", tolerance="1/1000"),
    "optimum": spec(SQUARE, [DISK], minimize="x*y - x/(3 + y)", tolerance=0.05),
    "weights": spec(SQUARE, [DISK, "x + y >= 1.415"], budget=200),
    "undecided": spec(SQUARE, [DISK, "x + y >= 1.4143", "x*y <= 3"], budget=1),
}


def reseal(artifact):
    body = {k: v for k, v in artifact.items() if k != "artifact_sha256"}
    return dict(body, artifact_sha256=engine.sha256(body))


class AuditTests(unittest.TestCase):
    def test_shares_no_code_with_the_toolkit(self):
        source = Path(audit.__file__).read_text(encoding="utf-8")
        imported = set()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                imported |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add("." * node.level + (node.module or ""))
        self.assertEqual(imported, {"__future__", "argparse", "fractions", "hashlib", "json", "pathlib", "re", "sys"})

    def test_accepts_every_kind_of_certificate(self):
        statuses = {name: audit.audit(engine.solve(raw), raw)["status"] for name, raw in CASES.items()}
        self.assertEqual(statuses, {
            "witness": "feasible", "tree": "infeasible", "segment": "feasible", "affine": "infeasible",
            "weights": "infeasible", "linear optimum": "optimal", "optimum": "optimal", "undecided": "undecided"})

    def test_rejects_false_claims_even_with_a_valid_hash(self):
        solved = {name: engine.solve(raw) for name, raw in CASES.items()}

        def rejected(name, change):
            broken = copy.deepcopy(solved[name])
            change(broken, broken["certificate"])
            with self.subTest(case=name), self.assertRaises(audit.Rejected):
                audit.audit(reseal(broken))

        def status(value):
            return lambda a, c: a.update(status=value, outcome=engine.OUTCOME[value])

        rejected("witness", lambda a, c: c.update(witness=["2", "2"]))
        rejected("witness", status("infeasible"))
        rejected("tree", lambda a, c: c.update(tree=[]))
        rejected("tree", lambda a, c: c.update(tree=c["tree"][:-1]))
        rejected("tree", status("feasible"))
        rejected("tree", lambda a, c: a["spec"].update(constraints=[DISK]))
        used = solved["weights"]["certificate"]["weights"]
        self.assertTrue(used)
        rejected("weights", lambda a, c: c.update(weights={k: {"0": "-1"} for k in used}))
        rejected("weights", lambda a, c: c.update(weights={k: {"7": "1"} for k in used}))
        rejected("weights", lambda a, c: a["spec"].update(constraints=[DISK, "x + y >= 1.41"]))
        rejected("segment", lambda a, c: c.update(segment=["0", "1"]))
        rejected("segment", lambda a, c: c.update(segment=[["0"], ["1"]]))
        rejected("affine", lambda a, c: c["affine"].update(multipliers=["0"] * len(c["affine"]["multipliers"])))
        rejected("affine", lambda a, c: c["affine"]["multipliers"].pop())
        rejected("linear optimum", lambda a, c: a.update(objective_bounds=["0", "0"]))
        rejected("optimum", lambda a, c: a.update(objective_bounds=[a["objective_bounds"][1]] * 2))
        rejected("undecided", status("infeasible"))
        with self.assertRaises(audit.Rejected):
            audit.audit(dict(solved["witness"], resumed=True))
        with self.assertRaises(audit.Rejected):
            audit.audit(solved["witness"], CASES["tree"])

    def test_finds_wrong_proofs_that_the_solver_accepts(self):
        """Put a mistake in the solver's own mathematics. It then confirms its own false proof."""
        enclose, slopes, value = engine.enclose, engine.slopes, engine.value

        def shrunk(node, box):
            found = enclose(node, box)
            if found is None or node[0] != "pow":
                return found
            return (found[0] + found[1]) / 2, found[1]

        def flat(node, box):
            return [(Q(0), Q(0))] * len(box)

        def shifted(node, x):
            return value(node, x) - (Q(1, 2) if node[0] == "-" else 0)

        possible = spec(SQUARE, [DISK, "x + y >= 1.4"])
        impossible = spec(SQUARE, [DISK, "x + y >= 1.5"])
        for name, fault, raw, wrong in (("enclose", shrunk, possible, "infeasible"),
                                        ("slopes", flat, possible, "infeasible"),
                                        ("value", shifted, impossible, "feasible")):
            with self.subTest(fault=name):
                with mock.patch.object(engine, name, fault):
                    artifact = engine.solve(raw)
                    engine.verify(artifact)
                self.assertEqual(artifact["status"], wrong)
                with self.assertRaises(audit.Rejected):
                    audit.audit(artifact)

    def test_expressions_agree_with_the_solver(self):
        rng = random.Random(5)

        def build(depth):
            if not depth or rng.random() < 0.2:
                return rng.choice(["x", "y", "2", "0.5", "1e-1", ".25"])
            a, b = build(depth - 1), build(depth - 1)
            return rng.choice([f"({a} + {b})", f"{a} - {b}", f"{a}*{b}", f"({a})/({b})", f"-{a}",
                               f"({a})**{rng.randrange(5)}", f"abs({a})", f"-({a})**2", f"{a} / -({b})"])

        for _ in range(400):
            text = build(4)
            mine, theirs = audit.Reader(text, ["x", "y"]).whole(), engine.parse(text, ["x", "y"])
            box = []
            for _ in "xy":
                box.append(tuple(sorted(Q(rng.randint(-9, 9), rng.randint(1, 4)) for _ in "ab")))
            found = audit.limits(mine, box)
            for _ in range(5):
                point = [p + (q - p) * Q(rng.randint(0, 6), 6) for p, q in box]
                try:
                    expected = engine.value(theirs, point)
                except ZeroDivisionError:
                    self.assertIsNone(found, text)
                    with self.assertRaises(ZeroDivisionError):
                        audit.at(mine, point)
                    continue
                self.assertEqual(audit.at(mine, point), expected, text)
                self.assertTrue(found is None or found[0] <= expected <= found[1], text)
        for text in ("x**y", "x**2**2", "x**-1", "x**17", "2x", "x y", "x//y", "abs", "z", "(x", "", "x.y", "1_0"):
            with self.subTest(text=text), self.assertRaises(audit.Rejected):
                audit.Reader(text, ["x", "y"]).whole()

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder:
            path, problem = Path(folder) / "a.json", Path(folder) / "p.json"
            path.write_text(json.dumps(engine.solve(CASES["witness"])), encoding="utf-8")
            for raw, code in ((CASES["witness"], 0), (CASES["tree"], 2)):
                problem.write_text(json.dumps(raw), encoding="utf-8")
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(audit.main([str(path), "--spec", str(problem)]), code)


if __name__ == "__main__":
    unittest.main()
