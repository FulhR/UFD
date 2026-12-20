"""Check file hashes, the training-only selector and summary against raw rows."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from .compare import CANDIDATES, METHODS, choose, instances, summarize


def verify(folder):
    root = Path(__file__).resolve().parents[1]
    summary = json.loads((folder/"summary.json").read_text(encoding="utf-8"))
    files = [root/"tools"/f"ufd_{name}.py" for name in ("search", "orchestrator", "profile")]
    files += [root/"templates"/"misra1a.example.json", root/"benchmarks"/"compare.py",
              root/"benchmarks"/"PROTOCOL.md"]
    files += [folder/name for name in ("policy.json", "train.csv", "test.csv", "regression.csv", "misra1a.csv")]
    if {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files} != summary["sha256"]:
        raise ValueError("source, data or result hashes differ")

    def rows(filename):
        with (folder/filename).open(encoding="utf-8", newline="") as stream:
            result = list(csv.DictReader(stream))
        for row in result:
            for key in (*METHODS, "policy", "rss", "dim", "calls", "target"):
                if key in row:
                    row[key] = float(row[key])
        return result

    train, test = rows("train.csv"), rows("test.csv")
    for split, data, start in (("train", train, 0), ("test", test, 100)):
        expected = {(name, dim, seed) for name, dim, _ in instances(split)
                    for seed in range(start, start+5)}
        actual = {(r["family"], r["dim"], int(r["seed"])) for r in data}
        if actual != expected or len(data) != len(expected) or any(r["split"] != split for r in data):
            raise ValueError("incomplete or mislabeled split")
    policy = choose(train)
    if policy != json.loads((folder/"policy.json").read_text(encoding="utf-8")):
        raise ValueError("training policy differs")
    for r in test:
        method = policy[r["family"]]
        if method not in CANDIDATES or r["policy"] != r[method]:
            raise ValueError("held-out decision differs")
    panel, real = rows("regression.csv"), rows("misra1a.csv")
    if len(panel) != 200 or len(real) != 182:
        raise ValueError("incomplete regression or measurement panel")
    for key, value in summarize(test, panel, real).items():
        if summary[key] != value:
            raise ValueError(f"summary differs for {key}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    verify(parser.parse_args().folder)
    print("Verified file hashes, splits, training choices and summary statistics.")
