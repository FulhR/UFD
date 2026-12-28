"""Faults found by reviewing the whole structure, each one reproduced before it was corrected."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from tools import ufd, ufd_audit, ufd_freeform, ufd_lock, ufd_solve, ufd_workspace

ROOT = Path(__file__).resolve().parents[1]
jsonschema = importlib.util.find_spec("jsonschema")


def tool(script, *args):
    return subprocess.run([sys.executable, str(ROOT / "tools" / script), *map(str, args)], capture_output=True,
                          text=True, encoding="utf-8", check=False)


class AuditorTests(unittest.TestCase):
    """The auditor stored variables as integers, so `y*1` looked like y squared when y is the variable number 1."""

    def solved(self, constraints, variables):
        spec = {"question": "q", "domain": "d", "variables": variables, "constraints": constraints, "budget": 300}
        return spec, ufd_solve.solve(spec)

    def test_a_false_impossibility_is_rejected(self):
        for constraint, variables in (("y*1 <= 3", {"x": [0, 1], "y": [2, 3]}), ("0*x <= 1", {"x": [2, 3]}),
                                      ("(0+x)*(x+0) <= 9", {"x": [-3, 3]}), ("(x+1)*(x+y) <= 6", {"x": [0, 2], "y": [2, 3]})):
            with self.subTest(constraint=constraint):
                spec, artifact = self.solved([constraint], variables)
                self.assertEqual(artifact["status"], "feasible")
                ufd_audit.audit(artifact, spec)
                artifact.update(status="infeasible", outcome="refuted", certificate={
                    "witness": None, "segment": None, "tree": [-1], "affine": None})
                del artifact["artifact_sha256"]
                artifact["artifact_sha256"] = ufd_audit.digest(artifact)
                with self.assertRaises(ufd_audit.Rejected):
                    ufd_audit.audit(artifact, spec)

    def test_ranges_with_constants_equal_to_a_variable_number(self):
        box = [(ufd_audit.Fraction(2), ufd_audit.Fraction(3))] * 2
        for text, expected in (("x*0", (0, 0)), ("y*1", (2, 3)), ("1*y", (2, 3)), ("y*y", (4, 9)), ("(x-y)*(x-y)", (0, 1))):
            with self.subTest(text=text):
                self.assertEqual(ufd_audit.spread(ufd_audit.Reader(text, ["x", "y"]).whole(), box)[0], expected)

    def test_a_correct_impossibility_is_accepted(self):
        spec, artifact = self.solved(["x*x - x*0 < x + x", "-(x + x) == x**3"], {"x": [-1, 0]})
        self.assertEqual(artifact["status"], "infeasible")
        ufd_audit.audit(artifact, spec)


class FreeformVerifyTests(unittest.TestCase):
    def test_changed_numbers_are_noticed(self):
        artifact = ufd_freeform.run(json.loads((ROOT / "templates" / "freeform.example.json").read_text(encoding="utf-8")))
        self.assertEqual(ufd_freeform.verify(artifact), [])
        design, coils = artifact["design"], artifact["design"]["coils"]
        places = [(design, "score", "score"), (design["certificate"], "limit_at_most", "certificate, limit_at_most"),
                  (design["certificate"], "cells", "certificate, cells"), (design["anatomy"][0], "loss", "loss without"),
                  (coils, "classical", "coils, classical"), (coils, "worst_with_current_errors", "coils, worst"),
                  (coils["blocks"][0], "ampere_turns", "ampere-turns of winding 1"),
                  *((coils["real_units"], name, f"real units, {name}") for name in coils["real_units"])]
        for place, name, _ in places:
            place[name] = place[name] * 1.01 + 1
        artifact["sha256"] = ufd_freeform._digest({k: v for k, v in artifact.items() if k != "sha256"})
        issues = ufd_freeform.verify(artifact)
        for _, _, message in places:
            self.assertTrue(any(issue.startswith(message) for issue in issues), message)


class SharedFileTests(unittest.TestCase):
    """Several agents that write at once lost claims without a warning and broke the chain of the ledger."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "study"

    def together(self, call, count=16):
        with ThreadPoolExecutor(8) as pool:
            for done in pool.map(call, range(count)):
                self.assertEqual(done.returncode, 0, done.stderr)

    def test_no_claim_is_lost(self):
        self.assertEqual(tool("ufd_engine.py", "init", ROOT / "templates" / "research-plan.example.json", self.root).returncode, 0)
        self.together(lambda i: tool("ufd_evidence.py", "add-claim", self.root, "--id", f"C-{i}", "--statement", "s",
                                     "--type", "hypothesis", "--scope", "x", "--uncertainty", "high"))
        claims = json.loads((self.root / "claims.json").read_text(encoding="utf-8"))["claims"]
        self.assertLessEqual({f"C-{i}" for i in range(16)}, {c["id"] for c in claims})

    def test_the_ledger_stays_valid(self):
        self.together(lambda i: tool("ufd_workspace.py", "log", self.root, "--kind", "k", "--status", "observed", "--summary", i))
        self.assertEqual(ufd_workspace.verify(self.root), (True, None))
        self.assertEqual(len(ufd_workspace.events(self.root)), 16)

    def test_a_busy_file_is_an_error_and_not_a_wait_for_ever(self):
        with ufd_lock.exclusive(self.root / "a"):
            with self.assertRaises(OSError):
                with ufd_lock.exclusive(self.root / "a", seconds=0.05):
                    pass
        with ufd_lock.exclusive(self.root / "a", seconds=0.05):
            pass

    def test_a_file_held_open_for_a_moment_is_replaced(self):
        self.root.mkdir()
        (self.root / "new").write_text("x", encoding="utf-8")
        real, calls = ufd_lock.os.replace, []

        def busy(source, target):
            calls.append(1)
            if len(calls) < 3:
                raise PermissionError("in use")
            real(source, target)

        with mock.patch.object(ufd_lock, "fcntl", None), mock.patch.object(ufd_lock.os, "replace", busy):
            ufd_lock.replace(self.root / "new", self.root / "old")
        self.assertEqual((len(calls), (self.root / "old").read_text(encoding="utf-8")), (3, "x"))


class InputTests(unittest.TestCase):
    def test_absurd_numbers_give_a_message_and_not_a_trace(self):
        with tempfile.TemporaryDirectory() as folder:
            spec, out = Path(folder) / "spec.json", Path(folder) / "out.json"
            for name, path, value in (("symbolic", ("rows", 0, "y"), 10**400), ("diversity", ("bounds", 1), 10**400),
                                      ("representations", ("bounds", 0), 10**400), ("law", ("rows", 1, 1), 10**400),
                                      ("reality", ("cases", 1, "design_error"), 10**400), ("loading", ("payload",), -1),
                                      ("loading", ("boxes", 1, "size", 1), 10**400), ("loading", ("boxes",), "x")):
                with self.subTest(tool=name, path=path):
                    data = json.loads((ROOT / "templates" / ufd.TOOLS[name].example).read_text(encoding="utf-8"))
                    place = data
                    for key in path[:-1]:
                        place = place[key]
                    place[path[-1]] = value
                    spec.write_text(json.dumps(data), encoding="utf-8")
                    result = ufd.run(name, spec, out)
                    self.assertEqual(result["status"], "failed")
                    self.assertNotIn("Traceback", result["error"])


class CatalogTests(unittest.TestCase):
    def test_every_tool_with_run_and_verify_is_in_the_catalog(self):
        listed = json.dumps(ufd.catalog())
        for path in sorted((ROOT / "tools").glob("ufd_*.py")):
            text = path.read_text(encoding="utf-8")
            if '"run"' in text and '"verify"' in text:
                self.assertIn(path.name, listed)

    @unittest.skipUnless(jsonschema, "needs jsonschema")
    def test_examples_and_normal_forms_follow_their_schemas(self):
        from jsonschema import Draft202012Validator
        from tools import ufd_orchestrator, ufd_pareto, ufd_qd, ufd_representations, ufd_symbolic

        def read(folder, name):
            return json.loads((ROOT / folder / name).read_text(encoding="utf-8"))
        for schema, example, normal in (
                ("autonomous-integration", "autonomous-integration", lambda s: ufd_orchestrator.run_portfolio(s)["spec"]),
                ("representation-tournament", "representation-tournament", ufd_representations.normalize_spec),
                ("pareto-search", "pareto-search", ufd_pareto.normalize_spec),
                ("pareto-search", "pareto-zdt1", ufd_pareto.normalize_spec),
                ("quality-diversity-search", "quality-diversity-search", ufd_qd.normalize_spec),
                ("symbolic-discovery", "symbolic-discovery", ufd_symbolic.normalize_spec),
                ("discovery-memory", "discovery-memory", None), ("evidence-graph", "cosmic-history.evidence", None),
                ("experiment-protocol", "experiment-protocol", None), ("experiment-run-manifest", "experiment-run", None)):
            with self.subTest(example=example):
                check, spec = Draft202012Validator(read("schemas", schema + ".schema.json")), read("templates", example + ".example.json")
                check.validate(spec)
                if normal:
                    check.validate(json.loads(json.dumps(normal(spec))))


if __name__ == "__main__":
    unittest.main()
