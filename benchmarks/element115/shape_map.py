"""Energy of every nucleus in every shape of a grid. Resumes by itself; one line per nucleus."""
import json
import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
from multiprocessing import Pool
from pathlib import Path
from . import shapes
from .measured import DATA

OUT = Path(__file__).parent/"results"/"shapes.jsonl"
B4 = [round(-.12+.04*i, 2) for i in range(9)]
WIDE = [round(-.5+.05*i, 2) for i in range(31)]            # to 1.0
NEAR = [round(-.3+.05*i, 2) for i in range(14)]            # to 0.35


def job(a):
    Z, N, wide = a
    grid = WIDE if wide else NEAR
    E = [[round(float(shapes.energy(Z, N, (x, y))[0]), 3) for y in B4] for x in grid]
    return dict(Z=Z, N=N, wide=wide, E=E)


def todo():
    k = {(115, N): True for N in range(166, 261)}
    k.update({(113, N): True for N in range(166, 259)})
    for Z in (114, 116):
        for N in range(168, 261):
            k[Z, N] = False
    for Z, N in DATA:
        for c in ((Z, N), (Z-2, N-2)):
            k.setdefault(c, False)
    # beyond 196 neutrons only isotopes with odd mass (the most lasting) and what they need
    return [(*c, w) for c, w in k.items() if c[1] <= 196 or (c[0]+c[1]) % 2 == 1]


if __name__ == "__main__":
    done = {(d["Z"], d["N"]) for d in map(json.loads, open(OUT))} if OUT.exists() else set()
    with Pool(os.cpu_count()) as p, open(OUT, "a") as f:
        for r in p.imap_unordered(job, sorted((t for t in todo() if t[:2] not in done), key=lambda t: t[1])):
            f.write(json.dumps(r)+"\n")
            f.flush()
