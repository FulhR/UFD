"""Can UFD begin by itself, from a simulator and a description? See BEGIN_PROTOCOL.md.

  python -m benchmarks.begin run [--cases FOLDER] --out FILE     every case, complete and incomplete (the third round if no folder is given)
  python -m benchmarks.begin report FILE
"""
from __future__ import annotations

import argparse
import json
import math
import re
import runpy
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "universal-form-discovery"))
from tools import ufd_begin as begin, ufd_rivals as rivals  # noqa: E402

EFFORT = 60_000


def same_name(a: str, b: str) -> bool:
    def plain(n):
        return re.sub(r"[^a-z0-9]", "", begin.reader_singular(n).lower())
    return plain(a) == plain(b)


def equal(a, b) -> bool:
    return a is None and b is None or a is not None and b is not None and abs(a - b) <= 1e-6 * max(abs(a), abs(b), 1e-12)


def claims(result: dict) -> list[dict]:
    """The facts of the plan that can be compared with the truth, in the form of truth.json."""
    out = []
    for f in result["facts"]:
        if f["label"] == "proposed" and not (f["topic"] == "rules" and f.get("quote")):  # a limit that an agent read in words counts, for good and for bad
            continue
        kind = {"kind": f["kind"]} if f.get("kind") else {}
        if f["topic"] == "goal" and "way" in f:
            out.append({"of": "goal", "name": f["name"], "way": f["way"]})
        elif "ordered" in f:
            out.append({"of": "ordered", "value": f["ordered"]})
        elif f["label"] == "measured":
            continue
        elif f.get("name") == "count":
            out.append({"of": "count", "name": "count", "low": f["low"], "high": f["high"]} | kind)
        elif f["topic"] == "settings" and not f["quote"].startswith(f["name"] + "="):
            out.append({"of": "condition", "name": f["name"], "low": f["value"], "high": f["value"]})
        elif f["topic"] == "ranges":
            out.append({"of": "property", "name": f["name"], "low": f["low"], "high": f["high"]} | kind)
        elif f["topic"] == "rules" and "total" in f:
            out.append({"of": "total", "name": f["name"], "low": f["total"], "high": f["total"]} | kind)
        elif f["topic"] == "rules" and f.get("sum"):
            out.append({"of": "total", "name": f["name"], "low": f["low"], "high": f["high"]} | kind)
        elif f["topic"] == "rules" and "low" in f:
            out.append({"of": "result", "name": f["name"], "low": f["low"], "high": f["high"]})
        elif f["topic"] == "rules" and f["text"].startswith("The same"):
            out.append({"of": "same", "name": f["name"]})
    return out


def wanted(truth: dict) -> list[dict]:
    rows = [{"of": "goal", "name": truth["goal"]["result"], "way": truth["goal"]["way"]}] + [dict(r) for r in truth["limits"]] + [{"of": "same", "name": n} for n in truth.get("same", [])]
    return rows + ([{"of": "ordered", "value": truth["ordered"]}] if truth.get("ordered") is not None else [])


def match(a: dict, b: dict) -> bool:
    if a["of"] != b["of"]:
        return False
    if a["of"] == "ordered":
        return a["value"] == b["value"]
    if not same_name(a["name"], b["name"]) or a.get("kind") and b.get("kind") and not same_name(a["kind"], b["kind"]):
        return False
    return a["way"] == b["way"] if a["of"] == "goal" else a["of"] == "same" or equal(a["low"], b["low"]) and equal(a["high"], b["high"])


def partial(claim: dict, rows: list[dict]) -> bool:
    """One end of a range that the truth gives whole. It is not false, and the range counts as recovered only if both ends are there."""
    return any(claim["of"] == t["of"] and "low" in claim and "low" in t and same_name(claim["name"], t["name"]) and not (claim.get("kind") and t.get("kind") and not same_name(claim["kind"], t["kind"])) and all(claim[e] is None or equal(claim[e], t[e]) for e in ("low", "high")) for t in rows)


def joined(rows: list[dict]) -> list[dict]:
    """Two halves of one range, read in different sentences, are one range."""
    out: list[dict] = []
    for r in rows:
        half = next((o for o in out if "low" in r and "low" in o and o["of"] == r["of"] and o["name"] == r["name"] and o.get("kind") == r.get("kind") and ((o["low"] is None) != (r["low"] is None)) and ((o["high"] is None) != (r["high"] is None))), None)
        if half:
            half["low"], half["high"] = half["low"] if half["low"] is not None else r["low"], half["high"] if half["high"] is not None else r["high"]
        else:
            out.append(dict(r))
    return out


def measure(folder: Path, result: dict, scratch: Path) -> dict:
    """The best simple rival of the plan, scored by the problem written by hand, against the one found from that problem."""
    hand = runpy.run_path(str(folder / "problem.py"))["problem"]
    best = rivals.hunt(dict(hand), EFFORT, 0)["strongest"]["score"]
    begin.write(result, scratch)
    field = begin.load(scratch / "plan.json")
    own = field["questions"][0]["problem"] | {"terms": None, "meshes": [(result["plan"]["mesh"] or {"levels": [1]})["levels"][0]], "numbers": rivals.Space(dict(hand)).numbers}
    found = rivals.hunt(own, EFFORT, 0)["strongest"]
    sim, plan = begin.Simulator(folder / "simulator.py", result["simulator"]["function"]), result["plan"]
    design = [(k, list(v)) for k, v in found["design"]]
    for name, total in plan["shares"].items():
        at = {k: list(row).index(name) for k, row in plan["parts"].items() if name in row}
        whole = sum(v[at[k]] for k, v in design if k in at)
        for k, v in design:
            if k in at:
                v[at[k]] *= total / whole
    del sim
    kinds, moved = list(hand["parts"]), []
    for k, v in design:
        kind = kinds[0] if len(kinds) == 1 else next((h for h in kinds if same_name(h, k)), None)
        names = list(plan["parts"][k])
        moved.append((kind, [v[next(i for i, n in enumerate(names) if same_name(n, h))] for h in hand["parts"][kind]]))
    try:
        value = float(hand["score"](moved, (hand.get("meshes") or [1])[-1]))
    except (ValueError, ArithmeticError):
        value = -math.inf
    return {"hand": best, "own": value if math.isfinite(value) else None, "design": moved, "good": value >= best - 0.01 * abs(best)}


def one(job):
    folder, scratch = Path(job[0]), Path(job[1])
    truth = json.loads((folder / "truth.json").read_text(encoding="utf-8"))
    row, started = {"case": folder.name}, time.perf_counter()
    for text in ("description", "incomplete"):
        try:
            read = folder / f"claims_{text}.json"
            raw = json.loads(read.read_text(encoding="utf-8")) if read.exists() else None
            result = begin.begin(folder / "simulator.py", (folder / f"{text}.txt").read_text(encoding="utf-8"), claims=raw)
        except Exception as error:  # noqa: BLE001  a crash is a failure of the tool, and is counted
            row[text] = {"crash": f"{type(error).__name__}: {error}"}
            continue
        said, goal = joined(claims(result)), wanted(truth)
        if text == "incomplete":
            gone = truth["removed"]
            named = any(m["topic"] == "goal" if gone["topic"] == "goal" else any(same_name(gone["name"], n.split(" (")[0]) for n in m["names"]) for m in result["missing"])
            row[text] = {"ready": result["ready"], "named": named, "good": named and not result["ready"], "removed": gone, "missing": [m["text"] for m in result["missing"]]}
            goal = [g for g in goal if not (gone["topic"] == g["of"] or same_name(gone["name"], g.get("name", "")))]
            row[text]["false"] = [c for c in said if not any(match(c, g) for g in wanted(truth)) and not partial(c, wanted(truth))]
            row[text]["claims"] = len(said)
            continue
        row[text] = {"ready": result["ready"], "wanted": len(goal), "lost": [g for g in goal if not any(match(c, g) for c in said)], "claims": len(said),
                     "false": [c for c in said if not any(match(c, g) for g in goal) and not partial(c, goal)], "missing": [m["text"] for m in result["missing"]],
                     "proposed": [f["text"] for f in result["facts"] if f["label"] == "proposed"], "not_used": result["not_used"]}
        if result["ready"]:
            try:
                row[text]["search"] = measure(folder, result, scratch / folder.name)
            except Exception as error:  # noqa: BLE001
                row[text]["search"] = {"good": False, "crash": f"{type(error).__name__}: {error}"}
    row["agent"] = unchecked(folder)
    row["seconds"] = time.perf_counter() - started
    return row


def unchecked(folder: Path) -> dict:
    """The claims of the agent as they came, before this tool checks them: how many are false."""
    truth, out = wanted(json.loads((folder / "truth.json").read_text(encoding="utf-8"))), {}
    for text in ("description", "incomplete"):
        path = folder / f"claims_{text}.json"
        if path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            rows = [c for c in (raw["claims"] if isinstance(raw, dict) else raw) if c["of"] not in ("none", "unclear")]

            def fits(c):
                for t in truth:
                    if t["of"] != c["of"] or not same_name(str(t.get("name")), str(c.get("name"))):
                        continue
                    if c["of"] in ("goal", "same"):
                        return c["of"] == "same" or c.get("way") == t["way"]
                    c = begin.reader._written(c)
                    ends = c.get("ends", {})
                    if len({begin.reader.unit(u) and begin.reader.unit(u)[0] for u in ends.values()}) > 1:
                        c = c | {e: c[e] * begin.reader.unit(ends[e])[0] for e in ends}
                    size = begin.reader.unit(c.get("unit")) or (1.0, {})  # the unit of the simulator is not known here, so any common factor is accepted
                    pairs = [(c.get(e), t[e]) for e in ("low", "high") if c.get(e) is not None]
                    if all(b is not None for _, b in pairs) and ("celsius" in size[1] or not pairs or all(a == b == 0 or a and abs(b / a / ((pairs[0][1] / pairs[0][0]) if pairs[0][0] else 1) - 1) < 1e-6 for a, b in pairs)):
                        return True
                return False
            out[text] = {"claims": len(rows), "false": [c for c in rows if not fits(c)]}
    return out


def summary(rows: list[dict]) -> dict:
    full, less = [r["description"] for r in rows], [r["incomplete"] for r in rows]
    total, lost = sum(f.get("wanted", 0) for f in full), sum(len(f.get("lost", [])) for f in full)
    said, false = sum(f.get("claims", 0) for f in full + less), sum(len(f.get("false", [])) for f in full + less)
    return {"cases": len(rows), "recovered": [total - lost, total], "false": [false, said], "named": [sum(bool(r.get("good")) for r in less), len(rows)],
            "started": sum(bool(f.get("ready")) for f in full), "as_good": [sum(bool(f.get("search", {}).get("good")) for f in full), len(rows)], "crashes": sum("crash" in f for f in full + less)}


def show(rows: list[dict]) -> None:
    s = summary(rows)
    for r in rows:
        f, i = r["description"], r["incomplete"]
        print(f"\n{r['case']}: " + (f["crash"] if "crash" in f else f"{f['wanted'] - len(f['lost'])}/{f['wanted']} facts, {'ready' if f['ready'] else 'not ready'}"
              + (f", search {f['search'].get('own')} against {f['search'].get('hand')} {f['search'].get('crash', '')}" if "search" in f else "")))
        for word in ("lost", "false", "missing"):
            for x in f.get(word, []):
                print(f"   {word}: {x}")
        print("   incomplete: " + (i["crash"] if "crash" in i else f"{'names it' if i['good'] else 'FAILS'} {i['removed']}" + ("" if i["good"] else f" {i['missing']}")))
        for x in i.get("false", []):
            print(f"   false in incomplete: {x}")
    print()
    for name, (a, b), least in (("facts recovered", s["recovered"], 0.9), ("missing fact named", s["named"], 0.9), ("as good as the problem by hand", s["as_good"], 0.8)):
        print(f"{name}: {a} of {b} ({a / max(1, b):.1%}), target {least:.0%}: {'met' if a >= least * b else 'missed'}")
    a, b = s["false"]
    print(f"false facts: {a} of {b} ({a / max(1, b):.1%}), target at most 2%: {'met' if a <= 0.02 * b else 'missed'}\ncrashes: {s['crashes']}")
    raw = [v for r in rows for v in r.get("agent", {}).values()]
    if raw:
        print(f"claims of the agent before the checks: {sum(len(v['false']) for v in raw)} false of {sum(v['claims'] for v in raw)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["run", "report"])
    parser.add_argument("file", nargs="?")
    parser.add_argument("--cases", default=str(ROOT / "benchmarks" / "begin_cases" / "third"))
    parser.add_argument("--out")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.action == "report":
        return show(json.loads(Path(args.file).read_text(encoding="utf-8")))
    import tempfile
    folders = sorted(p.parent for p in Path(args.cases).glob("*/truth.json"))
    with tempfile.TemporaryDirectory() as scratch, Pool(args.workers) as pool:
        rows = pool.map(one, [(str(f), scratch) for f in folders], 1)
    if args.out:
        Path(args.out).write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
    show(rows)


if __name__ == "__main__":
    main()
