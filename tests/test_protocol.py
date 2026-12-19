import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tools.ufd_protocol import validate_protocol, make_lock, validate_lock, build_run, verify_run, resolve_artifact, atomic_write, load, compare_runs, _bootstrap_mean_interval, compare_metrics, verify_comparison, verify_multi_comparison, make_paired_sample_size_plan, verify_paired_sample_size_plan, make_paired_sample_size_sensitivity, verify_paired_sample_size_sensitivity, _normal_quantile, sha_text, canonical


def protocol():
    return {
        "schema_version":"ufd.experiment-protocol.v1","protocol_id":"X-000001","title":"Test protocol",
        "domain":"computational mathematics","design_type":"computational","objective":"Compare candidate optimizer A to baseline B.",
        "linked_claims":["C-000001"],"system":"A deterministic benchmark objective.",
        "sampling":{"unit_of_analysis":"seeded run","sampling_method":"predeclared seeds","planned_sample_size":10,"paired_design":True,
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
    started_at = datetime.now(timezone.utc).isoformat()
    return {"run_id":"R-000001","operator":"researcher","started_at":started_at,
      "ended_at":started_at,"outcome":"completed","environment":{"python":"3.11","platform":"CI runner"},
      "seed":42,"deviations":[],"metrics":[{"name":"best score","value":0.05,"unit":"objective units","uncertainty":0.01,"uncertainty_type":"measurement_uncertainty","sample_size":1}],
      "artifacts":[{"path":"results/result.json","role":"result artifact"}],"summary":"Test run."}


class ProtocolTests(unittest.TestCase):
    def test_run_schemas_document_input_and_output_contracts(self):
        root=Path(__file__).resolve().parents[1]
        manifest_schema=json.loads((root/"schemas"/"experiment-run-manifest.schema.json").read_text(encoding="utf-8"))
        record_schema=json.loads((root/"schemas"/"experiment-run-record.schema.json").read_text(encoding="utf-8"))
        sample_plan_schema=json.loads((root/"schemas"/"paired-sample-size-plan.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(sample_plan_schema["properties"]["schema_version"]["const"],"ufd.paired-sample-size-plan.v1")
        sample=manifest()
        self.assertTrue(set(sample).issubset(set(manifest_schema["properties"])))
        self.assertEqual(record_schema["properties"]["schema_version"]["const"],"ufd.experiment-run.v1")
        self.assertIn("run_sha256",record_schema["required"])


    def _build_group_runs(self, root):
        lock=make_lock(protocol())
        records=[]
        run_paths=[]
        for group,values,outcomes in (
            ("random",[0.50,0.45,0.55],["completed","completed","failed"]),
            ("differential_evolution",[0.30,0.35,0.32],["completed","completed","inconclusive"])
        ):
            for index,(value,outcome) in enumerate(zip(values,outcomes),1):
                run_id=group+"-"+str(index)
                relative="results/"+run_id+".json"
                artifact=root/relative
                artifact.parent.mkdir(parents=True,exist_ok=True)
                artifact.write_text(json.dumps({"run_id":run_id,"score":value}),encoding="utf-8")
                item=manifest()
                item["run_id"]=run_id
                item["outcome"]=outcome
                item["environment"]["optimizer"]=group
                item["seed"]=index
                item["metrics"]=[
                    {"name":"best score","value":value,"unit":"objective units","uncertainty":0.01,
                     "uncertainty_type":"measurement_uncertainty","sample_size":1},
                    {"name":"runtime","value":20.0 + index + (0.0 if group == "random" else 0.25),
                     "unit":"seconds","uncertainty":0.1,"uncertainty_type":"measurement_uncertainty","sample_size":1}
                ]
                item["artifacts"]=[{"path":relative,"role":"optimizer output"}]
                record=build_run(lock,item,root)
                records.append(record)
                run_record_path="run-records/"+run_id+".json"
                run_file=root/run_record_path
                run_file.parent.mkdir(parents=True,exist_ok=True)
                run_file.write_text(json.dumps(record,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")
                run_paths.append(run_record_path)
        return lock,records,run_paths

    def test_compare_runs_verifies_and_summarizes_completed_groups(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            result=compare_runs(records,lock,root,"best score","optimizer","random","minimize",source_files=paths)
            self.assertEqual(result["schema_version"],"ufd.experiment-comparison.v1")
            self.assertEqual(result["groups"]["random"]["completed"],2)
            self.assertEqual(result["groups"]["random"]["failed"],1)
            self.assertEqual(result["groups"]["differential_evolution"]["inconclusive"],1)
            self.assertEqual(result["groups"]["differential_evolution"]["n_metric_values"],2)
            self.assertEqual(result["groups"]["random"]["uncertainty_type_counts"],{"measurement_uncertainty":2})
            paired=result["paired_comparisons"]["differential_evolution"]
            self.assertEqual(paired["n_paired"],2)
            self.assertEqual(paired["candidate_wins"],2)
            self.assertLess(paired["median_delta_candidate_minus_baseline"],0.0)
            self.assertEqual(paired["bootstrap_resamples"],2000)
            self.assertIsNotNone(paired["bootstrap_95_ci_mean_delta"])
            self.assertEqual(len(paired["bootstrap_95_ci_mean_delta"]),2)
            self.assertGreater(paired["sample_stdev_delta"],0.0)
            self.assertEqual(paired["bootstrap_method"],"percentile_bootstrap_with_replacement")
            self.assertEqual(paired["interpretation_limit"],"exploratory_fewer_than_10_paired_seeds")
            self.assertEqual(verify_comparison(result,lock,root),[])


    def test_pairwise_comparison_exposes_unpaired_seed_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            records[4]["seed"]=None
            body=dict(records[4]); body.pop("run_sha256",None)
            records[4]["run_sha256"]=sha_text(canonical(body))
            source=root/paths[4]
            source.write_text(json.dumps(records[4],sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")
            result=compare_runs(records,lock,root,"best score","optimizer","random","minimize",source_files=paths)
            paired=result["paired_comparisons"]["differential_evolution"]
            self.assertEqual(paired["n_paired"],1)
            self.assertEqual(paired["baseline_completed_with_seed"],2)
            self.assertEqual(paired["candidate_completed_with_seed"],1)
            self.assertEqual(paired["candidate_completed_without_seed"],1)
            self.assertEqual(paired["unmatched_baseline_seeds"],[2])
            self.assertEqual(paired["n_unpaired_baseline_metric_values"],1)
            self.assertEqual(paired["n_unpaired_candidate_metric_values"],1)
            self.assertEqual(verify_comparison(result,lock,root),[])

    def test_compare_runs_requires_two_groups(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            with self.assertRaises(ValueError):
                compare_runs(records[:3],lock,root,"best score","optimizer")

    def test_compare_runs_rejects_different_protocol_revisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            different=make_lock({**protocol(),"protocol_id":"X-000002"})
            with self.assertRaises(ValueError):
                compare_runs(records,different,root,"best score","optimizer")

    def test_compare_runs_rejects_missing_metric_from_completed_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            records[0]["metrics"]=[]
            body=dict(records[0]); body.pop("run_sha256",None)
            records[0]["run_sha256"]=sha_text(canonical(body))
            with self.assertRaises(ValueError):
                compare_runs(records,lock,root,"best score","optimizer")

    def test_compare_runs_requires_common_units(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            records[3]["metrics"][0]["unit"]="seconds"
            body=dict(records[3]); body.pop("run_sha256",None)
            records[3]["run_sha256"]=sha_text(canonical(body))
            with self.assertRaises(ValueError):
                compare_runs(records,lock,root,"best score","optimizer")

    def test_compare_runs_rejects_non_group_environment_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            records[3]["environment"]["python"]="3.12"
            body=dict(records[3]); body.pop("run_sha256",None)
            records[3]["run_sha256"]=sha_text(canonical(body))
            with self.assertRaisesRegex(ValueError,"non-group environment mismatch"):
                compare_runs(records,lock,root,"best score","optimizer")

    def test_compare_runs_rejects_duplicate_completed_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            records[1]["seed"]=records[0]["seed"]
            body=dict(records[1]); body.pop("run_sha256",None)
            records[1]["run_sha256"]=sha_text(canonical(body))
            with self.assertRaises(ValueError):
                compare_runs(records,lock,root,"best score","optimizer","random","minimize")

    def test_verify_comparison_detects_modified_run_input_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            result=compare_runs(records,lock,root,"best score","optimizer","random","minimize",source_files=paths)
            modified=root/paths[0]
            altered=json.loads(modified.read_text(encoding="utf-8"))
            altered["summary"]="tampered"
            modified.write_text(json.dumps(altered),encoding="utf-8")
            self.assertTrue(any("input run file SHA-256 mismatch" in error for error in verify_comparison(result,lock,root)))

    def test_cli_compare_and_verify_comparison(self):
        import subprocess, sys
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            lock_path=root/"protocol.lock.json"
            lock_path.write_text(json.dumps(lock),encoding="utf-8")
            out=root/"comparison.json"
            script=Path(__file__).resolve().parents[1]/"tools"/"ufd_protocol.py"
            command=[sys.executable,str(script),"compare",*paths,"--protocol-lock",str(lock_path),
                     "--artifact-root",str(root),"--metric","best score","--group-by","optimizer",
                     "--baseline","random","--direction","minimize","--out",str(out)]
            result=subprocess.run(command,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            verify_command=[sys.executable,str(script),"verify-comparison",str(out),"--protocol-lock",str(lock_path),
                            "--artifact-root",str(root)]
            verified=subprocess.run(verify_command,capture_output=True,text=True)
            self.assertEqual(verified.returncode,0,verified.stdout+verified.stderr)



    def test_normal_quantile_matches_reference_values(self):
        self.assertAlmostEqual(_normal_quantile(0.975),1.9599639845,places=7)
        self.assertAlmostEqual(_normal_quantile(0.80),0.8416212336,places=7)


    def test_paired_sample_size_plan_requires_explicit_paired_design(self):
        p=protocol()
        p["sampling"].pop("paired_design")
        lock=make_lock(p)
        with self.assertRaisesRegex(ValueError,"paired_design=true"):
            make_paired_sample_size_plan(lock,-0.1,0.15)
        p=protocol()
        p["sampling"]["paired_design"]=False
        lock=make_lock(p)
        with self.assertRaisesRegex(ValueError,"paired_design=true"):
            make_paired_sample_size_plan(lock,-0.1,0.15)

    def test_paired_sample_size_plan_is_hash_bound_and_explicitly_approximate(self):
        lock=make_lock(protocol())
        plan=make_paired_sample_size_plan(lock,-0.1,0.15,alpha=0.05,power=0.80,
                                          tail="two-sided",attrition_rate=0.10)
        self.assertEqual(plan["schema_version"],"ufd.paired-sample-size-plan.v1")
        self.assertEqual(plan["primary_outcome"]["name"],"best score")
        self.assertEqual(plan["calculation"]["required_evaluable_pairs"],18)
        self.assertEqual(plan["calculation"]["planned_pairs_with_attrition_allowance"],20)
        self.assertEqual(plan["protocol_declared_sample_size"],10)
        self.assertEqual(plan["protocol_sample_size_assessment"],"below_attrition_adjusted_estimate")
        self.assertEqual(plan["additional_pairs_to_reach_estimate"],10)
        self.assertEqual(plan["planning_status"],"approximation_only_not_a_final_power_analysis")
        self.assertEqual(verify_paired_sample_size_plan(plan,lock),[])
        changed=dict(plan)
        changed["calculation"]=dict(plan["calculation"])
        changed["calculation"]["required_evaluable_pairs"]+=1
        body=dict(changed); body.pop("plan_sha256",None)
        changed["plan_sha256"]=sha_text(canonical(body))
        self.assertTrue(verify_paired_sample_size_plan(changed,lock))


    def test_paired_sample_size_plan_marks_missing_declared_sample_size(self):
        p=protocol()
        p["sampling"]["planned_sample_size"]=None
        plan=make_paired_sample_size_plan(make_lock(p),-0.1,0.15)
        self.assertIsNone(plan["protocol_declared_sample_size"])
        self.assertEqual(plan["protocol_sample_size_assessment"],"not_declared_in_protocol")
        self.assertIsNone(plan["additional_pairs_to_reach_estimate"])

    def test_paired_sample_size_plan_rejects_invalid_assumptions(self):
        lock=make_lock(protocol())
        with self.assertRaisesRegex(ValueError,"non-zero"):
            make_paired_sample_size_plan(lock,0.0,0.15)
        with self.assertRaisesRegex(ValueError,"must be positive"):
            make_paired_sample_size_plan(lock,0.1,0.0)
        with self.assertRaisesRegex(ValueError,"target power"):
            make_paired_sample_size_plan(lock,0.1,0.15,power=0.5)
        with self.assertRaisesRegex(ValueError,"attrition_rate"):
            make_paired_sample_size_plan(lock,0.1,0.15,attrition_rate=1.0)

    def test_paired_sample_size_cli_plan_and_verification(self):
        import subprocess, sys
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock=make_lock(protocol())
            lock_path=root/"protocol.lock.json"
            lock_path.write_text(json.dumps(lock),encoding="utf-8")
            out=root/"sample-size-plan.json"
            script=Path(__file__).resolve().parents[1]/"tools"/"ufd_protocol.py"
            command=[sys.executable,str(script),"plan-sample-size",str(lock_path),
                     "--effect","-0.1","--sd-difference","0.15","--alpha","0.05",
                     "--power","0.8","--attrition","0.1","--out",str(out)]
            result=subprocess.run(command,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            verify_command=[sys.executable,str(script),"verify-sample-size-plan",str(out),
                            "--protocol-lock",str(lock_path)]
            verified=subprocess.run(verify_command,capture_output=True,text=True)
            self.assertEqual(verified.returncode,0,verified.stdout+verified.stderr)


    def test_sample_size_sensitivity_is_monotonic_and_hash_bound(self):
        lock=make_lock(protocol())
        result=make_paired_sample_size_sensitivity(
            lock,[-0.20,-0.10],[0.10,0.20],alpha=0.05,power=0.80,
            tail="two-sided",attrition_rate=0.10
        )
        self.assertEqual(result["schema_version"],"ufd.paired-sample-size-sensitivity.v1")
        self.assertEqual(result["scenario_count"],4)
        lookup={(item["effect"],item["sd_difference"]):item for item in result["scenarios"]}
        self.assertGreater(lookup[(-0.10,0.20)]["required_evaluable_pairs"],
                           lookup[(-0.20,0.20)]["required_evaluable_pairs"])
        self.assertGreater(lookup[(-0.10,0.20)]["required_evaluable_pairs"],
                           lookup[(-0.10,0.10)]["required_evaluable_pairs"])
        self.assertEqual(verify_paired_sample_size_sensitivity(result,lock),[])
        changed=dict(result)
        changed["scenarios"]=[dict(item) for item in result["scenarios"]]
        changed["scenarios"][0]["required_evaluable_pairs"]+=1
        body=dict(changed); body.pop("sensitivity_sha256",None)
        changed["sensitivity_sha256"]=sha_text(canonical(body))
        self.assertTrue(verify_paired_sample_size_sensitivity(changed,lock))

    def test_sample_size_sensitivity_rejects_invalid_grid(self):
        lock=make_lock(protocol())
        with self.assertRaisesRegex(ValueError,"2 to 20"):
            make_paired_sample_size_sensitivity(lock,[-0.1],[0.1,0.2])
        with self.assertRaisesRegex(ValueError,"unique"):
            make_paired_sample_size_sensitivity(lock,[-0.1,-0.1],[0.1,0.2])
        with self.assertRaisesRegex(ValueError,"same predeclared sign"):
            make_paired_sample_size_sensitivity(lock,[-0.1,0.1],[0.1,0.2],tail="one-sided")

    def test_sample_size_sensitivity_cli_and_verification(self):
        import subprocess, sys
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock=make_lock(protocol())
            lock_path=root/"protocol.lock.json"
            lock_path.write_text(json.dumps(lock),encoding="utf-8")
            out=root/"sensitivity.json"
            script=Path(__file__).resolve().parents[1]/"tools"/"ufd_protocol.py"
            command=[sys.executable,str(script),"plan-sample-size-sensitivity",str(lock_path),
                     "--effect","-0.2","--effect","-0.1","--sd-difference","0.1","--sd-difference","0.2",
                     "--out",str(out)]
            result=subprocess.run(command,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            verify_command=[sys.executable,str(script),"verify-sample-size-sensitivity",str(out),
                            "--protocol-lock",str(lock_path)]
            verified=subprocess.run(verify_command,capture_output=True,text=True)
            self.assertEqual(verified.returncode,0,verified.stdout+verified.stderr)

    def test_bootstrap_mean_interval_is_deterministic_and_requires_two_values(self):
        self.assertIsNone(_bootstrap_mean_interval([1.0]))
        first=_bootstrap_mean_interval([-0.2,-0.1,0.0,0.1])
        second=_bootstrap_mean_interval([-0.2,-0.1,0.0,0.1])
        self.assertEqual(first,second)
        self.assertEqual(len(first),2)
        self.assertLessEqual(first[0],first[1])

    def test_ten_paired_seeds_remain_descriptive_not_confirmatory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock=make_lock(protocol())
            records=[]
            paths=[]
            for group,offset in (("random",0.0),("candidate",-0.1)):
                for seed in range(10):
                    run_id=group+"-"+str(seed)
                    artifact_rel="results/"+run_id+".json"
                    artifact=root/artifact_rel
                    artifact.parent.mkdir(parents=True,exist_ok=True)
                    artifact.write_text(json.dumps({"seed":seed}),encoding="utf-8")
                    item=manifest()
                    item["run_id"]=run_id
                    item["environment"]["optimizer"]=group
                    item["seed"]=seed
                    item["metrics"]=[{"name":"best score","value":float(seed)+offset,"unit":"objective units"}]
                    item["artifacts"]=[{"path":artifact_rel,"role":"result artifact"}]
                    record=build_run(lock,item,root)
                    records.append(record)
                    run_path="run-records/"+run_id+".json"
                    run_file=root/run_path
                    run_file.parent.mkdir(parents=True,exist_ok=True)
                    run_file.write_text(json.dumps(record,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")
                    paths.append(run_path)
            result=compare_runs(records,lock,root,"best score","optimizer","random","minimize",source_files=paths)
            paired=result["paired_comparisons"]["candidate"]
            self.assertEqual(paired["n_paired"],10)
            self.assertEqual(paired["interpretation_limit"],"descriptive_only_not_confirmatory")
            self.assertEqual(verify_comparison(result,lock,root),[])

    def test_multi_metric_comparison_keeps_metrics_independent_and_verifiable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            result=compare_metrics(
                records,lock,root,["best score","runtime"],"optimizer","random",
                {"best score":"minimize","runtime":"maximize"},source_files=paths
            )
            self.assertEqual(result["schema_version"],"ufd.experiment-multi-comparison.v1")
            self.assertEqual(set(result["metrics"]),{"best score","runtime"})
            self.assertEqual(result["metrics"]["best score"]["unit"],"objective units")
            self.assertEqual(result["metrics"]["runtime"]["unit"],"seconds")
            self.assertEqual(result["metrics"]["best score"]["direction"],"minimize")
            self.assertEqual(result["metrics"]["runtime"]["direction"],"maximize")
            self.assertEqual(verify_multi_comparison(result,lock,root),[])

    def test_multi_metric_comparison_rejects_metric_unit_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            records[3]["metrics"][1]["unit"]="milliseconds"
            body=dict(records[3]); body.pop("run_sha256",None)
            records[3]["run_sha256"]=sha_text(canonical(body))
            with self.assertRaisesRegex(ValueError,"metric unit mismatch"):
                compare_metrics(records,lock,root,["best score","runtime"],"optimizer",source_files=paths)

    def test_multi_metric_comparison_rejects_missing_metric_in_completed_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            records[0]["metrics"]=[records[0]["metrics"][0]]
            body=dict(records[0]); body.pop("run_sha256",None)
            records[0]["run_sha256"]=sha_text(canonical(body))
            with self.assertRaisesRegex(ValueError,"must contain exactly one metric named runtime"):
                compare_metrics(records,lock,root,["best score","runtime"],"optimizer",source_files=paths)

    def test_multi_metric_comparison_rejects_duplicate_metric_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            with self.assertRaisesRegex(ValueError,"must be unique"):
                compare_metrics(records,lock,root,["runtime","runtime"],"optimizer",source_files=paths)

    def test_multi_metric_cli_and_verification(self):
        import subprocess, sys
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock,records,paths=self._build_group_runs(root)
            lock_path=root/"protocol.lock.json"
            lock_path.write_text(json.dumps(lock),encoding="utf-8")
            out=root/"multi-comparison.json"
            script=Path(__file__).resolve().parents[1]/"tools"/"ufd_protocol.py"
            command=[sys.executable,str(script),"compare",*paths,"--protocol-lock",str(lock_path),
                     "--artifact-root",str(root),"--metric","best score","--metric","runtime",
                     "--group-by","optimizer","--baseline","random","--direction","minimize",
                     "--direction","maximize","--out",str(out)]
            result=subprocess.run(command,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            verify_command=[sys.executable,str(script),"verify-comparison",str(out),"--protocol-lock",str(lock_path),
                            "--artifact-root",str(root)]
            verified=subprocess.run(verify_command,capture_output=True,text=True)
            self.assertEqual(verified.returncode,0,verified.stdout+verified.stderr)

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

    def test_record_rejects_run_started_before_preregistration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); artifact=root/"results"/"result.json"
            artifact.parent.mkdir(); artifact.write_text('{"score":0.05}',encoding="utf-8")
            lock=make_lock(protocol())
            item=manifest()
            registered=datetime.fromisoformat(lock["registered_at"].replace("Z","+00:00"))
            item["started_at"]=(registered-timedelta(seconds=1)).isoformat()
            item["ended_at"]=item["started_at"]
            with self.assertRaisesRegex(ValueError,"cannot precede protocol registered_at"):
                build_run(lock,item,root)

    def test_record_accepts_run_start_equal_to_registration_instant(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); artifact=root/"results"/"result.json"
            artifact.parent.mkdir(); artifact.write_text('{"score":0.05}',encoding="utf-8")
            lock=make_lock(protocol())
            item=manifest()
            item["started_at"]=lock["registered_at"]
            item["ended_at"]=lock["registered_at"]
            record=build_run(lock,item,root)
            self.assertEqual(verify_run(record,lock,root),[])

    def test_verify_rejects_pre_registration_run_even_when_record_is_rehashed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); artifact=root/"results"/"result.json"
            artifact.parent.mkdir(); artifact.write_text('{"score":0.05}',encoding="utf-8")
            lock=make_lock(protocol())
            record=build_run(lock,manifest(),root)
            registered=datetime.fromisoformat(lock["registered_at"].replace("Z","+00:00"))
            record["started_at"]=(registered-timedelta(seconds=1)).isoformat()
            record["ended_at"]=record["started_at"]
            body=dict(record); body.pop("run_sha256",None)
            record["run_sha256"]=sha_text(canonical(body))
            errors=verify_run(record,lock,root)
            self.assertTrue(any("started_at precedes protocol registered_at" in error for error in errors))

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
            lock=make_lock(protocol())
            item=manifest()
            with self.assertRaises(ValueError): build_run(lock,item,Path(tmp))

    def test_protocol_revision_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); artifact=root/"results"/"result.json"
            artifact.parent.mkdir(); artifact.write_text("{}",encoding="utf-8")
            lock=make_lock(protocol()); run=build_run(lock,manifest(),root)
            other=make_lock({**protocol(),"protocol_id":"X-000002"})
            self.assertTrue(any("different protocol revision" in x for x in verify_run(run,other,root)))


    def test_metric_uncertainty_requires_explicit_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            artifact=root/"results"/"result.json"
            artifact.parent.mkdir(); artifact.write_text("{}",encoding="utf-8")
            lock=make_lock(protocol())
            item=manifest()
            item["metrics"][0].pop("uncertainty_type",None)
            with self.assertRaisesRegex(ValueError,"uncertainty_type is required"):
                build_run(lock,item,root)

    def test_confidence_interval_uncertainty_requires_valid_confidence_level(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            artifact=root/"results"/"result.json"
            artifact.parent.mkdir(); artifact.write_text("{}",encoding="utf-8")
            lock=make_lock(protocol())
            item=manifest()
            item["metrics"][0]["uncertainty_type"]="confidence_interval_half_width"
            item["metrics"][0].pop("confidence_level",None)
            with self.assertRaisesRegex(ValueError,"confidence_level"):
                build_run(lock,item,root)
            item["metrics"][0]["confidence_level"]=0.95
            record=build_run(lock,item,root)
            self.assertEqual(record["metrics"][0]["confidence_level"],0.95)

    def test_verify_rejects_unknown_uncertainty_semantics_even_after_rehash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); artifact=root/"results"/"result.json"
            artifact.parent.mkdir(); artifact.write_text("{}",encoding="utf-8")
            lock=make_lock(protocol()); record=build_run(lock,manifest(),root)
            record["metrics"][0]["uncertainty_type"]="guessed"
            body=dict(record); body.pop("run_sha256",None)
            record["run_sha256"]=sha_text(canonical(body))
            self.assertTrue(any("missing or invalid uncertainty_type" in error for error in verify_run(record,lock,root)))

    def test_run_manifest_rejects_unknown_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); artifact=root/"results"/"result.json"
            artifact.parent.mkdir(); artifact.write_text("{}",encoding="utf-8")
            lock=make_lock(protocol())
            bad=manifest(); bad["operator_name"]="typo field"
            with self.assertRaises(ValueError):
                build_run(lock,bad,root)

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
            lock=make_lock(protocol())
            bad=manifest(); bad["metrics"][0]["value"]=float("nan")
            with self.assertRaises(ValueError): build_run(lock,bad,root)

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
