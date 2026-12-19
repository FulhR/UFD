#!/usr/bin/env python3
"""Freeze experiment protocols and verify run manifests and artifact hashes.

This records/checks manifests. It never runs laboratory procedures and cannot prove
that an operator, instrument, approval, or reported observation is authentic.
"""
import argparse, hashlib, json, math, os, re, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path

PROTOCOL_SCHEMA = "ufd.experiment-protocol.v1"
LOCK_SCHEMA = "ufd.experiment-lock.v1"
RUN_SCHEMA = "ufd.experiment-run.v1"
DESIGNS = {"computational","simulation","in_vitro","in_vivo","clinical","observational","survey","qualitative","engineering_test","other"}
ETHICS = {"not_applicable","pending","approved","not_approved","prohibited"}
OUTCOMES = {"completed","failed","inconclusive"}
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
    if datetime.fromisoformat(end.replace("Z","+00:00")) < datetime.fromisoformat(start.replace("Z","+00:00")):
        raise ValueError("ended_at cannot precede started_at")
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
        unknown_metric_fields = set(m) - {"name","value","unit","uncertainty","sample_size"}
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
        if uncertainty is not None:
            if isinstance(uncertainty,bool) or not isinstance(uncertainty,(int,float)) or not math.isfinite(uncertainty) or uncertainty<0:
                raise ValueError("metric uncertainty must be finite and non-negative")
            clean["uncertainty"]=float(uncertainty)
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
    elif datetime.fromisoformat(record["ended_at"].replace("Z","+00:00")) < datetime.fromisoformat(record["started_at"].replace("Z","+00:00")):
        errors.append("ended_at precedes started_at")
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
        unknown_metric_fields=set(metric)-{"name","value","unit","uncertainty","sample_size"}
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
        if uncertainty is not None and (isinstance(uncertainty,bool) or not isinstance(uncertainty,(int,float)) or not math.isfinite(uncertainty) or uncertainty<0):
            errors.append("invalid metric uncertainty at index "+str(index))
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
        errors=verify_run(load(args.run_record),load(args.protocol_lock),Path(args.artifact_root))
        print("VERIFIED" if not errors else "NOT VERIFIED")
        for item in errors: print("- "+item)
        return 0 if not errors else 1
    except (OSError,json.JSONDecodeError,ValueError,TypeError) as exc:
        print("ERROR: "+str(exc),file=sys.stderr); return 2


if __name__=="__main__":
    sys.exit(main())
