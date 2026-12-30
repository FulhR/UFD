#!/usr/bin/env python3
"""Low-volume public scholarly metadata search; Python 3.10+, stdlib only."""
from __future__ import annotations

import argparse
import http.client
import json
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

NCBI = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
ATOM = {"a": "http://www.w3.org/2005/Atom"}
# What a broken connection or an answer of another shape can raise. One provider must not stop the others.
FAILURES = (OSError, http.client.HTTPException, ValueError, ET.ParseError, AttributeError, KeyError, TypeError)


def get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "UFD-Research-Assistant/0.1",
                                                   "Accept": "application/json, application/atom+xml"})
    with urllib.request.urlopen(request, timeout=20) as reply:
        return reply.read()


def _europepmc(query: str, limit: int) -> list[dict[str, Any]]:
    data = json.loads(get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={query}&format=json&pageSize={limit}"))
    return [{"title": x.get("title"), "authors": x.get("authorString"), "year": x.get("pubYear"), "doi": x.get("doi"),
             "pmid": x.get("pmid"), "url": "https://europepmc.org/article/MED/" + x["pmid"] if x.get("pmid") else None}
            for x in data.get("resultList", {}).get("result", [])]


def _pubmed(query: str, limit: int) -> list[dict[str, Any]]:
    found = json.loads(get(f"{NCBI}esearch.fcgi?db=pubmed&retmode=json&retmax={limit}&term={query}"))
    ids = found.get("esearchresult", {}).get("idlist", [])
    if not ids:
        return []
    data = json.loads(get(f"{NCBI}esummary.fcgi?db=pubmed&retmode=json&id=" + ",".join(ids)))
    return [{"title": x.get("title"), "year": (x.get("pubdate") or "")[:4], "pmid": x.get("uid"),
             "url": f"https://pubmed.ncbi.nlm.nih.gov/{x.get('uid')}/"}
            for key, x in data.get("result", {}).items() if key != "uids" and isinstance(x, dict)]


def _openalex(query: str, limit: int) -> list[dict[str, Any]]:
    data = json.loads(get(f"https://api.openalex.org/works?search={query}&per-page={limit}"))
    return [{"title": x.get("title"), "year": x.get("publication_year"), "doi": x.get("doi"), "url": x.get("id")}
            for x in data.get("results", [])]


def _crossref(query: str, limit: int) -> list[dict[str, Any]]:
    data = json.loads(get(f"https://api.crossref.org/works?query={query}&rows={limit}"))
    return [{"title": (x.get("title") or [None])[0], "doi": x.get("DOI"), "url": x.get("URL")}
            for x in data.get("message", {}).get("items", [])]


def _arxiv(query: str, limit: int) -> list[dict[str, Any]]:
    root = ET.fromstring(get(f"https://export.arxiv.org/api/query?search_query=all:{query}&max_results={limit}"))
    return [{"title": e.findtext("a:title", default="", namespaces=ATOM).strip(), "url": e.findtext("a:id", namespaces=ATOM),
             "year": e.findtext("a:published", default="", namespaces=ATOM)[:4]} for e in root.findall("a:entry", ATOM)]


def _uniprot(query: str, limit: int) -> list[dict[str, Any]]:
    data = json.loads(get(f"https://rest.uniprot.org/uniprotkb/search?query={query}&format=json&size={limit}"))
    return [{"accession": x.get("primaryAccession"), "organism": x.get("organism", {}).get("scientificName"),
             "url": "https://www.uniprot.org/uniprotkb/" + x.get("primaryAccession", "")} for x in data.get("results", [])]


SEARCHES: dict[str, Callable[[str, int], list[dict[str, Any]]]] = {
    "europepmc": _europepmc, "pubmed": _pubmed, "openalex": _openalex, "crossref": _crossref, "arxiv": _arxiv, "uniprot": _uniprot}
PROVIDERS = tuple(SEARCHES)


def search(provider: str, query: str, limit: int) -> list[dict[str, Any]]:
    if provider not in SEARCHES:
        raise ValueError("Unknown provider " + provider)
    return [{**row, "provider": provider} for row in SEARCHES[provider](urllib.parse.quote(query), limit)]


def collect(query: str, providers: list[str], limit: int) -> dict[str, Any]:
    """Ask each provider. The answer names those that failed, so that a missing source is not read as an absence of papers."""
    out: dict[str, Any] = {"query": query, "retrieved_at": datetime.now(timezone.utc).isoformat(), "results": [], "errors": []}
    for provider in providers:
        try:
            out["results"] += search(provider, query, limit)
        except FAILURES as error:
            out["errors"].append({"provider": provider, "error": f"{type(error).__name__}: {error}"})
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    commands.add_parser("providers")
    find = commands.add_parser("search")
    find.add_argument("query")
    find.add_argument("--providers", nargs="+", choices=PROVIDERS, default=["europepmc"])
    find.add_argument("--limit", type=int, default=5)
    find.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.cmd == "providers":
        print("\n".join(PROVIDERS))
        return 0
    if not args.query.strip() or not 1 <= args.limit <= 25:
        parser.error("query required; limit must be 1..25")
    if args.out and args.out.exists():
        parser.error(f"output already exists: {args.out}")
    out = collect(args.query, args.providers, args.limit)
    payload = json.dumps(out, ensure_ascii=False, indent=2)
    if args.out:
        with args.out.open("x", encoding="utf-8") as stream:
            stream.write(payload + "\n")
    print(payload)
    for failed in out["errors"]:
        print(f"warning: {failed['provider']} did not answer: {failed['error']}", file=sys.stderr)
    return 0 if out["results"] else 2


if __name__ == "__main__":
    sys.exit(main())
