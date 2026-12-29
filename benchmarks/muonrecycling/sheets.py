"""Thin sheets of frozen fuel with a tritium coat, in a magnetic field and a rotating electric field.

wander(): the chain of fusions of one muon, with the walk of its atom inside a sheet.
flight(): the ion that carries a stuck muon, until the muon is freed and stops again.
"""
import json
import sys

import numpy as np

from .ion import ATOMS, BRANCHES, MASS_ION, MASS_MUON, START, constant_for, ionization, stopping

DECAY = .455                          # per microsecond
STICKING = .00857
DENSITY = 1.45
BASE = dict(a_td=1.5e-10, a_dd=3.0e-10, a_tt=5.5e-10, warm=10., cycle=193., kelvin=20.)
ENERGY = np.geomspace(.005, 200, 900)
S_ION, S_MUON, FREE = stopping(ENERGY, MASS_ION), stopping(ENERGY, MASS_MUON), ionization(ENERGY)
LOG = np.log(ENERGY)


def wander(fuel, coat, rng, walkers=1500, back=1., inputs=BASE, stick=0., cycles=3000, gap=None):
    """Mean fusions per muon. fuel and coat (each side) in micrometres; back: part of stuck muons that return.

    coat = None means a sheet without edges (plain fuel).
    """
    n = DENSITY*ATOMS*1e-4                       # atoms per cm2 in one micrometre
    transfer = 280.*DENSITY*.5
    form = 1/(1/inputs["cycle"] - .5*.19/transfer)
    floor = 1.5*8.617e-5*inputs["kelvin"]
    fused = np.zeros(walkers)
    fate = dict(decay=0, escape=0, coat=0, stuck=0)
    x = rng.uniform(0, fuel, walkers)
    who = np.arange(walkers)
    kind = np.zeros(walkers, int)                # 0: atom with deuterium, 1: atom with tritium
    energy = np.zeros(walkers)

    def birth(index):
        kind[index] = rng.random(index.size) > .5*.19
        warm = rng.random(index.size) < .5
        energy[index] = np.where(warm, rng.exponential(inputs["warm"], index.size), floor) + floor
        out = (x[index] < 0) | (x[index] > fuel)
        kind[index[out]] = 1
    birth(who)
    alive = np.ones(walkers, bool)
    edge = np.inf if coat is None else coat
    for _ in range(400*cycles):
        live = np.flatnonzero(alive)
        if not live.size:
            break
        inside = (x[live] >= 0) & (x[live] <= fuel) if coat is not None else np.ones(live.size, bool)
        k, e = kind[live], energy[live]
        mass = np.where(k == 1, 3.016, 2.014) + .11
        # target of the next collision: in the fuel half deuterium, half tritium; in the coat, tritium
        def sigma(length, other):
            wave2 = 2*(mass*other/(mass + other)*931.5e6)*e*other/(mass + other)/1.9733e-5**2
            return 4*np.pi*length**2/(1 + wave2*length**2)
        on_t = sigma(np.where(k == 1, inputs["a_tt"], inputs["a_td"]), 3.016)
        on_d = sigma(np.where(k == 1, inputs["a_td"], inputs["a_dd"]), 2.014)
        total = np.where(inside, .5*(on_t + on_d), on_t)*n
        speed = 2.998e8*np.sqrt(2*e/(mass*931.5e6))                              # micrometres per ns = m/s * 1e-3
        speed = speed*1e-3*1e3                                                   # micrometres per microsecond
        collide = total*speed
        change = np.where(k == 0, np.where(inside, transfer, 2*transfer), np.where(inside, form, 3.*DENSITY))
        rate = collide + change + DECAY
        time = rng.exponential(1/rate)
        cosine = rng.uniform(-1, 1, live.size)
        new = x[live] + cosine*speed*time
        if coat is not None:                     # stop at a boundary and draw again from there
            old = x[live]
            low, high = np.where(inside, 0., np.where(old < 0, -edge, fuel)), np.where(inside, fuel, np.where(old < 0, 0., fuel + edge))
            hit = (new < low) | (new > high)
            moved = np.where(new < low, low - 1e-6, np.where(new > high, high + 1e-6, new))
            x[live] = moved
            gone = hit & ((moved < -edge) | (moved > fuel + edge))
            fate["escape"] += int(gone.sum())
            alive[live[gone]] = False
        else:
            hit = np.zeros(live.size, bool)
        act = ~hit
        pick = rng.random(live.size)*rate
        dead = act & (pick < DECAY)
        fate["decay"] += int(dead.sum())
        alive[live[dead]] = False
        react = act & ~dead & (pick < DECAY + change)
        swap = live[react & (k == 0)]
        kind[swap] = 1
        energy[swap] = 19.
        lost = react & (k == 1) & ~inside
        fate["coat"] += int(lost.sum())
        alive[live[lost]] = False
        fuse = live[react & (k == 1) & inside]
        fused[fuse] += 1
        stuck = rng.random(fuse.size) < stick
        saved = rng.random(fuse.size) < back
        end = stuck & ~saved
        fate["stuck"] += int(end.sum())
        alive[fuse[end]] = False
        again = fuse[~end]
        if coat is not None:
            moved = stuck[~end]
            x[again] += rng.normal(0, .3, again.size)
            x[again[moved]] = rng.uniform(-edge, fuel + edge, moved.sum())
            outside = (x[again] < -edge) | (x[again] > fuel + edge)
            fate["escape"] += int(outside.sum())
            alive[again[outside]] = False
            again = again[~outside]
        birth(again)
        bounce = act & ~dead & ~react
        if bounce.any():
            i = live[bounce]
            tritium = rng.random(i.size) < np.where(inside[bounce], on_t[bounce]/(on_t + on_d)[bounce], 1.)
            other, m = np.where(tritium, 3.016, 2.014), mass[bounce]
            keep = (m*m + other*other + 2*m*other*rng.uniform(-1, 1, i.size))/(m + other)**2
            energy[i] = np.maximum(energy[i]*keep, floor)
    share = {name: value/walkers for name, value in fate.items()}
    return float(fused.mean()), float(fused.std()/walkers**.5), share


def cross(energy, path, table, rng=None, constant=0.):
    """Pass matter: path in micrometres of dense fuel. Returns energy left, and where the muon was freed (or nan)."""
    parts = 12
    step = path/parts*DENSITY*ATOMS*1e-4
    freed = np.full(energy.size, np.nan)
    at = np.zeros(energy.size)
    e = energy.copy()
    for part in range(parts):
        moving = e > .006
        half = np.where(moving, e - .5*step*np.interp(np.log(np.maximum(e, .005)), LOG, table), 0)
        half = np.maximum(half, .005)
        if constant:
            chance = 1 - np.exp(-constant*np.interp(np.log(half), LOG, FREE)*step)
            hit = moving & np.isnan(freed) & (rng.random(e.size) < chance)
            freed[hit] = (part + rng.random(hit.sum()))/parts
            at[hit] = half[hit]
        going = np.isnan(freed)
        e = np.where(going & moving, e - step*np.interp(np.log(half), LOG, table), e)
        e = np.maximum(e, 0.)
    return e, freed, at


def flight(sheet, gap, field, tesla, constant, rng, ions=1500, length=200., radius=60., detune=0.):
    """Part of stuck muons that end again in a sheet, and what the field spends. sheet um, gap cm, field MV/m."""
    c = 2.998e4
    turn = 89.8755*tesla/MASS_ION*(1 + detune)              # radians per microsecond x 1e0 (q B / m)
    turn = turn*1e3
    phase = rng.uniform(0, 2*np.pi, ions)
    pos = np.column_stack([np.zeros(ions), np.zeros(ions), rng.uniform(-length/2, length/2, ions)])
    pos[:, 0] = rng.integers(-3, 4, ions)*gap
    way = rng.normal(size=(ions, 3))
    way /= np.linalg.norm(way, axis=1)[:, None]
    inside = rng.random(ions)*sheet
    first = np.where(way[:, 0] > 0, sheet - inside, inside)/np.maximum(np.abs(way[:, 0]), 1e-3)
    left, freed, at = cross(np.full(ions, START), first, S_ION, rng, constant)
    work = np.zeros(ions)
    result = np.zeros(ions, int)                             # 1 returned, 2 ion stopped, 3 left the machine, 4 decayed
    clock = np.zeros(ions)
    muon = ~np.isnan(freed)
    depth = np.where(muon, (1 - np.nan_to_num(freed))*first*np.abs(way[:, 0]), 0)
    result[~muon & (left < .02)] = 2
    speed = np.where(muon, c*np.sqrt(2*np.maximum(at, 1e-3)/MASS_ION), c*np.sqrt(2*np.maximum(left, 1e-9)/MASS_ION))
    vel = way*speed[:, None]
    fresh = muon.copy()                                      # the muon still has to leave the sheet where it was freed

    def leave(index):
        """A muon freed inside a sheet: stops there or leaves with less energy."""
        s = np.linalg.norm(vel[index], axis=1)
        e = .5*MASS_MUON*(s/c)**2
        path = depth[index]/np.maximum(np.abs(vel[index, 0])/s, 1e-3)
        e2, _, _ = cross(e, path, S_MUON)
        result[index[e2 < .006]] = 1
        vel[index] *= (np.sqrt(np.maximum(e2, 1e-9)/e))[:, None]
    leave(np.flatnonzero(fresh))
    for kind, mass, charge, table in (("ion", MASS_ION, 1, S_ION), ("muon", MASS_MUON, -1, S_MUON)):
        spin = charge*89.8755*tesla/mass*1e3                 # signed cyclotron rate, rad/us
        dt = .06/abs(spin) if kind == "ion" else .15/abs(spin)
        kick = charge*field*1e-2*c*c/mass*dt                 # MV/m -> MV/cm; cm/us per step
        half = np.tan(spin*dt/2)
        for _ in range(60000):
            live = np.flatnonzero((result == 0) & (muon == (kind == "muon")))
            if not live.size:
                break
            t = clock[live] + dt/2
            angle = -turn*t + phase[live]                    # turns with the ion
            push = kick/2*np.column_stack([np.cos(angle), np.sin(angle)])
            v = vel[live].copy()
            before = (v**2).sum(1)
            v[:, :2] += push
            a = np.column_stack([v[:, 0] + v[:, 1]*half, v[:, 1] - v[:, 0]*half])
            f = 2*half/(1 + half*half)
            v[:, :2] += np.column_stack([a[:, 1]*f, -a[:, 0]*f])
            v[:, :2] += push
            work[live] += .5*mass*((v**2).sum(1) - before)/c/c
            old = pos[live, 0]
            new = pos[live] + v*dt
            crossed = np.floor(old/gap + 1e-9*np.sign(v[:, 0])) != np.floor(new[:, 0]/gap + 1e-9*np.sign(v[:, 0]))
            pos[live], vel[live] = new, v
            clock[live] += dt
            out = (np.abs(new[:, 2]) > length/2) | (np.hypot(new[:, 0], new[:, 1]) > radius)
            result[live[out]] = 3
            died = rng.random(live.size) < DECAY*dt
            result[live[died & (result[live] == 0)]] = 4
            hit = live[crossed & (result[live] == 0)]
            if hit.size:
                s = np.linalg.norm(vel[hit], axis=1)
                e = .5*mass*(s/c)**2
                path = np.minimum(sheet/np.maximum(np.abs(vel[hit, 0])/s, 1e-4), 1e5)
                if kind == "ion":
                    e2, freed, at = cross(e, path, table, rng, constant)
                    got = ~np.isnan(freed)
                    vel[hit] *= np.sqrt(np.where(got, at, np.maximum(e2, 1e-9))/e)[:, None]
                    result[hit[~got & (e2 < .02)]] = 2
                    new_muon = hit[got]
                    depth[new_muon] = (1 - freed[got])*sheet
                    muon[new_muon] = True
                    if new_muon.size:
                        leave(new_muon)
                else:
                    e2, _, _ = cross(e, path, table)
                    result[hit[e2 < .006]] = 1
                    vel[hit] *= np.sqrt(np.maximum(e2, 1e-9)/e)[:, None]
    share = {name: float((result == code).mean()) for code, name in enumerate(("unfinished", "returned", "ion stopped", "left", "decayed"))}
    return share, float(work.mean())


if __name__ == "__main__":
    rng = np.random.default_rng(1)
    k = constant_for(BRANCHES["theory"])
    print("plain fuel:", wander(1e9, None, rng, stick=STICKING, back=BRANCHES["theory"]))
    print("one thick block (should recover 0.35):", flight(5000., 1., 0., 5., k, rng))
    for coat in (.01, 2., 5., 15.):
        print("coat", coat, wander(60., coat, rng, stick=STICKING, back=1.))
    for field in (0., 3., 10.):
        print("field", field, flight(80., 3., field, 5., k, rng))
