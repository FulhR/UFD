#!/usr/bin/env python3
"""Reality filter: does an advantage survive when the model gets closer to the real thing?

A shape can win only because it exploits what a simple model leaves out. This tool takes the scores of a design and
of its rival, unchanged, under several models, and labels the advantage. It works for any field: the scores can come
from any simulator. Higher is better.

  ufd_reality.py SPEC --out ARTIFACT
  ufd_reality.py SPEC --verify ARTIFACT

Each case has a name, its kind, both scores and optionally the numerical error of each one:
  simple     the model used to find or to describe the shape
  realistic  a model with physics that the simple one leaves out
  mesh       the same model with a finer calculation
  variation  small changes: materials, sizes, position, errors

Labels
  robust          the design wins in every case, by more than the errors
  fragile         it wins in all realistic and mesh cases, but not in every variation
  simple-only     it wins in the simple model and loses in a realistic one
  numerical       the advantage disappears with a finer mesh
  not-an-advantage  it does not win in the simple model or in the realistic ones
  undecided       the errors are too large somewhere, or no realistic case was given
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

SCHEMA = "ufd.reality.v1"
KINDS = ("simple", "realistic", "mesh", "variation")
FIELDS = {"name", "kind", "design", "rival", "design_error", "rival_error"}


def _number(value: Any, name: str, low: float = -math.inf) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < low:
        raise ValueError(f"{name} must be a finite number" + (f" of at least {low:g}" if low > -math.inf else ""))
    return float(value)


def normalize_spec(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict) or set(raw) - {"name", "domain", "question", "cases", "threshold"}:
        raise ValueError("the specification accepts name, domain, question, threshold and cases")
    if not isinstance(raw.get("cases"), list) or not 1 <= len(raw["cases"]) <= 1000:
        raise ValueError("cases must be a list")
    cases = []
    for case in raw["cases"]:
        if not isinstance(case, dict) or set(case) - FIELDS or case.get("kind") not in KINDS or not isinstance(case.get("name"), str):
            raise ValueError("each case needs a name, a kind (" + ", ".join(KINDS) + "), design and rival")
        cases.append({"name": case["name"], "kind": case["kind"], "design": _number(case.get("design"), "design"),
                      "rival": _number(case.get("rival"), "rival"),
                      "design_error": _number(case.get("design_error", 0), "design_error", 0),
                      "rival_error": _number(case.get("rival_error", 0), "rival_error", 0)})
    if len({c["name"] for c in cases}) != len(cases):
        raise ValueError("case names must be different")
    text = {k: raw.get(k, "") for k in ("name", "domain", "question")}
    if not all(isinstance(v, str) for v in text.values()):
        raise ValueError("name, domain and question must be text")
    # A design must also reach this score. For a force, 0 means that it must still push.
    threshold = raw.get("threshold")
    return text | {"cases": cases, "threshold": None if threshold is None else _number(threshold, "threshold")}


def judge(cases: list[dict[str, Any]], threshold: float | None = None) -> dict[str, Any]:
    rows = []
    for c in cases:
        gap, error = c["design"] - c["rival"], c.get("design_error", 0) + c.get("rival_error", 0)
        if threshold is not None:
            floor = c["design"] - threshold
            if floor - c.get("design_error", 0) < gap - error:
                gap, error = floor, c.get("design_error", 0)
        verdict = "wins" if gap > error else "loses" if gap < -error or gap == error == 0 else "undecided"
        rows.append({"name": c["name"], "kind": c["kind"], "verdict": verdict,
                     "gain": (c["design"] - c["rival"]) / abs(c["rival"]) if c["rival"] else None})

    def among(*kinds):
        return [r["verdict"] for r in rows if r["kind"] in kinds]
    simple, real = among("simple"), among("realistic")
    if "loses" in real:
        label = "simple-only" if simple and all(v == "wins" for v in simple) else "not-an-advantage"
    elif "loses" in among("mesh"):
        label = "numerical"
    elif not real and "loses" in simple:
        label = "not-an-advantage"
    elif not real or "undecided" in among("realistic", "mesh"):
        label = "undecided"
    elif "loses" in among("variation"):
        label = "fragile"
    else:
        # A design found with a realistic model may lose in the simple one and still be a real advantage.
        label = "undecided" if "undecided" in among("variation") else "robust"
    return {"label": label, "cases": rows, "failed": [r["name"] for r in rows if r["verdict"] != "wins"]}


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def run(raw: Any) -> dict[str, Any]:
    spec = normalize_spec(raw)
    artifact = {"schema": SCHEMA, "spec": spec, "result": judge(spec["cases"], spec["threshold"]),
                "limits": "The label is only as good as the supplied scores. It says nothing about effects that no case includes."}
    artifact["sha256"] = _digest(artifact)
    return artifact


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("spec")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out")
    mode.add_argument("--verify")
    args = parser.parse_args(argv)
    try:
        artifact = run(json.loads(Path(args.spec).read_text(encoding="utf-8")))
        if args.verify:
            same = json.loads(Path(args.verify).read_text(encoding="utf-8")) == artifact
            print("VERIFIED" if same else "NOT VERIFIED: the label does not follow from this specification")
            return 0 if same else 1
        with open(args.out, "x", encoding="utf-8") as handle:
            json.dump(artifact, handle, indent=1, allow_nan=False)
            handle.write("\n")
        result = artifact["result"]
        print(f"{result['label']}: wins in {sum(r['verdict'] == 'wins' for r in result['cases'])} of {len(result['cases'])} cases"
              + (". Not in: " + ", ".join(result["failed"]) if result["failed"] else ""))
        return 0
    except (OSError, ValueError, ArithmeticError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
