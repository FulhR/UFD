"""Decay of 10,000 atoms of the longest-lived isotope, one by one: each atom draws its own times and its own way out."""
import json
import math
import random
import statistics as st
from collections import Counter
from . import decay
from .answer import HERE, load, q_alpha, q_beta, text
from .measured import Z as NUMBER

NAME = {v: k for k, v in NUMBER.items()}


def ways(e, shell, Z, N, corr):
    q = q_alpha(e, Z, N)
    if q is None:
        return None
    out = {"alpha": (decay.alpha(Z, N, q+corr), (Z-2, N-2), q+corr)}
    for sign, name, to in ((-1, "electron", (Z+1, N-1)), (1, "capture", (Z-1, N+1))):
        b = q_beta(e, Z, N, sign)
        if b is not None and b > 0:
            out[name] = (decay.beta(Z, Z+N, b, sign), to, b)
    if (Z, N) in shell:
        out["fission"] = (decay.fission(Z, N, shell[Z, N])[0], None, 200.)
    return out


def main(atoms=10000, seed=299):
    E, shell = load()
    rows = json.load(open(HERE/"isotopes.json"))["main"]
    best = max(rows, key=lambda r: r["life"][1])
    N0 = best["N"]
    e = E["SLy4"]                                      # the force with a complete map
    corr = best["q"][1]-q_alpha(e, 115, N0)            # so that the parent has the middle energy of all models
    rng = random.Random(seed)
    first, routes, ends, energy, seen = [], Counter(), Counter(), [], {}
    for _ in range(atoms):
        k, t, path, got = (115, N0), 0., [], 0.
        while True:
            w = seen.get(k) or ways(e, shell, *k, corr)
            if w is None:
                ends["leaves the map at "+NAME.get(k[0], str(k[0]))+f"-{sum(k)}"] += 1
                break
            seen[k] = w
            names = list(w)
            rate = [math.log(2)*10**-w[n][0] for n in names]
            dt = rng.expovariate(sum(rate))
            if not path:
                first.append(dt)
            t += dt
            how = rng.choices(names, rate)[0]
            path.append(f"{NAME[k[0]]}-{sum(k)} {how}")
            got += w[how][2]
            if how == "fission" or t > 100*3.156e7:
                ends[how if how == "fission" else "still alive after 100 years"] += 1
                break
            k = w[how][1]
        routes[" > ".join(path)] += 1
        energy.append(got)
    first.sort()
    out = dict(parent=f"Mc-{115+N0}", atoms=atoms, correction=round(corr, 2), half_life_s=first[atoms//2], last_atom_s=first[-1],
               after_1_day=sum(t > 86400 for t in first), routes=routes.most_common(6), ends=ends.most_common(),
               mean_energy_MeV=st.mean(energy),
               steps={f"{NAME[k[0]]}-{sum(k)}": {n: text(v[0]) for n, v in w.items()} for k, w in seen.items()},
               decay_times=[round(x, 3) for x in first[::atoms//400]])
    json.dump(out, open(HERE/"atoms.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "decay_times"}, indent=1))


if __name__ == "__main__":
    main()
