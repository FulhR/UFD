#!/usr/bin/env python3
"""From a wanted result to different physical principles, before anyone chooses a technology.

  ufd_outcome.py look SPEC                   effects that give the result
  ufd_outcome.py cards SPEC [--seed N]       effects and questions far from the ideas already written, each one to be forced into an idea
  ufd_outcome.py run SPEC --out ARTIFACT     compute the limit of every idea, drop the impossible ones and keep the best of each kind
  ufd_outcome.py verify ARTIFACT             compute everything again

You, the agent, write the ideas and their physics. The tool does not invent them and cannot know whether a formula is the
right one: it checks units, limits, requirements and repetitions, and it says which kinds of physics nobody has looked at.
See references/OUTCOME.md.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import random
import sys
from pathlib import Path
from typing import Any

try:
    from .ufd_reader import unit
except ImportError:
    from ufd_reader import unit

SCHEMA = "ufd.outcome.v1"
EFFECTS_FILE = Path(__file__).resolve().parent.parent / "integrations" / "PHYSICAL_EFFECTS.json"
_CATALOG = json.loads(EFFECTS_FILE.read_text(encoding="utf-8"))
EFFECTS: dict[str, dict[str, Any]] = {e["id"]: e for e in _CATALOG["effects"]}
ALSO: dict[str, list[str]] = _CATALOG["also"]
CARRIERS = sorted({e["carrier"] for e in EFFECTS.values()})
QUANTITIES = sorted({e[side] for e in EFFECTS.values() for side in ("from", "to")} | {q for v in ALSO.values() for q in v} | set(ALSO))
NEEDS = sorted({n for e in EFFECTS.values() for n in e["needs"]})

# Ways of turning a problem around. Each one changes the question, not the answer.
LENSES = {
    "direct": "Which effect gives the result itself, with nothing in between?",
    "ambient": "Which difference that is already there (temperature, height, humidity, light, motion, salt) could do the work for nothing?",
    "prevent": "What makes the result necessary? Could that cause, or the loss, be stopped instead?",
    "other_side": "The result is a difference between two things. Could the other one change: the surroundings, the reference, the observer?",
    "harm_works": "Which harmful effect here is strong? Could it be made to do the job?",
    "time": "Could it be done before, after, in pulses, at resonance, or stored from another moment?",
    "carrier": "Which completely different thing could carry the force, the heat, the matter or the information?",
    "scale": "What changes if it is split in a million small ones, or joined in a huge one? Which exponent then works for you?",
    "threshold": "Is there a transition, an instability or a critical point nearby where a small cause has a large effect?",
    "arrangement": "Could order alone do it: shape, layers, period, connections, with ordinary material?",
    "indirect": "Could you act on, or measure, something else that is tied to it, or its absence, or a balance to zero?",
    "disorder": "Could noise, randomness, mixing or many poor copies do it better than one perfect one?",
    "asymmetry": "Which property does everybody assume: steady, linear, passive, uniform, rigid, the same in both directions? What if it is broken?",
    "remove": "If the main part were forbidden, what that is already there would have to do its work: the load, the product, the waste, the wall?",
    "swap": "Exchange what is fixed and what varies: impose what you used to measure, move what used to be still, put inside what was outside.",
}
CONSTANTS = {  # CODATA 2018 / SI 2019
    "c0": (299792458.0, "m/s"), "g0": (9.80665, "m/s^2"), "kB": (1.380649e-23, "J/K"), "h_planck": (6.62607015e-34, "J*s"),
    "q_e": (1.602176634e-19, "A*s"), "eps0": (8.8541878128e-12, "F/m"), "mu0": (1.25663706212e-6, "H/m"),
    "sigma_sb": (5.670374419e-8, "W/m^2/K^4"), "R_gas": (8.314462618, "J/K"),  # per mole: moles count as pure numbers
    "pi": (math.pi, "1"),
}
OUTCOME_FIELDS = {"want", "gives", "have", "avoid", "metric"}
IDEA_FIELDS = {"name", "how", "effects", "carrier", "lens", "ordinary", "values", "ideal", "estimate", "blocked_by", "measured"}
STATES = ("works", "open", "short", "impossible", "forbidden", "wrong", "no numbers")


def _text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 4000:
        raise ValueError(f"{name} must be text")
    return value.strip()


def _known(values: Any, allowed: Any, name: str) -> list[str]:
    if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
        raise ValueError(f"{name} must be a list of words")
    strange = [v for v in values if v not in allowed]
    if strange:
        raise ValueError(f"{name}: {', '.join(strange)} not known. Use: {', '.join(sorted(allowed))}")
    return list(dict.fromkeys(values))


def _number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


def normalize(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict) or set(raw) - {"name", "domain", "question", "outcome", "ideas", "ruled_out"}:
        raise ValueError("the file accepts name, domain, question, outcome, ideas and ruled_out")
    o = raw.get("outcome")
    if not isinstance(o, dict) or set(o) - OUTCOME_FIELDS:
        raise ValueError("outcome accepts " + ", ".join(sorted(OUTCOME_FIELDS)))
    m = o.get("metric")
    if not isinstance(m, dict) or set(m) - {"name", "unit", "better", "need", "figure"} or m.get("better") not in ("max", "min"):
        raise ValueError("metric needs name, unit, better (max or min) and optionally need and figure")
    if unit(m.get("unit")) is None:
        raise ValueError(f"the unit of the metric, {m.get('unit')}, is not known")
    outcome = {"want": _text(o.get("want"), "want"), "gives": _known(o.get("gives"), QUANTITIES, "gives"),
               "have": _known(o.get("have", []), QUANTITIES, "have"), "avoid": _known(o.get("avoid", []), NEEDS, "avoid"),
               "metric": {"name": _text(m.get("name"), "metric name"), "unit": m["unit"], "better": m["better"],
                          "need": None if m.get("need") is None else _number(m["need"], "need"),
                          "figure": None if m.get("figure") is None else _text(m["figure"], "figure")}}
    if not outcome["gives"]:
        raise ValueError("gives needs at least one quantity: " + ", ".join(QUANTITIES))
    ideas = raw.get("ideas", [])
    if not isinstance(ideas, list) or len(ideas) > 500:
        raise ValueError("ideas must be a list of at most 500")
    rows, names, bad = [], set(), []
    for idea in ideas:
        if not isinstance(idea, dict) or set(idea) - IDEA_FIELDS:
            raise ValueError("an idea accepts " + ", ".join(sorted(IDEA_FIELDS)))
        name = _text(idea.get("name"), "name of the idea")
        if name in names:
            raise ValueError("two ideas are called " + name)
        names.add(name)
        try:
            rows.append(_idea(idea, name))
        except ValueError as error:
            bad.append(f"{name}: {error}")
    if bad:
        raise ValueError("\n".join(bad))
    ruled = raw.get("ruled_out", {})
    if not isinstance(ruled, dict):
        raise ValueError("ruled_out must be an object")
    _known(list(ruled), CARRIERS, "ruled_out")
    text = {k: raw[k] for k in ("name", "domain", "question") if isinstance(raw.get(k), str)}
    return text | {"outcome": outcome, "ideas": rows, "ruled_out": {k: _text(v, "the reason for " + k) for k, v in ruled.items()}}


def _idea(idea: dict, name: str) -> dict[str, Any]:
    effects = _known(idea.get("effects", []), EFFECTS, "effects")
    carrier = idea.get("carrier") or (EFFECTS[effects[-1]]["carrier"] if effects else None)
    if carrier not in CARRIERS:
        raise ValueError("give a carrier: " + ", ".join(CARRIERS))
    lens = idea.get("lens", "direct")
    if lens not in LENSES:
        raise ValueError("the lens is one of: " + ", ".join(LENSES))
    values = idea.get("values", {})
    if not isinstance(values, dict):
        raise ValueError("values must be an object")
    kept = {}
    for key, row in values.items():
        if not key.isidentifier() or key in CONSTANTS or not isinstance(row, list) or len(row) != 3:
            raise ValueError(f"the value {key} is written [number, unit, where it comes from]")
        if unit(row[1]) is None:
            raise ValueError(f"the unit {row[1]} of {key} is not known")
        kept[key] = [_number(row[0], key), row[1], _text(row[2], f"where {key} comes from")]
    measured = idea.get("measured")
    if measured is not None:
        if not isinstance(measured, dict) or set(measured) != {"value", "by"}:
            raise ValueError("measured needs value and by (the program or test that gave it)")
        measured = {"value": _number(measured["value"], "measured"), "by": _text(measured["by"], "by")}
    out = {"name": name, "how": _text(idea.get("how"), "how"), "effects": effects, "carrier": carrier, "lens": lens,
           "ordinary": idea.get("ordinary", False) is True, "values": kept,
           "blocked_by": _known(idea.get("blocked_by", []), QUANTITIES, "blocked_by"), "measured": measured}
    for field in ("ideal", "estimate"):
        out[field] = None if idea.get(field) is None else _text(idea[field], field)
    return out


# ------------------------------------------------------------------ formulas with units

def _merge(a: dict, b: dict, sign: float = 1) -> dict:
    total = {k: a.get(k, 0) + sign * b.get(k, 0) for k in {**a, **b}}
    return {k: v for k, v in total.items() if abs(v) > 1e-9}


def _quantity(row: Any) -> tuple[float, dict]:
    factor, dims = unit(row[1])
    if dims == {"celsius": 1}:
        return row[0] + 273.15, {"K": 1}
    # Angles count as pure numbers, so that a speed of rotation can be used as 1/s.
    return row[0] * factor, {k: v for k, v in dims.items() if k != "angle"}


def compute(formula: str, values: dict[str, list]) -> tuple[float, dict]:
    """The value of a formula in SI and its dimensions. Sums of different dimensions are an error."""
    names = {k: _quantity(v) for k, v in {**CONSTANTS, **values}.items()}

    def pure(item, what):
        if item[1]:
            raise ValueError(f"{what} needs a pure number and receives {_spell(item[1])}")
        return item[0]

    def walk(node) -> tuple[float, dict]:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return float(node.value), {}
        if isinstance(node, ast.Name):
            if node.id not in names:
                raise ValueError(f"{node.id} has no value")
            return names[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            a = walk(node.operand)
            return (-a[0] if isinstance(node.op, ast.USub) else a[0]), a[1]
        if isinstance(node, ast.BinOp):
            a, b = walk(node.left), walk(node.right)
            if isinstance(node.op, (ast.Add, ast.Sub)):
                if a[1] != b[1]:
                    raise ValueError(f"adds {_spell(a[1])} and {_spell(b[1])}")
                return (a[0] + b[0] if isinstance(node.op, ast.Add) else a[0] - b[0]), a[1]
            if isinstance(node.op, ast.Mult):
                return a[0] * b[0], _merge(a[1], b[1])
            if isinstance(node.op, ast.Div):
                return a[0] / b[0], _merge(a[1], b[1], -1)
            if isinstance(node.op, ast.Pow):
                power = pure(b, "an exponent")
                return a[0] ** power, {k: v * power for k, v in a[1].items() if abs(v * power) > 1e-9}
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            rows, name = [walk(x) for x in node.args], node.func.id
            if name in ("min", "max") and rows:
                if any(r[1] != rows[0][1] for r in rows):
                    raise ValueError(f"{name} compares different units")
                return (min if name == "min" else max)(r[0] for r in rows), rows[0][1]
            if name == "sqrt" and len(rows) == 1:
                return math.sqrt(rows[0][0]), {k: v / 2 for k, v in rows[0][1].items()}
            if name == "abs" and len(rows) == 1:
                return abs(rows[0][0]), rows[0][1]
            if name in ("exp", "log", "log2", "log10", "sin", "cos", "tan", "atan", "tanh") and len(rows) == 1:
                return getattr(math, name)(pure(rows[0], name)), {}
        raise ValueError("a formula accepts + - * / **, numbers, names and min max sqrt abs exp log log2 log10 sin cos tan atan tanh")

    if len(formula) > 2000:
        raise ValueError("the formula is too long")
    try:
        value, dims = walk(ast.parse(formula.replace("^", "**"), mode="eval").body)
    except SyntaxError:
        raise ValueError("the formula cannot be read") from None
    except (ZeroDivisionError, OverflowError, TypeError, RecursionError):
        raise ValueError("the formula has no finite value") from None
    if isinstance(value, complex) or not math.isfinite(value):
        raise ValueError("the formula has no finite value")
    return value, dims


def _spell(dims: dict) -> str:
    return " ".join(k if v == 1 else f"{k}^{v:g}" for k, v in sorted(dims.items())) or "a pure number"


# ------------------------------------------------------------------ look: from the result to effects

def closure(have: list[str]) -> set[str]:
    """What the sources give by themselves: sunlight is also light and heat."""
    found, queue = set(have), list(have)
    while queue:
        for q in ALSO.get(queue.pop(), []):
            if q not in found:
                found.add(q)
                queue.append(q)
    return found


def routes(outcome: dict[str, Any], steps: int = 3) -> list[dict[str, Any]]:
    """Every effect that gives the result, with the shortest chain to it from what is there."""
    allowed = [e for e in EFFECTS.values() if not set(e["needs"]) & set(outcome["avoid"])]
    reach: dict[str, list[str]] = {q: [] for q in sorted(closure(outcome["have"] + ["structure", "time"]))}  # always there
    for _ in range(steps - 1):
        fresh = {}
        for e in allowed:
            if e["from"] in reach and e["to"] not in reach and e["to"] not in fresh:
                fresh[e["to"]] = reach[e["from"]] + [e["id"]]
        for q, chain in list(fresh.items()):
            for extra in closure([q]):
                reach.setdefault(extra, chain)
    rows = []
    for e in EFFECTS.values():
        if e["to"] in outcome["gives"]:
            blocked = sorted(set(e["needs"]) & set(outcome["avoid"]))
            rows.append({"effect": e["id"], "carrier": e["carrier"], "from": e["from"], "to": e["to"], "law": e["law"], "cap": e["cap"],
                         "needs": e["needs"], "chain": None if blocked else reach.get(e["from"]), "blocked": blocked})
    return sorted(rows, key=lambda r: (bool(r["blocked"]), r["chain"] is None, r["carrier"], len(r["chain"] or []), r["effect"]))


def _line(e: dict[str, Any], start: str = "") -> str:
    return f"{e['id']} [{e['carrier']}] {start}{e['from']} -> {e['to']}: {e['law']}. Cap: {e['cap']}" + (f". Needs: {', '.join(e['needs'])}" if e["needs"] else "")


def look(spec: dict[str, Any]) -> str:
    o, rows = spec["outcome"], routes(spec["outcome"])
    lines = [f"WANTED: {o['want']}", "", "EFFECTS THAT GIVE " + ", ".join(o["gives"]).upper()]
    for title, chosen in (("From what is there", [r for r in rows if r["chain"] == []]),
                          ("In two or three steps", [r for r in rows if r["chain"]]),
                          ("Need another source", [r for r in rows if r["chain"] is None and not r["blocked"]])):
        if chosen:
            lines.append(f"  {title}:")
        lines += ["    " + _line(EFFECTS[r["effect"]], f"after {' and '.join(r['chain'])}, " if r["chain"] else "") for r in chosen]
    out = [r["effect"] + " (" + ", ".join(r["blocked"]) + ")" for r in rows if r["blocked"]]
    if out:
        lines.append("  Not allowed here: " + ", ".join(out))
    missing = [c for c in CARRIERS if c not in {r["carrier"] for r in rows if not r["blocked"]}]
    lines += ["", "NO DIRECT EFFECT IN THE CATALOG FROM: " + ", ".join(missing)]
    return "\n".join(lines)


def cards(spec: dict[str, Any], count: int = 12, seed: int = 0, target: list[str] | None = None) -> list[dict[str, Any]]:
    """Effects that no written idea uses, spread over the kinds of physics, the least used kinds first. Each has one question.

    One in three does not give the wanted quantity: it has to be linked by the agent, and that is where unusual ideas come from.
    """
    rng, o = random.Random(seed), spec["outcome"]
    used = {e for i in spec["ideas"] for e in i["effects"]}
    often = {c: sum(i["carrier"] == c for i in spec["ideas"]) for c in CARRIERS}
    asked = {n: sum(i["lens"] == n for i in spec["ideas"]) for n in LENSES}
    free = [e for e in EFFECTS.values() if e["id"] not in used and not set(e["needs"]) & set(o["avoid"])]
    goal = set(target or o["gives"])
    near = [e for e in free if e["to"] in goal]
    far = [e for e in free if e["to"] not in goal]

    def deal(pool, n):
        """Take turns between kinds of physics, so that a large kind does not fill the hand."""
        pool, hand = rng.sample(pool, len(pool)), []
        while pool and len(hand) < n:
            taken = {c: sum(h["carrier"] == c for h in hand) for c in CARRIERS}
            card = min(pool, key=lambda e: (often[e["carrier"]] + taken[e["carrier"]]))
            pool.remove(card)
            hand.append(card)
        return hand

    hand = deal(near, count - count // 3)
    hand += deal(far, count - len(hand))
    questions: list[str] = []
    while len(questions) < len(hand):
        questions += sorted(rng.sample(sorted(LENSES), len(LENSES)), key=asked.get)
    return [{"effect": e["id"], "lens": q} for e, q in zip(hand, questions)]


def show(hand: list[dict[str, Any]]) -> str:
    lines = ["For each card write the strongest idea in which THIS effect is the main cause of the result, or one line with the law that forbids it.",
             "The question is a second push: use it if the effect alone gives nothing."]
    for n, c in enumerate(hand, 1):
        lines += [f"{n}. {_line(EFFECTS[c['effect']])}", f"   {c['lens']}: {LENSES[c['lens']]}"]
    return "\n".join(lines)


# ------------------------------------------------------------------ run: limits, repetitions, gaps

def judge(spec: dict[str, Any]) -> dict[str, Any]:
    o = spec["outcome"]
    m = o["metric"]
    sign, (factor, dims) = (1 if m["better"] == "max" else -1), unit(m["unit"])
    if dims == {"celsius": 1}:
        dims, shift = {"K": 1}, 273.15
    else:
        dims, shift = {k: v for k, v in dims.items() if k != "angle"}, 0.0
    rows: list[dict[str, Any]] = []
    for idea in spec["ideas"]:
        row = {"name": idea["name"], "carrier": idea["carrier"], "lens": idea["lens"], "ordinary": idea["ordinary"], "ideal": None, "estimate": None, "notes": []}
        needs = {n for e in idea["effects"] for n in EFFECTS[e]["needs"]} & set(o["avoid"])
        for field in ("ideal", "estimate"):
            if idea[field] is None:
                continue
            try:
                value, found = compute(idea[field], idea["values"])
                if {k: round(v, 6) for k, v in found.items()} != {k: round(v, 6) for k, v in dims.items()}:
                    raise ValueError(f"it gives {_spell(found)} and the metric is {_spell(dims)}")
                row[field] = float(f"{value / factor - shift:.6g}")
            except ValueError as error:
                row["notes"].append(f"{field}: {error}")
        broken = bool(row["notes"])
        ideal, estimate, need = row["ideal"], idea["measured"]["value"] if idea["measured"] else row["estimate"], m["need"]
        row["score"], row["measured"] = estimate, bool(idea["measured"])
        if ideal is not None and estimate is not None and sign * estimate > sign * ideal + 1e-9 * abs(ideal):
            row["notes"].append("the estimate is better than its own ideal limit: one of the two is wrong")
            broken = True
        if needs:
            row["notes"].append("uses " + ", ".join(sorted(needs)) + ", which the outcome avoids")
        if broken:
            state = "wrong"
        elif needs:
            state = "forbidden"
        elif ideal is not None and need is not None and sign * ideal < sign * need:
            state = "impossible"
            row["notes"].append(f"even its ideal limit, {ideal:g}, misses the number asked, {need:g} {m['unit']}")
        elif estimate is None:
            state = "no numbers"
        elif need is None:
            state = "open"
        else:
            state = "works" if sign * estimate >= sign * need else "short"
        row["state"] = state
        if idea["blocked_by"] and state in ("works", "open", "short"):
            row["unblock"] = {q: [e["id"] for e in EFFECTS.values() if e["to"] == q and e["id"] not in idea["effects"] and not set(e["needs"]) & set(o["avoid"])]
                              for q in idea["blocked_by"]}
        rows.append(row)
    alive = sorted((r for r in rows if r["state"] in ("works", "open", "short")), key=lambda r: (-sign * r["score"], r["name"]))
    best: dict[str, str] = {}
    for r in alive:
        best.setdefault(r["carrier"], r["name"])
    seen: dict[tuple, str] = {}
    repeated = []
    for idea in spec["ideas"]:
        key = (idea["carrier"], tuple(sorted(idea["effects"])) or idea["name"])
        if key in seen:
            repeated.append([seen[key], idea["name"]])
        seen.setdefault(key, idea["name"])
    # The ordinary solution stays the rival even when it misses the number asked.
    ordinary = next((r for r in sorted((r for r in rows if r["ordinary"] and r["score"] is not None and r["state"] not in ("wrong", "forbidden")),
                                       key=lambda r: -sign * r["score"])), None)
    # An idea nobody has tested can win here only on paper, so the comparison says which numbers were measured.
    verdict, first = None, next((r for r in alive if not r["ordinary"]), None)
    if ordinary and first:
        gap = sign * (first["score"] - ordinary["score"])
        verdict = {"best_other": first["name"], "ordinary": ordinary["name"], "ahead": gap > 0, "tested": first["measured"] and ordinary["measured"],
                   "gain": gap / abs(ordinary["score"]) if ordinary["score"] else None}
    tried = {i["carrier"] for i in spec["ideas"]}
    return {"ideas": rows, "ranking": [r["name"] for r in alive], "best_of_each_kind": best, "same_principle": repeated,
            "kinds_not_looked_at": [c for c in CARRIERS if c not in tried and c not in spec["ruled_out"]],
            "has_ordinary_rival": ordinary is not None, "against_ordinary": verdict}


def explain(spec: dict[str, Any], r: dict[str, Any]) -> str:
    m, lines = spec["outcome"]["metric"], []
    lines.append(f"{m['name']} [{m['unit']}{', ' + m['figure'] if m['figure'] else ''}], " + ("more" if m["better"] == "max" else "less") + " is better" + ("" if m["need"] is None else f", need {m['need']:g}"))
    order = {n: i for i, n in enumerate(r["ranking"])}
    for row in sorted(r["ideas"], key=lambda x: (order.get(x["name"], 10**6), STATES.index(x["state"]))):
        numbers = ", ".join(f"{k} {row[f]:g}" for k, f in (("measured" if row["measured"] else "estimate", "score"), ("ideal limit", "ideal")) if row[f] is not None)
        lines.append(f"  {row['state'].upper()} {row['name']} [{row['carrier']}, {row['lens']}{', ordinary' if row['ordinary'] else ''}] {numbers}"
                     + "".join(f"\n      {n}" for n in row["notes"])
                     + "".join(f"\n      {q} could also come from: {', '.join(e) or 'nothing in the catalog'}" for q, e in row.get("unblock", {}).items()))
    for a, b in r["same_principle"]:
        lines.append(f"  The same principle twice: {a} and {b}")
    if r["kinds_not_looked_at"]:
        lines.append("NOT LOOKED AT: " + ", ".join(r["kinds_not_looked_at"]) + ". Deal more cards, or write a reason in ruled_out")
    if not r["has_ordinary_rival"]:
        lines.append("NO ORDINARY RIVAL with numbers. Add the best conventional solution with ordinary: true")
    v = r["against_ordinary"]
    if v:
        gain = "" if v["gain"] is None else f" by {abs(v['gain']):.1%}"
        lines.append(f"{v['best_other']} is {'ahead of' if v['ahead'] else 'not better than'} {v['ordinary']}{gain}, "
                     + ("both measured" if v["tested"] else "ON PAPER ONLY: test both in a simple model before you say so"))
    if r["best_of_each_kind"]:
        lines.append("TEST NEXT, one of each kind: " + ", ".join(r["best_of_each_kind"].values()))
    return "\n".join(lines)


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def run(raw: Any) -> dict[str, Any]:
    spec = normalize(raw)
    artifact = {"schema": SCHEMA, "spec": spec, "effects_sha256": _digest(_CATALOG), "result": judge(spec),
                "limits": "The formulas and values are the agent's. This checks their units and what follows from them, not that they describe the real thing."}
    artifact["sha256"] = _digest(artifact)
    return artifact


def verify(artifact: Any) -> list[str]:
    if not isinstance(artifact, dict) or artifact.get("schema") != SCHEMA:
        return ["not an artifact of this tool"]
    if artifact.get("effects_sha256") != _digest(_CATALOG):
        return ["it was made with another catalog of effects"]
    try:
        return [] if run(artifact.get("spec")) == artifact else ["the result does not follow from the ideas"]
    except ValueError as error:
        return [str(error)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("look", "cards", "run", "verify"):
        one = sub.add_parser(name)
        one.add_argument("file", type=Path)
        if name == "run":
            one.add_argument("--out", type=Path)
        if name == "cards":
            one.add_argument("--seed", type=int, default=0)
            one.add_argument("--count", type=int, default=12)
            one.add_argument("--for", dest="target", nargs="+", metavar="QUANTITY", help="what the best design lacks, instead of the result")
    sub.add_parser("words", help="the quantities, needs and kinds of physics that the file accepts")
    args = parser.parse_args(argv)
    try:
        if args.command == "words":
            print("quantities: " + ", ".join(QUANTITIES) + "\nneeds: " + ", ".join(NEEDS) + "\ncarriers: " + ", ".join(CARRIERS)
                  + "\nlenses: " + ", ".join(LENSES) + "\nconstants: " + ", ".join(f"{k} [{v[1]}]" for k, v in CONSTANTS.items()))
            return 0
        raw = json.loads(args.file.read_text(encoding="utf-8"))
        if args.command == "look":
            print(look(normalize(raw)))
        elif args.command == "cards":
            if not 1 <= args.count <= 60:
                raise ValueError("count goes from 1 to 60")
            print(show(cards(normalize(raw), args.count, args.seed, _known(args.target, QUANTITIES, "--for") if args.target else None)))
        elif args.command == "run":
            artifact = run(raw)
            if args.out:
                with args.out.open("x", encoding="utf-8") as handle:
                    json.dump(artifact, handle, indent=1, allow_nan=False)
                    handle.write("\n")
            print(explain(artifact["spec"], artifact["result"]))
        else:
            issues = verify(raw)
            print("VERIFIED" if not issues else "NOT VERIFIED: " + "; ".join(issues))
            return int(bool(issues))
        return 0
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
