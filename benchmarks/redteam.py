"""Does tools/ufd_redteam.py find mistakes by itself? See REDTEAM_PROTOCOL.md.

python -m benchmarks.redteam history [NAME ...]          mistakes that a person or Claude found by hand in this repository
python -m benchmarks.redteam blind --out FILE            mistakes hidden at random in fields that the tool has not seen
python -m benchmarks.redteam report FILE
"""
import argparse
import bisect
import json
import math
import random
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "universal-form-discovery" / "tools"))
import ufd_freeform as free  # noqa: E402
import ufd_redteam as redteam  # noqa: E402


# ---------------------------------------------------------------- 1. history: each case as it was and as it was corrected

def _cage():
    return json.loads((ROOT / "freeform" / "cage-a.json").read_text(encoding="utf-8"))


def _coils(build, blocks, currents, mesh):
    goal = free.coil_goal(blocks, build, 1.0, True, 60 * mesh, mesh)
    return goal.score(currents)


def _pair(build, r, mesh):
    """The classical trap: inner and outer radius and first and last angle of two opposite coils."""
    (a, b), (t, u) = sorted(r[:2]), sorted(map(math.radians, r[2:]))
    if b - a < 0.02 or u - t < 0.02:
        return 0.0
    goal = free.coil_goal([(a, b, t, u)], build | {"current_limit": None}, 1.0, True, 60 * mesh, mesh)
    peak = math.sqrt(max(goal.squares(*goal.limits[0], [1.0])[1]))
    return math.sqrt(min(goal.squares(*goal.strong, [1.0])[1])) / max(peak, 1 / build["current_limit"])


def weak_rival(corrected):
    """The rival could only use the blocks of the grid, which gave a false lead of 25 % (FREEFORM.md)."""
    artifact = _cage()
    build, table = artifact["spec"]["build"], artifact["design"]["coils"]["blocks"]
    half = [e for e in table if e["angle_degrees"][1] <= 90.001]
    blocks = [(*e["radius"], *map(math.radians, e["angle_degrees"])) for e in half]
    grid = [e * 150 / 14 + 15 for e in range(8)]
    pairs = [[a, b, t, u] for a, b in ((1.1, 1.35), (1.35, 1.6), (1.1, 1.6)) for i, t in enumerate(grid) for u in grid[i + 1:]]
    old = max(pairs, key=lambda r: _pair(build, r, 1))
    rival = [1.1048, 1.6, 29.978, 86.615] if corrected else old
    design = _coils(build, blocks, [e["current"] for e in half], 2)
    return {"name": "cage against a rival tied to the grid", "claim": redteam.gain(design, _pair(build, rival, 2)) * 0.99,
            "design": None, "rival": rival, "design_score": lambda d, mesh: _coils(build, blocks, [e["current"] for e in half], 2),
            "rival_score": lambda r, mesh: _pair(build, r, 2), "rival_bounds": [[1.1, 1.6]] * 2 + [[15, 90]] * 2}


def coarse_mesh(corrected):
    """The peaks of the field fell between the points of the mesh: 0.80 was really 0.74 (FREEFORM.md)."""
    artifact = _cage()
    build = artifact["spec"]["build"]
    if corrected:
        half = [e for e in artifact["design"]["coils"]["blocks"] if e["angle_degrees"][1] <= 90.001]
        blocks, c = [(*e["radius"], *map(math.radians, e["angle_degrees"])) for e in half], [e["current"] for e in half]
    else:
        blocks = free.coil_blocks(build, True)
        _, c = free.fit(free.coil_goal(blocks, build, 1.0, True, 60, 1), 3, random.Random(0), steps=200)
    rival = [1.1048, 1.6, 29.978, 86.615]
    claim = redteam.gain(_coils(build, blocks, c, 1), _pair(build, rival, 1))
    return {"name": "coils designed on a coarse mesh", "claim": claim * 0.99, "design": c, "rival": rival, "meshes": [1, 2, 3],
            "design_score": lambda d, mesh: _coils(build, blocks, d, mesh), "rival_score": lambda r, mesh: _pair(build, r, mesh)}


def simulator(corrected):
    """A quick tracker put the best place of the target at 76 mm, and a published study at 41 mm (POSITRON_SOURCE.md). Stored values."""
    place = [30, 41, 50, 60, 76, 105]
    yields = [14.95, 15.82, 15.58, 15.3, 15.02, 12.45] if corrected else [12.46, 12.88, 13.36, 13.44, 13.56, 11.15]

    def curve(x):
        i = min(max(bisect.bisect(place, x), 1), len(place) - 1)
        a, b = place[i - 1], place[i]
        return yields[i - 1] + (yields[i] - yields[i - 1]) * (x - a) / (b - a)
    scores = (16.07, 15.60) if corrected else (14.40, 13.72)  # the design in use against the reversed coil, or the opposite
    second = (16.07, 15.60) if corrected else (15.60, 16.07)
    return {"name": "positron magnet with a quick tracker", "claim": redteam.gain(*scores) * 0.99, "design": None, "rival": [0.0],
            "design_score": lambda d, mesh: scores[0], "rival_score": lambda r, mesh: scores[1],
            "optimum": [{"name": "distance from the magnet to the target, mm", "compute": curve, "bounds": [30, 105], "value": 41, "tolerance": 10}],
            "second_design": lambda d: second[0], "second_rival": lambda r: second[1]}


def gaps(corrected):
    """The energy conditions failed in a strip of less than 0.1 degrees that 200,000 random places had missed (WARP_SHELL_FULL.md)."""
    import gzip
    import numpy as np
    from benchmarks import warpshell_full as full
    path = ROOT / ("warpshell/full.json.gz" if corrected else "redteam/shell-before-repair.json.gz")
    with gzip.open(path, "rt") as handle:
        data = json.load(handle)
    shell, x = full.Full(np.array(data["radii"]), data["sectors"], False), full.read(path)

    def margin(points):
        p = np.array(points)
        # Closer to the axis than 1e-4 the program divides by almost zero. The proof in warpshell_proof.py covers that part.
        fit = 40 * -(-len(p) // 40)  # the compiled program wants equal parts
        p = np.concatenate([p, np.repeat(p[-1:], fit - len(p), 0)])
        return (-full.lack(shell, x, p[:, 0], np.maximum(p[:, 1], 1e-4)))[:len(points)].tolist()
    return {"name": "warp shell", "claim": 0.336, "design": None, "rival": [0.538], "design_score": lambda d, mesh: -0.357,
            "rival_score": lambda r, mesh: -r[0],
            "limits": [{"name": "energy conditions", "margin": margin, "bounds": [[10 + 1e-3, 20 - 1e-3], [0, math.pi / 2]]}]}


def build(corrected):
    """366 of 950 loops of wire were too tight to wind (HOLE_FREE_FORCES.md). The corrected case keeps only the others."""
    import numpy as np
    from benchmarks import holefree as h, holefree_wind as wind
    from benchmarks.holefree import CASES
    form = json.loads((ROOT / "holefree" / "designs.json").read_text(encoding="utf-8"))["free"]["A"]
    cage, c, _ = h.fine_score(CASES["A"], form["form"], np.array(form["numbers"]))
    top = np.linalg.norm(cage.limit @ c, axis=1).max()
    loops, _ = wind.loops(CASES["A"], form["form"], np.array(form["numbers"]), top, 0.0055 if corrected else 0.0)
    scores = (0.6847, 0.5992)
    return {"name": "cage without a hole", "claim": 0.14, "design": [loop[2][::2].tolist() for loop in loops], "rival": [0.0],
            "design_score": lambda d, mesh: scores[0], "rival_score": lambda r, mesh: scores[1],
            "build": [{"name": "bend of at least 5 mm", "margin": lambda d: min(map(redteam.tightest_bend, d)) - 0.005,
                       "repair": lambda: (0.320, 0.436)}]}


def rules(corrected):
    """Two openings chosen by the author hurt only the classical trap (HOLE_FREE_CAGE.md). Stored values."""
    with_openings = (0.6847, 0.5992) if corrected else (0.6847, 0.4400)
    return {"name": "cage with openings", "claim": redteam.gain(*with_openings) * 0.99, "design": None, "rival": [0.0],
            "design_score": lambda d, mesh: with_openings[0], "rival_score": lambda r, mesh: with_openings[1],
            "rules": [{"name": "openings along one axis for the rival", "design_score": lambda d, mesh: 0.6847, "rival_score": lambda r, mesh: 0.5992}]}


HISTORY = {"rival": weak_rival, "mesh": coarse_mesh, "simulator": simulator, "gaps": gaps, "build": build, "rules": rules}


def _replay(job):
    name, corrected = job
    report = redteam.audit(HISTORY[name](corrected), budget=400 if name == "rival" else 2000)
    row = next(c for c in report["checks"] if c["check"] == name)
    return name, corrected, row["status"], report["claim"], report["gain_left"], row["found"]


def history(names):
    good = True
    with Pool(4) as pool:
        for name, corrected, status, claim, left, found in pool.imap(_replay, [(n, c) for n in names or HISTORY for c in (False, True)], 1):
            ok = status == ("ok" if corrected else "error")
            good &= ok
            print(f"{'as expected' if ok else 'UNEXPECTED '} {name:9} {'corrected' if corrected else 'as it was':9} claim {claim:7.2%}, left {left:7.2%}: {found}", flush=True)
    return int(not good)



# ---------------------------------------------------------------- 2. blind cases

def _blind(job):
    from benchmarks import redteam_cases as cases
    field, kind, number = job
    made = cases.make(field, kind, number)
    if made is None:
        return {"field": field, "kind": kind, "number": number, "skipped": True}
    case, truth = made
    fixed, fresh = case["samples"], case.pop("fresh", None)
    if fresh:
        case["samples"] = fresh
    report = redteam.audit(case, budget=1000, seed=number)
    more = _three_ways(case, fixed, report) if fresh else {}
    return more | {"field": field, "kind": kind, "number": number, "errors": report["errors"], "not_checked": report["not_checked"], "verdict": report["verdict"],
            "gain_left": report["gain_left"], "truth": truth,
            "found": {c["check"]: c["found"] for c in report["checks"] if c["status"] == "error"}}


def _three_ways(case, fixed, report):
    """The fifth round: the same case with the rule of the fourth one, with the new rule and the same data, and with all the data it wants."""
    optimized = next(c["numbers"] for c in report["checks"] if c["check"] == "rival").get("rival", case["rival"])
    rivals, floor = [case["rival"], optimized], case["claim"] * (1 - redteam.SHARE)
    rows = [(s["design_score"](case["design"]), max(s["rival_score"](r) for r in rivals)) for s in fixed]
    gains, n = [redteam.gain(d, r) for d, r in rows], len(rows)
    middle, mean = redteam.gain(sum(d for d, _ in rows), sum(r for _, r in rows)), sum(gains) / n
    noise = 2 * math.sqrt(sum((g - mean) ** 2 for g in gains) / (n - 1) / n)
    old = "error" if middle + noise < floor else "not checked" if middle < floor else "ok"
    listed = redteam.check_samples(redteam.normalize(case | {"samples": fixed}) | {"_rival": optimized}, 1000, 0)[0]
    last = next(c for c in report["checks"] if c["check"] == "samples")
    numbers = last["numbers"]
    return {"ways": {"fourth round": old, "new rule": listed, "more data": last["status"]}, "count": numbers.get("count"),
            "new_gain": numbers.get("gain", numbers.get("undecided_gain")), "noise": numbers.get("noise")}


def blind(out, first=0, workers=4):
    from benchmarks import redteam_cases as cases, redteam_fields
    kinds = (*cases.KINDS, "clean") if first < 200 else (*cases.KINDS, *cases.SAMPLED, "clean") if first < 300 else tuple(cases.SAMPLED)
    jobs = [(f, k, first + i) for k in kinds for f in cases.FIELDS for i in range(8 if k == "clean" or first >= 300 else 4)]
    if first >= 500:
        jobs += [(f, k, first + i) for k in kinds for f in redteam_fields.FIELDS for i in range(8)]
    with Pool(workers) as pool:
        rows = pool.map(_blind, jobs, 1)
    Path(out).write_text("[\n" + ",\n".join(json.dumps(redteam._plain(r)) for r in rows) + "\n]\n", encoding="utf-8")
    return report(out)


def _compare(rows):
    from benchmarks import redteam_fields
    for title, new in (("known fields", False), ("new fields", True)):
        some = [r for r in rows if (r["field"] in redteam_fields.FIELDS) == new]
        for kind in ("samples", "clean-samples"):
            group = [r for r in some if r["kind"] == kind]
            for way in ("fourth round", "new rule", "more data"):
                count = [sum(r["ways"][way] == status for r in group) for status in ("error", "not checked", "ok")]
                print(f"  {title:12} {kind:13} {way:12} flagged {count[0]}, undecided {count[1]}, passed {count[2]} of {len(group)}")
    for r in rows:
        if r["ways"]["more data"] != ("error" if r["kind"] == "samples" else "ok"):
            print(f"  not as expected: {r['field']} {r['kind']} {r['number']}, {r['ways']['more data']} after {r['count']} samples, "
                  f"claim {r['truth']['claim']:.2%}, truth {r['truth']['true_gain']:.2%}, measured {float(r['new_gain']):.2%} give or take {float(r['noise']):.2%}")


def report(path):
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    made = [r for r in rows if not r.get("skipped")]
    print(f"{len(made)} cases, {len(rows) - len(made)} not possible")
    for kind in dict.fromkeys(r["kind"] for r in made if not r["kind"].startswith("clean")):
        some = [r for r in made if r["kind"] == kind]
        print(f"  {kind:9} flagged by the right check {sum(kind in r['errors'] for r in some)} of {len(some)}, by any {sum(bool(r['errors']) for r in some)}")
    hidden, clean = [r for r in made if not r["kind"].startswith("clean")], [r for r in made if r["kind"].startswith("clean")]
    hits, false = sum(r["kind"] in r["errors"] for r in hidden), sum(bool(r["errors"]) for r in clean)
    print(f"  hidden mistakes flagged by the right check: {hits} of {len(hidden)} ({hits / len(hidden):.1%}). Clean cases with an error: {false} of {len(clean)} ({false / len(clean):.1%})")
    unsure = [sum("samples" in r.get("not_checked", []) for r in some) for some in (hidden, clean)]
    print(f"  new data too noisy to decide: {unsure[0]} hidden, {unsure[1]} clean")
    if any("ways" in r for r in made):
        _compare(made)
    for field in dict.fromkeys(r["field"] for r in made):
        some = [r for r in hidden if r["field"] == field]
        print(f"  {field:9} {sum(r['kind'] in r['errors'] for r in some)} of {len(some)}, clean with an error {sum(bool(r['errors']) for r in clean if r['field'] == field)}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("history").add_argument("names", nargs="*", choices=[*HISTORY, []])
    go = commands.add_parser("blind")
    go.add_argument("--out", required=True)
    go.add_argument("--first", type=int, default=0, help="number of the first case: 0 in the first round, 100 in the second, 200 in the third, 300 in the fourth, 500 in the fifth")
    commands.add_parser("report").add_argument("file")
    args = parser.parse_args(argv)
    if args.command == "history":
        return history(args.names)
    return blind(args.out, args.first) if args.command == "blind" else report(args.file)


if __name__ == "__main__":
    raise SystemExit(main())
