"""Count the results of OUTCOME_PROTOCOL.md from the referees' verdicts: python -m benchmarks.outcome_score"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent / "outcome_results"


def score():
    key, verdicts = (json.loads((HERE / f"{n}.json").read_text(encoding="utf-8")) for n in ("key", "verdicts"))
    rows = {}
    for n, v in sorted(verdicts.items()):
        owner = key[f"principles_{n}"]
        only = {"with": 0, "without": 0}
        both = 0
        for group in v["groups"]:
            sides = {owner[m] for m in group["members"]}
            if group["valid"] is True:
                if len(sides) == 2:
                    both += 1
                else:
                    only[sides.pop()] += 1
        design = key[f"design_{n}"]
        rows[n] = {"only": only, "both": both, "better": design.get(v["better"], "level"),
                   "numbers": {design[p]: v["designs"][p]["yours"] for p in "PQ"}, "claimed": {design[p]: v["designs"][p]["claimed"] for p in "PQ"}}
    return rows


def main():
    rows = score()
    for n, r in rows.items():
        print(n, r)
    ours, theirs = (sum(r["only"][s] for r in rows.values()) for s in ("with", "without"))
    more = sum(r["only"]["with"] > r["only"]["without"] for r in rows.values())
    better = sum(r["better"] == "with" for r in rows.values())
    print(f"principles only with UFD {ours}, only without {theirs}, both {sum(r['both'] for r in rows.values())}; more in {more} of {len(rows)}: "
          + ("met" if ours >= 1.5 * theirs and more >= 4 else "NOT met"))
    print(f"better design with UFD in {better} of {len(rows)}: " + ("met" if better >= 5 else "NOT met"))


if __name__ == "__main__":
    main()
