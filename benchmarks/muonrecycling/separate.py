"""Beads with an accelerator beside them: cost of the cold, and part of the muons that can come back.

python -m benchmarks.muonrecycling.separate   writes results/separate.json
"""
import json
import pathlib

import numpy as np

from .beads import DECAY, S_ION, START, STICKING, cross
from .ion import ATOMS, BRANCHES, MASS_ION, MASS_MUON, constant_for, ionization, stopping
from .sheets import DENSITY

HELIUM = 3727.38
BACK = 20.4                                    # MeV of heat used for each fusion
SOLID = dict(Be=(1.848, 9.012), C=(2.0, 12.011))


def alpha_kept(size, shape, rng, rays=20000):
    """Part of the 3.52 MeV of a helium nucleus that stays in the piece of fuel where it is born."""
    q = dict(sheet=1, wire=2, bead=3)[shape]
    way = rng.normal(size=(rays, 3))
    way /= np.linalg.norm(way, axis=1)[:, None]
    x = rng.normal(size=(rays, q))
    x *= (rng.random(rays)**(1/q)/np.linalg.norm(x, axis=1))[:, None]*size/2
    u = way[:, :q]
    a, b, c = np.maximum((u*u).sum(1), 1e-6), (x*u).sum(1), (x*x).sum(1) - size**2/4
    path = (-b + np.sqrt(b*b - a*c))/a
    grid = np.linspace(.01, 3.52, 3000)
    lengths = np.concatenate([[0], np.cumsum(np.diff(grid)*.5*(1/(4*stopping(grid[1:], HELIUM)) + 1/(4*stopping(grid[:-1], HELIUM))))])
    lengths *= 1e4/(DENSITY*ATOMS)             # micrometres still to run at each energy
    out = np.interp(np.maximum(lengths[-1] - path, 0), lengths, grid)
    return float(1 - np.where(path >= lengths[-1], 0, out).mean()/3.52)


def cold(kept):
    heat = 3.52*kept
    rows = {}
    for kelvin in (8., 14., 19.8, 40.):
        least = heat*(300/kelvin - 1)
        rows[f"{kelvin:g} K"] = dict(least_work_MeV=least, real_plant_MeV=least/.3, least_over_fusion=least/BACK, real_over_fusion=least/.3/BACK)
    # temperature at which the least work, and the work of a real plant, equal all the heat of the fusion
    return dict(heat_MeV=heat, rows=rows, break_even_K_ideal=300/(1 + BACK/heat), break_even_K_real=300/(1 + .3*BACK/heat))


def foil(energy, material, constant):
    """Best thickness for ions of this energy (MeV): part of the muons that come out free. No saturation: favours the idea."""
    density, weight = SOLID[material]
    atoms = density/weight*6.022e23*1e-4        # per cm2 in one micrometre
    z = dict(Be=4, C=6)[material]
    rate = constant*float(ionization(energy, z))*atoms
    muon = energy*MASS_MUON/MASS_ION
    grid = np.linspace(.003, muon, 3000)
    reach = float(np.trapezoid(1/stopping(grid, MASS_MUON, material), grid)/atoms)
    best = (0., 0.)
    for thick in np.geomspace(.01, 5000, 600):
        blind = max(thick - reach, 0.)          # freed too early: the muon stops in the foil
        free = np.exp(-rate*blind) - np.exp(-rate*thick)
        if free > best[0]:
            best = (float(free), float(thick))
    return dict(free=best[0], thickness_um=best[1], muon_MeV=muon, muon_range_um=reach)


def leave_and_return(size, fill, length, muon_energy, constant, rng, ions=20000):
    """Ions go straight out along the field; muons bounce between two electric mirrors until they meet a bead."""
    way = rng.uniform(-1, 1, ions)
    x = rng.normal(size=(ions, 3))
    x *= (rng.random(ions)**(1/3)/np.linalg.norm(x, axis=1))[:, None]*size/2
    unit = rng.normal(size=(ions, 3))
    unit /= np.linalg.norm(unit, axis=1)[:, None]
    b = (x*unit).sum(1)
    path = -b + np.sqrt(b*b - (x*x).sum(1) + size**2/4)
    energy, freed, _ = cross(np.full(ions, START), path, S_ION, rng, constant)
    home = ~np.isnan(freed)
    stopped = ~home & (energy < .02)
    live = ~home & ~stopped
    free = size*1e-4*2/3/fill                    # cm between beads
    todo = rng.uniform(0, length, ions)/np.maximum(np.abs(way), 1e-3)
    while True:
        step = rng.exponential(free, ions)
        meets = live & (step < todo)
        if not meets.any():
            break
        todo = np.where(meets, todo - step, 0.)
        i = np.flatnonzero(meets)
        e, f, _ = cross(energy[i], size*np.sqrt(rng.random(i.size)), S_ION, rng, constant)
        got = ~np.isnan(f)
        home[i[got]] = True
        energy[i] = e
        dead = ~got & (e < .02)
        stopped[i[dead]] = True
        live[i[got | dead]] = False
        live &= todo >= 0
        todo[~meets] = 0.
    speed = 2.998e4*np.sqrt(2*muon_energy/MASS_MUON)
    back = 1/(1 + DECAY*free/speed)
    out = energy[live]
    return dict(freed_in_fuel=float(home.mean()), stopped=float(stopped.mean()), out=float(live.mean()), muon_back=float(back),
                out_MeV_low=float(np.quantile(out, .1)), out_MeV_high=float(np.quantile(out, .9)))


if __name__ == "__main__":
    rng = np.random.default_rng(11)
    k = constant_for(BRANCHES["theory"])
    report = dict(cold={}, foil={}, zone=[], chain={})
    for shape, size in (("sheet", 100.), ("wire", 200.), ("wire", 271.5), ("bead", 300.), ("bead", 400.)):
        report["cold"][f"{shape} {size:g} um"] = dict(kept=(kept := alpha_kept(size, shape, rng)), **cold(kept))
    for material in SOLID:
        for energy in (3.5, 10., 20., 40., 80., 150.):
            report["foil"][f"{material} {energy:g} MeV"] = foil(energy, material, 1.)
    for size in (250., 300., 350.):
        for fill in (1e-4, 2e-4, 4e-4, 8e-4):
            for length in (1., 3., 10.):
                zone = leave_and_return(size, fill, length, .15, k, rng)
                report["zone"].append(dict(size=size, fill=fill, length_cm=length, **zone))
    leak = lambda size: .107*3/size
    # a ring sends the ion many times through a foil thinner than the muon's range, so every muon can come out
    single = max(row["free"] for row in report["foil"].values())
    for name, strip in (("everything ideal: ring, capture and return", 1.), ("ideal capture, one real foil", single),
                        ("ring, published capture of 30%", .3)):
        best = None
        for zone in report["zone"]:
            saved = zone["freed_in_fuel"] + zone["out"]*strip*zone["muon_back"]
            total = 1/(DECAY/193 + leak(zone["size"]) + STICKING*(1 - saved))
            if best is None or total > best["fusions"]:
                best = dict(fusions=total, of_the_ions_out=strip*zone["muon_back"], zone=zone)
        report["chain"][name] = best
    needed = []
    for zone in report["zone"]:
        allowed = (BACK/5000 - DECAY/193 - leak(zone["size"]))/STICKING
        needed.append((1 - allowed - zone["freed_in_fuel"])/(zone["out"]*zone["muon_back"]))
    report["capture_needed"] = min(needed)
    path = pathlib.Path(__file__).parent/"results"/"separate.json"
    path.write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps({key: report[key] for key in ("foil", "chain", "capture_needed")}, indent=1))
    print(max(report["zone"], key=lambda z: z["out"]*z["muon_back"]))
