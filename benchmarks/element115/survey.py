"""Energies of the nuclei for each model. Resumes by itself.

"drop" and SLy4 cover the whole map, Z 109 to 118 and N 164 to 192. The other forces cover what the answer needs.
"""
import json
import os
os.environ.setdefault("OMP_NUM_THREADS", "1")   # before NumPy: the work is shared by nucleus
import sys
from multiprocessing import Pool
from pathlib import Path
from . import droplet, nucleus
from .measured import DATA

HERE = Path(__file__).parent/"results"
PAIR = {"SLy4": (-440.0, -457.2), "SkM*": (-361.2, -410.0), "SkP": (-349.3, -375.2),
        "SLy5": (-421.6, -432.2), "SIII": (-386.1, -445.8)}   # from nucleus.pairing_strength


def job(a):
    model, Z, N = a
    r = droplet.energy(Z, N) if model == "drop" else nucleus.ground(Z, N, model, PAIR[model])
    out = dict(model=model, Z=Z, N=N, E=round(float(r["E"]), 4), ok=bool(r["ok"]))
    if model == "drop":
        out["shell"] = [round(float(x), 3) for x in r["shell"]]
    out["level"] = [None if x is None else list(map(int, x)) for x in r["level"]]
    return out


def needed():
    """What the answer uses: element 115, its neighbours and daughters, and the measured nuclei with their daughters."""
    k = {(Z, N) for Z in (113, 114, 115, 116) for N in range(168, 192)}
    for Z, N in DATA:
        if N >= 170 and Z >= 111:
            k |= {(Z, N), (Z-2, N-2)}
    return k


def main(models):
    path = HERE/"energies.jsonl"
    need = needed()
    done = {(d["model"], d["Z"], d["N"]) for d in map(json.loads, open(path))} if path.exists() else set()
    todo = [(m, Z, N) for m in models for Z in range(109, 119) for N in range(164, 193)
            if (m, Z, N) not in done and (m in ("drop", "SLy4") or (Z, N) in need)]
    with Pool(os.cpu_count()) as p, open(path, "a") as f:
        for r in p.imap_unordered(job, todo):
            f.write(json.dumps(r)+"\n")
            f.flush()


if __name__ == "__main__":
    main(sys.argv[1:] or ["drop", *PAIR])
