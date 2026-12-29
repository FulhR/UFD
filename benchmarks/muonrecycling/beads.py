"""Frozen beads (or wires along the magnetic field) of fuel in vacuum, with a rotating electric field.

leak(): part of the muonic atoms that leave a bead in each cycle.   flight(): fate of the ion with the stuck muon.
"""
import json
import sys

import numpy as np

from .ion import ATOMS, BRANCHES, MASS_ION, MASS_MUON, START, constant_for
from .sheets import BASE, DECAY, DENSITY, S_ION, S_MUON, STICKING, cross


def leak(size, rng, shape="bead", walkers=400, cycles=150, inputs=BASE):
    """Atoms lost through the surface in each cycle. size: diameter in micrometres. Chains of 150 cycles, as atoms near the surface go first."""
    n = DENSITY*ATOMS*1e-4
    transfer = 280.*DENSITY*.5
    form = 1/(1/inputs["cycle"] - .5*.19/transfer)
    floor = 1.5*8.617e-5*inputs["kelvin"]
    q = 3 if shape == "bead" else 2
    x = rng.normal(size=(walkers, q))
    x *= (rng.random(walkers)**(1/q)/np.linalg.norm(x, axis=1))[:, None]*size/2
    done = np.zeros(walkers, int)
    alive = np.ones(walkers, bool)
    kind = (rng.random(walkers) > .095).astype(int)
    warm = lambda m: np.where(rng.random(m) < .5, rng.exponential(inputs["warm"], m), 0.) + floor
    energy = warm(walkers)
    lost = finished = 0
    while alive.any():
        i = np.flatnonzero(alive)
        k, e = kind[i], energy[i]
        mass = np.where(k == 1, 3.126, 2.124)

        def sigma(length, other):
            wave2 = 2*(mass*other/(mass + other)*931.5e6)*e*other/(mass + other)/1.9733e-5**2
            return 4*np.pi*length**2/(1 + wave2*length**2)
        on_t = sigma(np.where(k == 1, inputs["a_tt"], inputs["a_td"]), 3.016)
        on_d = sigma(np.where(k == 1, inputs["a_td"], inputs["a_dd"]), 2.014)
        speed = 2.998e8*np.sqrt(2*e/(mass*931.5e6))
        collide = .5*(on_t + on_d)*n*speed
        change = np.where(k == 0, transfer, form)
        way = rng.normal(size=(i.size, 3))
        way /= np.linalg.norm(way, axis=1)[:, None]
        x[i] += way[:, :q]*(speed*rng.exponential(1/(collide + change)))[:, None]
        out = np.linalg.norm(x[i], axis=1) > size/2
        lost += int(out.sum())
        alive[i[out]] = False
        react = ~out & (rng.random(i.size)*(collide + change) < change)
        swap = i[react & (k == 0)]
        kind[swap], energy[swap] = 1, 19.
        fuse = i[react & (k == 1)]
        finished += fuse.size
        done[fuse] += 1
        alive[fuse[done[fuse] >= cycles]] = False
        kind[fuse] = rng.random(fuse.size) > .095
        energy[fuse] = warm(fuse.size)
        x[fuse] += rng.normal(0, .3, (fuse.size, q))
        hit = ~out & ~react
        j = i[hit]
        other = np.where(rng.random(j.size) < (on_t/(on_t + on_d))[hit], 3.016, 2.014)
        m = mass[hit]
        energy[j] = np.maximum(energy[j]*(m*m + other*other + 2*m*other*rng.uniform(-1, 1, j.size))/(m + other)**2, floor)
    return lost/max(finished + lost, 1)


def flight(size, fill, field, tesla, constant, rng, ions=1500, shape="bead", length=1000., radius=150., drag=1., detune=0.):
    """Fate of the stuck muon. size in um, fill: part of the volume, field in MV/m, length and radius in cm."""
    c = 2.998e4
    q = 3 if shape == "bead" else 2
    s_ion, s_muon = S_ION*drag, S_MUON*drag
    turn = 89.8755e3*tesla/MASS_ION*(1 + detune)
    phase = rng.uniform(0, 2*np.pi, ions)
    pos = np.zeros((ions, 3))
    pos[:, :2] = rng.uniform(-radius/3, radius/3, (ions, 2))
    pos[:, 2] = rng.uniform(-length/2, length/2, ions)
    way = rng.normal(size=(ions, 3))
    way /= np.linalg.norm(way, axis=1)[:, None]

    def exit_path(direction):
        """Way out from a point drawn at random in the volume."""
        m = len(direction)
        x = rng.normal(size=(m, q))
        x *= (rng.random(m)**(1/q)/np.linalg.norm(x, axis=1))[:, None]*size/2
        u = direction[:, :q]
        a, b, r = np.maximum((u*u).sum(1), 1e-9), (x*u).sum(1), (x*x).sum(1) - size**2/4
        return np.minimum((-b + np.sqrt(b*b - a*r))/a, 1e5)

    def chord(direction):
        """Way through a bead met by chance."""
        if q == 3:
            return size*np.sqrt(rng.random(len(direction)))
        flat = np.maximum(np.sqrt((direction[:, :2]**2).sum(1)), 1e-4)
        return np.minimum(size*np.sqrt(1 - rng.random(len(direction))**2)/flat, 1e5)

    result, muon = np.zeros(ions, int), np.zeros(ions, bool)
    work, clock = np.zeros(ions), np.zeros(ions)
    speed = np.full(ions, c*np.sqrt(2*START/MASS_ION))
    vel = way*speed[:, None]

    def through(index, path, is_ion):
        s = np.linalg.norm(vel[index], axis=1)
        mass = MASS_ION if is_ion else MASS_MUON
        e = .5*mass*(s/c)**2
        if not is_ion:
            e2, _, _ = cross(e, path, s_muon)
            result[index[e2 < .006]] = 1
            vel[index] *= np.sqrt(np.maximum(e2, 1e-9)/e)[:, None]
            return
        e2, freed, at = cross(e, path, s_ion, rng, constant)
        got = ~np.isnan(freed)
        result[index[~got & (e2 < .02)]] = 2
        vel[index] *= np.sqrt(np.where(got, at, np.maximum(e2, 1e-9))/e)[:, None]
        new = index[got]
        if new.size:
            muon[new] = True
            through(new, (1 - freed[got])*path[got], False)
    everyone = np.arange(ions)
    through(everyone, exit_path(way), True)
    born = np.bincount(result, minlength=5)/ions
    for is_ion, mass, charge in ((True, MASS_ION, 1), (False, MASS_MUON, -1)):
        spin = charge*89.8755e3*tesla/mass
        dt = (.05 if is_ion else .15)/abs(spin)
        kick, half = charge*field*1e-2*c*c/mass*dt, np.tan(spin*dt/2)
        for _ in range(60000):
            i = np.flatnonzero((result == 0) & (muon != is_ion))
            if not i.size:
                break
            angle = -turn*(clock[i] + dt/2) + phase[i]
            push = kick/2*np.column_stack([np.cos(angle), np.sin(angle)])
            v = vel[i].copy()
            before = (v**2).sum(1)
            v[:, :2] += push
            a = np.column_stack([v[:, 0] + v[:, 1]*half, v[:, 1] - v[:, 0]*half])
            v[:, :2] += np.column_stack([a[:, 1], -a[:, 0]])*2*half/(1 + half*half) + push
            after = (v**2).sum(1)
            work[i] += .5*mass*(after - before)/c/c
            pos[i] += v*dt
            vel[i] = v
            clock[i] += dt
            out = (np.abs(pos[i, 2]) > length/2) | (np.hypot(pos[i, 0], pos[i, 1]) > radius)
            result[i[out]] = 3
            died = (rng.random(i.size) < DECAY*dt) & ~out
            result[i[died]] = 4
            across = np.sqrt(after) if q == 3 else np.sqrt((v[:, :2]**2).sum(1))
            free = size*1e-4*(2/3 if q == 3 else np.pi/4)/fill
            met = i[~out & ~died & (rng.random(i.size) < 1 - np.exp(-across*dt/free))]
            if met.size:
                through(met, chord(vel[met]/np.linalg.norm(vel[met], axis=1)[:, None]), is_ion)
    share = {name: float((result == code).mean()) for code, name in enumerate(("unfinished", "returned", "stopped", "left", "decayed"))}
    share.update(stopped_at_birth=float(born[2]), MeV=float(work.mean()), microseconds=float(clock.mean()))
    return share


def fusions(size, fill, field, tesla, rng, branch="theory", shape="bead", inputs=BASE, sticking=STICKING, part=None, ions=1500,
            drag=1., walkers=400, **machine):
    constant = constant_for(BRANCHES[branch] if part is None else part)
    away = leak(size, rng, shape, walkers, inputs=inputs)
    fate = flight(size, fill, field, tesla, constant, rng, ions, shape, drag=drag, **machine)
    return dict(fusions=1/(DECAY/inputs["cycle"] + away + sticking*(1 - fate["returned"])), leak=away, **fate)


if __name__ == "__main__":
    seed, trials, path = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    rng = np.random.default_rng(seed)
    for _ in range(trials):
        shape = str(rng.choice(["bead", "wire"]))
        size = float(np.exp(rng.uniform(np.log(120), np.log(500))))
        fill = float(np.exp(rng.uniform(np.log(1e-4), np.log(3e-3))))
        field, tesla = float(rng.uniform(5, 10)), float(rng.uniform(3, 10))
        detune = float(rng.choice([0., rng.uniform(-.1, .1)]))
        out = fusions(size, fill, field, tesla, rng, shape=shape, ions=200, walkers=120, length=2000., radius=300., detune=detune)
        with open(path, "a") as handle:
            handle.write(json.dumps(dict(shape=shape, size=size, fill=fill, field=field, tesla=tesla, detune=detune, **out)) + "\n")
