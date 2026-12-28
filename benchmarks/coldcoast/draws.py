"""Random combinations of the uncertain data, 5 T in a 20 mm hole, every design optimized again.

python -m benchmarks.coldcoast.draws OUT.jsonl FIRST LAST WORKERS
Draws already in OUT.jsonl are not repeated, so it can be stopped and started again.
"""
import json
import math
import os
import random
import sys
from multiprocessing import Pool

from . import model, search

RANGES = {"tape": (0.64, 0.95), "mli": (0.5, 3), "wall": (2, 15), "fibre": (2, 8), "lift": (0.75, 1.1),
          "contact": (0.3, 3), "fluid": (1, 6), "tubes": (0.7, 2), "idle": (0.0005, 0.004), "joint": (2e-9, 50e-9)}
KINDS = [("visit", "GTLT"), ("parked", "GTLT"), ("fluids", "GTLT"), ("cycle", "GTLT"), ("steady", "MT")]


def data_of(number):
    rng = random.Random(f"coldcoast {number}")
    return {"use": 0.60, **{k: math.exp(rng.uniform(math.log(a), math.log(b))) for k, (a, b) in RANGES.items()}}


def draw(number):
    data, row = data_of(number), {}
    for kind, cooler in KINDS:
        used = {**data, "contact": 10.0} if kind == "cycle" else data
        row[kind] = round(float(search.optimize(0.020, 5.0, kind, cooler, used, 2)[0]), 3)
    return {"draw": number, "power": row, "data": data}


def main(out, first, last, workers):
    done = set()
    if os.path.exists(out):
        done = {json.loads(line)["draw"] for line in open(out, encoding="utf-8")}
    todo = [n for n in range(int(first), int(last)) if n not in done]
    with Pool(int(workers)) as pool, open(out, "a", encoding="utf-8", newline="\n") as handle:
        for row in pool.imap_unordered(draw, todo, chunksize=1):
            handle.write(json.dumps(row) + "\n")
            handle.flush()
            print(row["draw"], row["power"], flush=True)


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    main(*sys.argv[1:])
