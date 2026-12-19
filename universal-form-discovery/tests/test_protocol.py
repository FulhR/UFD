import json
import tempfile
import unittest
from pathlib import Path
from tools.ufd_protocol import validate_protocol, make_lock, validate_lock, build_run, verify_run, resolve_artifact, atomic_write, load


def protocol():
    return {
        "schema_version":"ufd.experiment-protocol.v1","protocol_id":"X-000001","title":"Test protocol",
        "domain":"computational mathematics","design_type":"computational","objective":"Compare candidate optimizer A to baseline B.",
        "linked_claims":["C-000001"],"system":"A deterministic benchmark objective.",
        "sampling":{"unit_of_analysis":"seeded run","sampling_method":"predeclared seeds","planned_sample_size":10,
          "sample_size_rationale":"Ten seeds are a smoke test, not strong inference.","inclusion_criteria":["valid run"],"exclusion_criteria":["none unless predeclared"]},
        "variables":{"independent":["optimizer"],"dependent":["best score"],"controlled":["objective","budget"],"potential_confounders":["runtime"]},
        "comparator":"random search with equal evaluation budget","procedure":["freeze objective","run paired seeds","retain outcomes"],
        "primary_outcome":{"name":"best score","definition":"best score after budget","unit":"objective units","measurement_method":"read result artifact"},
        "secondary_outcomes":["invalid evaluations"],
        "analysis_plan":{"primary_analysis":"paired per-seed median","decision_rule":"report only robust changes","missing_data":"retain failures",
          "exclusions":"only predeclared technical failures","sensitivity_analysis":"repeat with more seeds"},
        "success_criteria":["all runs have verifiable artifacts"],"failure_criteria":["missing artifacts"],
        "safety_ethics":{"risk_assessment":"low-risk offline computation","ethics_status":"not_applicable",
          "applicability_rationale":"No people, animals or sensitive data involved.","mitigation":"Bound compute budget."},
        "limitations":"This benchmark is not a physical model."
    }


def manifest():
    return {"run_id":"R-000001","operator":"researcher","started_at":"2026-12-18T10:00:00+00:00",
      "ended_at":"2026-12-18T10:01:00+00:00","outcome":"completed","environment":{"python":"3.11","platform":"CI runner"},
      "seed":42,"deviations":[],"metrics":[{"name":"best score","value":0.05,"unit":"objective units","uncertainty":0.01,"sample_size":1}],
      "artifacts":[{"path":"results/result.json","role":"result artifact"}],"summary":"Test run."}


class ProtocolTests(unittest.TestCase):
    def test_run_schemas_document_input_and_output_contracts(self):
        root=Path(__file__).resolve().parents[1]
        manifest_schema=json.loads((root/"schemas"/"experiment-run-manifest.schema.json").read_text(encoding="utf-8"))
        record_schema=json.loads((root/"schemas"/"experiment-run-record.schema.json").read_text(encoding="utf-8"))
        sample=manifest()
        self.assertTrue(set(sample).issubset(set(manifest_schema["properties"])))
        self.assertEqual(record_schema["properties"]["schema_version"]["const"],"ufd.experiment-run.v1")
        self.assertIn("run_sha256",record_schema["required"])

    def test_protocol_validates(self):
        self.assertEqual(validate_protocol(protocol()), [])

    def test_analysis_and_ethics_rationale_are_required(self):
        p=protocol(); p["analysis_plan"]["decision_rule"]=""; p["safety_ethics"]["applicability_rationale"]=""
        errors=validate_protocol(p)
        self.assertTrue(any("decision_rule" in x for x in errors))
        self.assertTrue(any("applicability_rationale" in x for x in errors))

    def test_approved_ethics_requires_reference(self):
        p=protocol(); p["safety_ethics"]["ethics_status"]="approved"
        self.assertTrue(any("approval_reference" in x for x in validate_protocol(p)))

    def test_freeze_sets_registration_and_digest(self):
        lock=make_lock(protocol())
        self.assertEqual(validate_lock(lock), [])
        self.assertEqual(lock["protocol"]["status"], "registered")

    def test_registered_protocol_cannot_be_frozen_again(self):
        with self.assertRaises(ValueError):
            make_lock(make_lock(protocol())["protocol"])

    def test_record_verify_and_detect_artifact_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); artifact=root/"results"/"result.json"
            artifact.parent.mkdir(); artifact.write_text('{"score":0.05}',encoding="utf-8")
            lock=make_lock(protocol()); run=build_run(lock,manifest(),root)
            self.assertEqual(verify_run(run,lock,root),[])
            artifact.write_text('{"score":0.06}',encoding="utf-8")
            self.assertTrue(any("SHA-256 mismatch" in x for x in verify_run(run,lock,root)))

    def test_parent_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError): resolve_artifact(Path(tmp),"../secret")

    def test_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            root=Path(tmp); secret=Path(outside)/"secret.txt"; secret.write_text("secret")
            link=root/"escape"
            try: link.symlink_to(secret)
            except (OSError,NotImplementedError): self.skipTest("symlink creation unavailable")
            with self.assertRaises(ValueError): resolve_artifact(root,"escape")

    def test_missing_artifact_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError): build_run(make_lock(protocol()),manifest(),Path(tmp))

    def test_protocol_revision_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); artifact=root/"results"/"result.json"
            artifact.parent.mkdir(); artifact.write_text("{}",encoding="utf-8")
            lock=make_lock(protocol()); run=build_run(lock,manifest(),root)
            other=make_lock({**protocol(),"protocol_id":"X-000002"})
            self.assertTrue(any("different protocol revision" in x for x in verify_run(run,other,root)))

    def test_run_manifest_rejects_unknown_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); artifact=root/"results"/"result.json"
            artifact.parent.mkdir(); artifact.write_text("{}",encoding="utf-8")
            bad=manifest(); bad["operator_name"]="typo field"
            with self.assertRaises(ValueError):
                build_run(make_lock(protocol()),bad,root)

    def test_verify_run_rejects_unknown_fields_even_if_rehashed(self):
        import hashlib
        record={"schema_version":"ufd.experiment-run.v1","unknown":"ignored?"}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); artifact=root/"results"/"result.json"
            artifact.parent.mkdir(); artifact.write_text("{}",encoding="utf-8")
            lock=make_lock(protocol()); record=build_run(lock,manifest(),root)
            record["unknown"]="hidden extra"
            body=dict(record); body.pop("run_sha256",None)
            record["run_sha256"]=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")).hexdigest()
            self.assertTrue(any("unknown run-record fields" in error for error in verify_run(record,lock,root)))

    def test_nonfinite_metric_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); artifact=root/"results"/"result.json"
            artifact.parent.mkdir(); artifact.write_text("{}",encoding="utf-8")
            bad=manifest(); bad["metrics"][0]["value"]=float("nan")
            with self.assertRaises(ValueError): build_run(make_lock(protocol()),bad,root)

    def test_lock_tampering_detected(self):
        lock=make_lock(protocol()); lock["protocol"]["objective"]="changed"
        self.assertTrue(validate_lock(lock))

    def test_malformed_lock_protocol_does_not_crash(self):
        self.assertTrue(validate_lock({"schema_version":"ufd.experiment-lock.v1","protocol":None}))

    def test_run_record_metric_tampering_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); artifact=root/"results"/"result.json"
            artifact.parent.mkdir(); artifact.write_text("{}",encoding="utf-8")
            lock=make_lock(protocol()); run=build_run(lock,manifest(),root)
            run["metrics"][0]["value"]=999
            self.assertTrue(any("run-record SHA-256 mismatch" in x for x in verify_run(run,lock,root)))


    def test_atomic_write_refuses_to_replace_registered_protocol_or_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"record.json"
            original={"schema_version":"test.v1","value":1}
            atomic_write(path,original)
            before=path.read_bytes()
            with self.assertRaises(FileExistsError):
                atomic_write(path,{"schema_version":"test.v1","value":2})
            self.assertEqual(path.read_bytes(),before)

    def test_verify_run_checks_metric_fields_and_artifact_metadata_even_if_rehashed(self):
        import hashlib
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); artifact_path=root/"results"/"result.json"
            artifact_path.parent.mkdir(); artifact_path.write_text("{}",encoding="utf-8")
            lock=make_lock(protocol()); record=build_run(lock,manifest(),root)
            record["metrics"][0]["unit"]=""
            record["artifacts"][0]["role"]=""
            body=dict(record); body.pop("run_sha256",None)
            record["run_sha256"]=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")).hexdigest()
            errors=verify_run(record,lock,root)
            self.assertTrue(any("invalid metric name or unit" in error for error in errors))
            self.assertTrue(any("invalid artifact role" in error for error in errors))

    def test_verify_run_rejects_duplicate_artifact_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); artifact_path=root/"results"/"result.json"
            artifact_path.parent.mkdir(); artifact_path.write_text("{}",encoding="utf-8")
            lock=make_lock(protocol()); record=build_run(lock,manifest(),root)
            record["artifacts"].append(dict(record["artifacts"][0]))
            self.assertTrue(any("duplicate artifact path" in error for error in verify_run(record,lock,root)))

    def test_atomic_lock_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"protocol.lock.json"; lock=make_lock(protocol())
            atomic_write(path,lock)
            self.assertEqual(validate_lock(load(path)),[])


if __name__=="__main__":
    unittest.main()
