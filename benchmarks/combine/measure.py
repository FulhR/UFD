"""Run the experimental tool alone on the drawn problems and judge it against the hand devices and the rivals.

  python -m benchmarks.combine.measure          writes artifacts/N.json and results.json
  python -m benchmarks.combine.measure verify
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from benchmarks.combine.hands import hands, problems, tool

HERE = Path(__file__).parent


def solve(number):
    raw = problems()[number - 1]
    # The file keeps the four strongest rivals, the ones that the judge uses.
    first = tool.run(raw, search=False)["result"]["rivals"]
    top = sorted(first, key=lambda k: -first[k]["value"])[:4]
    raw = raw | {"rivals": {k: raw["rivals"][k] for k in top}}
    alone = tool.run(raw, seconds=120)["result"]["best"]  # the search does not receive the hand devices
    artifact = tool.run(raw | {"hands": hands(number, raw)}, seconds=120)
    assert abs(artifact["result"]["best"]["value"] - alone["value"]) <= 1e-6 * alone["value"]
    (HERE / "artifacts").mkdir(exist_ok=True)
    (HERE / "artifacts" / f"{number}.json").write_text(json.dumps(artifact) + "\n", encoding="utf-8")
    return number, tool.verify(artifact)


def judge(job):
    number, seed = job
    return tool.judge(json.loads((HERE / "artifacts" / f"{number}.json").read_text(encoding="utf-8")), 300, seed)


def main():
    if "verify" in sys.argv:
        with ProcessPoolExecutor() as pool:
            for number, issues in enumerate(pool.map(tool.verify, [json.loads((HERE / "artifacts" / f"{n}.json").read_text(encoding="utf-8")) for n in range(1, 13)]), 1):
                print(number, "VERIFIED" if not issues else issues)
        return
    with ProcessPoolExecutor() as pool:
        for number, issues in pool.map(solve, range(1, 13)):
            print(number, "VERIFIED" if not issues else issues, flush=True)
        rows = list(pool.map(judge, [(n, 0) for n in range(1, 13)]))
    (HERE / "results.json").write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
    for n, (row, raw) in enumerate(zip(rows, problems()), 1):
        r = json.loads((HERE / "artifacts" / f"{n}.json").read_text(encoding="utf-8"))["result"]
        h, b, o = row["hand"], row["best"], row["best_over_hand"]
        print(f"{n}. {raw['name']} | original {h['median_gain']:+.1%} ({h['ahead_in']:.0%}) {'WIN' if h['wins'] else ''} | experimental {b['median_gain']:+.1%} ({b['ahead_in']:.0%}) {'WIN' if b['wins'] else ''}"
              f" | over the original {o['median_gain']:+.1%} ({o['ahead_in']:.0%}) | {', '.join(r['best']['parts'])} | limit {r['any_number_of_parts']['value'] / r['best']['value'] - 1:+.1%}")
    print("wins, original:", sum(r["hand"]["wins"] for r in rows), "experimental:", sum(r["best"]["wins"] for r in rows))


if __name__ == "__main__":
    main()
