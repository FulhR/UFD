#!/usr/bin/env python3
"""Simulate a physical case with a checked model. Every value comes with its error, and it says when the model does not apply.

  ufd_simulate.py list [MODEL]               models, what they receive, what they assume and an example
  ufd_simulate.py run SPEC --out ARTIFACT    simulate a case
  ufd_simulate.py verify ARTIFACT            calculate it again and compare
  ufd_simulate.py check [MODEL]              compare the models with published results and with measurements

SPEC is {"model": NAME, "input": {...}} with two optional parts:
  "uncertain": {"constants.k": "5%"}         how well each input is known, to see how much it moves the results
  "measured": {"x": {"value": 2, "error": 0.1}}  what was measured, to know whether the model agrees with it
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

try:
    from . import ufd_sim_core as core
except ImportError:
    import ufd_sim_core as core

SCHEMA = "ufd.simulate.v1"
MODELS = {name: "ufd_sim_" + name for name in ("motion", "magnets", "optics", "frames", "fields", "flow", "quantum")}
LIMITS = ("The error bar covers the arithmetic: how far the answer is from the exact solution of the equations of the model. It does not cover what the model leaves out, "
          "which is listed in 'assumes'. A simulated value is not a measurement")
SYMBOLS = {"N": {"kg": 1, "m": 1, "s": -2}, "Pa": {"kg": 1, "m": -1, "s": -2}, "J": {"kg": 1, "m": 2, "s": -2}, "T": {"kg": 1, "s": -2, "A": -1}, "H": {"kg": 1, "m": 2, "s": -2, "A": -2},
           "Hz": {"s": -1}, "N/m": {"kg": 1, "s": -2}, "W": {"kg": 1, "m": 2, "s": -3}, "V": {"kg": 1, "m": 2, "s": -3, "A": -1}}


def model(name: Any):
    if name not in MODELS:
        raise core.Refused("model must be one of " + ", ".join(MODELS))
    package = __package__ + "." if __package__ else ""
    return importlib.import_module(package + MODELS[name])


def unit_text(dims: dict | None) -> str | None:
    if dims is None:
        return None
    for symbol, same in SYMBOLS.items():
        if dims == same:
            return symbol
    up = [k + (f"^{v:g}" if v != 1 else "") for k, v in dims.items() if v > 0 and k != "angle"]
    down = [k + (f"^{-v:g}" if v != -1 else "") for k, v in dims.items() if v < 0]
    text = "*".join(up) or ("1" if down else "rad" if "angle" in dims else "")
    return text + ("/" + ("(" + "*".join(down) + ")" if len(down) > 1 else down[0]) if down else "")


def _named_unit(name: str, dims: dict | None) -> str | None:
    """A torque is not an energy and a rate of growth is not a frequency, although their dimensions are the same."""
    text = unit_text(dims)
    if text == "J" and re.search(r"_[mt][xyz]$", name):
        return "N*m"
    return "1/s" if text == "Hz" and not name.startswith("frequency") else text


def _simulate(name: str, given: Any) -> dict[str, Any]:
    try:
        found = model(name).simulate(given)
    except ImportError as error:
        raise core.Refused(f"the model {name} needs NumPy and SciPy: {error}") from error
    except (KeyError, TypeError, AttributeError, IndexError) as error:
        raise core.Refused(f"the input is not written as the model expects ({type(error).__name__}: {error}). See ufd_simulate.py list {name}") from error
    except (OverflowError, ZeroDivisionError) as error:
        raise core.Refused(f"the numbers of the input go beyond what can be calculated: {error}") from error
    for key, row in found["values"].items():
        row["unit"] = _named_unit(key, row["unit"])
        if not math.isfinite(row["value"]):
            raise core.Refused("the result is not a finite number")
        if not math.isfinite(row["error"]):
            row["error"] = None
    return found


def _place(given: Any, path: str) -> tuple[Any, Any]:
    """The object and the key that a path such as parts.coil.current or layers.0.thickness points to."""
    keys, here = path.split("."), given
    for i, k in enumerate(keys):
        # A name may contain dots, as the sides of an outline do.
        rest = ".".join(keys[i:])
        if isinstance(here, dict) and rest in here:
            return here, rest
        try:
            k = int(k) if isinstance(here, list) else k
            if i == len(keys) - 1:
                here[k]
                return here, k
            here = here[k]
        except (KeyError, ValueError, IndexError, TypeError):
            raise core.Refused(f"uncertain: there is no '{path}' in the input") from None
    raise core.Refused("uncertain: empty path")


def _moved(value: Any, by: Any, sign: int, path: str) -> Any:
    amount, _, unit = value.partition(" ") if isinstance(value, str) else (value, "", "")
    try:
        amount = float(amount)
        if isinstance(by, str) and by.strip().endswith("%"):
            step = abs(amount) * float(by.strip()[:-1]) / 100
        elif isinstance(by, str):
            theirs, ours = core.quantity(by, path), core.quantity("1 " + unit, path) if unit else (1.0, None)
            step = theirs[0] / ours[0]
        else:
            step = float(by)
    except ValueError:
        raise core.Refused(f"uncertain: '{path}' must be a number, with an uncertainty such as 0.1, \"2 mm\" or \"5%\"") from None
    if not step > 0 or not math.isfinite(step):
        raise core.Refused(f"uncertain: the uncertainty of '{path}' must be positive")
    moved = amount + sign * step
    return f"{moved!r} {unit}" if unit else moved


def run(raw: Any) -> dict[str, Any]:
    """The case, its results and what limits them."""
    core.keys(raw, "the specification", ("model", "input"), ("uncertain", "measured", "question"))
    spec = json.loads(json.dumps(raw, allow_nan=False))
    result = _simulate(spec["model"], copy.deepcopy(spec["input"]))
    values = result["values"]
    uncertain = spec.get("uncertain") or {}
    if not isinstance(uncertain, dict) or len(uncertain) > 40:
        raise core.Refused("uncertain must be an object of at most 40 inputs")
    shares: dict[str, dict[str, float]] = {n: {} for n in values}
    for path, by in uncertain.items():
        ends = []
        for sign in (1, -1):
            given = copy.deepcopy(spec["input"])
            where, key = _place(given, path)
            where[key] = _moved(where[key], by, sign, path)
            ends.append(_simulate(spec["model"], given))
        for n in values:
            if all(n in e["values"] for e in ends):
                # The larger side counts, so an optimum does not hide the effect.
                shares[n][path] = max(abs(e["values"][n]["value"] - values[n]["value"]) for e in ends)
        if not all(e["inside"] for e in ends) and result["inside"]:
            result["warnings"].append(f"within the uncertainty of {path} the model stops being valid")
    if uncertain:
        for n, row in values.items():
            row["from_inputs"] = math.sqrt(sum(v * v for v in shares[n].values()))
            row["most_from"] = max(shares[n], key=shares[n].get) if row["from_inputs"] > 0 else None
    measured = spec.get("measured") or {}
    if measured:
        result["against_measurements"] = {}
        for n, m in measured.items():
            core.keys(m, f"measured {n}", ("value", "error"))
            if n not in values:
                raise core.Refused(f"measured: the model does not give '{n}'")
            row, error = values[n], core.number(m["error"], f"measured {n}: error", 0, open_low=True)
            gap = row["value"] - core.number(m["value"], f"measured {n}: value")
            doubt = math.sqrt(error ** 2 + row.get("from_inputs", 0.0) ** 2 + (row["error"] or 0.0) ** 2)
            result["against_measurements"][n] = {"difference": gap, "doubt": doubt, "agrees": bool(row["error"] is not None and abs(gap) <= 2 * doubt)}
    artifact = {"schema": SCHEMA, "spec": spec, "result": result, "assumes": model(spec["model"]).ABOUT["assumes"], "limits": LIMITS}
    artifact["sha256"] = _digest(artifact)
    return artifact


def value(name: str, given: Any, wanted: str) -> float:
    """One result, for a search. It raises Refused if the model does not apply, so that no search feeds on its faults."""
    found = _simulate(name, given)
    if not found["inside"]:
        raise core.Refused("; ".join(found["warnings"]) or "outside the range of the model")
    return found["values"][wanted]["value"]


def _digest(artifact: Any) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in artifact.items() if k != "sha256"}, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def verify(artifact: Any) -> list[str]:
    """What does not match when everything is calculated again. Other computers round differently, so error bars decide."""
    if not isinstance(artifact, dict) or artifact.get("schema") != SCHEMA:
        return ["it is not a simulation"]
    issues = [] if artifact.get("sha256") == _digest(artifact) else ["the content does not match its seal"]
    again = run(artifact.get("spec"))
    old, new = artifact.get("result"), again["result"]
    if not isinstance(old, dict) or set(old) != set(new) or not isinstance(old.get("values"), dict) or set(old["values"]) != set(new["values"]):
        return issues + ["it does not have the results of this specification"]
    for n, b in new["values"].items():
        a = old["values"][n]
        if not isinstance(a, dict) or set(a) != set(b) or a["unit"] != b["unit"]:
            issues.append(f"{n} is not written as this model gives it")
            continue
        try:
            reach = (b["error"] or 0.0) + 1e-9 * abs(b["value"])
            if (a["error"] is None) != (b["error"] is None) or not abs(a["value"] - b["value"]) <= reach:
                issues.append(f"{n} is {a['value']:.10g} and it should be {b['value']:.10g}")
            elif b["error"] is not None and not b["error"] / 3 <= a["error"] <= 3 * b["error"] and max(a["error"], b["error"]) > 1e-6 * abs(b["value"]):
                issues.append(f"the error of {n} is {a['error']:.3g} and it should be about {b['error']:.3g}")
            elif "from_inputs" in b and not abs(a["from_inputs"] - b["from_inputs"]) <= 2 * reach + 1e-6 * abs(b["from_inputs"]):
                issues.append(f"the effect of the inputs on {n} is not the one obtained")
        except TypeError:
            issues.append(f"{n} is not a number")
    if old["inside"] != new["inside"]:
        issues.append("whether the model applies does not match")
    if [w.split(":")[0] for w in old["warnings"]] != [w.split(":")[0] for w in new["warnings"]]:
        issues.append("the warnings do not match")
    for n, b in new.get("against_measurements", {}).items():
        a = old["against_measurements"].get(n, {})
        if a.get("agrees") != b["agrees"]:
            issues.append(f"whether {n} agrees with the measurement does not match")
    if artifact.get("assumes") != again["assumes"] or artifact.get("limits") != LIMITS:
        issues.append("the assumptions were changed")
    return issues


def published(name: str) -> list[dict[str, Any]]:
    """Each comparison of a model with a published result: value, reference and whether it is within the error."""
    rows = []
    for case in model(name).CHECKS:
        found = model(name).simulate(case["input"])["values"]
        plain = {k: v["value"] for k, v in found.items()}
        got = case["derive"](plain) if "derive" in case else plain
        for key, (reference, digit) in case["expect"].items():
            bar = found[key]["error"] if key in found and "derive" not in case else 0.0
            if "derive" in case:  # The error of a combination: how much it moves with each value.
                for k, v in found.items():
                    moved = case["derive"]({**plain, k: v["value"] + v["error"]})
                    bar += abs(moved[key] - got[key])
            rows.append({"model": name, "case": case["name"], "value": key, "got": got[key], "reference": reference, "error": bar, "last_digit": digit, "source": case["source"],
                         "measured": bool(case.get("measured")), "right": abs(got[key] - reference) <= bar + digit * (1 + 1e-9)})
    return rows


def _example(name: str) -> Any:
    folder = Path(__file__).resolve().parent.parent / "templates"
    path = folder / f"simulate-{name}.example.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for word in ("list", "check"):
        sub.add_parser(word).add_argument("model", nargs="?", choices=MODELS)
    go = sub.add_parser("run")
    go.add_argument("spec")
    go.add_argument("--out", required=True)
    sub.add_parser("verify").add_argument("artifact")
    args = parser.parse_args(argv)
    try:
        if args.command == "list":
            if args.model:
                print(json.dumps({**model(args.model).ABOUT, "example": _example(args.model)}, indent=2))
            else:
                print(json.dumps({n: {k: model(n).ABOUT[k] for k in ("title", "assumes", "needs")} for n in MODELS}, indent=2))
            return 0
        if args.command == "check":
            rows = [r for n in ([args.model] if args.model else MODELS) for r in published(n)]
            for r in rows:
                word = "measured" if r["measured"] else "right" if r["right"] else "WRONG"
                print(f"{word:9}{r['model']:9}{r['case']}, {r['value']}: {r['got']:.9g} against {r['reference']:.9g} ({(r['got'] - r['reference']) / (abs(r['reference']) or 1):+.1e})")
            wrong = sum(not r["right"] for r in rows if not r["measured"])
            print(f"{sum(not r['measured'] for r in rows) - wrong} of {sum(not r['measured'] for r in rows)} published results are right, and {sum(r['measured'] for r in rows)} measurements are compared")
            return int(wrong > 0)
        if args.command == "verify":
            issues = verify(json.loads(Path(args.artifact).read_text(encoding="utf-8")))
            print("VERIFIED: everything was calculated again" if not issues else "NOT VERIFIED: " + "; ".join(issues[:10]))
            return int(bool(issues))
        artifact = run(json.loads(Path(args.spec).read_text(encoding="utf-8")))
        with open(args.out, "x", encoding="utf-8") as handle:
            json.dump(artifact, handle, indent=1, allow_nan=False)
            handle.write("\n")
        result = artifact["result"]
        for n, r in list(result["values"].items())[:40]:
            print(f"{n} = {r['value']:.9g} {r['unit'] or ''}".rstrip() + (f"  +- {r['error']:.1e}" if r["error"] is not None else "  error unknown")
                  + (f"  (inputs: +- {r['from_inputs']:.1e})" if "from_inputs" in r else ""))
        for n, r in result.get("against_measurements", {}).items():
            print(f"{n} {'agrees' if r['agrees'] else 'DOES NOT AGREE'} with the measurement: difference {r['difference']:.3g}, doubt {r['doubt']:.3g}")
        if not result["inside"]:
            print("OUTSIDE THE MODEL: do not trust these values")
        for w in result["warnings"]:
            print("warning: " + w)
        return 0
    except (OSError, ValueError, ArithmeticError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
