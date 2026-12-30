"""Is an invented compound more stable than every mixture of known phases? Exact answer for the energies given.

    python tools/ufd_matter.py swaps  templates/matter-swaps.example.json
    python tools/ufd_matter.py run    templates/matter.example.json --out found.json
    python tools/ufd_matter.py verify found.json

`swaps` writes hypotheses: it exchanges ions of known compounds for others of the same charge and drops known formulas.
`run` finds, for each method of calculation, the mixture of rival phases with the lowest energy. The answer carries prices of the
elements that prove that no other mixture is lower, and `verify` checks them with fractions, without solving anything again.
The energies come from outside. The proof covers the arithmetic, not the energies, nor phases that nobody listed.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import re
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

SCHEMA = "ufd.matter.v1"
_TOKEN = re.compile(r"([A-Z][a-z]?)|(\()|(\))|(\d+)")
_MAX_HYPOTHESES = 5_000_000


def atoms(formula: str) -> dict[str, int]:
    """Atoms of a formula with whole numbers and brackets, such as Ba4Ca(IO6)2."""
    if not isinstance(formula, str) or not formula:
        raise ValueError("a formula must be text")
    stack: list[dict[str, int]] = [{}]
    last: dict[str, int] | None = None
    at = 0
    while at < len(formula):
        m = _TOKEN.match(formula, at)
        if not m:
            raise ValueError(f"cannot read the formula {formula!r}")
        at = m.end()
        if m[1]:
            last = {m[1]: 1}
        elif m[2]:
            stack.append({})
            last = None
            continue
        elif m[3]:
            if len(stack) < 2 or not stack[-1]:
                raise ValueError(f"brackets do not match in {formula!r}")
            last = stack.pop()
        else:
            raise ValueError(f"a number has nothing before it in {formula!r}")
        n = re.compile(r"\d+").match(formula, at)
        times = 1
        if n:
            at = n.end()
            times = int(n[0])
            if not times:
                raise ValueError(f"zero atoms in {formula!r}")
        for e, k in last.items():
            stack[-1][e] = stack[-1].get(e, 0) + k * times
    if len(stack) != 1:
        raise ValueError(f"brackets do not match in {formula!r}")
    return stack[0]


def reduced(formula: str) -> tuple[tuple[str, int], ...]:
    a = atoms(formula)
    g = math.gcd(*a.values())
    return tuple(sorted((e, k // g) for e, k in a.items()))


def swaps(raw: dict[str, Any]) -> dict[str, Any]:
    """Every exchange of ions with the same charge in the templates, without the known formulas."""
    known = {reduced(f) for f in raw.get("known", [])}
    ions = raw["ions"]
    tried, dropped, new = 0, 0, {}
    for t in raw["templates"]:
        a, charges = atoms(t["formula"]), t["charges"]
        if set(a) != set(charges):
            raise ValueError(f"give one charge for each element of {t['formula']}")
        if sum(a[e] * charges[e] for e in a):
            raise ValueError(f"the charges of {t['formula']} do not add up to zero")
        old = sorted(a)
        for pick in itertools.product(*(sorted({e, *ions.get(str(charges[e]), [])}) for e in old)):
            tried += 1
            if tried > _MAX_HYPOTHESES:
                raise ValueError(f"more than {_MAX_HYPOTHESES} hypotheses; give fewer ions or templates")
            if len(set(pick)) < len(pick) or list(pick) == old:
                continue
            f = "".join(e + (str(a[o]) if a[o] > 1 else "") for e, o in sorted(zip(pick, old), key=lambda p: (charges[p[1]] < 0, charges[p[1]], p[0])))
            key = reduced(f)
            if key in known:
                dropped += 1
                continue
            new.setdefault(key, {"formula": f, "like": t["formula"], "changed": sum(x != y for x, y in zip(pick, old))})
    found = sorted(new.values(), key=lambda x: (x["changed"], x["formula"]))
    return {"tried": tried, "already_known": dropped, "new": found}


def _number(x: Any) -> Fraction:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError("an energy must be a finite number, in eV per atom")
    return Fraction(repr(x)) if isinstance(x, float) else Fraction(x)


def lowest(target: dict[str, int], phases: list[tuple[dict[str, int], Fraction]]) -> tuple[Fraction, dict[int, Fraction], dict[str, Fraction]] | None:
    """Lowest energy of a mixture with the atoms of `target`: energy, amounts and prices. Exact simplex with Bland's rule."""
    elements = sorted(target)
    m, n = len(elements), len(phases)
    # columns: phases, then one artificial phase per element. Costs are pairs (artificial, energy), compared in that order.
    rows = [[Fraction(p[0].get(e, 0)) for p in phases] + [Fraction(i == j) for j in range(m)] + [Fraction(target[e])] for i, e in enumerate(elements)]
    cost = [(Fraction(0), p[1]) for p in phases] + [(Fraction(1), Fraction(0))] * m
    basis = [n + i for i in range(m)]
    while True:
        enter = None
        for j in range(n):
            if j in basis:
                continue
            gain = tuple(cost[j][k] - sum(cost[b][k] * rows[i][j] for i, b in enumerate(basis)) for k in (0, 1))
            if gain < (0, 0):
                enter = j
                break
        if enter is None:
            break
        ratios = [(rows[i][-1] / rows[i][enter], basis[i], i) for i in range(m) if rows[i][enter] > 0]
        if not ratios:  # cannot happen: a phase uses up atoms
            raise ArithmeticError("unbounded")
        r = min(ratios)[2]
        pivot = rows[r][enter]
        rows[r] = [v / pivot for v in rows[r]]
        for i in range(m):
            if i != r and rows[i][enter]:
                q = rows[i][enter]
                rows[i] = [v - q * w for v, w in zip(rows[i], rows[r])]
        basis[r] = enter
    if any(b >= n and rows[i][-1] for i, b in enumerate(basis)):
        return None
    # prices of the elements, read from the artificial columns. An artificial left at zero has no energy, and a price for its
    # element may then break a rival, so those prices are lowered until every rival is respected.
    prices = [sum(cost[b][1] * rows[i][n + k] for i, b in enumerate(basis)) for k in range(m)]
    big = [sum(cost[b][0] * rows[i][n + k] for i, b in enumerate(basis)) for k in range(m)]
    need = Fraction(0)
    for p, e in phases:
        slack = e - sum(prices[i] * p.get(x, 0) for i, x in enumerate(elements))
        if slack < 0:
            need = max(need, slack / sum(big[i] * p.get(x, 0) for i, x in enumerate(elements)))
    prices = [p + need * b for p, b in zip(prices, big)]
    amounts = {b: rows[i][-1] for i, b in enumerate(basis) if b < n and rows[i][-1]}
    return sum((amounts[b] * phases[b][1] for b in amounts), Fraction(0)), amounts, dict(zip(elements, prices))


def run(raw: dict[str, Any]) -> dict[str, Any]:
    c = raw["candidate"]
    target = atoms(c["formula"])
    size = sum(target.values())
    margin = _number(raw.get("margin", 0.005))
    if margin < 0:
        raise ValueError("the margin cannot be negative")
    methods = {}
    for name, own in c["energies"].items():
        listed, used, without, forms = [], [], [], {}
        for r in raw["rivals"]:
            a = atoms(r["formula"])
            if not set(a) <= set(target):
                raise ValueError(f"{r['formula']} has elements that the candidate does not have")
            if reduced(r["formula"]) == reduced(c["formula"]) and not r.get("structure"):
                raise ValueError("a rival with the formula of the candidate needs its `structure`")
            if name not in r["energies"]:
                without.append(r["formula"])
                continue
            if reduced(r["formula"]) == reduced(c["formula"]):
                forms[r["structure"]] = float(_number(own) - _number(r["energies"][name]))
                continue
            listed.append((a, _number(r["energies"][name]) * sum(a.values())))
            used.append(r)
        best = lowest(target, listed)
        if best is None:
            methods[name] = {"verdict": "undecided", "reason": "the rivals cannot make the atoms of the candidate", "without_energy": without}
            continue
        energy, amounts, prices = best
        gap = _number(own) - energy / size
        methods[name] = {
            "verdict": "refuted" if gap >= 0 or max(forms.values(), default=0) > 0 else "weak" if gap > -margin else "stable",
            "ev_per_atom_against_best_mixture": float(gap),
            "exact": str(gap),
            "best_mixture": [{"formula": used[i]["formula"], "structure": used[i].get("structure"), "amount": str(x)} for i, x in sorted(amounts.items())],
            "prices": {e: str(p) for e, p in prices.items()},
            "ev_per_atom_against_other_structures": forms,
            "without_energy": without,
        }
    if not methods:
        raise ValueError("the candidate has no energies")
    verdicts = [m["verdict"] for m in methods.values()]
    # one method that refutes is enough, because each one is only an approximation
    overall = next((v for v in ("refuted", "undecided", "weak") if v in verdicts), "stable")
    tests = raw.get("tests", {})
    missing = [t for t in ("other_structures", "vibrations", "heat", "second_method", "novelty") if tests.get(t, {}).get("passed") is None]
    if len(methods) > 1 and "second_method" in missing:
        missing.remove("second_method")
    failed = [t for t, v in tests.items() if v.get("passed") is False]
    if overall == "stable" and failed:
        overall = "refuted"
    if overall == "stable":
        overall = "candidate" if not missing else "stable, tests missing"
    return {"verdict": overall, "methods": methods, "tests_missing": missing, "tests_failed": failed,
            "note": "Stable against the phases listed, with the energies given. Only a laboratory can say that it exists."}


def _digest(x: Any) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def verify(artifact: dict[str, Any]) -> list[str]:
    """Check each answer with its amounts and prices. This shares the reading of formulas with `run`, but not the search."""
    if artifact.get("schema") != SCHEMA:
        return ["not a file of ufd_matter run"]
    raw, result, issues = artifact["case"], artifact["result"], []
    if artifact.get("case_sha256") != _digest(raw):
        return ["the case was changed after the run"]
    target = atoms(raw["candidate"]["formula"])
    size = sum(target.values())
    if set(result["methods"]) != set(raw["candidate"]["energies"]):
        return ["the methods are not those of the case"]
    for name, m in result["methods"].items():
        if "prices" not in m:
            continue
        prices = {e: Fraction(p) for e, p in m["prices"].items()}
        rivals = [r for r in raw["rivals"] if name in r["energies"] and reduced(r["formula"]) != reduced(raw["candidate"]["formula"])]
        whole = lambda r: _number(r["energies"][name]) * sum(atoms(r["formula"]).values())  # noqa: E731
        if any(sum(prices[e] * k for e, k in atoms(r["formula"]).items()) > whole(r) for r in rivals):
            issues.append(f"{name}: a rival costs less than its atoms")
        made, cost = dict.fromkeys(target, Fraction(0)), Fraction(0)
        for part in m["best_mixture"]:
            x = Fraction(part["amount"])
            same = [r for r in rivals if r["formula"] == part["formula"] and r.get("structure") == part["structure"]]
            if x <= 0 or not same:
                issues.append(f"{name}: the mixture uses a phase that is not a rival")
                break
            cost += x * min(whole(r) for r in same)
            for e, k in atoms(part["formula"]).items():
                made[e] += x * k
        if made != target:
            issues.append(f"{name}: the mixture does not have the atoms of the candidate")
        if cost != sum(prices[e] * k for e, k in target.items()):
            issues.append(f"{name}: the prices do not prove that the mixture is the lowest")
        if Fraction(m["exact"]) != _number(raw["candidate"]["energies"][name]) - cost / size:
            issues.append(f"{name}: the difference is wrong")
    if not issues and run(raw) != result:
        issues.append("the verdict does not follow from the case")
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("swaps", "run", "verify"):
        p = commands.add_parser(name)
        p.add_argument("file", type=Path)
        if name != "verify":
            p.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        raw = json.loads(args.file.read_text(encoding="utf-8"))
        if args.command == "verify":
            issues = verify(raw)
            print("VERIFIED: the prices prove each mixture for the energies given" if not issues else "FAILED: " + "; ".join(issues))
            return 1 if issues else 0
        if args.out and args.out.exists():
            raise ValueError(f"output already exists: {args.out}")
        result = swaps(raw) if args.command == "swaps" else run(raw)
        if args.out:
            whole = result if args.command == "swaps" else {"schema": SCHEMA, "case": raw, "case_sha256": _digest(raw), "result": result}
            with args.out.open("x", encoding="utf-8") as stream:
                json.dump(whole, stream, indent=1, allow_nan=False)
        print(json.dumps(result, indent=1))
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ArithmeticError) as error:
        print(f"ERROR: {type(error).__name__}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
