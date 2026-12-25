#!/usr/bin/env python3
"""Search recorded outcomes and report the ones that disagree. Standard library only.

Reads the records written by ufd_orchestrator.add_memory_record (v1) and adds v2
records, which also declare the conditions of each result. All output is JSON.
A reported conflict is a pair to review. It never decides which record is right.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from .ufd_orchestrator import OUTCOMES, canonical, sha256
except ImportError:
    from ufd_orchestrator import OUTCOMES, canonical, sha256

SCHEMA_V1 = "ufd.discovery-memory-record.v1"
SCHEMA_V2 = "ufd.discovery-memory-record.v2"
LIMITS = {"record_type": 80, "domain": 120, "question": 2000, "notes": 4000}
FIELDS = {*LIMITS, "conditions", "outcome", "source_artifact_sha256", "created_at"}
CATEGORIES = ("direct", "underspecified", "different_conditions")
_SHA = re.compile(r"[0-9a-f]{64}")


def _squash(text: str) -> str:
    # NFC, not NFKC: compatibility folding would turn x² into x2.
    return " ".join(unicodedata.normalize("NFC", text).split())


def _conditions(raw: Any) -> dict[str, Any] | None:
    if raw is None:
        return None
    if not isinstance(raw, dict) or len(raw) > 50:
        raise ValueError("conditions must be null or an object with at most 50 entries")
    result = {}
    for key, value in raw.items():
        name = _squash(key)
        if not name or len(name) > 120 or name in result:
            raise ValueError("condition names must be unique non-empty text of at most 120 characters")
        if isinstance(value, str):
            value = _squash(value)
            if not value or len(value) > 500:
                raise ValueError("condition text must have 1 to 500 characters: " + name)
        elif type(value) not in (bool, int, float) or (type(value) is float and not math.isfinite(value)):
            raise ValueError("conditions must be text, booleans or finite numbers: " + name)
        result[name] = value
    return result


def normalize_record(raw: Any) -> dict[str, Any]:
    """Return a v2 body. Unknown or oversized fields are rejected, never cut."""
    if not isinstance(raw, dict):
        raise ValueError("record must be an object")
    if raw.keys() - FIELDS:
        raise ValueError("unknown record fields: " + ", ".join(sorted(raw.keys() - FIELDS)))
    values = {"record_type": "observation", "notes": "", **raw}
    for name, limit in LIMITS.items():
        value = values.get(name)
        if not isinstance(value, str) or len(value) > limit or (name != "notes" and not value.strip()):
            raise ValueError(f"{name} must be text of at most {limit} characters")
    if values.get("outcome") not in OUTCOMES:
        raise ValueError("outcome must be one of: " + ", ".join(OUTCOMES))
    source = values.get("source_artifact_sha256")
    if not isinstance(source, str) or not _SHA.fullmatch(source):
        raise ValueError("source_artifact_sha256 must be a lowercase SHA-256")
    created = values.get("created_at", "")
    if created != "":
        try:
            parsed = datetime.fromisoformat(created.replace("Z", "+00:00"))
        except (AttributeError, TypeError, ValueError) as exc:
            raise ValueError("created_at must be an ISO-8601 timestamp") from exc
        if parsed.tzinfo is None:
            raise ValueError("created_at must include a timezone")
    return {
        "schema": SCHEMA_V2, "record_type": values["record_type"], "domain": values["domain"],
        "question": values["question"], "conditions": _conditions(values.get("conditions")),
        "outcome": values["outcome"], "source_artifact_sha256": source, "notes": values["notes"],
        "created_at": created, "epistemic_status": "unverified_observation",
        "promotion_policy": "never auto-promote records to established facts",
    }


def _load_json(path: Path) -> Any:
    def unique(pairs):
        value = dict(pairs)
        if len(value) != len(pairs):
            raise ValueError("duplicate JSON field")
        return value

    def reject(token):
        raise ValueError("nonfinite JSON number: " + token)

    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique, parse_constant=reject)


def _check_record(path: Path) -> dict[str, Any]:
    if path.is_symlink():
        raise ValueError("symbolic links are not accepted")
    item = _load_json(path)
    if not isinstance(item, dict) or item.get("schema") not in (SCHEMA_V1, SCHEMA_V2):
        raise ValueError("unsupported record schema")
    body = {k: v for k, v in item.items() if k not in ("record_id", "record_sha256")}
    if item.get("record_id") != sha256(body) or path.stem != item["record_id"]:
        raise ValueError("record id does not match its content")
    if item.get("record_sha256") != sha256(dict(body, record_id=item["record_id"])):
        raise ValueError("record SHA-256 mismatch")
    if item["schema"] == SCHEMA_V2:
        if normalize_record({k: v for k, v in body.items() if k in FIELDS}) != body:
            raise ValueError("record is not in normalized form")
    elif item.get("outcome") not in OUTCOMES or any(
            not isinstance(item.get(k), str) for k in (*LIMITS, "source_artifact_sha256", "created_at")):
        raise ValueError("malformed v1 record")
    return item


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(memory_dir: str | Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Return the valid records and one message per invalid file."""
    records, errors = [], []
    for path in sorted((Path(memory_dir) / "records").glob("*.json")):
        try:
            records.append(_check_record(path))
        except (OSError, ValueError, TypeError) as exc:
            errors.append(f"{path.name}: {exc}")
    return records, errors


def load_records(memory_dir: str | Path) -> list[dict[str, Any]]:
    records, errors = audit(memory_dir)
    if errors:
        raise ValueError("memory integrity failure: " + "; ".join(errors))
    return records


def _compare(left: dict[str, Any], right: dict[str, Any]) -> tuple[str, list[str]]:
    """Classify two opposite outcomes whose questions match when case is ignored."""
    a, b = left.get("conditions"), right.get("conditions")
    unclear = []
    if _squash(left["question"]) != _squash(right["question"]):
        unclear.append("questions differ in letter case")
    if _squash(left["domain"]) != _squash(right["domain"]):
        unclear.append("domains differ")
    if a is None or b is None:
        return "underspecified", unclear + ["conditions not declared"]
    different = []
    for key in sorted(a.keys() | b.keys()):
        if key not in a or key not in b:
            unclear.append("condition declared on one side only: " + key)
            continue
        kinds = ["number" if type(v) in (int, float) else type(v).__name__ for v in (a[key], b[key])]
        if kinds[0] != kinds[1]:
            unclear.append("condition types cannot be compared: " + key)
        elif a[key] != b[key]:
            different.append("condition differs: " + key)
    if different:
        return "different_conditions", different + unclear
    return ("underspecified", unclear) if unclear else ("direct", [])


def find_conflicts(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pair every supported record with every refuted record of the same question.

    Failed and inconclusive records oppose nothing. No meaning is inferred:
    differently worded questions are not matched.
    """
    groups: dict[str, dict[str, list]] = {}
    for item in records:
        question = _squash(item["question"]).casefold()
        if question and item["outcome"] in ("supported", "refuted"):
            groups.setdefault(question, {"supported": [], "refuted": []})[item["outcome"]].append(item)
    found = []
    for group in groups.values():
        for yes in group["supported"]:
            for no in group["refuted"]:
                category, reasons = _compare(yes, no)
                found.append({
                    "category": category, "question": yes["question"], "reasons": reasons,
                    "supported": yes["record_id"], "refuted": no["record_id"],
                    "same_source": yes["source_artifact_sha256"] == no["source_artifact_sha256"],
                })
    return sorted(found, key=lambda c: (CATEGORIES.index(c["category"]), c["supported"], c["refuted"]))


def add_record(memory_dir: str | Path, raw: dict[str, Any]) -> dict[str, Any]:
    """Store a record, even if it disagrees with earlier ones, and return its conflicts."""
    body = normalize_record(raw)
    records = load_records(memory_dir)
    rid = sha256(body)
    sealed = dict(body, record_id=rid)
    sealed["record_sha256"] = sha256(sealed)
    created = all(item["record_id"] != rid for item in records)
    if created:
        folder = Path(memory_dir) / "records"
        folder.mkdir(parents=True, exist_ok=True)
        # The name depends on the content, so a concurrent writer stores the same bytes.
        partial = folder / f".{rid}.{os.getpid()}.tmp"
        partial.write_text(json.dumps(sealed, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                           encoding="utf-8", newline="\n")
        os.replace(partial, folder / (rid + ".json"))
        records.append(sealed)
    conflicts = [c for c in find_conflicts(records) if rid in (c["supported"], c["refuted"])]
    return {"record": sealed, "created": created, "conflicts": conflicts}


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold()))


def search(records: list[dict[str, Any]], query: str = "", *, domain: str | None = None,
           outcome: str | None = None) -> list[dict[str, Any]]:
    """Rank by shared words. Each hit lists the records that oppose it."""
    wanted = _words(query)
    if query.strip() and not wanted:
        raise ValueError("query contains no words")
    opposed: dict[str, dict[str, list[str]]] = {}
    for c in find_conflicts(records):
        for mine, other in ((c["supported"], c["refuted"]), (c["refuted"], c["supported"])):
            opposed.setdefault(mine, {}).setdefault(c["category"], []).append(other)
    hits = []
    for item in records:
        if domain is not None and _squash(item["domain"]).casefold() != _squash(domain).casefold():
            continue
        if outcome is not None and item["outcome"] != outcome:
            continue
        rest = " ".join((item["domain"], item["notes"], canonical(item.get("conditions") or {})))
        score = 2 * len(wanted & _words(item["question"])) + len(wanted & _words(rest))
        if score or not wanted:
            hits.append({"score": score, "record": item, "opposed_by": opposed.get(item["record_id"], {})})
    return sorted(hits, key=lambda h: (-h["score"], h["record"]["record_id"]))


def _positive(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add", help="store one record and report its conflicts")
    add.add_argument("memory")
    add.add_argument("record", type=Path)
    add.add_argument("--artifact", type=Path, help="hash this file as the source")
    find = sub.add_parser("search", help="rank records by shared words")
    find.add_argument("memory")
    find.add_argument("query", nargs="?", default="")
    find.add_argument("--domain")
    find.add_argument("--outcome", choices=OUTCOMES)
    find.add_argument("--limit", type=_positive, default=20)
    clash = sub.add_parser("conflicts", help="list opposite outcomes, exit 1 if any is direct")
    clash.add_argument("memory")
    clash.add_argument("--limit", type=_positive, default=100)
    check = sub.add_parser("verify", help="check every stored record, exit 1 on failure")
    check.add_argument("memory")
    args = parser.parse_args(argv)
    status = 0
    try:
        if args.command != "add" and not Path(args.memory).is_dir():
            raise ValueError("memory directory does not exist: " + args.memory)
        if args.command == "add":
            raw = _load_json(args.record)
            if args.artifact:
                digest = file_sha256(args.artifact)
                if not isinstance(raw, dict) or raw.get("source_artifact_sha256", digest) != digest:
                    raise ValueError("declared source hash differs from --artifact")
                raw["source_artifact_sha256"] = digest
            output = add_record(args.memory, raw)
        elif args.command == "search":
            hits = search(load_records(args.memory), args.query, domain=args.domain, outcome=args.outcome)
            output = {"total": len(hits), "results": hits[:args.limit]}
        elif args.command == "conflicts":
            found = find_conflicts(load_records(args.memory))
            counts = {name: sum(c["category"] == name for c in found) for name in CATEGORIES}
            output = {"total": len(found), "counts": counts, "conflicts": found[:args.limit]}
            status = int(counts["direct"] > 0)
        else:
            records, errors = audit(args.memory)
            output = {"valid_records": len(records), "errors": errors}
            status = int(bool(errors))
    except (OSError, ValueError, TypeError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2
    # ASCII escapes keep the output valid on consoles that are not UTF-8.
    print(json.dumps(output, indent=2, allow_nan=False))
    return status


if __name__ == "__main__":
    sys.exit(main())
