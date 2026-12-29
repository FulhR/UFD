"""python -m benchmarks.deviation.run METHOD SEED OUT [--development] [--part K/N]    then    python -m benchmarks.deviation.run report FILES"""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "universal-form-discovery" / "tools"))
import ufd_deviation as tool  # noqa: E402

from . import cases, rivals  # noqa: E402


def ours(raw):
    started = time.perf_counter()
    case = tool.Case(raw)
    found = tool.search(raw)
    law = None
    if found["verdict"] == "candidate":
        r = case.whiten(case.y - (f := case.predict(case.best[0])))
        slopes = case.slopes(case.best[0])
        parts = [slopes] + ([tool._groups(case, f)] if case.groups else []) + ([tool._drift(case)] if case.order is not None else [])
        nuisance = np.hstack(parts)
        library = tool.Library(case, tool.grammar(case), f, slopes)
        best = tool._forms(case, library, r, f, nuisance if len(parts) > 1 else None)[0]

        def law(x):
            g = case.predict(best["p"], x)
            return g + tool._columns(best["parts"], x, g) @ best["size"]
    return found["verdict"], law, time.perf_counter() - started, found


def closeness(raw, truth, law):
    """Error of the reported law divided by the error of the old theory, without noise: inside the range, and a quarter beyond it."""
    case = tool.Case(raw)
    rng = np.random.default_rng(99)
    out = []
    for beyond in (0.0, 0.25):
        x = {}
        for k, r in truth["ranges"].items():
            low, high = r[0], r[1]
            wide = (high - low) * beyond if len(r) == 2 else 0
            top = high + wide if len(r) == 2 else high * (high / low) ** beyond
            x[k] = rng.uniform(high, top, 400) if beyond else rng.uniform(low, high, 400)
        with np.errstate(all="ignore"):
            real, old, new = truth["law"](**x), case.predict(case.best[0], x), law(x)
            good = np.isfinite(real) & (np.abs(real) > 0)
            ratio = np.sqrt(np.nanmean(((new - real) / real)[good] ** 2) / np.mean(((old - real) / real)[good] ** 2)) if good.any() else math.nan
        out.append(float(ratio) if np.isfinite(ratio) else None)
    return out


def main(argv):
    if argv[0] == "report":
        return report([json.loads(Path(p).read_text()) for p in argv[1:]])
    method, seed, out = argv[0], int(argv[1]), Path(argv[2])
    part, parts = map(int, argv[argv.index("--part") + 1].split("/")) if "--part" in argv else (0, 1)
    rows = []
    for index, (raw, truth) in enumerate(cases.panel(tool, seed, "--development" in argv)):
        if index % parts != part:
            continue
        if method == "UFD":
            verdict, law, seconds, found = ours(raw)
            extra = {k: found.get(k) for k in ("search", "form", "forms_the_data_cannot_separate", "causes", "groups")}
        else:
            verdict, law, seconds = rivals.judge(tool, method, raw)
            extra = {}
        near = closeness(raw, truth, law) if truth["deviation"] and verdict == "candidate" else None
        rows.append({"index": index, "case": raw["name"], "deviation": truth["deviation"], "kind": truth["kind"], "strength": truth["strength"],
                     "verdict": verdict, "seconds": seconds, "closeness": near, **extra})
        print(index, raw["name"], "|", truth["kind"], "|", verdict, near, round(seconds, 1), flush=True)
    out.write_text(json.dumps({"method": method, "seed": seed, "rows": rows}, indent=1) + "\n")
    return 0


def report(files):
    table = {}
    for f in files:
        table.setdefault(f["method"], []).extend(f["rows"])
    for method, rows in table.items():
        real, false = [r for r in rows if r["deviation"]], [r for r in rows if not r["deviation"]]
        hit, alarm = [r for r in real if r["verdict"] == "candidate"], [r for r in false if r["verdict"] == "candidate"]
        near = [np.median([r["closeness"][k] if r["closeness"][k] is not None else math.inf for r in hit]) if hit else None for k in (0, 1)]
        print(f"{method}: found {len(hit)}/{len(real)}, false alarms {len(alarm)}/{len(false)}, right {len(hit) + len(false) - len(alarm)}/{len(rows)}, "
              f"median error against the old theory inside {near[0]:.2f}, beyond {near[1]:.2f}, median seconds {np.median([r['seconds'] for r in rows]):.1f}")
        for r in sorted(alarm, key=lambda r: r["index"]):
            print("   false alarm:", r["case"])
    if "UFD" in table:
        right = {m: {r["index"]: (r["verdict"] == "candidate") == r["deviation"] for r in rows} for m, rows in table.items()}
        for m in table:
            if m != "UFD":
                win = sum(right["UFD"][i] and not right[m][i] for i in right["UFD"])
                lose = sum(right[m][i] and not right["UFD"][i] for i in right["UFD"])
                p = min(1.0, 2 * sum(math.comb(win + lose, k) for k in range(max(win, lose), win + lose + 1)) / 2 ** (win + lose))
                print(f"UFD against {m}: only UFD right {win}, only {m} right {lose}, sign test p = {p:.3g}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
