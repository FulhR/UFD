#!/usr/bin/env python3
"""Adaptive bounded search, local simulator adapter, numerical validation and discovery memory.

The subprocess adapter is not a sandbox. Numerical checks are not formal proofs.
"""
from __future__ import annotations
import argparse, hashlib, json, math, subprocess, sys
from pathlib import Path
from typing import Any
try:
    from . import ufd_search
except ImportError:
    import ufd_search

SCHEMA = "ufd.autonomous-integration.v2"
MAX_TOTAL_BUDGET = 2_000_000
OUTCOMES = ("supported", "refuted", "inconclusive", "failed")

def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)

def sha256(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()

def source_hash() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

def normalize_portfolio(raw: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict): raise ValueError("spec must be an object")
    objective, dimension = raw.get("objective"), raw.get("dimension")
    bounds = raw.get("bounds", [-5.12, 5.12])
    algorithms = raw.get("algorithms", ["random", "differential_evolution"])
    seed, population = raw.get("seed", 0), raw.get("population_size", 24)
    pilot, chunk, total = raw.get("pilot_budget", 64), raw.get("allocation_chunk", 64), raw.get("total_budget", 1024)
    direction, expression = raw.get("direction", "minimize"), raw.get("expression")
    if not isinstance(objective, str) or objective not in (*ufd_search.DEFAULT_BOUNDS, "custom"): raise ValueError("unsupported objective")
    if isinstance(dimension, bool) or not isinstance(dimension, int) or not 1 <= dimension <= 100: raise ValueError("dimension must be in [1, 100]")
    if not isinstance(bounds, list) or len(bounds) != 2 or any(isinstance(x, bool) or not isinstance(x, (int,float)) or not math.isfinite(x) for x in bounds) or bounds[0] >= bounds[1]: raise ValueError("bounds must be [finite lower, finite upper]")
    if not isinstance(algorithms, list) or not algorithms or len(set(algorithms)) != len(algorithms) or any(a not in ufd_search.ALGORITHMS for a in algorithms): raise ValueError("algorithms must be unique supported UFD algorithms")
    for name, value, lo, hi in (("seed",seed,-2**63,2**63-1),("population_size",population,4,500),("pilot_budget",pilot,1,MAX_TOTAL_BUDGET),("allocation_chunk",chunk,1,MAX_TOTAL_BUDGET),("total_budget",total,1,MAX_TOTAL_BUDGET)):
        if isinstance(value,bool) or not isinstance(value,int) or not lo <= value <= hi: raise ValueError(name+" outside allowed range")
    if direction not in ("minimize","maximize"): raise ValueError("direction must be minimize or maximize")
    if objective == "custom": ufd_search.validate_expression(expression,dimension)
    elif expression is not None: raise ValueError("expression only applies to custom objective")
    minimum = population if "differential_evolution" in algorithms else 1
    mode = raw.get("mode", "continuous")
    if mode not in ("continuous", "restart"):
        raise ValueError("mode must be continuous or restart")
    if pilot < minimum or (mode == "restart" and chunk < minimum):
        raise ValueError("each fresh DE run must fund a population")
    if total < len(algorithms)*pilot: raise ValueError("total_budget must fund one pilot per algorithm")
    return {"mode":mode,"objective":objective,"dimension":dimension,"bounds":[float(bounds[0]),float(bounds[1])],"algorithms":algorithms,"seed":seed,"population_size":population,"pilot_budget":pilot,"allocation_chunk":chunk,"total_budget":total,"direction":direction,"expression":expression}

def _rank_rewards(scores: dict[str,float]) -> dict[str,float]:
    ordered=sorted(scores,key=lambda arm:(scores[arm],arm))
    return {arm:(0.5 if len(ordered)==1 else (len(ordered)-1-i)/(len(ordered)-1)) for i,arm in enumerate(ordered)}

def _schedule(spec: dict[str, Any], *, evaluator=None) -> dict[str, Any]:
    """Run the same allocation rule for CLI objectives and local benchmark functions."""
    arms = spec["algorithms"]
    counts = {a: 0 for a in arms}
    states, best, trials = {}, {}, []
    used = 0
    restart = spec["mode"] == "restart"

    def execute(arm: str, budget: int) -> None:
        nonlocal used
        ordinal = counts[arm]
        seed = spec["seed"] + arms.index(arm) * 97_409
        if restart:
            seed += ordinal * 1_000_003
        if seed >= 2**63:
            seed -= 2**64
        if restart or arm not in states:
            keys = ("objective", "dimension", "bounds", "population_size", "direction", "expression")
            config = {key: spec[key] for key in keys}
            config.update(algorithm=arm, seed=seed, budget=budget if restart else spec["total_budget"])
            states[arm] = ufd_search.SearchState(config, evaluator=evaluator)

        state = states[arm]
        result = state.advance(budget)
        # This spec reproduces the full prefix, including the current allocation.
        run_spec = dict(state.spec, budget=result["evaluations"])
        trials.append({"algorithm": arm, "ordinal": ordinal, "budget": budget,
                       "spec": run_spec, "result": result})
        counts[arm] += 1
        used += budget
        if not restart or arm not in best or result["best_score"] < best[arm]["best_score"]:
            best[arm] = result

    for arm in arms:
        execute(arm, spec["pilot_budget"])
    min_cost = spec["population_size"] if restart and "differential_evolution" in arms else 1
    while spec["total_budget"] - used >= min_cost:
        budget = min(spec["allocation_chunk"], spec["total_budget"] - used)
        rewards = _rank_rewards({a: best[a]["best_score"] for a in arms})
        pulls = sum(counts.values())
        ucb = {a: rewards[a] + math.sqrt(2 * math.log(pulls) / counts[a]) for a in arms}
        execute(max(arms, key=lambda a: (ucb[a], a)), budget)
    winner = min(arms, key=lambda a: (best[a]["best_score"], a))
    return {"trials": trials, "allocation_counts": counts, "best_by_algorithm": best,
            "winner": winner, "best_result": best[winner], "evaluations_used": used,
            "evaluations_unused": spec["total_budget"] - used}


def run_portfolio(raw: dict[str, Any]) -> dict[str, Any]:
    spec = normalize_portfolio(raw)
    body = {
        "schema": SCHEMA, "engine": "ufd_orchestrator.py", "engine_sha256": source_hash(),
        "search_sha256": ufd_search.engine_sha256(), "spec": spec, **_schedule(spec),
        "allocation_policy": "equal pilot per arm, then deterministic UCB over rank-normalized incumbent scores",
        "interpretation": "budget-allocation heuristic; not a universal algorithm ranking",
    }
    body["artifact_sha256"] = sha256(body)
    return body


def verify_portfolio(artifact: dict[str,Any]) -> list[str]:
    if isinstance(artifact, dict) and artifact.get("schema") == "ufd.autonomous-integration.v1":
        return ["verify v1 using its original engine revision (e.g. 23edde2)"]
    if not isinstance(artifact,dict) or artifact.get("schema")!=SCHEMA: return ["unsupported portfolio artifact"]
    body={k:v for k,v in artifact.items() if k!="artifact_sha256"}; errors=[]
    if artifact.get("artifact_sha256")!=sha256(body): errors.append("artifact SHA-256 mismatch")
    if artifact.get("engine_sha256")!=source_hash(): errors.append("orchestrator source hash differs")
    try:
        if canonical(run_portfolio(artifact["spec"]))!=canonical(artifact): errors.append("deterministic replay differs")
    except (KeyError,TypeError,ValueError,ArithmeticError) as exc: errors.append("replay failed: "+str(exc))
    return errors

def run_simulator(command: list[str], payload: dict[str,Any], timeout_seconds: int=60) -> dict[str,Any]:
    """JSON stdin/stdout subprocess adapter. The process is NOT sandboxed."""
    if not isinstance(command,list) or not command or len(command)>32 or any(not isinstance(a,str) or not a or len(a)>4096 for a in command): raise ValueError("command must be an argv list of 1-32 non-empty strings")
    if isinstance(timeout_seconds,bool) or not isinstance(timeout_seconds,int) or not 1<=timeout_seconds<=300: raise ValueError("timeout_seconds must be in [1,300]")
    if not isinstance(payload,dict): raise ValueError("payload must be a JSON object")
    done=subprocess.run(command,input=canonical(payload),text=True,capture_output=True,timeout=timeout_seconds,check=False,shell=False)
    if len(done.stdout.encode("utf-8"))>5_000_000 or len(done.stderr.encode("utf-8"))>5_000_000: raise ValueError("simulator output exceeds 5 MB")
    if done.returncode: raise RuntimeError("simulator exit "+str(done.returncode)+": "+done.stderr[-2000:])
    try: output=json.loads(done.stdout)
    except json.JSONDecodeError as exc: raise ValueError("simulator stdout must be one JSON document") from exc
    if not isinstance(output,dict): raise ValueError("simulator output must be an object")
    return {"adapter":"local-subprocess-json.v1","argv":command,"returncode":done.returncode,"input_sha256":sha256(payload),"output":output,"output_sha256":sha256(output),"stderr":done.stderr[-2000:],"timeout_seconds":timeout_seconds,"execution_note":"Runs with current-user OS permissions; no sandbox or network isolation."}

def validate_candidate(candidate: list[float],bounds: list[list[float]],objective: str|None=None,expression: dict[str,Any]|None=None,direction: str="minimize",claimed_value: float|None=None) -> dict[str,Any]:
    if not isinstance(candidate,list) or not isinstance(bounds,list) or not candidate or len(candidate)!=len(bounds): raise ValueError("candidate and bounds must be non-empty equal-length lists")
    if direction not in ("minimize","maximize"): raise ValueError("invalid direction")
    checks=[]
    for i,(value,pair) in enumerate(zip(candidate,bounds)):
        finite=not isinstance(value,bool) and isinstance(value,(int,float)) and math.isfinite(value)
        checks.append({"check":"finite","index":i,"passed":finite})
        if not isinstance(pair,list) or len(pair)!=2 or any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in pair) or pair[0]>=pair[1]: raise ValueError("invalid finite [lower, upper] bound")
        checks.append({"check":"within_bounds","index":i,"passed":finite and pair[0]<=value<=pair[1]})
    recomputed=None
    if objective is not None and all(c["passed"] for c in checks if c["check"]=="finite"):
        if objective not in (*ufd_search.DEFAULT_BOUNDS,"custom"): raise ValueError("unsupported objective")
        if objective=="custom": ufd_search.validate_expression(expression,len(candidate))
        recomputed=ufd_search.objective_value(objective,candidate,expression)
        if claimed_value is not None:
            if isinstance(claimed_value,bool) or not isinstance(claimed_value,(int,float)) or not math.isfinite(claimed_value): raise ValueError("claimed_value must be finite")
            checks.append({"check":"objective_recomputed","passed":math.isclose(recomputed,claimed_value,rel_tol=1e-10,abs_tol=1e-12)})
    return {"schema":"ufd.validation-report.v1","passed":all(c["passed"] for c in checks),"checks":checks,"recomputed_objective":recomputed,"direction":direction,"scope":"numerical invariants only; not formal proof or scientific validation"}

def add_memory_record(memory_dir: str|Path,record: dict[str,Any]) -> dict[str,Any]:
    if not isinstance(record,dict) or record.get("outcome") not in OUTCOMES: raise ValueError("record outcome must be supported, refuted, inconclusive or failed")
    source=record.get("source_artifact_sha256")
    if not isinstance(source,str) or len(source)!=64 or any(c not in "0123456789abcdef" for c in source): raise ValueError("source_artifact_sha256 must be lowercase SHA-256")
    body={"schema":"ufd.discovery-memory-record.v1","record_type":str(record.get("record_type","observation")),"domain":str(record.get("domain","unspecified"))[:120],"question":str(record.get("question",""))[:2000],"outcome":record["outcome"],"source_artifact_sha256":source,"notes":str(record.get("notes",""))[:4000],"created_at":str(record.get("created_at",""))[:64],"epistemic_status":"unverified_observation","promotion_policy":"never auto-promote records to established facts"}
    rid=sha256(body); sealed=dict(body,record_id=rid); sealed["record_sha256"]=sha256(sealed)
    folder=Path(memory_dir)/"records"; folder.mkdir(parents=True,exist_ok=True); path=folder/(rid+".json")
    try:
        with path.open("x",encoding="utf-8",newline="\n") as stream: stream.write(json.dumps(sealed,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    except FileExistsError:
        if json.loads(path.read_text(encoding="utf-8"))!=sealed: raise ValueError("memory hash collision or modified record")
    return sealed

def query_memory(memory_dir: str|Path,domain: str|None=None) -> list[dict[str,Any]]:
    folder=Path(memory_dir)/"records"
    if not folder.exists(): return []
    found=[]
    for path in sorted(folder.glob("*.json")):
        if path.is_symlink(): continue
        item=json.loads(path.read_text(encoding="utf-8")); body={k:v for k,v in item.items() if k!="record_sha256"}
        if item.get("record_sha256")!=sha256(body): raise ValueError("memory integrity failure: "+path.name)
        if domain is None or item.get("domain")==domain: found.append(item)
    return found

def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__); sub=parser.add_subparsers(dest="command",required=True)
    run=sub.add_parser("run"); run.add_argument("spec"); run.add_argument("--out",required=True)
    verify=sub.add_parser("verify"); verify.add_argument("artifact")
    args=parser.parse_args()
    try:
        if args.command=="run":
            raw=json.loads(Path(args.spec).read_text(encoding="utf-8")); artifact=run_portfolio(raw)
            with Path(args.out).open("x",encoding="utf-8",newline="\n") as stream: stream.write(json.dumps(artifact,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
            print(json.dumps({"winner":artifact["winner"],"evaluations_used":artifact["evaluations_used"],"evaluations_unused":artifact["evaluations_unused"]},sort_keys=True)); return 0
        errors=verify_portfolio(json.loads(Path(args.artifact).read_text(encoding="utf-8")))
        print("VERIFIED" if not errors else "NOT VERIFIED")
        for error in errors: print("- "+error)
        return 0 if not errors else 1
    except (OSError,json.JSONDecodeError,ValueError,TypeError,ArithmeticError) as exc:
        print("ERROR: "+str(exc),file=sys.stderr); return 2

if __name__=="__main__": sys.exit(main())
