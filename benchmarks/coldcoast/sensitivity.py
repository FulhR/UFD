"""Each datum alone at its pessimistic value, 5 T in a 20 mm hole, every design optimized again.

python -m benchmarks.coldcoast.sensitivity OUT.json
"""
import json
import sys
from multiprocessing import Pool

from . import model, search

KINDS = [("visit", "GTLT"), ("cycle", "GTLT"), ("steady", "MT")]


def job(args):
    key, kind, cooler = args
    data = dict(model.NOMINAL)
    if key == "no margin for the rival":
        data["idle"] = 0.0005
    else:
        data[key] = model.PESSIMISTIC[key]
    if kind == "cycle":                         # its cooler is bolted for good, so its joint is better
        data["contact"] = 10.0
    return key, kind, search.optimize(0.020, 5.0, kind, cooler, data)[0]


if __name__ == "__main__":
    keys = [k for k in model.NOMINAL if model.NOMINAL[k] != model.PESSIMISTIC[k]] + ["no margin for the rival"]
    with Pool() as pool:
        rows = pool.map(job, [(k, *kc) for k in keys for kc in KINDS], chunksize=1)
    table = {}
    for key, kind, power in rows:
        table.setdefault(key, {})[kind] = round(float(power), 2)
    for key, r in table.items():
        r["ratio"] = round(min(r["cycle"], r["steady"]) / r["visit"], 2)
        print(key, r)
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as handle:
        json.dump(table, handle, indent=1)
        handle.write("\n")
