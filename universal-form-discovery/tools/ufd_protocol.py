#!/usr/bin/env python3
"""Freeze experiment protocols and verify run manifests and artifact hashes.

This records/checks manifests. It never runs laboratory procedures and cannot prove
that an operator, instrument, approval, or reported observation is authentic.
"""
import argparse, hashlib, json, math, os, random, re, statistics, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path

PROTOCOL_SCHEMA = "ufd.experiment-protocol.v1"
LOCK_SCHEMA = "ufd.experiment-lock.v1"
RUN_SCHEMA = "ufd.experiment-run.v1"
DESIGNS = {"computational","simulation","in_vitro","in_vivo","clinical","observational","survey","qualitative","engineering_test","other"}
ETHICS = {"not_applicable","pending","approved","not_approved","prohibited"}
OUTCOMES = {"completed","failed","inconclusive"}
UNCERTAINTY_TYPES = {"standard_deviation","standard_error","confidence_interval_half_width","measurement_uncertainty","other"}
CLAIM_ID = re.compile(r"^C-[A-Z0-9][A-Z0-9._-]{0,63}$")


def now():
    return datetime.now(timezone.utc).isoformat()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha_text(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sha_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load(path):
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("JSON root must be an object")
    return value


def text(value, maximum=4000):
    return isinstance(value, str) and 1 <= len(value.strip()) <= maximum


def timestamp(value):
    if not isinstance(value, str):
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.tzinfo is not None and parsed.utcoffset() is not None
    except ValueError:
        return False


def validate_protocol(p):
    if not isinstance(p, dict):
        return ["protocol root must be an object"]
    errors = []
    if p.get("schema_version") != PROTOCOL_SCHEMA:
        errors.append("schema_version must be " + PROTOCOL_SCHEMA)
    for key in ("protocol_id","title","domain","objective","system","comparator","limitations"):
        if not text(p.get(key), 2000 if key == "title" else 4000):
            errors.append(key + " must be non-empty text")
    if isinstance(p.get("protocol_id"), str) and not re.fullmatch(r"X-[A-Z0-9][A-Z0-9._-]{0,63}", p["protocol_id"]):
        errors.append("protocol_id must use X-... identifier format")
    if not isinstance(p.get("design_type"), str) or p.get("design_type") not in DESIGNS:
        errors.append("design_type is unsupported")
    claims = p.get("linked_claims")
    if not isinstance(claims, list) or not claims or any(not isinstance(x, str) or not CLAIM_ID.fullmatch(x) for x in claims):
        errors.append("linked_claims must contain one or more C-... identifiers")
    elif len(set(claims)) != len(claims):
        errors.append("linked_claims contains duplicates")
    sampling = p.get("sampling")
    if not isinstance(sampling, dict):
        errors.append("sampling must be an object")
    else:
        for key in ("unit_of_analysis","sampling_method","sample_size_rationale"):
            if not text(sampling.get(key)):
                errors.append("sampling." + key + " must be non-empty text")
        if "paired_design" in sampling and not isinstance(sampling.get("paired_design"), bool):
            errors.append("sampling.paired_design must be a boolean when supplied")
        size = sampling.get("planned_sample_size")
        if size is not None and (isinstance(size, bool) or not isinstance(size, int) or size < 1):
            errors.append("sampling.planned_sample_size must be a positive integer or null")
        for key in ("inclusion_criteria","exclusion_criteria"):
            value = sampling.get(key)
            if not isinstance(value, list) or any(not text(x) for x in value):
                errors.append("sampling." + key + " must be a list of non-empty strings")
    variables = p.get("variables")
    if not isinstance(variables, dict):
        errors.append("variables must be an object")
    else:
        for key in ("independent","dependent","controlled","potential_confounders"):
            value = variables.get(key)
            if not isinstance(value, list) or any(not text(x) for x in value):
                errors.append("variables." + key + " must be a list of non-empty strings")
            elif key in ("independent","dependent") and not value:
                errors.append("variables." + key + " must not be empty")
    steps = p.get("procedure")
    if not isinstance(steps, list) or not steps or any(not text(x) for x in steps):
        errors.append("procedure must be a non-empty list of non-empty steps")
    primary = p.get("primary_outcome")
    if not isinstance(primary, dict):
        errors.append("primary_outcome must be an object")
    else:
        for key in ("name","definition","unit","measurement_method"):
            if not text(primary.get(key)):
                errors.append("primary_outcome." + key + " must be non-empty text")
    for key in ("success_criteria","failure_criteria","secondary_outcomes"):
        value = p.get(key, [])
        if not isinstance(value, list) or any(not text(x) for x in value):
            errors.append(key + " must be a list of non-empty strings")
    if not p.get("success_criteria"):
        errors.append("success_criteria must not be empty")
    if not p.get("failure_criteria"):
        errors.append("failure_criteria must not be empty")
    analysis = p.get("analysis_plan")
    if not isinstance(analysis, dict):
        errors.append("analysis_plan must be an object")
    else:
        for key in ("primary_analysis","decision_rule","missing_data","exclusions","sensitivity_analysis"):
            if not text(analysis.get(key)):
                errors.append("analysis_plan." + key + " must be non-empty text")
    safety = p.get("safety_ethics")
    if not isinstance(safety, dict):
        errors.append("safety_ethics must be an object")
    else:
        for key in ("risk_assessment","applicability_rationale","mitigation"):
            if not text(safety.get(key)):
                errors.append("safety_ethics." + key + " must be non-empty text")
        if not isinstance(safety.get("ethics_status"), str) or safety.get("ethics_status") not in ETHICS:
            errors.append("safety_ethics.ethics_status is unsupported")
        approval = safety.get("approval_reference")
        if approval is not None and not text(approval):
            errors.append("approval_reference must be non-empty text when supplied")
        if safety.get("ethics_status") == "approved" and approval is None:
            errors.append("approved ethics status requires approval_reference")
    if p.get("registered_at") is not None and not timestamp(p["registered_at"]):
        errors.append("registered_at must be timezone-aware ISO-8601")
    return errors


def make_lock(protocol):
    errors = validate_protocol(protocol)
    if errors:
        raise ValueError("\n".join(errors))
    frozen = dict(protocol)
    if frozen.get("registered_at"):
        raise ValueError("protocol already registered; create a new revision to re-register")
    frozen["registered_at"] = now()
    frozen["status"] = "registered"
    return {"schema_version":LOCK_SCHEMA,"protocol_id":frozen["protocol_id"],
            "registered_at":frozen["registered_at"],"protocol_sha256":sha_text(canonical(frozen)),
            "protocol":frozen,"notice":"SHA-256 detects changes but is not a signature or trusted timestamp."}


def validate_lock(lock):
    if not isinstance(lock, dict) or lock.get("schema_version") != LOCK_SCHEMA:
        return ["invalid protocol-lock schema"]
    p = lock.get("protocol")
    errors = validate_protocol(p)
    if not isinstance(p, dict):
        return errors
    if p.get("status") != "registered":
        errors.append("embedded protocol status must be registered")
    if lock.get("protocol_id") != p.get("protocol_id") or lock.get("registered_at") != p.get("registered_at"):
        errors.append("lock metadata does not match embedded protocol")
    try:
        if lock.get("protocol_sha256") != sha_text(canonical(p)):
            errors.append("protocol SHA-256 mismatch")
    except (TypeError, ValueError):
        errors.append("embedded protocol cannot be canonically encoded")
    return errors


def resolve_artifact(root, relative):
    if not isinstance(relative, str) or not relative.strip():
        raise ValueError("artifact path must be non-empty text")
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("artifact path must be relative and cannot traverse parent directories")
    base = Path(root).resolve()
    resolved = (base / rel).resolve()
    try:
        resolved.relative_to(base)
    except ValueError as exc:
        raise ValueError("artifact path resolves outside artifact root") from exc
    if not resolved.is_file():
        raise ValueError("artifact missing or not a file: " + relative)
    return resolved


def build_run(lock, manifest, root):
    lock_errors = validate_lock(lock)
    if lock_errors:
        raise ValueError("invalid protocol lock:\n" + "\n".join(lock_errors))
    if not isinstance(manifest, dict):
        raise ValueError("run manifest must be an object")
    allowed_manifest_fields = {"run_id","operator","started_at","ended_at","outcome","environment",
                               "seed","deviations","metrics","artifacts","summary"}
    unknown_manifest_fields = set(manifest) - allowed_manifest_fields
    if unknown_manifest_fields:
        raise ValueError("unknown run manifest fields: " + ", ".join(sorted(unknown_manifest_fields)))
    for key in ("run_id","operator"):
        if not text(manifest.get(key), 1000):
            raise ValueError(key + " must be non-empty text")
    env = manifest.get("environment")
    if not isinstance(env, dict) or not env or any(not text(k,200) or not text(v,1000) for k,v in env.items()):
        raise ValueError("environment must be a non-empty object of named string values")
    start, end = manifest.get("started_at"), manifest.get("ended_at")
    if not timestamp(start) or not timestamp(end):
        raise ValueError("started_at and ended_at must be timezone-aware ISO-8601")
    start_dt = datetime.fromisoformat(start.replace("Z","+00:00"))
    end_dt = datetime.fromisoformat(end.replace("Z","+00:00"))
    registered_dt = datetime.fromisoformat(lock["registered_at"].replace("Z","+00:00"))
    if end_dt < start_dt:
        raise ValueError("ended_at cannot precede started_at")
    if start_dt < registered_dt:
        raise ValueError("started_at cannot precede protocol registered_at; runs must start after preregistration")
    outcome = manifest.get("outcome")
    if not isinstance(outcome, str) or outcome not in OUTCOMES:
        raise ValueError("outcome must be completed, failed or inconclusive")
    deviations = manifest.get("deviations", [])
    if not isinstance(deviations,list) or any(not text(x) for x in deviations):
        raise ValueError("deviations must be a list of non-empty strings")
    metrics = manifest.get("metrics",[])
    if not isinstance(metrics,list):
        raise ValueError("metrics must be an array")
    clean_metrics=[]
    metric_names=set()
    for i,m in enumerate(metrics):
        if not isinstance(m,dict) or not text(m.get("name")) or not text(m.get("unit"),200):
            raise ValueError("metric "+str(i)+" needs name and unit")
        unknown_metric_fields = set(m) - {"name","value","unit","uncertainty","uncertainty_type","confidence_level","sample_size"}
        if unknown_metric_fields:
            raise ValueError("unknown metric fields at index "+str(i)+": "+", ".join(sorted(unknown_metric_fields)))
        value=m.get("value")
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
            raise ValueError("metric "+str(i)+" value must be finite numeric")
        if m["name"].strip() in metric_names:
            raise ValueError("duplicate metric name: " + m["name"])
        metric_names.add(m["name"].strip())
        clean={"name":m["name"].strip(),"value":float(value),"unit":m["unit"].strip()}
        uncertainty=m.get("uncertainty")
        uncertainty_type=m.get("uncertainty_type")
        confidence_level=m.get("confidence_level")
        if uncertainty is not None:
            if isinstance(uncertainty,bool) or not isinstance(uncertainty,(int,float)) or not math.isfinite(uncertainty) or uncertainty<0:
                raise ValueError("metric uncertainty must be finite and non-negative")
            if uncertainty_type not in UNCERTAINTY_TYPES:
                raise ValueError("metric uncertainty_type is required and must identify the meaning of uncertainty")
            if uncertainty_type == "confidence_interval_half_width":
                if (isinstance(confidence_level,bool) or not isinstance(confidence_level,(int,float))
                    or not math.isfinite(confidence_level) or not 0 < confidence_level < 1):
                    raise ValueError("confidence_interval_half_width requires confidence_level strictly between 0 and 1")
            elif confidence_level is not None:
                raise ValueError("confidence_level is only valid for confidence_interval_half_width")
            clean["uncertainty"]=float(uncertainty)
            clean["uncertainty_type"]=uncertainty_type
            if confidence_level is not None:
                clean["confidence_level"]=float(confidence_level)
        elif uncertainty_type is not None or confidence_level is not None:
            raise ValueError("uncertainty_type/confidence_level cannot be supplied without uncertainty")
        n=m.get("sample_size")
        if n is not None:
            if isinstance(n,bool) or not isinstance(n,int) or n<1:
                raise ValueError("metric sample_size must be a positive integer")
            clean["sample_size"]=n
        clean_metrics.append(clean)
    artifacts=manifest.get("artifacts",[])
    if not isinstance(artifacts,list):
        raise ValueError("artifacts must be an array")
    clean_artifacts=[]; seen=set()
    for i,item in enumerate(artifacts):
        if not isinstance(item,dict):
            raise ValueError("artifact "+str(i)+" must be an object")
        unknown_artifact_fields = set(item) - {"path","role"}
        if unknown_artifact_fields:
            raise ValueError("unknown artifact fields at index "+str(i)+": "+", ".join(sorted(unknown_artifact_fields)))
        rel=item.get("path"); resolved=resolve_artifact(root,rel); rel=Path(rel).as_posix()
        if rel in seen:
            raise ValueError("duplicate artifact path: "+rel)
        seen.add(rel); role=item.get("role","result_artifact")
        if not text(role,200):
            raise ValueError("artifact role must be non-empty text")
        clean_artifacts.append({"path":rel,"role":role,"sha256":sha_file(resolved),"size_bytes":resolved.stat().st_size})
    seed=manifest.get("seed")
    if seed is not None and (isinstance(seed,bool) or not isinstance(seed,int)):
        raise ValueError("seed must be an integer when supplied")
    summary=manifest.get("summary","")
    if not isinstance(summary,str) or (summary and not text(summary)):
        raise ValueError("summary must be text and non-empty when supplied")
    record = {"schema_version":RUN_SCHEMA,"protocol_id":lock["protocol_id"],"protocol_sha256":lock["protocol_sha256"],
              "run_id":manifest["run_id"],"operator":manifest["operator"],"started_at":start,"ended_at":end,
              "recorded_at":now(),"outcome":outcome,"environment":env,"seed":seed,"deviations":deviations,
              "metrics":clean_metrics,"artifacts":clean_artifacts,"summary":summary}
    record["run_sha256"] = sha_text(canonical(record))
    return record


def verify_run(record, lock, root):
    errors=[]
    if not isinstance(record,dict) or record.get("schema_version")!=RUN_SCHEMA:
        return ["invalid run-record schema"]
    allowed_record_fields = {"schema_version","protocol_id","protocol_sha256","run_id","operator","started_at",
                             "ended_at","recorded_at","outcome","environment","seed","deviations","metrics",
                             "artifacts","summary","run_sha256"}
    unknown_record_fields = set(record) - allowed_record_fields
    errors = (["unknown run-record fields: " + ", ".join(sorted(unknown_record_fields))]
              if unknown_record_fields else [])
    lock_errors=validate_lock(lock)
    if lock_errors:
        return ["invalid protocol lock: "+"; ".join(lock_errors)]
    if record.get("protocol_id")!=lock["protocol_id"] or record.get("protocol_sha256")!=lock["protocol_sha256"]:
        errors.append("run record references a different protocol revision")
    body = dict(record)
    claimed_run_sha = body.pop("run_sha256", None)
    try:
        if claimed_run_sha != sha_text(canonical(body)):
            errors.append("run-record SHA-256 mismatch")
    except (TypeError, ValueError):
        errors.append("run record cannot be canonically encoded")
    if not isinstance(record.get("run_id"), str) or not text(record.get("run_id"), 1000):
        errors.append("invalid run_id")
    if not isinstance(record.get("operator"), str) or not text(record.get("operator"), 1000):
        errors.append("invalid operator")
    if not isinstance(record.get("outcome"), str) or record.get("outcome") not in OUTCOMES:
        errors.append("invalid run outcome")
    if not timestamp(record.get("started_at")) or not timestamp(record.get("ended_at")) or not timestamp(record.get("recorded_at")):
        errors.append("invalid run timestamps")
    else:
        start_dt = datetime.fromisoformat(record["started_at"].replace("Z","+00:00"))
        end_dt = datetime.fromisoformat(record["ended_at"].replace("Z","+00:00"))
        registered_dt = datetime.fromisoformat(lock["registered_at"].replace("Z","+00:00"))
        if end_dt < start_dt:
            errors.append("ended_at precedes started_at")
        if start_dt < registered_dt:
            errors.append("started_at precedes protocol registered_at")
    env = record.get("environment")
    if not isinstance(env, dict) or not env or any(not isinstance(k,str) or not text(v,1000) for k,v in env.items()):
        errors.append("invalid environment record")
    deviations = record.get("deviations")
    if not isinstance(deviations,list) or any(not text(x) for x in deviations):
        errors.append("invalid deviations list")
    seed = record.get("seed")
    if seed is not None and (isinstance(seed,bool) or not isinstance(seed,int)):
        errors.append("invalid seed")
    if not isinstance(record.get("metrics"),list) or not isinstance(record.get("artifacts"),list):
        errors.append("metrics and artifacts must be arrays")
        return errors
    metric_names=set()
    for index,metric in enumerate(record["metrics"]):
        if not isinstance(metric,dict):
            errors.append("invalid metric record at index "+str(index))
            continue
        unknown_metric_fields=set(metric)-{"name","value","unit","uncertainty","uncertainty_type","confidence_level","sample_size"}
        if unknown_metric_fields:
            errors.append("unknown metric fields at index "+str(index))
        name,unit,value=metric.get("name"),metric.get("unit"),metric.get("value")
        if not text(name,4000) or not text(unit,200):
            errors.append("invalid metric name or unit at index "+str(index))
        elif name in metric_names:
            errors.append("duplicate metric name: "+name)
        else:
            metric_names.add(name)
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
            errors.append("invalid metric value at index "+str(index))
        uncertainty=metric.get("uncertainty")
        uncertainty_type=metric.get("uncertainty_type")
        confidence_level=metric.get("confidence_level")
        if uncertainty is not None:
            if isinstance(uncertainty,bool) or not isinstance(uncertainty,(int,float)) or not math.isfinite(uncertainty) or uncertainty<0:
                errors.append("invalid metric uncertainty at index "+str(index))
            if uncertainty_type not in UNCERTAINTY_TYPES:
                errors.append("missing or invalid uncertainty_type at index "+str(index))
            if uncertainty_type == "confidence_interval_half_width":
                if (isinstance(confidence_level,bool) or not isinstance(confidence_level,(int,float))
                    or not math.isfinite(confidence_level) or not 0 < confidence_level < 1):
                    errors.append("invalid confidence_level for metric at index "+str(index))
            elif confidence_level is not None:
                errors.append("confidence_level is only valid for confidence_interval_half_width at index "+str(index))
        elif uncertainty_type is not None or confidence_level is not None:
            errors.append("uncertainty_type/confidence_level without uncertainty at index "+str(index))
        sample_size=metric.get("sample_size")
        if sample_size is not None and (isinstance(sample_size,bool) or not isinstance(sample_size,int) or sample_size<1):
            errors.append("invalid metric sample_size at index "+str(index))
    summary=record.get("summary","")
    if summary and not text(summary):
        errors.append("invalid run summary")
    if not isinstance(record.get("protocol_id"),str) or not text(record.get("protocol_id"),100):
        errors.append("invalid protocol_id")
    artifact_paths=set()
    for index,artifact in enumerate(record["artifacts"]):
        if not isinstance(artifact,dict):
            errors.append("invalid artifact record at index "+str(index))
            continue
        unknown_artifact_fields=set(artifact)-{"path","role","sha256","size_bytes"}
        if unknown_artifact_fields:
            errors.append("unknown artifact fields at index "+str(index))
        relative=artifact.get("path")
        if not isinstance(relative,str) or not relative.strip():
            errors.append("invalid artifact path at index "+str(index))
            continue
        normalized=Path(relative).as_posix()
        if normalized in artifact_paths:
            errors.append("duplicate artifact path: "+normalized)
            continue
        artifact_paths.add(normalized)
        if not text(artifact.get("role"),200):
            errors.append("invalid artifact role: "+normalized)
        digest=artifact.get("sha256")
        if not isinstance(digest,str) or not re.fullmatch(r"[0-9a-f]{64}",digest):
            errors.append("invalid artifact SHA-256 field: "+normalized)
        size=artifact.get("size_bytes")
        if isinstance(size,bool) or not isinstance(size,int) or size<0:
            errors.append("invalid artifact size field: "+normalized)
        try:
            path=resolve_artifact(root,relative)
            if isinstance(digest,str) and digest!=sha_file(path):
                errors.append("artifact SHA-256 mismatch: "+normalized)
            if isinstance(size,int) and not isinstance(size,bool) and size!=path.stat().st_size:
                errors.append("artifact size mismatch: "+normalized)
        except (OSError,ValueError) as exc:
            errors.append("artifact verification failed: "+str(exc))
    return errors



COMPARISON_SCHEMA = "ufd.experiment-comparison.v1"
MULTI_COMPARISON_SCHEMA = "ufd.experiment-multi-comparison.v1"
PLAN_SCHEMA = "ufd.paired-sample-size-plan.v1"
SENSITIVITY_SCHEMA = "ufd.paired-sample-size-sensitivity.v1"


def _bootstrap_median_interval(values, resamples=2000):
    if len(values) < 2:
        return None
    rng = random.Random(0xA11CE)
    samples = sorted(
        float(statistics.median(rng.choices(values, k=len(values))))
        for _ in range(resamples)
    )
    return [
        samples[int(0.025 * (resamples - 1))],
        samples[int(0.975 * (resamples - 1))]
    ]


def _bootstrap_mean_interval(values, resamples=2000):
    if len(values) < 2:
        return None
    rng = random.Random(0xB0075)
    samples = sorted(
        float(statistics.fmean(rng.choices(values, k=len(values))))
        for _ in range(resamples)
    )
    return [
        samples[int(0.025 * (resamples - 1))],
        samples[int(0.975 * (resamples - 1))]
    ]


def compare_runs(records, lock, root, metric_name, group_by,
                 baseline=None, direction=None, source_files=None):
    """Verify and summarize records from one frozen protocol; keep failures visible."""
    if not isinstance(records, list) or not 1 <= len(records) <= 10000:
        raise ValueError("comparison needs 1 to 10,000 run records")
    if not text(metric_name, 4000):
        raise ValueError("metric name must be non-empty text")
    if not text(group_by, 200):
        raise ValueError("group_by must be a non-empty environment field name")
    if baseline is not None and not text(baseline, 1000):
        raise ValueError("baseline group must be non-empty text")
    if direction is not None and direction not in {"minimize", "maximize"}:
        raise ValueError("direction must be minimize or maximize")
    if direction is not None and baseline is None:
        raise ValueError("direction requires a declared baseline group")
    if source_files is not None and (
        not isinstance(source_files, list) or len(source_files) != len(records)
    ):
        raise ValueError("source_files must contain one path per run record")

    lock_errors = validate_lock(lock)
    if lock_errors:
        raise ValueError("invalid protocol lock: " + "; ".join(lock_errors))

    groups = {}
    seen_run_ids = set()
    seen_runs = []
    metric_unit = None
    shared_control_environment = None

    for index, record in enumerate(records):
        errors = verify_run(record, lock, root)
        if errors:
            run_label = record.get("run_id", str(index)) if isinstance(record, dict) else str(index)
            raise ValueError("run " + str(run_label) + " failed verification: " + "; ".join(errors))
        run_id = record["run_id"]
        if run_id in seen_run_ids:
            raise ValueError("duplicate run_id in comparison: " + run_id)
        seen_run_ids.add(run_id)

        environment = record["environment"]
        group_name = environment.get(group_by)
        if not text(group_name, 1000):
            raise ValueError("run " + run_id + " lacks a non-empty environment field: " + group_by)
        control_environment = {key: value for key, value in environment.items() if key != group_by}
        if shared_control_environment is None:
            shared_control_environment = control_environment
        elif canonical(control_environment) != canonical(shared_control_environment):
            raise ValueError(
                "non-group environment mismatch in run " + run_id
                + "; only the declared grouping field may differ"
            )

        group = groups.setdefault(group_name, {
            "runs_total": 0, "completed": 0, "failed": 0, "inconclusive": 0,
            "metric_values": [], "seed_map": {}
        })
        group["runs_total"] += 1
        outcome = record["outcome"]
        group[outcome] += 1

        if outcome == "completed":
            matching = [item for item in record["metrics"] if item.get("name") == metric_name]
            if len(matching) != 1:
                raise ValueError("completed run " + run_id + " must contain exactly one metric named " + metric_name)
            selected_metric = matching[0]
            unit = selected_metric["unit"]
            if metric_unit is None:
                metric_unit = unit
            elif unit != metric_unit:
                raise ValueError("metric unit mismatch: expected " + metric_unit + ", got " + unit + " in " + run_id)
            value = float(selected_metric["value"])
            seed = record.get("seed")
            if seed is not None and seed in group["seed_map"]:
                raise ValueError("duplicate completed seed " + str(seed) + " in group " + group_name)
            group["metric_values"].append({
                "run_id": run_id, "seed": seed, "value": value,
                "uncertainty": selected_metric.get("uncertainty"),
                "uncertainty_type": selected_metric.get("uncertainty_type"),
                "confidence_level": selected_metric.get("confidence_level"),
                "sample_size": selected_metric.get("sample_size")
            })
            if seed is not None:
                group["seed_map"][seed] = value

        source_metadata = {}
        if source_files is not None:
            relative = Path(source_files[index]).as_posix()
            source_path = resolve_artifact(root, relative)
            source_metadata = {
                "source_path": relative,
                "source_file_sha256": sha_file(source_path)
            }
        seen_runs.append({
            "run_id": run_id,
            "run_sha256": record["run_sha256"],
            "outcome": outcome,
            "group": group_name,
            "seed": record.get("seed"),
            **source_metadata
        })

    if len(groups) < 2:
        raise ValueError("comparison requires at least two distinct groups")
    if baseline is not None and baseline not in groups:
        raise ValueError("baseline group not present: " + baseline)

    group_results = {}
    for group_name, group in sorted(groups.items()):
        values = [entry["value"] for entry in group["metric_values"]]
        uncertainty_type_counts = {}
        for entry in group["metric_values"]:
            kind = entry.get("uncertainty_type")
            if kind is not None:
                uncertainty_type_counts[kind] = uncertainty_type_counts.get(kind, 0) + 1
        group_results[group_name] = {
            "runs_total": group["runs_total"],
            "completed": group["completed"],
            "failed": group["failed"],
            "inconclusive": group["inconclusive"],
            "metric": metric_name,
            "unit": metric_unit,
            "n_metric_values": len(values),
            "mean": float(statistics.fmean(values)) if values else None,
            "median": float(statistics.median(values)) if values else None,
            "sample_stdev": float(statistics.stdev(values)) if len(values) > 1 else (0.0 if values else None),
            "minimum": min(values) if values else None,
            "maximum": max(values) if values else None,
            "uncertainty_type_counts": uncertainty_type_counts,
            "values": group["metric_values"]
        }

    paired_results = {}
    if baseline is not None:
        baseline_map = groups[baseline]["seed_map"]
        for group_name, group in sorted(groups.items()):
            if group_name == baseline:
                continue
            candidate_map = group["seed_map"]
            baseline_entries = groups[baseline]["metric_values"]
            candidate_entries = group["metric_values"]
            common_seeds = sorted(set(baseline_map) & set(candidate_map))
            unmatched_baseline_seeds = sorted(set(baseline_map) - set(candidate_map))
            unmatched_candidate_seeds = sorted(set(candidate_map) - set(baseline_map))
            baseline_without_seed = sum(entry["seed"] is None for entry in baseline_entries)
            candidate_without_seed = sum(entry["seed"] is None for entry in candidate_entries)
            deltas = [candidate_map[seed] - baseline_map[seed] for seed in common_seeds]
            wins = ties = losses = None
            interpretation = "candidate minus baseline; sign is descriptive only"
            if direction == "minimize":
                wins = sum(delta < 0 for delta in deltas)
                ties = sum(delta == 0 for delta in deltas)
                losses = sum(delta > 0 for delta in deltas)
                interpretation = "negative favors candidate for minimization"
            elif direction == "maximize":
                wins = sum(delta > 0 for delta in deltas)
                ties = sum(delta == 0 for delta in deltas)
                losses = sum(delta < 0 for delta in deltas)
                interpretation = "positive favors candidate for maximization"
            paired_results[group_name] = {
                "baseline": baseline,
                "paired_seeds": common_seeds,
                "n_paired": len(deltas),
                "baseline_completed_with_seed": len(baseline_map),
                "candidate_completed_with_seed": len(candidate_map),
                "baseline_completed_without_seed": baseline_without_seed,
                "candidate_completed_without_seed": candidate_without_seed,
                "unmatched_baseline_seeds": unmatched_baseline_seeds,
                "unmatched_candidate_seeds": unmatched_candidate_seeds,
                "n_unpaired_baseline_metric_values": len(baseline_entries) - len(deltas),
                "n_unpaired_candidate_metric_values": len(candidate_entries) - len(deltas),
                "median_delta_candidate_minus_baseline": float(statistics.median(deltas)) if deltas else None,
                "mean_delta_candidate_minus_baseline": float(statistics.fmean(deltas)) if deltas else None,
                "minimum_delta": min(deltas) if deltas else None,
                "maximum_delta": max(deltas) if deltas else None,
                "sample_stdev_delta": statistics.stdev(deltas) if len(deltas) > 1 else (0.0 if deltas else None),
                "bootstrap_95_ci_median_delta": _bootstrap_median_interval(deltas),
                "bootstrap_95_ci_mean_delta": _bootstrap_mean_interval(deltas),
                "bootstrap_resamples": 2000 if len(deltas) > 1 else 0,
                "bootstrap_method": "percentile_bootstrap_with_replacement",
                "bootstrap_seed_median": 659918,
                "bootstrap_seed_mean": 721013,
                "interpretation_limit": "exploratory_fewer_than_10_paired_seeds" if len(deltas) < 10 else "descriptive_only_not_confirmatory",
                "candidate_wins": wins,
                "ties": ties,
                "candidate_losses": losses,
                "delta_interpretation": interpretation
            }

    result = {
        "schema_version": COMPARISON_SCHEMA,
        "protocol_id": lock["protocol_id"],
        "protocol_sha256": lock["protocol_sha256"],
        "metric": metric_name,
        "unit": metric_unit,
        "group_by": group_by,
        "baseline_group": baseline,
        "direction": direction,
        "shared_control_environment": shared_control_environment or {},
        "groups": group_results,
        "paired_comparisons": paired_results,
        "input_runs": seen_runs,
        "comparison_limits": {
            "failed_and_inconclusive_runs_are_counted_but_excluded_from_metric_summaries": True,
            "bootstrap_interval_is_descriptive_not_a_significance_test": True,
            "only_runs_verified_against_the_same_protocol_lock_are_included": True
        }
    }
    result["comparison_sha256"] = sha_text(canonical(result))
    return result



def compare_metrics(records, lock, root, metric_names, group_by,
                    baseline=None, directions=None, source_files=None):
    """Create independent, protocol-verified comparisons for multiple metrics."""
    if not isinstance(metric_names, list) or not 2 <= len(metric_names) <= 50:
        raise ValueError("multi-metric comparison needs 2 to 50 metric names")
    if any(not text(name, 4000) for name in metric_names):
        raise ValueError("every metric name must be non-empty text")
    if len(set(metric_names)) != len(metric_names):
        raise ValueError("metric names must be unique")
    if source_files is None:
        raise ValueError("multi-metric comparisons require source_files for reproducible verification")
    if directions is None:
        directions = {}
    if not isinstance(directions, dict) or set(directions) - set(metric_names):
        raise ValueError("directions must map only selected metric names")
    if any(value not in {"minimize", "maximize", None} for value in directions.values()):
        raise ValueError("metric directions must be minimize, maximize, or null")

    reports = {}
    for metric_name in sorted(metric_names):
        reports[metric_name] = compare_runs(
            records, lock, root, metric_name, group_by, baseline,
            directions.get(metric_name), source_files=source_files
        )

    first = reports[sorted(reports)[0]]
    result = {
        "schema_version": MULTI_COMPARISON_SCHEMA,
        "protocol_id": lock["protocol_id"],
        "protocol_sha256": lock["protocol_sha256"],
        "group_by": group_by,
        "baseline_group": baseline,
        "metrics": reports,
        "input_runs": first["input_runs"],
        "comparison_limits": {
            "metrics_are_analyzed_independently": True,
            "no_composite_score_is_created": True,
            "no_multiple_testing_correction_or_confirmatory_inference_is_performed": True,
            "each_metric_retains_its_own_unit_and_uncertainty_metadata": True
        }
    }
    result["multi_comparison_sha256"] = sha_text(canonical(result))
    return result


def verify_multi_comparison(comparison, lock, root):
    if not isinstance(comparison, dict) or comparison.get("schema_version") != MULTI_COMPARISON_SCHEMA:
        return ["invalid experiment-multi-comparison schema"]
    body = dict(comparison)
    claimed = body.pop("multi_comparison_sha256", None)
    try:
        if claimed != sha_text(canonical(body)):
            return ["multi-comparison SHA-256 mismatch"]
    except (TypeError, ValueError):
        return ["multi-comparison cannot be canonically encoded"]

    metrics = comparison.get("metrics")
    source_runs = comparison.get("input_runs")
    if not isinstance(metrics, dict) or not 2 <= len(metrics) <= 50:
        return ["multi-comparison metrics must contain 2 to 50 entries"]
    if not isinstance(source_runs, list) or not 1 <= len(source_runs) <= 10000:
        return ["multi-comparison input_runs must contain 1 to 10,000 entries"]
    expected_limits = {
        "metrics_are_analyzed_independently": True,
        "no_composite_score_is_created": True,
        "no_multiple_testing_correction_or_confirmatory_inference_is_performed": True,
        "each_metric_retains_its_own_unit_and_uncertainty_metadata": True
    }
    if comparison.get("comparison_limits") != expected_limits:
        return ["multi-comparison limits declaration is invalid"]

    records = []
    paths = []
    for index, item in enumerate(source_runs):
        if not isinstance(item, dict):
            return ["multi-comparison input run entry is invalid at index " + str(index)]
        relative = item.get("source_path")
        if not isinstance(relative, str) or not relative:
            return ["multi-comparison lacks source_path at index " + str(index)]
        try:
            source_path = resolve_artifact(root, relative)
            if item.get("source_file_sha256") != sha_file(source_path):
                return ["input run file SHA-256 mismatch: " + relative]
            record = load(source_path)
            if not isinstance(record, dict) or record.get("run_sha256") != item.get("run_sha256"):
                return ["input run record hash mismatch: " + relative]
            records.append(record)
            paths.append(relative)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return ["input run verification failed: " + relative + ": " + str(exc)]

    directions = {}
    for metric_name, report in metrics.items():
        if not isinstance(metric_name, str) or not text(metric_name, 4000) or not isinstance(report, dict):
            return ["multi-comparison contains an invalid metric entry"]
        if (report.get("metric") != metric_name
                or report.get("protocol_id") != comparison.get("protocol_id")
                or report.get("protocol_sha256") != comparison.get("protocol_sha256")
                or report.get("group_by") != comparison.get("group_by")
                or report.get("baseline_group") != comparison.get("baseline_group")
                or canonical(report.get("input_runs")) != canonical(source_runs)):
            return ["metric report does not share the declared protocol and input runs: " + metric_name]
        directions[metric_name] = report.get("direction")

    try:
        rebuilt = compare_metrics(
            records, lock, root, sorted(metrics), comparison["group_by"],
            comparison.get("baseline_group"), directions, source_files=paths
        )
    except (KeyError, TypeError, ValueError) as exc:
        return ["cannot rebuild multi-comparison: " + str(exc)]
    if canonical(rebuilt) != canonical(comparison):
        return ["multi-comparison contents do not match the verified source run records"]
    return []


def verify_comparison(comparison, lock, root):
    errors = []
    if not isinstance(comparison, dict) or comparison.get("schema_version") != COMPARISON_SCHEMA:
        return ["invalid experiment-comparison schema"]
    body = dict(comparison)
    claimed = body.pop("comparison_sha256", None)
    try:
        if claimed != sha_text(canonical(body)):
            errors.append("comparison SHA-256 mismatch")
    except (TypeError, ValueError):
        errors.append("comparison cannot be canonically encoded")
    if errors:
        return errors
    source_runs = comparison.get("input_runs")
    if not isinstance(source_runs, list) or not source_runs:
        return ["comparison input_runs must be a non-empty array"]

    records = []
    paths = []
    for index, item in enumerate(source_runs):
        if not isinstance(item, dict):
            errors.append("comparison input run entry is invalid at index " + str(index))
            continue
        relative = item.get("source_path")
        if not isinstance(relative, str) or not relative:
            errors.append("comparison lacks a verifiable source_path at index " + str(index))
            continue
        try:
            source_path = resolve_artifact(root, relative)
            if item.get("source_file_sha256") != sha_file(source_path):
                errors.append("input run file SHA-256 mismatch: " + relative)
                continue
            record = load(source_path)
            if not isinstance(record, dict) or record.get("run_sha256") != item.get("run_sha256"):
                errors.append("input run record hash mismatch: " + relative)
                continue
            records.append(record)
            paths.append(relative)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append("input run verification failed: " + relative + ": " + str(exc))
    if errors:
        return errors
    try:
        rebuilt = compare_runs(
            records, lock, root, comparison["metric"], comparison["group_by"],
            comparison.get("baseline_group"), comparison.get("direction"), source_files=paths
        )
    except (KeyError, TypeError, ValueError) as exc:
        return ["cannot rebuild comparison: " + str(exc)]
    if canonical(rebuilt) != canonical(comparison):
        errors.append("comparison contents do not match the verified source run records")
    return errors




def _normal_quantile(probability):
    """Acklam rational approximation to the standard-normal inverse CDF."""
    if not isinstance(probability, (int, float)) or isinstance(probability, bool):
        raise ValueError("normal probability must be numeric")
    p = float(probability)
    if not math.isfinite(p) or not 0.0 < p < 1.0:
        raise ValueError("normal probability must be strictly between zero and one")
    a = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00)
    b = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00)
    lower = 0.02425
    upper = 1.0 - lower
    if p < lower:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1.0)
    if p > upper:
        q = math.sqrt(-2.0 * math.log(1.0-p))
        return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1.0)
    q = p - 0.5
    r = q*q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1.0)


def make_paired_sample_size_plan(lock, effect, sd_difference,
                                 alpha=0.05, power=0.80, tail="two-sided",
                                 attrition_rate=0.0):
    """Estimate paired units with a large-sample normal approximation only."""
    lock_errors = validate_lock(lock)
    if lock_errors:
        raise ValueError("invalid protocol lock: " + "; ".join(lock_errors))

    def numeric(value, name):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            raise ValueError(name + " must be a finite number")
        return float(value)

    effect = numeric(effect, "effect")
    sd_difference = numeric(sd_difference, "sd_difference")
    alpha = numeric(alpha, "alpha")
    power = numeric(power, "power")
    attrition_rate = numeric(attrition_rate, "attrition_rate")
    if effect == 0.0:
        raise ValueError("minimum relevant mean difference must be non-zero")
    if sd_difference <= 0.0:
        raise ValueError("paired-difference standard deviation must be positive")
    if not 0.0 < alpha < 0.5:
        raise ValueError("alpha must be strictly between zero and 0.5")
    if not 0.5 < power < 1.0:
        raise ValueError("target power must be strictly between 0.5 and 1")
    if not isinstance(tail, str) or tail not in {"two-sided", "one-sided"}:
        raise ValueError("tail must be two-sided or one-sided")
    if not 0.0 <= attrition_rate < 1.0:
        raise ValueError("attrition_rate must be at least zero and less than one")

    protocol = lock["protocol"]
    primary = protocol.get("primary_outcome")
    sampling = protocol.get("sampling")
    if not isinstance(primary, dict) or not text(primary.get("name"), 4000):
        raise ValueError("protocol must declare a named primary_outcome")
    if not isinstance(sampling, dict) or not text(sampling.get("unit_of_analysis"), 1000):
        raise ValueError("protocol must declare sampling.unit_of_analysis")
    if sampling.get("paired_design") is not True:
        raise ValueError("paired sample-size planning requires explicit sampling.paired_design=true")

    z_alpha = _normal_quantile(1.0 - alpha / 2.0 if tail == "two-sided" else 1.0 - alpha)
    z_power = _normal_quantile(power)
    continuous_pairs = ((z_alpha + z_power) * sd_difference / abs(effect)) ** 2
    if not math.isfinite(continuous_pairs) or continuous_pairs > 100000000:
        raise ValueError("calculated sample size exceeds the supported bound")
    required_pairs = max(2, math.ceil(continuous_pairs))
    planned_pairs = math.ceil(required_pairs / (1.0 - attrition_rate))
    if planned_pairs > 100000000:
        raise ValueError("planned sample size exceeds the supported bound")

    alternative = ("mean paired difference is not equal to zero" if tail == "two-sided"
                   else "mean paired difference has the predeclared sign of effect")
    declared_sample_size = sampling.get("planned_sample_size")
    if declared_sample_size is None:
        sample_size_assessment = "not_declared_in_protocol"
        additional_pairs = None
    elif declared_sample_size < planned_pairs:
        sample_size_assessment = "below_attrition_adjusted_estimate"
        additional_pairs = planned_pairs - declared_sample_size
    else:
        sample_size_assessment = "meets_or_exceeds_attrition_adjusted_estimate"
        additional_pairs = 0

    result = {
        "schema_version": PLAN_SCHEMA,
        "protocol_id": lock["protocol_id"],
        "protocol_sha256": lock["protocol_sha256"],
        "primary_outcome": {
            "name": primary["name"],
            "unit": primary.get("unit"),
            "unit_of_analysis": sampling["unit_of_analysis"]
        },
        "method": "large_sample_normal_approximation_for_paired_mean",
        "inputs": {
            "minimum_relevant_mean_difference": effect,
            "paired_difference_standard_deviation": sd_difference,
            "alpha": alpha,
            "target_power": power,
            "tail": tail,
            "attrition_rate": attrition_rate
        },
        "calculation": {
            "critical_z": z_alpha,
            "power_z": z_power,
            "standardized_effect_magnitude": abs(effect) / sd_difference,
            "continuous_required_pairs": continuous_pairs,
            "required_evaluable_pairs": required_pairs,
            "planned_pairs_with_attrition_allowance": planned_pairs
        },
        "protocol_declared_sample_size": declared_sample_size,
        "protocol_sample_size_assessment": sample_size_assessment,
        "additional_pairs_to_reach_estimate": additional_pairs,
        "assumptions": {
            "independent_paired_units": True,
            "approximately_normal_paired_differences": True,
            "paired_difference_sd_is_known_or_reasonably_estimated": True,
            "one_predeclared_primary_outcome": True,
            "multiple_testing_adjustment_applied": False,
            "interim_stopping_adjustment_applied": False,
            "alternative": alternative
        },
        "planning_status": "approximation_only_not_a_final_power_analysis",
        "limitations": [
            "Uses a large-sample normal approximation, not an exact noncentral-t power calculation.",
            "Assumes independent paired units and approximately normal paired differences.",
            "Treats the paired-difference standard deviation as known or adequately estimated; pilot SD uncertainty is not propagated.",
            "Does not model clustering, repeated-measures dependence, missingness beyond the simple attrition allowance, or interim stopping.",
            "Does not apply multiplicity correction; use one predeclared primary outcome for this estimate.",
            "A numerical target power is a planning assumption, not a guarantee of achieved power or scientific validity."
        ]
    }
    result["plan_sha256"] = sha_text(canonical(result))
    return result


def verify_paired_sample_size_plan(plan, lock):
    if not isinstance(plan, dict) or plan.get("schema_version") != PLAN_SCHEMA:
        return ["invalid paired-sample-size-plan schema"]
    body = dict(plan)
    claimed = body.pop("plan_sha256", None)
    try:
        if claimed != sha_text(canonical(body)):
            return ["sample-size plan SHA-256 mismatch"]
    except (TypeError, ValueError):
        return ["sample-size plan cannot be canonically encoded"]
    inputs = plan.get("inputs")
    if not isinstance(inputs, dict):
        return ["sample-size plan inputs are invalid"]
    try:
        rebuilt = make_paired_sample_size_plan(
            lock, inputs.get("minimum_relevant_mean_difference"),
            inputs.get("paired_difference_standard_deviation"),
            inputs.get("alpha"), inputs.get("target_power"),
            inputs.get("tail"), inputs.get("attrition_rate")
        )
    except (KeyError, TypeError, ValueError) as exc:
        return ["cannot rebuild sample-size plan: " + str(exc)]
    return [] if canonical(rebuilt) == canonical(plan) else ["sample-size plan does not match protocol and declared inputs"]



def make_paired_sample_size_sensitivity(lock, effect_values, sd_difference_values,
                                        alpha=0.05, power=0.80, tail="two-sided",
                                        attrition_rate=0.0):
    """Evaluate a bounded grid of plausible paired-effect and SD assumptions."""
    def scenarios(values, name, positive=False):
        if not isinstance(values, list) or not 2 <= len(values) <= 20:
            raise ValueError(name + " must contain 2 to 20 scenario values")
        parsed = []
        for value in values:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValueError(name + " values must be finite numbers")
            number = float(value)
            if positive and number <= 0.0:
                raise ValueError(name + " values must be positive")
            if not positive and number == 0.0:
                raise ValueError(name + " values must be non-zero")
            parsed.append(number)
        if len(set(parsed)) != len(parsed):
            raise ValueError(name + " values must be unique")
        return parsed

    effects = scenarios(effect_values, "effect_values")
    deviations = scenarios(sd_difference_values, "sd_difference_values", positive=True)
    if len(effects) * len(deviations) > 400:
        raise ValueError("sensitivity grid exceeds 400 scenarios")
    if tail == "one-sided" and len({math.copysign(1.0, value) for value in effects}) != 1:
        raise ValueError("one-sided effect scenarios must all have the same predeclared sign")

    child_plans = []
    for effect in sorted(effects):
        for sd_difference in sorted(deviations):
            plan = make_paired_sample_size_plan(
                lock, effect, sd_difference, alpha, power, tail, attrition_rate
            )
            child_plans.append({
                "effect": effect,
                "sd_difference": sd_difference,
                "continuous_required_pairs": plan["calculation"]["continuous_required_pairs"],
                "required_evaluable_pairs": plan["calculation"]["required_evaluable_pairs"],
                "planned_pairs_with_attrition_allowance": plan["calculation"]["planned_pairs_with_attrition_allowance"],
                "scenario_plan_sha256": plan["plan_sha256"]
            })

    planned = [item["planned_pairs_with_attrition_allowance"] for item in child_plans]
    result = {
        "schema_version": SENSITIVITY_SCHEMA,
        "protocol_id": lock["protocol_id"],
        "protocol_sha256": lock["protocol_sha256"],
        "method": "grid_of_independent_large_sample_normal_paired_mean_approximations",
        "effect_values": sorted(effects),
        "sd_difference_values": sorted(deviations),
        "shared_assumptions": {
            "alpha": alpha,
            "target_power": power,
            "tail": tail,
            "attrition_rate": attrition_rate
        },
        "scenarios": child_plans,
        "scenario_count": len(child_plans),
        "planned_pairs_range": {
            "minimum": min(planned),
            "maximum": max(planned)
        },
        "interpretation": "scenario_grid_not_a_probability_distribution_or_exact_power_analysis",
        "limitations": [
            "Each cell is a separate normal-approximation calculation for paired mean differences.",
            "The grid assigns no probability or plausibility weight to any scenario.",
            "Effect and paired-difference SD assumptions must be justified from domain knowledge or pilot data.",
            "The calculation does not propagate uncertainty in pilot estimates, model clustering or apply multiplicity correction.",
            "The range is conditional on the supplied assumptions and is not a guaranteed sample-size bound."
        ]
    }
    result["sensitivity_sha256"] = sha_text(canonical(result))
    return result


def verify_paired_sample_size_sensitivity(sensitivity, lock):
    if not isinstance(sensitivity, dict) or sensitivity.get("schema_version") != SENSITIVITY_SCHEMA:
        return ["invalid paired-sample-size-sensitivity schema"]
    body = dict(sensitivity)
    claimed = body.pop("sensitivity_sha256", None)
    try:
        if claimed != sha_text(canonical(body)):
            return ["sample-size sensitivity SHA-256 mismatch"]
    except (TypeError, ValueError):
        return ["sample-size sensitivity cannot be canonically encoded"]
    assumptions = sensitivity.get("shared_assumptions")
    if not isinstance(assumptions, dict):
        return ["sample-size sensitivity assumptions are invalid"]
    try:
        rebuilt = make_paired_sample_size_sensitivity(
            lock, sensitivity.get("effect_values"), sensitivity.get("sd_difference_values"),
            assumptions.get("alpha"), assumptions.get("target_power"),
            assumptions.get("tail"), assumptions.get("attrition_rate")
        )
    except (KeyError, TypeError, ValueError) as exc:
        return ["cannot rebuild sample-size sensitivity: " + str(exc)]
    return [] if canonical(rebuilt) == canonical(sensitivity) else ["sample-size sensitivity does not match protocol and declared scenario grid"]


def atomic_write(path, value):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    data=json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
    fd,temp_name=tempfile.mkstemp(prefix=path.name+".",suffix=".tmp",dir=str(path.parent))
    try:
        with os.fdopen(fd,"w",encoding="utf-8",newline="\n") as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        # Hard-link publication is atomic and refuses to replace an existing record.
        # The temporary file is on the same filesystem as the destination.
        os.link(temp_name,path)
        os.unlink(temp_name)
    except Exception:
        try: os.unlink(temp_name)
        except OSError: pass
        raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="cmd",required=True)
    p=sub.add_parser("validate"); p.add_argument("protocol")
    p=sub.add_parser("freeze"); p.add_argument("protocol"); p.add_argument("--out",required=True)
    p=sub.add_parser("record"); p.add_argument("protocol_lock"); p.add_argument("manifest"); p.add_argument("--artifact-root",default="."); p.add_argument("--out",required=True)
    p=sub.add_parser("verify"); p.add_argument("run_record"); p.add_argument("--protocol-lock",required=True); p.add_argument("--artifact-root",default=".")
    p=sub.add_parser("compare"); p.add_argument("run_records",nargs="+"); p.add_argument("--protocol-lock",required=True); p.add_argument("--artifact-root",default=".")
    p.add_argument("--metric",action="append",required=True); p.add_argument("--group-by",required=True); p.add_argument("--baseline"); p.add_argument("--direction",action="append",choices=("minimize","maximize")); p.add_argument("--out",required=True)
    p=sub.add_parser("verify-comparison"); p.add_argument("comparison"); p.add_argument("--protocol-lock",required=True); p.add_argument("--artifact-root",default=".")
    p=sub.add_parser("plan-sample-size"); p.add_argument("protocol_lock"); p.add_argument("--effect",type=float,required=True); p.add_argument("--sd-difference",type=float,required=True)
    p.add_argument("--alpha",type=float,default=0.05); p.add_argument("--power",type=float,default=0.80); p.add_argument("--tail",choices=("two-sided","one-sided"),default="two-sided"); p.add_argument("--attrition",type=float,default=0.0); p.add_argument("--out",required=True)
    p=sub.add_parser("verify-sample-size-plan"); p.add_argument("plan"); p.add_argument("--protocol-lock",required=True)
    p=sub.add_parser("plan-sample-size-sensitivity"); p.add_argument("protocol_lock"); p.add_argument("--effect",type=float,action="append",required=True); p.add_argument("--sd-difference",type=float,action="append",required=True)
    p.add_argument("--alpha",type=float,default=0.05); p.add_argument("--power",type=float,default=0.80); p.add_argument("--tail",choices=("two-sided","one-sided"),default="two-sided"); p.add_argument("--attrition",type=float,default=0.0); p.add_argument("--out",required=True)
    p=sub.add_parser("verify-sample-size-sensitivity"); p.add_argument("sensitivity"); p.add_argument("--protocol-lock",required=True)
    args=parser.parse_args()
    try:
        if args.cmd=="validate":
            errors=validate_protocol(load(args.protocol)); print("VALID" if not errors else "INVALID")
            for item in errors: print("- "+item)
            return 0 if not errors else 1
        if args.cmd=="freeze":
            lock=make_lock(load(args.protocol)); atomic_write(args.out,lock)
            print("REGISTERED "+lock["protocol_id"]+" "+lock["protocol_sha256"]); return 0
        if args.cmd=="record":
            run=build_run(load(args.protocol_lock),load(args.manifest),Path(args.artifact_root))
            atomic_write(args.out,run); print("RECORDED "+run["run_id"]); return 0
        if args.cmd=="compare":
            root=Path(args.artifact_root)
            lock=load(args.protocol_lock)
            relative_paths=[Path(item).as_posix() for item in args.run_records]
            resolved_paths=[resolve_artifact(root,item) for item in relative_paths]
            records=[load(item) for item in resolved_paths]
            if len(args.metric) == 1:
                if args.direction and len(args.direction) != 1:
                    raise ValueError("single-metric comparison accepts at most one --direction")
                direction = args.direction[0] if args.direction else None
                comparison=compare_runs(records,lock,root,args.metric[0],args.group_by,args.baseline,direction,source_files=relative_paths)
                group_count=len(comparison["groups"])
            else:
                if args.direction and len(args.direction) != len(args.metric):
                    raise ValueError("multi-metric comparison requires one --direction per --metric, or none")
                directions=dict(zip(args.metric,args.direction or []))
                comparison=compare_metrics(records,lock,root,args.metric,args.group_by,args.baseline,directions,source_files=relative_paths)
                group_count=len(next(iter(comparison["metrics"].values()))["groups"])
            atomic_write(args.out,comparison)
            print("COMPARED "+str(len(comparison["input_runs"]))+" runs across "+str(group_count)+" groups")
            return 0
        if args.cmd=="verify-comparison":
            comparison=load(args.comparison)
            if isinstance(comparison, dict) and comparison.get("schema_version") == MULTI_COMPARISON_SCHEMA:
                errors=verify_multi_comparison(comparison,load(args.protocol_lock),Path(args.artifact_root))
            else:
                errors=verify_comparison(comparison,load(args.protocol_lock),Path(args.artifact_root))
            print("VERIFIED" if not errors else "NOT VERIFIED")
            for item in errors: print("- "+item)
            return 0 if not errors else 1
        if args.cmd=="plan-sample-size":
            plan=make_paired_sample_size_plan(load(args.protocol_lock),args.effect,args.sd_difference,
                                              args.alpha,args.power,args.tail,args.attrition)
            atomic_write(args.out,plan)
            print("PLANNED "+str(plan["calculation"]["required_evaluable_pairs"])+" evaluable pairs")
            return 0
        if args.cmd=="verify-sample-size-plan":
            errors=verify_paired_sample_size_plan(load(args.plan),load(args.protocol_lock))
            print("VERIFIED" if not errors else "NOT VERIFIED")
            for item in errors: print("- "+item)
            return 0 if not errors else 1
        if args.cmd=="plan-sample-size-sensitivity":
            result=make_paired_sample_size_sensitivity(
                load(args.protocol_lock),args.effect,args.sd_difference,args.alpha,
                args.power,args.tail,args.attrition
            )
            atomic_write(args.out,result)
            print("PLANNED "+str(result["scenario_count"])+" sample-size scenarios")
            return 0
        if args.cmd=="verify-sample-size-sensitivity":
            errors=verify_paired_sample_size_sensitivity(load(args.sensitivity),load(args.protocol_lock))
            print("VERIFIED" if not errors else "NOT VERIFIED")
            for item in errors: print("- "+item)
            return 0 if not errors else 1
        errors=verify_run(load(args.run_record),load(args.protocol_lock),Path(args.artifact_root))
        print("VERIFIED" if not errors else "NOT VERIFIED")
        for item in errors: print("- "+item)
        return 0 if not errors else 1
    except (OSError,json.JSONDecodeError,ValueError,TypeError) as exc:
        print("ERROR: "+str(exc),file=sys.stderr); return 2


if __name__=="__main__":
    sys.exit(main())
