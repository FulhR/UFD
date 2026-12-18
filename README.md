# UFD — Universal Form Discovery

Development line: 4.5.0-dev (unreleased)

UFD is an evidence-first workflow and small computational research toolkit for interdisciplinary exploration. It helps formulate testable questions, compare rival hypotheses, search scholarly metadata, run bounded computational searches, maintain a structured claim/evidence graph, register experiment protocols, verify result-artifact integrity and calibrate conclusions to evidence. It is not an autonomous scientist, proof engine, laboratory or guarantee of discovery.

## Agent Skill package

universal-form-discovery/ is the self-contained Agent Skill bundle. Copy the entire directory when installing it. See universal-form-discovery/README.md.

## Quick start (Python 3.10+)

    python -m unittest discover -s tests -v
    python tools/ufd_check.py
    python tools/ufd_engine.py validate templates/research-plan.example.json
    python tools/ufd_search.py compare templates/optimization.example.json --out ./research/comparison.json
    python tools/ufd_search.py verify ./research/comparison.json
    python tools/ufd_evidence.py validate ./research/demo
    python tools/ufd_protocol.py validate templates/experiment-protocol.example.json
    python tools/ufd_sources.py providers

The protocol registry freezes preregistered plans and records run metadata and artifact hashes. It does not execute procedures, prove operator identity, certify ethics approval or establish scientific truth.
