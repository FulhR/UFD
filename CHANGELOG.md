# Changelog — UFD

## 4.4.0-dev — 2026-12-18 (unreleased)

- Added the versioned claim/evidence graph ufd.evidence-graph.v1, JSON Schema and executable referential-integrity validator.
- Added claim/evidence creation, typed relation edges, rationale-required status transitions, dependency-cycle detection, duplicate detection and graph reports.
- Added idempotent import of scholarly metadata results with provider, locator and retrieval provenance; imports do not auto-link sources to claims or assert source quality.
- Added streamed SHA-256 calculation for local evidence artifacts and atomic graph writes.
- Connected research-plan initialization to a valid empty evidence graph; workspace reporting checks the graph.
- Hardened research-plan validation against malformed IDs and top-level objects.
- Added dotted workspace path coverage and kept root and packaged implementations synchronized.

## 4.3.0-dev — 2026-12-18

- Added bounded random search and Differential Evolution, custom safe JSON expressions, paired multi-seed comparisons and deterministic artifact replay.
- Added benchmark protocol and a pinned review of selected Cursor pstack engineering practices.

## 4.2.0-dev — 2026-12-18

- Made the Agent Skill package self-contained and repaired the research-plan example/CI validation.

## 4.1.0 — 2026-12-18

- Added interdisciplinary research guidance, metadata source adapters, research-plan validation and SHA-256 event ledger.

## Implementation boundary

A claim graph validates structure and explicit provenance links, not factual truth or scientific quality. Search optimization explores the declared mathematical objective, not the physical world. UFD has not shipped general scientific simulators, arbitrary experimental adapters, formal proof of the search implementation or independent cross-implementation replay.
