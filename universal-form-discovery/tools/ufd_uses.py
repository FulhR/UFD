#!/usr/bin/env python3
"""From a known phenomenon to new uses: chain effects, and test each use against its best rival with uncertain data.

  ufd_uses.py chains EFFECT [--links 2]      where the effects of the catalog lead from this one
  ufd_uses.py run SPEC --out ARTIFACT        compare each use with its rivals and give a verdict
  ufd_uses.py verify ARTIFACT                calculate it again

You, the agent, write the uses, the formulas and the searches. The tool cannot know whether a formula describes the real
thing or whether a search was good. It refuses a use without a rival, without a search or without a way to refute it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from pathlib import Path
from typing import Any

try:
    from . import ufd_sim_core as core
    from .ufd_outcome import EFFECTS
except ImportError:
    import ufd_sim_core as core
    from ufd_outcome import EFFECTS

SCHEMA = "ufd.uses.v1"
VERDICTS = {
    "worth_testing": "beats every rival by the factor asked in enough draws, and the search found nobody who proposed it",
    "already_proposed": "somebody proposed it before",
    "rival_wins": "the best rival is as good or better in most draws",
    "uncertain": "better in most draws, but not by enough or not often enough",
}


def chains(effect: str, links: int = 2) -> list[dict[str, Any]]:
    """Sequences of effects in which the result of one is what the next one needs."""
    if effect not in EFFECTS:
        raise core.Refused(f"'{effect}' is not in the catalog of effects")
    core.number(links, "links", 1, 4)
    out, front = [], [[effect]]
    for _ in range(links):
        front = [path + [e["id"]] for path in front for e in EFFECTS.values()
                 if e["from"] == EFFECTS[path[-1]]["to"] and e["id"] not in path]
        out += [{"path": p, "gives": EFFECTS[p[-1]]["to"], "carriers": len({EFFECTS[i]["carrier"] for i in p})} for p in front]
    return sorted(out, key=lambda c: (len(c["path"]), -c["carriers"], c["path"]))


def _formula(raw: Any, names: list[str], label: str):
    return core.compiled([core.parse(raw, names, label)], names, {})


def _draw(rng: random.Random, value: tuple[float, float, float]) -> float:
    """The central value is the median, and the logarithm is even on each side of it. Zero or negative limits: the value itself is even."""
    middle, low, high = value
    end, share = (low, high)[rng.random() < 0.5], rng.random()
    return middle * (end / middle) ** share if low > 0 else middle + (end - middle) * share


def _values(raw: Any, label: str) -> dict[str, tuple[float, float, float]]:
    if not isinstance(raw, dict) or not raw:
        raise core.Refused(f"{label}: values must hold the data of the formulas")
    out = {}
    for name, v in raw.items():
        if not isinstance(v, (list, tuple)) or len(v) != 4 or not isinstance(v[3], str) or not v[3].strip():
            raise core.Refused(f"{label}: {name} must be [value, lowest, highest, where it comes from]")
        middle, low, high = (core.number(q, name) for q in v[:3])
        if not low <= middle <= high:
            raise core.Refused(f"{label}: {name} must lie between its lowest and its highest value")
        out[name] = (middle, low, high)
    return out


def assess(use: dict[str, Any], factor: float, share: float, draws: int, seed: int) -> dict[str, Any]:
    core.keys(use, "a use", ("name", "phenomenon", "better", "gives", "rivals", "values", "searched", "refute"), ("unit", "about", "proposed_by", "assumes"))
    label = str(use["name"])
    if use["better"] not in ("max", "min"):
        raise core.Refused(f"{label}: better must be max or min")
    if not isinstance(use["rivals"], dict) or not use["rivals"]:
        raise core.Refused(f"{label}: write at least one rival, the best that exists today")
    if not isinstance(use["searched"], list) or not use["searched"]:
        raise core.Refused(f"{label}: list what was searched to see whether it was already proposed")
    core.keys(use["refute"], f"{label}: refute", ("measure", "fails_if"))
    values = _values(use["values"], label)
    names = list(values)
    ours = _formula(use["gives"], names, label)
    rivals = {k: _formula(v, names, f"{label}, rival {k}") for k, v in use["rivals"].items()}

    def compare(point: list[float]) -> tuple[float, float, str]:
        try:
            mine = float(ours(*point))
            theirs = {k: float(f(*point)) for k, f in rivals.items()}
        except (ArithmeticError, ValueError, TypeError) as error:
            raise core.Refused(f"{label}: a formula cannot be calculated: {error}") from error
        if min(mine, *theirs.values()) <= 0 or not all(map(math.isfinite, [mine, *theirs.values()])):
            raise core.Refused(f"{label}: the numbers to compare must be positive")
        best = (max if use["better"] == "max" else min)(theirs, key=theirs.get)
        return mine, theirs[best], best
    gain = (lambda a, b: a / b) if use["better"] == "max" else (lambda a, b: b / a)
    middle = [v[0] for v in values.values()]
    mine, theirs, best = compare(middle)
    rng = random.Random(f"{seed}:{label}")
    found = sorted(gain(*compare([_draw(rng, v) for v in values.values()])[:2]) for _ in range(draws))
    enough = sum(g >= factor for g in found) / draws
    moves = {}
    for k, name in enumerate(names):
        ends = []
        for end in values[name][1:]:
            point = list(middle)
            point[k] = end
            ends.append(gain(*compare(point)[:2]))
        moves[name] = max(ends) / min(ends)
    if use.get("proposed_by"):
        verdict = "already_proposed"
    elif enough >= share:
        verdict = "worth_testing"
    else:
        verdict = "rival_wins" if found[draws // 2] <= 1 else "uncertain"
    return {"name": label, "verdict": verdict, "meaning": VERDICTS[verdict], "value": mine, "best_rival": best, "rival_value": theirs,
            "gain": gain(mine, theirs), "gain_in_nine_of_ten": [found[draws // 20], found[-draws // 20 - 1]], "draws_that_reach_the_factor": enough,
            "decided_by": sorted(moves, key=lambda n: -moves[n])[:3], "refute": use["refute"], "searched": use["searched"],
            **({"proposed_by": use["proposed_by"]} if use.get("proposed_by") else {})}


def run(spec: dict[str, Any]) -> dict[str, Any]:
    core.keys(spec, "the file", ("uses",), ("schema", "about", "factor", "share", "draws", "seed"))
    if not isinstance(spec["uses"], list) or not spec["uses"]:
        raise core.Refused("uses must be a list")
    factor = core.number(spec.get("factor", 2), "factor", 1)
    share = core.number(spec.get("share", 0.9), "share", 0.5, 1)
    draws = int(core.number(spec.get("draws", 20000), "draws", 100, 1_000_000))
    seed = int(core.number(spec.get("seed", 0), "seed", 0, 2**31))
    found = [assess(u, factor, share, draws, seed) for u in spec["uses"]]
    order = list(VERDICTS)
    return {"schema": SCHEMA, "spec": spec, "factor": factor, "share": share, "uses": sorted(found, key=lambda u: (order.index(u["verdict"]), -u["gain"])),
            "limits": "The gains follow from the formulas and data written in the file. No use has been built, and not finding a proposal does not make it new."}


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    walk = commands.add_parser("chains")
    walk.add_argument("effect")
    walk.add_argument("--links", type=int, default=2)
    go = commands.add_parser("run")
    go.add_argument("spec", type=Path)
    go.add_argument("--out", type=Path)
    check = commands.add_parser("verify")
    check.add_argument("artifact", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "chains":
            for c in chains(args.effect, args.links):
                print(" > ".join(c["path"]) + "  =>  " + c["gives"])
            return 0
        if args.command == "run":
            if args.out and args.out.exists():
                raise core.Refused(f"output already exists: {args.out}")
            result = run(json.loads(args.spec.read_text(encoding="utf-8")))
            result["sha256"] = _digest(result)
            if args.out:
                with args.out.open("x", encoding="utf-8") as stream:
                    json.dump(result, stream, indent=1)
            for u in result["uses"]:
                print(f"{u['verdict']}: {u['name']}. {u['value']:.3g} against {u['rival_value']:.3g} ({u['best_rival']}), gain {u['gain']:.3g}, "
                      f"{100 * u['draws_that_reach_the_factor']:.0f}% of the draws reach {result['factor']:g}")
            return 0
        saved = json.loads(args.artifact.read_text(encoding="utf-8"))
        again = run(saved["spec"])
        again["sha256"] = _digest(again)
        good = saved == json.loads(json.dumps(again))
        print("VERIFIED: every use was calculated again" if good else "FAILED: the result does not follow from the file")
        return 0 if good else 1
    except (core.Refused, OSError, ValueError, TypeError, KeyError, OverflowError) as error:
        print("ERROR: " + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
