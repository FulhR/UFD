"""The same models, with no correction, on round nuclei just above the shell N = 126, where energies are measured."""
import json
import math
from multiprocessing import Pool
import os
from pathlib import Path
from .answer import q_alpha
from .survey import PAIR, job

# measured alpha energies, MeV (tables 1 and 2 of arXiv 2005.03836)
MEASURED = {(84, 124): 5.216, (84, 126): 5.408, (84, 128): 8.954, (85, 126): 5.982, (85, 128): 9.254,
            (86, 126): 6.385, (86, 128): 9.208, (87, 126): 6.905, (87, 128): 9.540, (88, 126): 7.273,
            (88, 128): 9.526, (89, 128): 9.832}


def main():
    need = sorted({k for Z, N in MEASURED for k in ((Z, N), (Z-2, N-2))})
    with Pool(os.cpu_count()) as p:
        res = p.map(job, [(m, *k) for m in ("drop", *PAIR) for k in need], chunksize=1)
    E = {}
    for r in res:
        E.setdefault(r["model"], {})[r["Z"], r["N"]] = r["E"]
    out = {}
    for m, e in E.items():
        d = {f"{Z}-{Z+N}": round(q-q_alpha(e, Z, N), 2) for (Z, N), q in MEASURED.items()}
        v = list(d.values())
        out[m] = dict(mean=round(sum(v)/len(v), 3), rms=round(math.sqrt(sum(x*x for x in v)/len(v)), 3), each=d)
        print(m, out[m])
    json.dump(out, open(Path(__file__).parent/"results"/"near_lead.json", "w"), indent=1)


if __name__ == "__main__":
    main()
