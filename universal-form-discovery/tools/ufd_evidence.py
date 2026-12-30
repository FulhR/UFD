#!/usr/bin/env python3
"""Manage a structured, provenance-aware claim/evidence graph. Python stdlib only."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

try:
    from .ufd_lock import exclusive, replace
except ImportError:
    from ufd_lock import exclusive, replace

SCHEMA_VERSION = "ufd.evidence-graph.v2"
LEGACY_SCHEMA_VERSION = "ufd.evidence-graph.v1"
EVIDENCE_REVIEW_STATUSES = {"recorded", "reviewed"}
CLAIM_TYPES = {"established_fact", "observation", "derivation", "computation", "hypothesis", "speculation"}
CLAIM_STATUSES = {"proposed", "evaluated", "supported", "contested", "refuted", "inconclusive", "withdrawn"}
REVIEW_LEVELS = {"I0", "I1", "I2", "I3", "I4"}
EVIDENCE_KINDS = {"publication", "dataset", "experiment", "computation", "formal_proof", "observation", "webpage", "document", "other"}
RELATIONS = {"supports", "contradicts", "qualifies", "depends_on", "derived_from"}
CLAIM_ID = re.compile(r"^C-[A-Z0-9][A-Z0-9._-]{0,63}$")
EVIDENCE_ID = re.compile(r"^E-[A-Z0-9][A-Z0-9._-]{0,63}$")
SHA256 = re.compile(r"^[a-f0-9]{64}$")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def empty_graph() -> dict[str, Any]:
    stamp = now_iso()
    return {"schema_version": SCHEMA_VERSION, "created_at": stamp, "updated_at": stamp,
            "claims": [], "evidence": [], "relations": []}


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def load_graph(path: Path) -> dict[str, Any]:
    if not path.exists():
        return empty_graph()
    graph = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_no_duplicate_keys)
    if not isinstance(graph, dict):
        raise ValueError("evidence graph root must be a JSON object")
    # Upgrade the legacy empty placeholder and v1 graphs conservatively.
    if set(graph) == {"claims"} and graph.get("claims") == []:
        return empty_graph()
    if graph.get("schema_version") == LEGACY_SCHEMA_VERSION:
        migrated = copy.deepcopy(graph)
        migrated["schema_version"] = SCHEMA_VERSION
        for evidence in migrated.get("evidence", []):
            if isinstance(evidence, dict):
                evidence.setdefault("review_status", "recorded")
        for claim in migrated.get("claims", []):
            if not isinstance(claim, dict):
                continue
            old_status = claim.get("status")
            if old_status not in {"proposed", "withdrawn"}:
                claim["legacy_status"] = old_status
                if claim.get("status_rationale") is not None:
                    claim["legacy_status_rationale"] = claim["status_rationale"]
                claim["status"] = "proposed"
                claim["status_rationale"] = (
                    "Migrated from evidence-graph.v1; prior status="
                    + str(old_status) + ". Reassess only after reviewing linked evidence."
                )
                claim["updated_at"] = now_iso()
        return migrated
    return graph


def graph_path(workspace: str | Path) -> Path:
    path = Path(workspace)
    if path.name == "claims.json" or path.suffix.lower() == ".json":
        return path
    return path / "claims.json"


def save_graph(path: Path, graph: dict[str, Any], require_reviewed_evidence: bool = True) -> None:
    _raise_if_invalid(graph, require_reviewed_evidence=require_reviewed_evidence)
    path.parent.mkdir(parents=True, exist_ok=True)
    graph["updated_at"] = now_iso()
    payload = json.dumps(graph, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def _is_text(value: Any, minimum: int = 1, maximum: int = 4000) -> bool:
    return isinstance(value, str) and minimum <= len(value.strip()) <= maximum


def _is_iso_datetime(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.tzinfo is not None and parsed.utcoffset() is not None
    except ValueError:
        return False


def _is_iso_date(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def validate_graph(graph: dict[str, Any], require_reviewed_evidence: bool = True) -> list[str]:
    if not isinstance(graph, dict):
        return ["evidence graph root must be an object"]
    errors: list[str] = []
    allowed_graph_fields = {"schema_version", "created_at", "updated_at", "claims", "evidence", "relations"}
    unknown_graph_fields = set(graph) - allowed_graph_fields
    if unknown_graph_fields:
        errors.append("graph has unknown fields: " + ", ".join(sorted(map(str, unknown_graph_fields))))
    if graph.get("schema_version") != SCHEMA_VERSION:
        errors.append("schema_version must be " + SCHEMA_VERSION)
    for field in ("created_at", "updated_at"):
        if not _is_iso_datetime(graph.get(field)):
            errors.append(field + " must be an ISO-8601 timestamp with timezone")
    for key in ("claims", "evidence", "relations"):
        if not isinstance(graph.get(key), list):
            errors.append(key + " must be an array")
    if errors:
        return errors
    if len(graph["claims"]) > 10000 or len(graph["evidence"]) > 10000 or len(graph["relations"]) > 50000:
        return ["graph exceeds the supported record limits (10,000 claims/evidence; 50,000 relations)"]

    claim_map: dict[str, dict[str, Any]] = {}
    evidence_map: dict[str, dict[str, Any]] = {}
    all_ids: set[str] = set()

    for index, claim in enumerate(graph["claims"]):
        prefix = f"claims[{index}]"
        if not isinstance(claim, dict):
            errors.append(prefix + " must be an object")
            continue
        allowed = {"id", "statement", "type", "status", "scope", "uncertainty", "reviewer_level",
                   "status_rationale", "legacy_status", "legacy_status_rationale", "created_at", "updated_at"}
        unknown = set(claim) - allowed
        if unknown:
            errors.append(prefix + " has unknown fields: " + ", ".join(sorted(map(str, unknown))))
        cid = claim.get("id")
        if not isinstance(cid, str) or not CLAIM_ID.fullmatch(cid):
            errors.append(prefix + ".id must match C-[A-Z0-9][A-Z0-9._-]{0,63}")
        elif cid in all_ids:
            errors.append("duplicate record id: " + cid)
        else:
            claim_map[cid] = claim
            all_ids.add(cid)
        for field in ("statement", "scope", "uncertainty"):
            if not _is_text(claim.get(field), maximum=8000 if field == "statement" else 4000):
                errors.append(prefix + "." + field + " must be non-empty text")
        if not isinstance(claim.get("type"), str) or claim.get("type") not in CLAIM_TYPES:
            errors.append(prefix + ".type is not a supported claim type")
        if not isinstance(claim.get("status"), str) or claim.get("status") not in CLAIM_STATUSES:
            errors.append(prefix + ".status is not a supported claim status")
        if not isinstance(claim.get("reviewer_level"), str) or claim.get("reviewer_level") not in REVIEW_LEVELS:
            errors.append(prefix + ".reviewer_level must be I0 through I4")
        for field in ("created_at", "updated_at"):
            if not _is_iso_datetime(claim.get(field)):
                errors.append(prefix + "." + field + " must be an ISO-8601 timestamp with timezone")
        if claim.get("status") != "proposed" and not _is_text(claim.get("status_rationale")):
            errors.append(prefix + ".status_rationale is required after proposed")
        elif "status_rationale" in claim and not _is_text(claim.get("status_rationale")):
            errors.append(prefix + ".status_rationale must be non-empty text when supplied")
        if "legacy_status" in claim and claim.get("legacy_status") not in CLAIM_STATUSES:
            errors.append(prefix + ".legacy_status is invalid")
        if "legacy_status_rationale" in claim and not _is_text(claim.get("legacy_status_rationale")):
            errors.append(prefix + ".legacy_status_rationale must be non-empty text when supplied")

    for index, evidence in enumerate(graph["evidence"]):
        prefix = f"evidence[{index}]"
        if not isinstance(evidence, dict):
            errors.append(prefix + " must be an object")
            continue
        allowed = {"id", "kind", "title", "locator", "provider", "added_at", "retrieved_at", "method",
                   "published_on", "observed_on", "content_sha256", "notes", "review_status", "reviewed_at", "review_note"}
        unknown = set(evidence) - allowed
        if unknown:
            errors.append(prefix + " has unknown fields: " + ", ".join(sorted(map(str, unknown))))
        eid = evidence.get("id")
        if not isinstance(eid, str) or not EVIDENCE_ID.fullmatch(eid):
            errors.append(prefix + ".id must match E-[A-Z0-9][A-Z0-9._-]{0,63}")
        elif eid in all_ids:
            errors.append("duplicate record id: " + eid)
        else:
            evidence_map[eid] = evidence
            all_ids.add(eid)
        for field in ("title", "locator", "provider"):
            if not _is_text(evidence.get(field), maximum=2000):
                errors.append(prefix + "." + field + " must be non-empty text")
        if not isinstance(evidence.get("kind"), str) or evidence.get("kind") not in EVIDENCE_KINDS:
            errors.append(prefix + ".kind is not a supported evidence kind")
        if not _is_iso_datetime(evidence.get("added_at")) or not _is_iso_datetime(evidence.get("retrieved_at")):
            errors.append(prefix + " timestamps must be ISO-8601 with timezone")
        if "review_status" not in evidence:
            errors.append(prefix + ".review_status is required by evidence-graph.v2")
        review_status = evidence.get("review_status")
        if not isinstance(review_status, str) or review_status not in EVIDENCE_REVIEW_STATUSES:
            errors.append(prefix + ".review_status must be recorded or reviewed")
        elif review_status == "reviewed":
            if not _is_iso_datetime(evidence.get("reviewed_at")):
                errors.append(prefix + ".reviewed_at is required and must be timezone-aware")
            if not _is_text(evidence.get("review_note"), maximum=4000):
                errors.append(prefix + ".review_note is required for reviewed evidence")
        elif evidence.get("reviewed_at") is not None or evidence.get("review_note") is not None:
            errors.append(prefix + " recorded evidence cannot contain review metadata")
        for field in ("published_on", "observed_on"):
            if evidence.get(field) is not None and not _is_iso_date(evidence.get(field)):
                errors.append(prefix + "." + field + " must be YYYY-MM-DD when supplied")
        digest = evidence.get("content_sha256")
        if digest is not None and (not isinstance(digest, str) or not SHA256.fullmatch(digest)):
            errors.append(prefix + ".content_sha256 must be a lowercase SHA-256 hex digest")
        if evidence.get("method") is not None and not _is_text(evidence.get("method"), maximum=4000):
            errors.append(prefix + ".method must be non-empty text when supplied")
        if evidence.get("notes") is not None and not _is_text(evidence.get("notes"), maximum=4000):
            errors.append(prefix + ".notes must be non-empty text when supplied")

    relation_ids: set[str] = set()
    edge_keys: set[tuple[str, str, str]] = set()
    claim_links: dict[str, list[dict[str, Any]]] = {cid: [] for cid in claim_map}
    dependency_edges: dict[str, set[str]] = {cid: set() for cid in claim_map}
    for index, relation in enumerate(graph["relations"]):
        prefix = f"relations[{index}]"
        if not isinstance(relation, dict):
            errors.append(prefix + " must be an object")
            continue
        allowed = {"id", "from_id", "to_id", "relation", "note", "created_at"}
        unknown = set(relation) - allowed
        if unknown:
            errors.append(prefix + " has unknown fields: " + ", ".join(sorted(map(str, unknown))))
        rid = relation.get("id")
        if not isinstance(rid, str) or not re.fullmatch(r"R-[0-9]{6}", rid):
            errors.append(prefix + ".id must match R-000001")
        elif rid in relation_ids:
            errors.append("duplicate relation id: " + rid)
        else:
            relation_ids.add(rid)
        source = relation.get("from_id")
        target = relation.get("to_id")
        rel = relation.get("relation")
        if not isinstance(source, str) or source not in claim_map:
            errors.append(prefix + ".from_id must reference an existing claim")
        target_is_claim = isinstance(target, str) and target in claim_map
        target_is_evidence = isinstance(target, str) and target in evidence_map
        if not (target_is_claim or target_is_evidence):
            errors.append(prefix + ".to_id must reference an existing claim or evidence record")
        if not isinstance(rel, str) or rel not in RELATIONS:
            errors.append(prefix + ".relation is unsupported")
        if source == target:
            errors.append(prefix + " cannot reference itself")
        if isinstance(source, str) and isinstance(target, str) and isinstance(rel, str):
            edge_key = (source, target, rel)
            if edge_key in edge_keys:
                errors.append(prefix + " duplicates an existing relation")
            edge_keys.add(edge_key)
        source_is_claim = isinstance(source, str) and source in claim_map
        if source_is_claim:
            claim_links[source].append(relation)
        if source_is_claim and target_is_claim and isinstance(rel, str) and rel in {"depends_on", "derived_from"}:
            dependency_edges[source].add(target)
        if source_is_claim and target_is_evidence and isinstance(rel, str) and rel in {"depends_on", "derived_from"}:
            errors.append(prefix + " dependency relations must target another claim")
        if (require_reviewed_evidence and source_is_claim and target_is_evidence
            and isinstance(rel, str) and rel in {"supports", "contradicts", "qualifies"}
            and evidence_map[target].get("review_status") != "reviewed"):
            errors.append(prefix + " cannot interpret unreviewed evidence; use review-evidence with a substantive appraisal first")
        if _is_text(relation.get("note"), maximum=4000) is False:
            errors.append(prefix + ".note must be non-empty text")
        if not _is_iso_datetime(relation.get("created_at")):
            errors.append(prefix + ".created_at must be an ISO-8601 timestamp with timezone")

    # Dependency/derivation edges must be acyclic so the graph remains interpretable.
    indegree = {cid: 0 for cid in dependency_edges}
    for source, targets in dependency_edges.items():
        for target in targets:
            if target in indegree:
                indegree[target] += 1
    ready = [cid for cid, degree in indegree.items() if degree == 0]
    visited_count = 0
    while ready:
        node = ready.pop()
        visited_count += 1
        for target in dependency_edges[node]:
            indegree[target] -= 1
            if indegree[target] == 0:
                ready.append(target)
    if visited_count != len(indegree):
        errors.append("depends_on/derived_from relations contain a cycle")

    for cid, claim in claim_map.items():
        relations = claim_links[cid]
        reviewed_targets = {
            r.get("to_id") for r in relations
            if isinstance(r.get("to_id"), str)
            and r.get("to_id") in evidence_map
            and evidence_map[r.get("to_id")].get("review_status") == "reviewed"
        }
        has_support = any(r.get("relation") == "supports" and r.get("to_id") in reviewed_targets for r in relations)
        has_contradiction = any(r.get("relation") == "contradicts" and r.get("to_id") in reviewed_targets for r in relations)
        has_any_reviewed_evidence_link = bool(reviewed_targets)
        status = claim.get("status")
        if status == "evaluated" and not has_any_reviewed_evidence_link:
            errors.append(cid + " is evaluated but has no direct reviewed evidence link")
        elif status == "supported":
            if not has_support:
                errors.append(cid + " is supported but has no direct reviewed supporting evidence link")
            if has_contradiction:
                errors.append(cid + " has reviewed evidence on both sides; use contested, not supported")
        elif status == "refuted":
            if not has_contradiction:
                errors.append(cid + " is refuted but has no direct reviewed contradicting evidence link")
            if has_support:
                errors.append(cid + " has reviewed evidence on both sides; use contested, not refuted")
        elif status == "contested" and not (has_support and has_contradiction):
            errors.append(cid + " is contested but lacks direct reviewed supporting and contradicting evidence links")

    return errors


def add_claim(graph: dict[str, Any], *, claim_id: str, statement: str, claim_type: str,
              scope: str, uncertainty: str, reviewer_level: str = "I0") -> None:
    if any(item.get("id") == claim_id for item in graph.get("claims", []) if isinstance(item, dict)):
        raise ValueError("claim id already exists: " + claim_id)
    staged = copy.deepcopy(graph)
    stamp = now_iso()
    staged["claims"].append({"id": claim_id, "statement": statement, "type": claim_type,
                             "status": "proposed", "scope": scope, "uncertainty": uncertainty,
                             "reviewer_level": reviewer_level, "created_at": stamp, "updated_at": stamp})
    _raise_if_invalid(staged)
    graph.clear(); graph.update(staged)


def add_evidence(graph: dict[str, Any], *, evidence_id: str, kind: str, title: str, locator: str,
                 provider: str, method: str | None = None, published_on: str | None = None,
                 observed_on: str | None = None, content_sha256: str | None = None,
                 notes: str | None = None, retrieved_at: str | None = None) -> None:
    if any(item.get("id") == evidence_id for item in graph.get("evidence", []) if isinstance(item, dict)):
        raise ValueError("evidence id already exists: " + evidence_id)
    staged = copy.deepcopy(graph)
    stamp = now_iso()
    record = {"id": evidence_id, "kind": kind, "title": title, "locator": locator,
              "provider": provider, "added_at": stamp, "retrieved_at": retrieved_at or stamp,
              "review_status": "recorded"}
    for key, value in (("method", method), ("published_on", published_on), ("observed_on", observed_on),
                       ("content_sha256", content_sha256), ("notes", notes)):
        if value is not None:
            record[key] = value
    staged["evidence"].append(record)
    _raise_if_invalid(staged)
    graph.clear(); graph.update(staged)



def review_evidence(graph: dict[str, Any], evidence_id: str, review_note: str) -> None:
    """Record a declared human appraisal; this does not verify reviewer identity or quality."""
    evidence = next((item for item in graph.get("evidence", [])
                     if isinstance(item, dict) and item.get("id") == evidence_id), None)
    if evidence is None:
        raise ValueError("unknown evidence id: " + evidence_id)
    if evidence.get("review_status") == "reviewed":
        raise ValueError("evidence is already reviewed; create a new evidence revision to change the appraisal")
    if not _is_text(review_note, maximum=4000):
        raise ValueError("review_note must describe what was inspected and important limitations")
    staged = copy.deepcopy(graph)
    target = next(item for item in staged["evidence"] if item.get("id") == evidence_id)
    target["review_status"] = "reviewed"
    target["reviewed_at"] = now_iso()
    target["review_note"] = review_note.strip()
    _raise_if_invalid(staged, require_reviewed_evidence=False)
    graph.clear()
    graph.update(staged)


def add_relation(graph: dict[str, Any], *, from_id: str, to_id: str, relation: str, note: str) -> str:
    staged = copy.deepcopy(graph)
    next_id = max((int(r["id"][2:]) for r in staged.get("relations", []) if isinstance(r, dict)
                   and isinstance(r.get("id"), str) and re.fullmatch(r"R-[0-9]{6}", r["id"])), default=0) + 1
    record_id = f"R-{next_id:06d}"
    if any(r.get("from_id") == from_id and r.get("to_id") == to_id and r.get("relation") == relation
           for r in staged.get("relations", []) if isinstance(r, dict)):
        raise ValueError("this relation already exists")
    staged["relations"].append({"id": record_id, "from_id": from_id, "to_id": to_id,
                                "relation": relation, "note": note, "created_at": now_iso()})
    _raise_if_invalid(staged)
    graph.clear(); graph.update(staged)
    return record_id


TRANSITIONS = {
    "proposed": {"evaluated", "withdrawn"},
    "evaluated": {"supported", "contested", "refuted", "inconclusive", "withdrawn"},
    "supported": {"evaluated", "withdrawn"},
    "contested": {"evaluated", "withdrawn"},
    "refuted": {"evaluated", "withdrawn"},
    "inconclusive": {"evaluated", "withdrawn"},
    "withdrawn": set(),
}


def set_claim_status(graph: dict[str, Any], claim_id: str, status: str, rationale: str) -> None:
    claim = next((item for item in graph["claims"] if item.get("id") == claim_id), None)
    if claim is None:
        raise ValueError("unknown claim id: " + claim_id)
    current = claim["status"]
    if status not in TRANSITIONS.get(current, set()):
        raise ValueError(f"invalid claim status transition: {current} -> {status}")
    if not _is_text(rationale):
        raise ValueError("a status rationale is required")
    staged = copy.deepcopy(graph)
    claim = next(item for item in staged["claims"] if item.get("id") == claim_id)
    claim["status"] = status
    claim["status_rationale"] = rationale
    claim["updated_at"] = now_iso()
    _raise_if_invalid(staged)
    graph.clear(); graph.update(staged)


def _raise_if_invalid(graph: dict[str, Any], require_reviewed_evidence: bool = True) -> None:
    errors = validate_graph(graph, require_reviewed_evidence=require_reviewed_evidence)
    if errors:
        raise ValueError("\n".join(errors))


def import_source_results(graph: dict[str, Any], source_payload: dict[str, Any]) -> tuple[int, int, list[str]]:
    """Import metadata results as evidence records; duplicate provider/locator pairs are skipped."""
    _raise_if_invalid(graph)
    if not isinstance(source_payload, dict) or not isinstance(source_payload.get("results"), list):
        raise ValueError("source result file must contain a results array")
    if len(source_payload["results"]) > 5000:
        raise ValueError("source result file exceeds the import cap of 5,000 results")
    retrieved_at = source_payload.get("retrieved_at")
    if retrieved_at is not None and not _is_iso_datetime(retrieved_at):
        raise ValueError("source result retrieved_at must be timezone-aware ISO-8601")
    seen = {(e.get("provider"), e.get("locator")) for e in graph.get("evidence", []) if isinstance(e, dict)}
    next_number = max((int(e["id"][2:]) for e in graph.get("evidence", []) if isinstance(e, dict)
                       and isinstance(e.get("id"), str) and re.fullmatch(r"E-[0-9]{6}", e["id"])), default=0) + 1
    imported = 0
    skipped = 0
    added_ids: list[str] = []
    provider_names = {"europepmc": "Europe PMC", "pubmed": "PubMed", "openalex": "OpenAlex",
                      "crossref": "Crossref", "arxiv": "arXiv", "uniprot": "UniProt"}
    staged = json.loads(json.dumps(graph))
    for index, item in enumerate(source_payload["results"]):
        if not isinstance(item, dict):
            raise ValueError(f"results[{index}] must be an object")
        raw_provider = item.get("provider")
        if not isinstance(raw_provider, str) or not raw_provider.strip():
            raise ValueError(f"results[{index}] has no provider")
        doi = item.get("doi")
        url = item.get("url")
        if isinstance(doi, str) and doi.strip():
            locator = "https://doi.org/" + doi.strip().removeprefix("https://doi.org/").removeprefix("http://doi.org/")
        elif isinstance(url, str) and url.strip():
            locator = url.strip()
        elif item.get("pmid"):
            locator = "https://pubmed.ncbi.nlm.nih.gov/" + str(item["pmid"]) + "/"
        elif item.get("accession"):
            locator = "https://www.uniprot.org/uniprotkb/" + str(item["accession"])
        else:
            raise ValueError(f"results[{index}] has no DOI, URL, PMID, or accession locator")
        provider = provider_names.get(raw_provider.lower(), raw_provider)
        key = (provider, locator)
        if key in seen:
            skipped += 1
            continue
        title = item.get("title") or item.get("accession") or item.get("pmid")
        if not isinstance(title, str) or not title.strip():
            raise ValueError(f"results[{index}] has no title or stable identifier")
        kind = "dataset" if raw_provider.lower() == "uniprot" else "publication"
        extras = []
        for key_name in ("authors", "doi", "pmid", "accession", "organism", "year"):
            if item.get(key_name) is not None:
                extras.append(f"{key_name}={item[key_name]}")
        add_evidence(staged, evidence_id=f"E-{next_number:06d}", kind=kind, title=title.strip(),
                     locator=locator, provider=provider,
                     method="Metadata record imported by ufd_evidence; full text and scientific validity not reviewed.",
                     notes="; ".join(extras) if extras else None,
                     retrieved_at=retrieved_at or now_iso())
        added_ids.append(f"E-{next_number:06d}")
        seen.add((provider, locator))
        next_number += 1
        imported += 1
    graph.clear()
    graph.update(staged)
    return imported, skipped, added_ids


def report(graph: dict[str, Any]) -> str:
    errors = validate_graph(graph)
    evidence_map = {e.get("id"): e for e in graph.get("evidence", []) if isinstance(e, dict)}
    claim_map = {c.get("id"): c for c in graph.get("claims", []) if isinstance(c, dict)}
    lines = ["# Arje evidence graph", "", f"Claims: {len(graph.get('claims', []))}",
             f"Evidence records: {len(graph.get('evidence', []))}",
             f"Relations: {len(graph.get('relations', []))}",
             "Validation: " + ("PASS" if not errors else "FAIL")]
    for error in errors:
        lines.append("- " + error)
    lines.append("")
    for claim in graph.get("claims", []):
        if not isinstance(claim, dict):
            continue
        links = [r for r in graph.get("relations", []) if isinstance(r, dict) and r.get("from_id") == claim.get("id")]
        lines.append(f"## {claim.get('id', '?')} [{claim.get('status', '?')}] {claim.get('statement', '')}")
        lines.append(f"Type: {claim.get('type', '?')} | Reviewer: {claim.get('reviewer_level', '?')} | Direct links: {len(links)}")
        if claim.get("legacy_status"):
            lines.append("Legacy v1 status (not revalidated): " + str(claim["legacy_status"]))
        if claim.get("status_rationale"):
            lines.append("Rationale: " + claim["status_rationale"])
        for relation in links:
            target_id = relation.get("to_id")
            target = evidence_map.get(target_id) or claim_map.get(target_id) or {}
            target_title = target.get("title") or target.get("statement") or "unresolved target"
            lines.append(f"- {relation.get('relation')} → {target_id} ({target_title}): {relation.get('note')}")
        lines.append("")
    if evidence_map:
        lines.append("## Evidence register")
        for evidence in evidence_map.values():
            lines.append(f"- {evidence.get('id')}: {evidence.get('title')} | {evidence.get('provider')} | review={evidence.get('review_status', 'missing')} | {evidence.get('locator')} | retrieved {evidence.get('retrieved_at')}")
            if evidence.get("review_note"):
                lines.append("  - Appraisal: " + evidence["review_note"])
            if evidence.get("content_sha256"):
                lines.append("  - SHA-256: " + evidence["content_sha256"])
    lines.append("")
    lines.append("A validated graph checks record structure and links, not whether sources are truthful or claims are scientifically correct.")
    return "\n".join(lines)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def command() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "report"):
        p = sub.add_parser(name)
        p.add_argument("workspace")
    p = sub.add_parser("add-claim")
    p.add_argument("workspace"); p.add_argument("--id", required=True); p.add_argument("--statement", required=True)
    p.add_argument("--type", choices=sorted(CLAIM_TYPES), required=True); p.add_argument("--scope", required=True)
    p.add_argument("--uncertainty", required=True); p.add_argument("--reviewer-level", choices=sorted(REVIEW_LEVELS), default="I0")
    p = sub.add_parser("add-evidence")
    p.add_argument("workspace"); p.add_argument("--id", required=True); p.add_argument("--kind", choices=sorted(EVIDENCE_KINDS), required=True)
    p.add_argument("--title", required=True); p.add_argument("--locator", required=True); p.add_argument("--provider", required=True)
    p.add_argument("--method"); p.add_argument("--published-on"); p.add_argument("--observed-on"); p.add_argument("--content-sha256"); p.add_argument("--file", help="local artifact whose SHA-256 should be calculated"); p.add_argument("--notes"); p.add_argument("--retrieved-at")
    p = sub.add_parser("import-search")
    p.add_argument("workspace"); p.add_argument("results_json")
    p = sub.add_parser("review-evidence")
    p.add_argument("workspace"); p.add_argument("--id", required=True); p.add_argument("--note", required=True)
    p = sub.add_parser("link")
    p.add_argument("workspace"); p.add_argument("--from", dest="from_id", required=True); p.add_argument("--to", dest="to_id", required=True)
    p.add_argument("--relation", choices=sorted(RELATIONS), required=True); p.add_argument("--note", required=True)
    p = sub.add_parser("set-status")
    p.add_argument("workspace"); p.add_argument("--id", required=True); p.add_argument("--status", choices=sorted(CLAIM_STATUSES), required=True)
    p.add_argument("--rationale", required=True)
    args = parser.parse_args()
    try:
        path = graph_path(args.workspace)
        graph = load_graph(path)
        if args.command == "validate":
            errors = validate_graph(graph)
            print("VALID" if not errors else "INVALID")
            for error in errors:
                print("- " + error)
            return 0 if not errors else 1
        if args.command == "report":
            print(report(graph))
            return 0 if not validate_graph(graph) else 1
        # Read again under the lock: another agent may have saved the graph since then.
        with exclusive(path):
            graph = load_graph(path)
            if args.command == "add-claim":
                add_claim(graph, claim_id=args.id, statement=args.statement, claim_type=args.type,
                          scope=args.scope, uncertainty=args.uncertainty, reviewer_level=args.reviewer_level)
            elif args.command == "add-evidence":
                content_sha256 = args.content_sha256
                if args.file:
                    file_path = Path(args.file)
                    calculated = sha256_file(file_path)
                    if content_sha256 is not None and content_sha256 != calculated:
                        raise ValueError("provided content_sha256 does not match the file")
                    content_sha256 = calculated
                add_evidence(graph, evidence_id=args.id, kind=args.kind, title=args.title, locator=args.locator,
                             provider=args.provider, method=args.method, published_on=args.published_on,
                             observed_on=args.observed_on, content_sha256=content_sha256,
                             notes=args.notes, retrieved_at=args.retrieved_at)
            elif args.command == "import-search":
                payload = json.loads(Path(args.results_json).read_text(encoding="utf-8"), object_pairs_hook=_no_duplicate_keys)
                imported, skipped, ids = import_source_results(graph, payload)
                print(f"IMPORTED {imported}; SKIPPED_DUPLICATES {skipped}; IDS {','.join(ids)}")
            elif args.command == "review-evidence":
                review_evidence(graph, args.id, args.note)
            elif args.command == "link":
                relation_id = add_relation(graph, from_id=args.from_id, to_id=args.to_id, relation=args.relation, note=args.note)
                print(relation_id)
            elif args.command == "set-status":
                set_claim_status(graph, args.id, args.status, args.rationale)
            require_reviewed = args.command != "review-evidence"
            _raise_if_invalid(graph, require_reviewed_evidence=require_reviewed)
            save_graph(path, graph, require_reviewed_evidence=require_reviewed)
            if args.command != "link":
                print("UPDATED " + str(path))
            return 0
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(command())
