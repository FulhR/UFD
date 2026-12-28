"""Second program on the visiting design of some random draws. python -m benchmarks.coldcoast.second_draws OUT.json"""
import json
import sys
from multiprocessing import Pool

from . import draws, search
from .second import follow


def check(number):
    data = draws.data_of(number)
    power, x = search.optimize(0.020, 5.0, "visit", "GTLT", data, 2)
    detail = search.calculate(x, 5.0, 0.020, data, "visit", "GTLT")[1]
    found = follow(detail, 6, 20.0, data["lift"], data["contact"])
    return {"draw": number, "model": float(power), "second": found["power"], "hottest": found["hottest"], "limit": detail["t2"]}


if __name__ == "__main__":
    with Pool() as pool:
        rows = pool.map(check, range(12), chunksize=1)
    for r in rows:
        print({k: round(v, 2) for k, v in r.items()}, round(r["second"] / r["model"], 3))
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as handle:
        json.dump(rows, handle, indent=1)
        handle.write("\n")
