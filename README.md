# UFD — Universal Form Discovery

Development line: 4.4.0-dev (unreleased)

UFD is an evidence-first workflow and small computational research toolkit for interdisciplinary exploration. It helps formulate testable questions, compare rival hypotheses, search scholarly metadata, run bounded computational searches, maintain a structured claim/evidence graph, preserve provenance and calibrate conclusions to evidence. It is not an autonomous scientist, proof engine, laboratory or guarantee of discovery.

## Agent Skill package

universal-form-discovery/ is the self-contained Agent Skill bundle. Copy the entire directory when installing it. See universal-form-discovery/README.md.

## Quick start (Python 3.10+)

    python -m unittest discover -s tests -v
    python tools/ufd_check.py
    python tools/ufd_engine.py validate templates/research-plan.example.json
    python tools/ufd_search.py compare templates/optimization.example.json --out ./research/comparison.json
    python tools/ufd_search.py verify ./research/comparison.json
    python tools/ufd_evidence.py validate ./research/demo
    python tools/ufd_sources.py providers

Initialize an empty research project, then add evidence:

    python tools/ufd_engine.py init templates/research-plan.example.json ./research/demo
    python tools/ufd_evidence.py add-claim ./research/demo --id C-000001 --statement "The candidate mechanism changes P." --type hypothesis --scope "System S under X." --uncertainty "Mechanism uncertain."
    python tools/ufd_sources.py search "cellular senescence" --providers europepmc pubmed openalex --limit 5 --out ./research/literature.json
    python tools/ufd_evidence.py import-search ./research/demo ./research/literature.json
    python tools/ufd_evidence.py report ./research/demo

A metadata import records provenance only. It does not review article content or make a claim supported automatically. Claim status changes require explicit evidence links and rationales.

## Computational search boundary

ufd_search.py supports random search and Differential Evolution over benchmark functions or a restricted JSON expression. It does not execute arbitrary Python, external simulators, physical experiments, noisy objectives, general constraints or multi-objective optimization. Search results are candidates, not scientific discoveries.

## Evidence graph boundary

ufd_evidence.py validates versioned claims, evidence records, relationships, status transitions, dependencies and artifact digests. A structurally valid record is not proof that its sources are true or conclusions correct. The graph is single-writer and not a signed or immutable database.

## Development checks

CI tests both the repository and packaged skill, including graph transitions and invalid/tampered records, package paths, research plans, bounded search comparisons and deterministic replay.
