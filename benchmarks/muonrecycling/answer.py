"""Final numbers: rivals, limit of each shape with a perfect field, and the best design with uncertain inputs.

python -m benchmarks.muonrecycling.answer [DRAWS]   writes results/answer.json
"""
import json
import pathlib
import sys

import numpy as np

from .beads import BASE, DECAY, STICKING, cross, fusions
from .ion import BRANCHES, MASS_ION, START, constant_for, stopping
from .sheets import S_ION

HERE = pathlib.Path(__file__).parent/"results"
BEST = dict(shape="wire", size=271.5158, fill=.0005, field=8.9948, tesla=9.0818, detune=.0408)
NEEDED = 5000/20.4


def yield_of(sticking, cycle=193., extra=0.):
    return 1/(DECAY/cycle + extra + sticking)


def rivals():
    left = dict(theory=.00557, measured=.0045)
    out = {}
    for branch, value in left.items():
        exponent = -np.log(1 - BRANCHES[branch])
        table = {"plain solid fuel": yield_of(value), "infinitely fast cycles": yield_of(value, 1e12),
                 "density 2, cycle rate 312 (published model)": yield_of(value, 312.)}
        for name, z in (("Be", 4), ("C", 6)):
            gain = z*z*float(stopping(START, MASS_ION)/stopping(START, MASS_ION, name))
            share = np.linspace(0, .9, 91)               # part of the matter, counted by its stopping
            back = (1 - np.exp(-exponent*(1 - share + share*gain)))*(1 - share)
            # muons that stop in the foils after an ordinary fusion are also lost; this version forgives them
            table[f"foils of {name}, forgiving other losses"] = float(max(yield_of(STICKING*(1 - back))))
        out[branch] = table
    out["electrons at 1000 eV, published sticking 0.347%"] = dict(at_solid_rate=yield_of(.00347), infinitely_fast=yield_of(.00347, 1e12))
    out["X-rays, published optimistic case"] = 156.5
    out["sticking allowed with infinitely fast cycles"] = 1/NEEDED
    out["sticking allowed at the solid rate"] = 1/NEEDED - DECAY/193
    return out


def limits(rng, rays=20000):
    """Every ion that comes out of the fuel is recovered: nobody can do better with this shape."""
    out = {}
    for branch, part in BRANCHES.items():
        for shape, q in (("sheet", 1), ("wire", 2), ("bead", 3)):
            best = None
            for size in (60, 80, 100, 130, 160, 200, 250, 300, 400, 500, 700):
                way = rng.normal(size=(rays, 3))
                way /= np.linalg.norm(way, axis=1)[:, None]
                x = rng.normal(size=(rays, q))
                x *= (rng.random(rays)**(1/q)/np.linalg.norm(x, axis=1))[:, None]*size/2
                u = way[:, :q]
                a, b, c = np.maximum((u*u).sum(1), 1e-6), (x*u).sum(1), (x*x).sum(1) - size**2/4
                energy, freed, _ = cross(np.full(rays, START), (-b + np.sqrt(b*b - a*c))/a, S_ION, rng, constant_for(part))
                lost = float((np.isnan(freed) & (energy < .02)).mean())
                home = float((~np.isnan(freed)).mean())
                leak = .107*q/size
                total = yield_of(STICKING*lost, extra=leak)
                allowed = (1/NEEDED - DECAY/193 - leak)/STICKING
                need = (1 - home - allowed)/(1 - home - lost)
                if best is None or total > best["fusions"]:
                    best = dict(size_um=size, fusions=total, ions_out_that_must_be_recovered=need)
            out[f"{shape}, {branch}"] = best
    return out


def draws(count, rng):
    design = {key: value for key, value in BEST.items()}
    values, plain = [], []
    for _ in range(count):
        inputs = dict(BASE, cycle=193*rng.normal(1, .1), warm=rng.uniform(5, 20))
        for key in ("a_td", "a_dd", "a_tt"):
            inputs[key] = BASE[key]*2**rng.uniform(-1, 1)
        sticking, part = STICKING*rng.normal(1, .07), rng.uniform(BRANCHES["theory"], BRANCHES["measured"])
        result = fusions(design["size"], design["fill"], design["field"], design["tesla"], rng, shape=design["shape"], inputs=inputs,
                         sticking=sticking, part=part, ions=400, walkers=120, drag=rng.normal(1, .1), detune=design["detune"],
                         length=2000., radius=300.)
        values.append(result["fusions"])
        plain.append(1/(DECAY/inputs["cycle"] + sticking*(1 - part)))
    values, plain = np.array(values), np.array(plain)
    return dict(draws=count, middle=float(np.median(values)), low=float(np.quantile(values, .05)), high=float(np.quantile(values, .95)),
                reach_target=float((values >= NEEDED).mean()), better_than_plain=float((values > plain).mean()),
                gain_middle=float(np.median(values/plain)))


if __name__ == "__main__":
    rng = np.random.default_rng(20261229)
    big = {}
    for branch in BRANCHES:
        big[branch] = fusions(BEST["size"], BEST["fill"], BEST["field"], BEST["tesla"], rng, branch=branch, shape="wire", ions=4000,
                              walkers=800, detune=BEST["detune"], length=2000., radius=300.)
    report = dict(needed=NEEDED, design=BEST, best=big, rivals=rivals(), limits=limits(rng), uncertain=draws(int(sys.argv[1]) if len(sys.argv) > 1 else 60, rng))
    HERE.mkdir(exist_ok=True)
    (HERE/"answer.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report, indent=1))
