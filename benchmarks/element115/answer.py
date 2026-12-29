"""Tests C and D, half-lives of every isotope of element 115, and decay atom by atom."""
import json
import math
import random
import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path
from . import decay, droplet
from .measured import DATA

HERE = Path(__file__).parent/"results"
HE4 = 28.29566
YEAR = 3.15576e7


def load():
    E, shell = {}, {}
    for d in map(json.loads, open(HERE/"energies.jsonl")):
        if d["ok"] and d["E"] == d["E"]:
            E.setdefault(d["model"], {})[d["Z"], d["N"]] = d["E"]
            if "shell" in d:
                shell[d["Z"], d["N"]] = sum(d["shell"])
    return E, shell


def electrons(Z):
    return (14.4381*Z**2.39+1.55468e-6*Z**5.35)*1e-6


def q_alpha(e, Z, N):
    a, b = e.get((Z, N)), e.get((Z-2, N-2))
    return None if a is None or b is None else a-b+HE4+electrons(Z-2)-electrons(Z)


def q_beta(e, Z, N, sign):
    """Between neutral atoms. sign -1: Z+1. +1: Z-1."""
    a, b = e.get((Z, N)), e.get((Z+1, N-1) if sign < 0 else (Z-1, N+1))
    if a is None or b is None:
        return None
    d = droplet.MN-droplet.MH
    other = Z+1 if sign < 0 else Z-1
    return a-b+(d if sign < 0 else -d)+electrons(other)-electrons(Z)


def test_c(E, first=170):
    out = {}
    for m, e in E.items():
        diff = {k: q-q_alpha(e, *k) for k, (q, _) in DATA.items() if k[1] >= first and q_alpha(e, *k) is not None}
        v = list(diff.values())
        if len(v) < 5:
            continue
        n = len(v)
        left_out = [x-(sum(v)-x)/(n-1) for x in v]
        out[m] = dict(nuclei=n, offset=st.mean(v), rms=math.sqrt(sum(x*x for x in left_out)/n),
                      worst=max(left_out, key=abs))
        out[m]["kept"] = out[m]["rms"] <= .5
    return out


def bias():
    """Error of the alpha formula with measured energies: mean and spread of log10(calculated/measured)."""
    r = [decay.alpha(*k, q)-t for k, (q, t) in DATA.items()]
    return st.mean(r), st.pstdev(r), sum(abs(x) <= 1 for x in r), len(r)


def quantile(v, p):
    v = sorted(v)
    return v[min(len(v)-1, max(0, int(p*len(v))))]


def near_shell():
    """Second correction: error on polonium-210, astatine-211 and radon-212, just above the last known shells."""
    d = json.load(open(HERE/"near_lead.json"))
    return {m: st.mean([v["each"][k] for k in ("84-210", "85-211", "86-212")]) for m, v in d.items()}


def isotopes(E, C, S, models, draws, seed=115, correction="between"):
    """The alpha formula gives lives that are 3 times too long on average. It is not corrected, which favours a stable element."""
    rng = random.Random(seed)
    spread = bias()[1]
    goal = math.log10(20*YEAR)
    rows = []
    for N in range(170, 191):
        q = {m: q_alpha(E[m], 115, N) for m in models}
        q = {m: x for m, x in q.items() if x is not None}
        if not q:
            continue
        bm = {m: q_beta(E[m], 115, N, -1) for m in q}
        bp = {m: q_beta(E[m], 115, N, 1) for m in q}
        lives, alone, qs = [], [], []
        for _ in range(draws):
            m = rng.choice(list(q))
            err = C[m]["rms"]
            c = 0 if correction == "none" else S[m]+rng.random()*(C[m]["offset"]-S[m])
            qa = q[m]+c+rng.gauss(0, err)
            qs.append(qa)
            a = decay.alpha(115, N, qa)+rng.gauss(0, spread)
            alone.append(a)
            both = [a]
            for x, sign in ((bm[m], -1), (bp[m], 1)):
                if x is not None:   # half an MeV of doubt, and a power of ten for the structure
                    both.append(decay.beta(115, 115+N, x+rng.gauss(0, .5), sign)+rng.gauss(0, 1))
            lives.append(decay.join(*both))
        three = lambda v: [round(quantile(v, p), 2) for p in (.05, .5, .95)]
        rows.append(dict(A=115+N, N=N, models=len(q), raw={m: round(x, 2) for m, x in q.items()},
                         q=three(qs), alpha=three(alone), life=three(lives),
                         q_plus={m: None if x is None else round(x, 2) for m, x in bp.items()},
                         q_minus={m: None if x is None else round(x, 2) for m, x in bm.items()},
                         years20=sum(x >= goal for x in lives)/draws,
                         day=sum(x >= math.log10(86400) for x in lives)/draws))
    return rows


def test_d(E, C, models):
    """Measured isotopes 287 to 290: the correction is taken without them."""
    out = {}
    for m in models:
        ref = [q-q_alpha(E[m], *k) for k, (q, _) in DATA.items()
               if k[1] >= 170 and k[0] != 115 and q_alpha(E[m], *k) is not None]
        for N in range(172, 176):
            out[f"{m} {115+N}"] = round(decay.alpha(115, N, q_alpha(E[m], 115, N)+st.mean(ref))-DATA[115, N][1], 2)
    return out


def text(logt):
    t = 10**logt
    for name, size in (("million years", 1e6*YEAR), ("years", YEAR), ("days", 86400), ("hours", 3600), ("minutes", 60), ("s", 1)):
        if t >= size:
            return f"{t/size:.3g} {name}"
    return f"{t*1000:.3g} ms"


def main():
    draws = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    E, shell = load()
    C, S = test_c(E), near_shell()
    kept = [m for m in C if C[m]["kept"]]
    result = dict(test_b=bias(), test_c=C, near_shell=S, kept=kept, test_d=test_d(E, C, kept))
    for k, v in result.items():
        print(k, json.dumps(v))
    result["needed_q_20_years"] = decay.alpha_energy(115, 184, math.log10(20*YEAR))
    print("alpha energy for 20 years", result["needed_q_20_years"])
    cases = [("main", kept, "between"), ("no correction", kept, "none"), ("drop only", ["drop"], "between")]
    with Pool(3) as p:
        runs = [p.apply_async(isotopes, (E, C, S, m, draws), dict(correction=c)) for _, m, c in cases]
        runs = [r.get() for r in runs]
    for (name, _, _), rows in zip(cases, runs):
        result[name] = rows
        print("==", name)
        for r in rows:
            sf, barrier = decay.fission(115, r["N"], shell[115, r["N"]])
            r["fission"], r["barrier"] = round(sf, 1), round(barrier, 1)
            print(r["A"], r["models"], "Q", r["q"], "life", *(text(x) for x in r["life"]), "| P20y", r["years20"], "Pday", r["day"], "SF", r["fission"])
    json.dump(result, open(HERE/"isotopes.json", "w"), indent=1)


if __name__ == "__main__":
    main()
