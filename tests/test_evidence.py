import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.ufd_evidence import (
    add_claim, add_evidence, add_relation, empty_graph, report,
    set_claim_status, validate_graph, save_graph, load_graph, import_source_results,
    review_evidence,
)


class EvidenceGraphTests(unittest.TestCase):
    def setUp(self):
        self.graph = empty_graph()

    def add_c(self, cid="C-000001"):
        add_claim(self.graph, claim_id=cid, statement="The candidate mechanism changes observable P.",
                  claim_type="hypothesis", scope="System S under condition X.",
                  uncertainty="Mechanism and confounders remain uncertain.")

    def add_e(self, eid="E-000001"):
        add_evidence(self.graph, evidence_id=eid, kind="publication", title="Primary study",
                     locator="https://example.org/paper", provider="Example source",
                     method="Reported controlled measurement", published_on="2025-04-02")

    def test_empty_graph_validates(self):
        self.assertEqual(validate_graph(self.graph), [])

    def test_claim_and_evidence_creation(self):
        self.add_c(); self.add_e()
        self.assertEqual(len(self.graph["claims"]), 1)
        self.assertEqual(len(self.graph["evidence"]), 1)

    def test_evaluated_requires_direct_evidence_link(self):
        self.add_c()
        with self.assertRaises(ValueError):
            set_claim_status(self.graph, "C-000001", "evaluated", "Evidence reviewed")

    def test_supported_transition_requires_evidence_relation(self):
        self.add_c(); self.add_e()
        with self.assertRaises(ValueError):
            add_relation(self.graph, from_id="C-000001", to_id="E-000001", relation="supports", note="Not reviewed yet.")
        review_evidence(self.graph, "E-000001", "Read study design, sample, outcomes and limitations.")
        add_relation(self.graph, from_id="C-000001", to_id="E-000001", relation="supports", note="Prediction agrees.")
        set_claim_status(self.graph, "C-000001", "evaluated", "Compared against the stated prediction.")
        set_claim_status(self.graph, "C-000001", "supported", "Evidence supports within the declared scope.")
        self.assertEqual(validate_graph(self.graph), [])

    def test_contested_requires_both_sides(self):
        self.add_c(); self.add_e("E-000001"); self.add_e("E-000002")
        review_evidence(self.graph, "E-000001", "Reviewed methods, outcomes and limitations of source one.")
        review_evidence(self.graph, "E-000002", "Reviewed methods, outcomes and limitations of source two.")
        add_relation(self.graph, from_id="C-000001", to_id="E-000001", relation="supports", note="Supports the prediction.")
        add_relation(self.graph, from_id="C-000001", to_id="E-000002", relation="contradicts", note="Reports a conflicting outcome.")
        set_claim_status(self.graph, "C-000001", "evaluated", "Evidence on both sides was reviewed.")
        set_claim_status(self.graph, "C-000001", "contested", "The results conflict across the included sources.")
        self.assertEqual(validate_graph(self.graph), [])

    def test_refuted_requires_contradiction(self):
        self.add_c(); self.add_e()
        review_evidence(self.graph, "E-000001", "Reviewed data, methods, comparator and limitations.")
        add_relation(self.graph, from_id="C-000001", to_id="E-000001", relation="contradicts", note="The observation fails the prediction.")
        set_claim_status(self.graph, "C-000001", "evaluated", "Direct contradictory evidence was found.")
        set_claim_status(self.graph, "C-000001", "refuted", "The prediction is contradicted within the recorded scope.")
        self.assertEqual(validate_graph(self.graph), [])

    def test_cannot_skip_evaluation(self):
        self.add_c()
        with self.assertRaises(ValueError):
            set_claim_status(self.graph, "C-000001", "supported", "Premature status.")

    def test_duplicate_relation_rejected(self):
        self.add_c(); self.add_e()
        review_evidence(self.graph, "E-000001", "Inspected the source and declared its limits.")
        add_relation(self.graph, from_id="C-000001", to_id="E-000001", relation="supports", note="First link.")
        with self.assertRaises(ValueError):
            add_relation(self.graph, from_id="C-000001", to_id="E-000001", relation="supports", note="Duplicate.")

    def test_dependency_cycles_rejected(self):
        self.add_c("C-000001"); self.add_c("C-000002")
        add_relation(self.graph, from_id="C-000001", to_id="C-000002", relation="depends_on", note="C1 depends on C2.")
        with self.assertRaises(ValueError):
            add_relation(self.graph, from_id="C-000002", to_id="C-000001", relation="depends_on", note="Would create cycle.")

    def test_unknown_targets_rejected(self):
        self.add_c()
        with self.assertRaises(ValueError):
            add_relation(self.graph, from_id="C-000001", to_id="E-000404", relation="supports", note="Missing target.")

    def test_invalid_digest_rejected_transactionally(self):
        self.add_c()
        before = json.dumps(self.graph, sort_keys=True)
        with self.assertRaises(ValueError):
            add_evidence(self.graph, evidence_id="E-000001", kind="dataset", title="Data", locator="local:data.csv",
                         provider="local", content_sha256="not-a-hash")
        self.assertEqual(json.dumps(self.graph, sort_keys=True), before)

    def test_invalid_claim_id_rejected_transactionally(self):
        before = json.dumps(self.graph, sort_keys=True)
        with self.assertRaises(ValueError):
            add_claim(self.graph, claim_id="bad", statement="Bad", claim_type="hypothesis", scope="S", uncertainty="U")
        self.assertEqual(json.dumps(self.graph, sort_keys=True), before)

    def test_atomic_save_roundtrip(self):
        self.add_c(); self.add_e()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "claims.json"
            save_graph(path, self.graph)
            loaded = load_graph(path)
            self.assertEqual(validate_graph(loaded), [])
            self.assertEqual(loaded["claims"][0]["id"], "C-000001")

    def test_duplicate_json_keys_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "claims.json"
            path.write_text('{"schema_version":"a","schema_version":"b"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_graph(path)

    def test_legacy_empty_claims_file_migrates(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "claims.json"
            path.write_text('{"claims": []}', encoding="utf-8")
            migrated = load_graph(path)
            self.assertEqual(validate_graph(migrated), [])
            self.assertEqual(migrated["schema_version"], "ufd.evidence-graph.v2")

    def test_v1_migration_marks_sources_unreviewed_and_preserves_old_claim_status(self):
        self.add_c()
        self.add_e()
        review_evidence(self.graph, "E-000001", "Read methods, comparator, outcomes and limitations.")
        add_relation(self.graph, from_id="C-000001", to_id="E-000001", relation="supports", note="Legacy support.")
        set_claim_status(self.graph, "C-000001", "evaluated", "Old review rationale.")
        set_claim_status(self.graph, "C-000001", "supported", "Old support rationale.")
        legacy = copy.deepcopy(self.graph)
        legacy["schema_version"] = "ufd.evidence-graph.v1"
        for evidence in legacy["evidence"]:
            evidence.pop("review_status", None)
            evidence.pop("reviewed_at", None)
            evidence.pop("review_note", None)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "claims.json"
            path.write_text(json.dumps(legacy), encoding="utf-8")
            migrated = load_graph(path)
            self.assertEqual(migrated["schema_version"], "ufd.evidence-graph.v2")
            self.assertEqual(migrated["evidence"][0]["review_status"], "recorded")
            self.assertEqual(migrated["claims"][0]["status"], "proposed")
            self.assertEqual(migrated["claims"][0]["legacy_status"], "supported")
            self.assertTrue(validate_graph(migrated))

    def test_malformed_inputs_fail_closed(self):
        self.assertTrue(validate_graph([]))
        malformed = empty_graph()
        malformed["relations"] = [{"id": "R-000001", "from_id": ["bad"], "to_id": [], "relation": [], "note": "broken", "created_at": "bad"}]
        self.assertTrue(validate_graph(malformed))

    def test_source_import_idempotent(self):
        payload = {"retrieved_at": "2026-12-18T12:00:00+00:00", "results": [
            {"provider": "pubmed", "title": "Study A", "pmid": "123", "year": "2025"},
            {"provider": "openalex", "title": "Study B", "doi": "10.1234/example", "year": 2024},
        ]}
        imported, skipped, ids = import_source_results(self.graph, payload)
        self.assertEqual((imported, skipped), (2, 0))
        self.assertTrue(all(item["review_status"] == "recorded" for item in self.graph["evidence"]))
        self.assertEqual(ids, ["E-000001", "E-000002"])
        self.assertEqual(validate_graph(self.graph), [])
        imported2, skipped2, ids2 = import_source_results(self.graph, payload)
        self.assertEqual((imported2, skipped2, ids2), (0, 2, []))

    def test_import_missing_locator_rejected(self):
        with self.assertRaises(ValueError):
            import_source_results(self.graph, {"results": [{"provider": "unknown", "title": "No locator"}]})

    def test_artifact_hashes_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "result.bin"
            file.write_bytes(b"fixed artifact")
            expected = hashlib.sha256(file.read_bytes()).hexdigest()
            from tools.ufd_evidence import sha256_file
            self.assertEqual(sha256_file(file), expected)

    def test_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "study"
            workspace.mkdir()
            save_graph(workspace / "claims.json", self.graph)
            tool = Path(__file__).resolve().parents[1] / "tools" / "ufd_evidence.py"
            def run(*args):
                return subprocess.run([sys.executable, str(tool), *map(str, args)],
                                      check=True, capture_output=True, text=True)
            run("add-claim", workspace, "--id", "C-000001", "--statement", "The mechanism changes P.",
                "--type", "hypothesis", "--scope", "System S under X.", "--uncertainty", "Mechanism uncertain.")
            run("add-evidence", workspace, "--id", "E-000001", "--kind", "publication", "--title", "Study",
                "--locator", "https://example.org/study", "--provider", "Example", "--method", "Controlled test")
            with self.assertRaises(subprocess.CalledProcessError):
                run("link", workspace, "--from", "C-000001", "--to", "E-000001", "--relation", "supports", "--note", "Premature.")
            run("review-evidence", workspace, "--id", "E-000001", "--note", "Inspected study design, sample, outcomes and limitations.")
            run("link", workspace, "--from", "C-000001", "--to", "E-000001", "--relation", "supports", "--note", "Prediction agrees.")
            run("set-status", workspace, "--id", "C-000001", "--status", "evaluated", "--rationale", "Reviewed source.")
            run("set-status", workspace, "--id", "C-000001", "--status", "supported", "--rationale", "Evidence supports within scope.")
            result = run("validate", workspace)
            self.assertIn("VALID", result.stdout)


    def test_legacy_graph_with_multiple_links_can_be_reviewed_incrementally(self):
        self.add_c()
        self.add_e("E-000001")
        self.add_e("E-000002")
        review_evidence(self.graph, "E-000001", "Reviewed source one before legacy serialization.")
        review_evidence(self.graph, "E-000002", "Reviewed source two before legacy serialization.")
        add_relation(self.graph, from_id="C-000001", to_id="E-000001", relation="supports", note="Legacy support one.")
        add_relation(self.graph, from_id="C-000001", to_id="E-000002", relation="contradicts", note="Legacy contradiction two.")
        set_claim_status(self.graph, "C-000001", "evaluated", "Old rationale.")
        set_claim_status(self.graph, "C-000001", "contested", "Old contested conclusion.")
        legacy = copy.deepcopy(self.graph)
        legacy["schema_version"] = "ufd.evidence-graph.v1"
        for evidence in legacy["evidence"]:
            evidence.pop("review_status", None)
            evidence.pop("reviewed_at", None)
            evidence.pop("review_note", None)
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "legacy.study"
            workspace.mkdir()
            path = workspace / "claims.json"
            path.write_text(json.dumps(legacy), encoding="utf-8")
            tool_path = Path(__file__).resolve().parents[1] / "tools" / "ufd_evidence.py"
            def run(*args):
                return subprocess.run([sys.executable, str(tool_path), *map(str, args)],
                                      check=True, capture_output=True, text=True)
            run("review-evidence", workspace, "--id", "E-000001",
                "--note", "Inspected original data, methods and limitations for source one.")
            partial = load_graph(path)
            self.assertEqual(partial["evidence"][0]["review_status"], "reviewed")
            self.assertEqual(partial["evidence"][1]["review_status"], "recorded")
            self.assertTrue(validate_graph(partial))
            run("review-evidence", workspace, "--id", "E-000002",
                "--note", "Inspected original data, methods and limitations for source two.")
            complete = load_graph(path)
            self.assertEqual(validate_graph(complete), [])
            self.assertEqual(complete["claims"][0]["status"], "proposed")
            self.assertEqual(complete["claims"][0]["legacy_status"], "contested")

    def test_review_requires_note_and_is_one_way(self):
        self.add_e()
        with self.assertRaises(ValueError):
            review_evidence(self.graph, "E-000001", " ")
        review_evidence(self.graph, "E-000001", "Inspected methods, sample, comparator, outcomes and limitations.")
        with self.assertRaises(ValueError):
            review_evidence(self.graph, "E-000001", "Replacing the original appraisal silently.")

    def test_report_mentions_validity_boundary(self):
        self.assertIn("not whether sources are truthful", report(self.graph))


    def test_dotted_workspace_name_is_treated_as_directory(self):
        from tools.ufd_evidence import graph_path
        self.assertEqual(graph_path("study.v2"), Path("study.v2") / "claims.json")


if __name__ == "__main__":
    unittest.main()
