import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.ufd_engine import validate, init, build_dossier
from tools.ufd_evidence import validate_graph, load_graph, add_claim, add_evidence, review_evidence, add_relation, save_graph, set_claim_status
from tools.ufd_workspace import append


class EngineTests(unittest.TestCase):
    def valid_plan(self):
        return {"title":"T","question":"Q?","objective":"O","domains":["math"],"constraints":["none"],"baseline":"B","success_criteria":["S"],"failure_criteria":["F"],"hypotheses":[{"id":"H1","mechanism":"A","prediction":"P","discriminating_test":"T","status":"proposed"},{"id":"H0","mechanism":"null","prediction":"P0","discriminating_test":"T0","status":"proposed"}]}

    def test_valid_plan(self):
        self.assertEqual(validate(self.valid_plan()), [])

    def test_requires_rival_hypotheses(self):
        plan=self.valid_plan(); plan["hypotheses"]=plan["hypotheses"][:1]
        self.assertTrue(any("at least two" in e for e in validate(plan)))

    def test_duplicate_ids(self):
        plan=self.valid_plan(); plan["hypotheses"][1]["id"]="H1"
        self.assertTrue(any("duplicate" in e for e in validate(plan)))

    def test_unhashable_hypothesis_id_rejected_without_crashing(self):
        plan=self.valid_plan(); plan["hypotheses"][0]["id"]=[]
        self.assertTrue(any("id must be" in e for e in validate(plan)))

    def test_init_creates_valid_evidence_graph(self):
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/"plan.json"
            source.write_text(json.dumps(self.valid_plan()), encoding="utf-8")
            output=Path(directory)/"study"
            init(source, output)
            graph=load_graph(output/"claims.json")
            self.assertEqual(validate_graph(graph), [])
            self.assertEqual(graph["claims"], [])

    def test_non_object_plan_rejected_without_crash(self):
        self.assertTrue(validate(["not", "a", "plan"]))


    def test_dossier_consolidates_plan_evidence_decisions_and_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/"plan.json"
            source.write_text(json.dumps(self.valid_plan()), encoding="utf-8")
            workspace=Path(directory)/"study"
            init(source,workspace)
            (workspace/"decisions.md").write_text("# Decisions\\n\\nRejected the first model due to an unmeasured confounder.\\n",encoding="utf-8")
            graph=load_graph(workspace/"claims.json")
            add_claim(graph,claim_id="C-000001",statement="Mechanism A changes P.",claim_type="hypothesis",
                      scope="System S under X.",uncertainty="Effect size uncertain.")
            add_evidence(graph,evidence_id="E-000001",kind="publication",title="Primary study",
                         locator="https://example.org/study",provider="Test source")
            review_evidence(graph,"E-000001","Inspected methods, sample, comparator, outcomes and limitations.")
            add_relation(graph,from_id="C-000001",to_id="E-000001",relation="supports",note="Observed result matches prediction.")
            set_claim_status(graph,"C-000001","evaluated","The result was compared with the predeclared prediction.")
            set_claim_status(graph,"C-000001","supported","The reviewed source supports the claim within its scope.")
            save_graph(workspace/"claims.json",graph)
            append(workspace,{"kind":"analysis","status":"observed","summary":"Recorded a deterministic fixture event.","claims":["C-000001"]})
            content,status=build_dossier(workspace)
            self.assertEqual(status,0)
            self.assertNotIn(str(workspace.resolve()),content)
            self.assertIn("Core file inventory",content)
            self.assertRegex(content,r"plan\\.json \\| bytes=[0-9]+ \\| sha256=[0-9a-f]{64}")
            for marker in ("Predeclared success criteria","Predeclared failure criteria","Rival hypotheses",
                           "Primary study","review=reviewed","Inspected methods","Rejected the first model",
                           "Event ledger","Integrity: PASS","Dossier checks: PASS"):
                self.assertIn(marker,content)

    def test_dossier_fails_when_event_ledger_is_tampered(self):
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/"plan.json"
            source.write_text(json.dumps(self.valid_plan()),encoding="utf-8")
            workspace=Path(directory)/"study"
            init(source,workspace)
            append(workspace,{"kind":"test","status":"written","summary":"Original."})
            ledger=workspace/"events.jsonl"
            raw=json.loads(ledger.read_text(encoding="utf-8"))
            raw["summary"]="Changed without a new hash."
            ledger.write_text(json.dumps(raw)+"\n",encoding="utf-8")
            content,status=build_dossier(workspace)
            self.assertEqual(status,1)
            self.assertIn("Integrity: FAIL at event 1",content)
            self.assertIn("Dossier checks: FAIL",content)


    def test_dossier_cli_creates_snapshot_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/"plan.json"
            source.write_text(json.dumps(self.valid_plan()),encoding="utf-8")
            workspace=Path(directory)/"study"
            init(source,workspace)
            output=Path(directory)/"dossier.md"
            script=Path(__file__).resolve().parents[1]/"tools"/"ufd_engine.py"
            command=[sys.executable,str(script),"dossier",str(workspace),"--out",str(output)]
            first=subprocess.run(command,capture_output=True,text=True)
            self.assertEqual(first.returncode,0,first.stderr)
            self.assertTrue(output.is_file())
            self.assertIn("# Research dossier — T",output.read_text(encoding="utf-8"))
            original=output.read_bytes()
            second=subprocess.run(command,capture_output=True,text=True)
            self.assertEqual(second.returncode,2)
            self.assertIn("File exists",second.stderr)
            self.assertEqual(output.read_bytes(),original)

    def test_dossier_malformed_domains_do_not_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/"plan.json"
            malformed=self.valid_plan()
            malformed["domains"]="not-a-list"
            source.write_text(json.dumps(malformed),encoding="utf-8")
            workspace=Path(directory)/"study"
            init_path=Path(directory)/"valid.json"
            init_path.write_text(json.dumps(self.valid_plan()),encoding="utf-8")
            init(init_path,workspace)
            (workspace/"plan.json").write_text(json.dumps(malformed),encoding="utf-8")
            content,status=build_dossier(workspace)
            self.assertEqual(status,1)
            self.assertIn("Invalid domains field type: str",content)

    def test_dossier_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            source=Path(directory)/"plan.json"
            source.write_text(json.dumps(self.valid_plan()),encoding="utf-8")
            workspace=Path(directory)/"study"
            init(source,workspace)
            external=Path(outside)/"claims.json"
            external.write_text(json.dumps(load_graph(workspace/"claims.json")),encoding="utf-8")
            (workspace/"claims.json").unlink()
            try:
                (workspace/"claims.json").symlink_to(external)
            except (OSError,NotImplementedError):
                self.skipTest("symlink creation unavailable")
            with self.assertRaises(ValueError):
                build_dossier(workspace)

    def test_dossier_requires_plan_and_claims_file(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                build_dossier(directory)


if __name__=="__main__":
    unittest.main()
