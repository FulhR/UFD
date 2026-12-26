"""Collecting positrons: target and magnet of a positron source. See POSITRON_SOURCE.md.

python -m benchmarks.positronsource limits                 conductor, peak field and stress of the stored magnets
python -m benchmarks.positronsource shower MAGNET FIRST N  make N batches of particles in the true field of a magnet
python -m benchmarks.positronsource quick MAGNET N         accepted positrons with the tracker of this file
python -m benchmarks.positronsource rftrack MAGNET N       the same with CERN's RF-Track
python -m benchmarks.positronsource position disk|cone MM   published coils with the target exit at MM from their centre, in both trackers
python -m benchmarks.positronsource report                 compare the magnets from the stored counts
python -m benchmarks.positronsource search free|one SEED   search a magnet with the corrected tracker, after `uniform`; the original search used the first one
python -m benchmarks.positronsource uniform B              make the particles of the search in a uniform field of B = 3, 6 ... 21 T

Lengths in mm, fields in T, momenta in MeV/c. z = 0 is the exit face of the target, and the beam goes towards positive z.
A coil is (start, inner radius, thickness, length, current density divided by J0). Needs NumPy, SciPy and Numba. Showers need
geant4_pybind and the Geant4 data. RF-Track is the PyPI package RF_Track, with its own licence. Batches go to the folder in UFD_POSITRONS.
"""
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
from scipy.special import ellipe, ellipk

DATA = Path(__file__).with_name("positronsource")
WORK = Path(os.environ.get("UFD_POSITRONS", "/tmp/ufd-positrons"))
MASS, LIGHT = 0.51099895, 299.792458  # MeV, mm/ns
J0 = 743.6888274796327  # A/mm2 in the published coils, scaled so that they give their 15.2 T at the centre
CAPTURE = 0.5  # uniform field of the linac solenoid
BATCH = 250  # electrons per batch
DISK = [(17.5, 20.0, 20.0)]
CONE = [(25.0, 1.8, 0.6)]  # published target: length, radius at the entrance and at the exit, and optionally the radii of a hole; radius 0 is a gap
FINAL, SPREAD, WINDOW, FREQUENCY, GRADIENT = 1540.0, 0.038, 16.7, 2.0, 13.3  # MeV, share, mm, GHz, MV/m
BORE, APERTURE, CRYOSTAT = 30.0, 30.0, 68.0


def magnets():
    return json.loads((DATA / "magnets.json").read_text())


# Field of the coils -------------------------------------------------------------------------------------------------

def loop(r, z, radius, centre, current):
    """Radial and axial field of a circular loop."""
    d = z - centre
    a, c = (radius + r) ** 2 + d * d, (radius - r) ** 2 + d * d
    k = 4 * radius * r / a
    first, second = ellipk(k), ellipe(k)
    scale = 4e-4 * np.pi * current / (2 * np.pi * np.sqrt(a))
    axial = scale * (first + (radius**2 - r * r - d * d) / c * second)
    radial = np.where(r > 1e-9, scale * d / np.maximum(r, 1e-9) * (-first + (radius**2 + r * r + d * d) / c * second), 0)
    return radial, axial


def field(coils, r, z, cell=16.0):
    """Field at points of the bore. Each coil becomes Gauss-weighted loops no further apart than the cell."""
    radial = np.full(np.broadcast(r, z).shape, 0.0)
    axial = np.full(radial.shape, CAPTURE)
    for start, inner, thick, length, share in coils:
        x, w = np.polynomial.legendre.leggauss(max(3, math.ceil(thick / cell) + 1))
        y, v = np.polynomial.legendre.leggauss(max(3, math.ceil(length / cell) + 1))
        for xi, wi in zip(x, w):
            for yi, vi in zip(y, v):
                br, bz = loop(r, z, inner + thick * (1 + xi) / 2, start + length * (1 + yi) / 2, share * J0 * thick * length * wi * vi / 4)
                radial += br
                axial += bz
    return radial, axial


def limits(coils, cell=4.0):
    """Conductor (published coils = 1), peak field on the conductor and largest J x B x r in MPa, the hoop stress of a free turn."""
    radii, heights, density = [], [], []
    for start, inner, thick, length, share in coils:
        for u in (0, 0.33, 0.67, 1):
            for v in np.linspace(0, 1, max(3, int(length // 20) + 2) | 1):
                radii.append(inner + thick * u)
                heights.append(start + length * v)
                density.append(share * J0)
    r, z = np.array(radii)[:, None], np.array(heights)[:, None] + 1e-6
    radius, centre, current, section = [], [], [], []
    for start, inner, thick, length, share in coils:
        n, m = math.ceil(thick / cell), math.ceil(length / cell)
        for i in range(n):
            for k in range(m):
                radius.append(inner + thick * (i + 0.5) / n)
                centre.append(start + length * (k + 0.5) / m)
                section.append(thick * length / n / m)
                current.append(share * J0 * section[-1])
    # A loop has a finite section: inside it the field falls to zero instead of growing without limit.
    inside = np.minimum(1, ((r - radius) ** 2 + (z - centre) ** 2) * math.pi / np.array(section))
    br, bz = loop(r, z, np.array(radius), np.array(centre), np.array(current))
    br, bz = (br * inside).sum(1), (bz * inside).sum(1) + CAPTURE
    used = sum(((a + t) ** 2 - a * a) * length * abs(share) for _, a, t, length, share in coils) / (5 * (109.5**2 - 61**2) * 12)
    return used, float(np.hypot(br, bz).max()), float((np.array(density) * bz * r[:, 0]).max()) / 1000


# Particles ----------------------------------------------------------------------------------------------------------

def data_variables():
    """Point Geant4 to data packages unpacked below G4PK, for example those of conda-forge."""
    root = Path(os.environ["G4PK"])
    names = dict(G4LEDATA="EMLOW*", G4ABLADATA="ABLA*", G4ENSDFSTATEDATA="ENSDFSTATE*", G4PARTICLEXSDATA="*PARTICLEXS*",
                 G4LEVELGAMMADATA="*hotonEvaporation*", G4INCLDATA="INCL*", G4SAIDXSDATA="*SAIDDATA*", G4RADIOACTIVEDATA="*adioactiveDecay*",
                 G4PIIDATA="PII*", G4NEUTRONHPDATA="-", G4REALSURFACEDATA="-", G4CHANNELINGDATA="-", G4NUDEXLIBDATA="-", G4URRPTDATA="-")
    for name, pattern in names.items():
        found = sorted(root.glob(f"*/share/Geant4/data/{pattern}"))
        os.environ.setdefault(name, str(found[0]) if found else "/nonexistent")


def shower(coils, seed, electrons=BATCH, target=CONE, spot=0.5, energy=6000.0, option=0):
    """Positrons at the exit face of a tungsten target, in the field of the coils or in a uniform one: x, y, px, py, pz, t in ns. One call per process."""
    data_variables()
    import random

    import geant4_pybind as g

    depth = sum(part[0] for part in target)
    axis = np.linspace(-45, 20, 66)
    bz = np.full(66, coils) if isinstance(coils, float) else field(coils, np.zeros(66), axis)[1]
    slope = np.gradient(bz, axis)
    bend = np.gradient(slope, axis).tolist()
    bz, slope = bz.tolist(), slope.tolist()
    found, keep = [], []
    vector = g.G4ThreeVector

    class Field(g.G4MagneticField):
        def GetFieldValue(self, point, *out):
            u = point[2] - depth / 2 + 45
            i = min(max(int(u), 0), 64)
            f, r2 = u - i, point[0] ** 2 + point[1] ** 2
            side = -0.5 * (slope[i] * (1 - f) + slope[i + 1] * f)
            value = [side * point[0] * g.tesla, side * point[1] * g.tesla, (bz[i] * (1 - f) + bz[i + 1] * f - r2 / 4 * bend[i]) * g.tesla]
            if out:
                for k in range(3):
                    out[0][k] = value[k]
            return value

    class Plane(g.G4VSensitiveDetector):
        def __init__(self, name, wanted):
            super().__init__(name)
            self.wanted = wanted

        def ProcessHits(self, step, history):
            track = step.GetTrack()
            if self.wanted and track.GetDefinition().GetParticleName() == "e+":
                p, q = track.GetPosition(), track.GetMomentum()
                found.append((p.x, p.y, q.x, q.y, q.z, track.GetGlobalTime()))
            track.SetTrackStatus(g.fStopAndKill)
            return True

    class Setup(g.G4VUserDetectorConstruction):
        def Construct(self):
            nist = g.G4NistManager.Instance()
            empty, tungsten = nist.FindOrBuildMaterial("G4_Galactic"), nist.FindOrBuildMaterial("G4_W")

            def tube(name, outer, length):
                return g.G4LogicalVolume(g.G4Tubs(name, 0, outer, length / 2, 0, g.twopi), empty, name)

            def place(z, volume, mother, name):
                keep.append(g.G4PVPlacement(None, vector(0, 0, z), volume, name, mother, False, 0))

            self.world = g.G4LogicalVolume(g.G4Box("world", 100, 100, depth / 2 + 50), empty, "world")
            world = g.G4PVPlacement(None, vector(), self.world, "world", None, False, 0)
            around = tube("around", 40, depth + 4)
            self.steps = g.G4UserLimits(20, 1e12, 1.5, 0.0, 0.0)
            around.SetUserLimits(self.steps)
            place(-2, around, self.world, "around")
            self.exit = tube("exit", 40, 0.02)
            place(depth / 2 + 0.01, self.exit, self.world, "exit")
            z = -depth / 2 + 2
            for i, (length, first, last, *hole) in enumerate(target):
                near, far = hole or (0, 0)
                if first > 0:
                    piece = g.G4LogicalVolume(g.G4Cons(f"p{i}", near, first, far, last, length / 2, 0, g.twopi), tungsten, f"p{i}")
                    place(z + length / 2, piece, around, f"p{i}")
                z += length
            return world

        def ConstructSDandField(self):
            self.lost, self.good = Plane("lost", False), Plane("good", True)
            for plane, volume in ((self.lost, self.world), (self.good, self.exit)):
                g.G4SDManager.GetSDMpointer().AddNewDetector(plane)
                volume.SetSensitiveDetector(plane)
            manager = g.G4TransportationManager.GetTransportationManager().GetFieldManager()
            manager.SetDeltaIntersection(0.02)
            manager.SetDeltaOneStep(0.02)
            manager.SetMinimumEpsilonStep(1e-4)
            manager.SetMaximumEpsilonStep(1e-3)
            self.field = Field()
            self.equation = g.G4Mag_UsualEqRhs(self.field)
            self.stepper = g.G4ClassicalRK4(self.equation)
            self.finder = g.G4ChordFinder(self.field, 0.01, self.stepper)
            manager.SetDetectorField(self.field)
            manager.SetChordFinder(self.finder)

    dice = random.Random(seed)

    class Beam(g.G4VUserPrimaryGeneratorAction):
        def __init__(self):
            super().__init__()
            self.gun = g.G4ParticleGun(1)
            self.gun.SetParticleDefinition(g.G4ParticleTable.GetParticleTable().FindParticle("e-"))
            self.gun.SetParticleMomentumDirection(vector(0, 0, 1))
            self.gun.SetParticleEnergy(energy)

        def GeneratePrimaries(self, event):
            self.gun.SetParticlePosition(vector(dice.gauss(0, spot), dice.gauss(0, spot), -depth / 2 - 1))
            self.gun.GeneratePrimaryVertex(event)

    class Actions(g.G4VUserActionInitialization):
        def Build(self):
            self.SetUserAction(Beam())

    class Physics(g.G4VModularPhysicsList):
        def __init__(self):
            super().__init__()
            self.RegisterPhysics(g.G4EmStandardPhysics_option4() if option == 4 else g.G4EmStandardPhysics())
            limiter = g.G4StepLimiterPhysics()
            limiter.SetApplyToAll(True)
            self.RegisterPhysics(limiter)

    run = g.G4RunManager()
    g.G4Random.setTheSeed(seed + 1)
    keep += [Setup(), Physics(), Actions(), run]
    for part in keep[-4:-1]:
        run.SetUserInitialization(part)
    run.Initialize()
    run.BeamOn(electrons)
    return np.array(found)


# Two trackers: from the target to 1.54 GeV ---------------------------------------------------------------------------

def quick_tracker():
    import numba

    @numba.njit(cache=True, fastmath=True)
    def push(h, br, bz, step, bore, aperture, end, dr, dz, z0):
        """Boris steps through the field map. Keeps position, momentum and delay behind light."""
        out, count = np.empty((len(h), 7)), 0
        for i in range(len(h)):
            x, y, px, py, pz, t = h[i, :6]
            p = math.sqrt(px * px + py * py + pz * pz)
            speed = p / math.sqrt(p * p + MASS * MASS)
            u, v, w, z, path = px / p, py / p, pz / p, 0.0, 0.0
            f = 0.299792458 * step / p / 2
            for _ in range(int(8 * end / step)):
                x, y, z = x + u * step / 2, y + v * step / 2, z + w * step / 2
                r = math.sqrt(x * x + y * y)
                if r >= bore or z < -2:
                    break
                a = r / dr
                ia = min(int(a), br.shape[0] - 2)
                a -= ia
                b = (z - z0) / dz
                ib = min(max(int(b), 0), br.shape[1] - 2)
                b -= ib
                k00, k01, k10, k11 = (1 - a) * (1 - b), (1 - a) * b, a * (1 - b), a * b
                side = k00 * br[ia, ib] + k01 * br[ia, ib + 1] + k10 * br[ia + 1, ib] + k11 * br[ia + 1, ib + 1]
                tz = (k00 * bz[ia, ib] + k01 * bz[ia, ib + 1] + k10 * bz[ia + 1, ib] + k11 * bz[ia + 1, ib + 1]) * f
                tx, ty = (side * x / r * f, side * y / r * f) if r > 0 else (0.0, 0.0)
                qx, qy, qz = u + v * tz - w * ty, v + w * tx - u * tz, w + u * ty - v * tx
                s = 2 / (1 + tx * tx + ty * ty + tz * tz)
                u, v, w = u + s * (qy * tz - qz * ty), v + s * (qz * tx - qx * tz), w + s * (qx * ty - qy * tx)
                x, y, z = x + u * step / 2, y + v * step / 2, z + w * step / 2
                path += step
                if z >= end:
                    if x * x + y * y < aperture * aperture:
                        out[count] = (x, y, u * p, v * p, w * p, t * 299.792458 + path / speed - z, h[i, 6])
                        count += 1
                    break
        return out[:count]

    @numba.njit(cache=True, fastmath=True)
    def accelerate(side, along, delay, gradient, wave, phase):
        """Energy, cosine of the phase and delay after 200 MV of constant gradient. Later the delay hardly changes."""
        out = np.zeros((len(side), 3))
        for i in range(len(side)):
            p, t, m2 = along[i], delay[i], side[i] ** 2 + MASS * MASS
            good = True
            for _ in range(int(200 / gradient / 0.02)):
                e = math.sqrt(p * p + m2)
                p += gradient * 2e-2 * math.cos(wave * t + phase) * e / p
                if p <= 0.05:
                    good = False
                    break
                t += (math.sqrt(p * p + m2) / p - 1) * 20
            if good:
                out[i] = math.sqrt(p * p + m2), math.cos(wave * t + phase), t
        return out

    return push, accelerate


def window(energy, cosine, delay, group, setting=None, width=WINDOW):
    """Choose the final gain and the time window, or use a given choice. Returns the count of each group and the choice."""
    if setting is None:
        crest = energy[cosine > 0.95]
        best = (0, None)
        if len(crest) < 10:
            return 0, None
        for scale in (1, 1.02, 1.04):
            gain = (FINAL - np.median(crest)) * scale
            t = np.sort(delay[abs(energy + gain * cosine - FINAL) < SPREAD * FINAL])
            if len(t):
                count = np.searchsorted(t, t + width, "right") - np.arange(len(t))
                best = max(best, (int(count.max()), (float(gain), float(t[count.argmax()]))), key=lambda b: b[0])
        return best
    gain, first = setting
    good = (abs(energy + gain * cosine - FINAL) < SPREAD * FINAL) & (delay >= first) & (delay <= first + width)
    return group[good], setting


def quick(coils, linac, h, step=1.0, gradient=GRADIENT, width=WINDOW, bore=BORE, aperture=APERTURE):
    """Group of every accepted positron. h has a seventh column with the group."""
    push, accelerate = quick_tracker()
    r, z = np.linspace(0, 36, 19), np.arange(-3, 403.01, 2)
    q = push(h, *field(coils, *np.meshgrid(r, z, indexing="ij")), step, bore, aperture, float(linac), r[1], 2.0, -3.0)
    curl, side = 0.299792458 * CAPTURE, np.hypot(q[:, 2], q[:, 3])
    q = q[np.hypot(q[:, 0] + q[:, 3] / curl, q[:, 1] - q[:, 2] / curl) + side / curl < aperture]  # the whole circle fits
    side, wave = np.hypot(q[:, 2], q[:, 3]), 2 * np.pi * FREQUENCY / LIGHT

    def at(phase, q, side, setting=None):
        out = accelerate(side, q[:, 4], q[:, 5], gradient, wave, phase)
        ok = out[:, 0] > 0
        return window(out[ok, 0], out[ok, 1], out[ok, 2], q[ok, 6], setting, width)

    few = slice(None, None, max(1, len(q) // 3000))
    turn = 2 * np.pi / 36
    rough = max(range(36), key=lambda k: at(k * turn, q[few], side[few])[0])
    phase = max(((rough + k / 2) * turn for k in (-1, 0, 1)), key=lambda p: at(p, q, side)[0])
    return at(phase, q, side, at(phase, q, side)[1])[0]


def rf_volume(coils, linac, phase, start, structures, bore, aperture):
    import RF_Track as rft

    v = rft.Volume()
    r, z = np.arange(0, 37.5, 1.0), np.arange(start, 1200.5, 1.0)
    br, bz = field(coils, *np.meshgrid(r, z))
    v.add(rft.Static_Magnetic_FieldMap_2d(br.copy(), bz.copy(), 1e-3, 1e-3, -1), 0, 0, 0, "entrance")

    def pipe(length, radius, at):
        part = rft.Drift(length)
        part.set_aperture(radius * 1e-3, radius * 1e-3, "circular")
        v.add(part, 0, 0, at, "entrance")

    at = (linac - start) * 1e-3
    if at > 0:
        pipe(at, bore, 0)
    cell = LIGHT / FREQUENCY / 3 * 1e-3
    for gradient in structures:
        part = rft.TW_Structure(gradient * 1e6, 0, FREQUENCY * 1e9, 2 * math.pi / 3, 60)
        part.set_aperture(aperture * 1e-3, aperture * 1e-3, "circular")
        part.set_t0(at * 1e3 + start)
        part.set_phid(float(phase))
        v.add(part, 0, 0, at, "entrance")
        at += 60 * cell
        pipe(0.2, aperture, at)
        at += 0.2
    end = (1200 - start) * 1e-3
    if at > end:
        rest = rft.Drift(at - end)
        rest.set_static_Bfield(0, 0, CAPTURE)
        v.add(rest, 0, 0, end, "entrance")
    v.set_s0(0.0)
    v.set_s1(at)
    v.dt_mm = 10.0 if structures else 1.0
    v.t_max_mm = at * 1e3 + start + 3000
    return v


def rf_entrance(coils, linac, h, bore=BORE):
    """RF-Track from the target to the linac. Returns its phase space."""
    import RF_Track as rft

    rft.cvar.number_of_threads = 1
    p = np.sqrt((h[:, 2:5] ** 2).sum(1))
    x = np.c_[h[:, 0], h[:, 2] / h[:, 4] * 1e3, h[:, 1], h[:, 3] / h[:, 4] * 1e3, h[:, 5] * LIGHT, p]
    return rf_volume(coils, linac, 0, 0, (), bore, bore).track(rft.Bunch6d(MASS, 1.0, 1.0, x)).get_phase_space("%x %xp %y %yp %t %Pc")


def rf_linac(coils, linac, entrance, phase, aperture=APERTURE, gradient=GRADIENT):
    """RF-Track through five travelling-wave structures of 3 m. Returns energy and time."""
    import RF_Track as rft

    v = rf_volume(coils, linac, phase, linac, (gradient,) * round(5 * GRADIENT / gradient), BORE, aperture)
    q = v.track(rft.Bunch6d(MASS, 1.0, 1.0, entrance)).get_phase_space("%t %Pc")
    return np.hypot(q[:, 1], MASS), q[:, 0]


def rf_choice(parts, setting=None, width=WINDOW):
    """The rest of the acceleration follows the wave: best crest, final gain and time window. parts holds (energy, time) of each group."""
    energy = np.concatenate([p[0] for p in parts])
    delay = np.concatenate([p[1] for p in parts])
    group = np.repeat(np.arange(len(parts)), [len(p[0]) for p in parts])
    wave, best = 2 * np.pi * FREQUENCY / LIGHT, (0, None, 0)
    if setting:
        crest, choice = setting
        return window(energy, np.cos(wave * (delay - crest)), delay, group, choice, width)[0]
    for crest in np.linspace(0, LIGHT / FREQUENCY, 48, endpoint=False):
        count, choice = window(energy, np.cos(wave * (delay - crest)), delay, group, None, width)
        best = max(best, (count, choice, crest), key=lambda b: b[0])
    return best[0], (best[2], best[1])


# Search -------------------------------------------------------------------------------------------------------------

RANGES = [(-200, 300), (61, 180), (4, 90), (5, 200), (-1, 1)]


class Magnet:
    """Problem for ufd_evolve: up to `most` coils and the start of the linac, with the resources of the published coils."""

    def __init__(self, value, most=5, conductor=1.0):
        self.value, self.most, self.conductor = value, most, conductor
        self.cap = limits(magnets()["published"]["coils"])

    def fix(self, linac, coils):
        out = [[min(max(v, lo), hi) for v, (lo, hi) in zip(c, RANGES)] for c in coils[: self.most]]
        out = [c for c in out if abs(c[4]) > 0.03] or [[-32, 61, 48.5, 64, 0.9]]
        extra = limits(out)[0] / self.conductor
        if extra > 1:
            for c in out:
                c[0] += c[3] * (1 - 1 / extra) / 2
                c[3] /= extra
        linac = min(max(linac, 100), 400)
        for c in out:
            c[0] = min(c[0], linac - CRYOSTAT - c[3])
        for _ in range(4):
            _, peak, stress = limits(out)
            if peak <= self.cap[1] and stress <= self.cap[2]:
                break
            share = min(0.997, (self.cap[1] - 0.55) / (peak - 0.5) if peak > self.cap[1] else 1, (self.cap[2] / stress) ** 0.5 * 0.998 if stress > self.cap[2] else 1)
            for c in out:
                c[4] *= share
        return round(linac), tuple(sorted(tuple(round(float(v), 3 if i == 4 else 1) for i, v in enumerate(c)) for c in out))

    def founders(self):
        for start, linac in ((-62, 250), (-107, 280)):
            yield self.fix(linac, [[start, 61, 48.5, 60, 1]]), "one solenoid like the published one"

    def founder(self, rng):
        return self.fix(rng.uniform(150, 350), [[rng.uniform(-150, 100), rng.uniform(61, 110), rng.uniform(8, 60), rng.uniform(10, 120), rng.choice([1, 1, 1, -1]) * rng.uniform(0.3, 1)] for _ in range(rng.randint(1, self.most))])

    def mutate(self, rng, genome):
        linac, coils = genome[0], [list(c) for c in genome[1]]
        kind, i, size = rng.random(), rng.randrange(len(coils)), rng.choice([0.3, 1])
        if kind < 0.6:
            for _ in range(rng.choice([1, 2, 3])):
                j = rng.randrange(5)
                coils[rng.randrange(len(coils))][j] += rng.gauss(0, size * [25, 12, 10, 20, 0.25][j])
            note = "reshape a coil"
        elif kind < 0.72:
            linac, note = linac + rng.gauss(0, size * 40), "move the linac"
        elif kind < 0.8:
            shift, note = rng.gauss(0, size * 30), "move the target"
            for c in coils:
                c[0] += shift
        elif kind < 0.92 and len(coils) < self.most:
            (start, inner, thick, length, share), f, note = coils[i], rng.uniform(0.3, 0.7), "split a coil"
            coils[i : i + 1] = [[start - rng.uniform(0, 15), inner, thick, length * f, share],
                                [start + length * f + rng.uniform(0, 15), inner, thick, length * (1 - f), share * rng.choice([1, 1, 0.6, -0.3])]]
        elif len(coils) > 1:
            coils.pop(i)
            note = "remove a coil"
        else:
            coils[0][3] *= rng.uniform(0.7, 1.3)
            note = "stretch"
        return self.fix(linac, coils), note

    def crossover(self, rng, a, b):
        return self.fix(rng.choice([a[0], b[0]]), [list(c) for c in a[1] + b[1] if rng.random() < 0.55]), "mix coils"

    def score(self, genome):
        coils = genome[1]
        for i, a in enumerate(coils):
            for b in coils[:i]:
                if a[0] < b[0] + b[3] and b[0] < a[0] + a[3] and a[1] < b[1] + b[2] and b[1] < a[1] + a[2]:
                    return math.inf
        _, peak, stress = limits(coils)
        if peak > self.cap[1] * 1.003 or stress > self.cap[2] * 1.005:
            return math.inf
        return -self.value(coils, float(genome[0]))


# Commands -----------------------------------------------------------------------------------------------------------

def load(name, batches):
    """Particles of several batches, with the batch number in the seventh column."""
    parts = [np.load(WORK / f"{name}-{k}.npy") for k in batches]
    return np.concatenate([np.c_[p, np.full(len(p), i)] for i, p in enumerate(parts)])


def summary(groups, batches):
    """Mean per electron, its statistical error and the count of each batch."""
    counts = np.bincount(np.asarray(groups, int), minlength=batches)
    return dict(mean=float(counts.mean() / BATCH), error=float(counts.std(ddof=1) / BATCH / math.sqrt(batches)), counts=counts.tolist())


def parallel(function, jobs):
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context

    with ProcessPoolExecutor(min(4, os.cpu_count() or 1), mp_context=get_context("spawn")) as pool:
        return list(pool.map(function, jobs))


def make(job):
    """One batch of showers in its own process, because Geant4 allows one run per process."""
    import subprocess

    name, k, option = job
    if not (WORK / f"{name}-{k}.npy").exists():
        subprocess.run([sys.executable, "-m", "benchmarks.positronsource", "batch", name, str(k), str(option)], check=True, stdout=subprocess.DEVNULL, timeout=600)
    return k


def shower_alone(coils, seed, target):
    """Particles of one shower, made in a process that ends with it."""
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        path = str(Path(folder) / "h.npy")
        code = f"import os, numpy; from benchmarks.positronsource import shower; numpy.save({path!r}, shower({coils!r}, {seed}, target={target!r})); os._exit(0)"
        subprocess.run([sys.executable, "-c", code], check=True, stdout=subprocess.DEVNULL, timeout=600)
        return np.load(path)


def positions(name):
    """Starts of the linac that every magnet may choose from."""
    magnet = magnets()[name.removesuffix("-option4")]
    last = max(c[0] + c[3] for c in magnet["coils"]) + CRYOSTAT
    return [linac for linac in (magnet["linac"] + d for d in (-20, 0, 20)) if linac >= last], magnet["coils"]


def quick_job(job):
    name, linac, batches, options = job
    return summary(quick(positions(name)[1], linac, load(name, batches), **options), len(batches))


def rf_tune(job):
    """Best phase for one start of the linac, on the tuning particles."""
    name, linac = job
    coils = positions(name)[1]
    entrance = [rf_entrance(coils, linac, load(name, [k])) for k in TUNING]

    def at(phase, parts):
        return rf_choice([rf_linac(coils, linac, e, phase) for e in parts])[0]

    rough = max(range(0, 360, 30), key=lambda p: at(p, entrance[:1]))
    return max((at(p, entrance), p, linac) for p in (rough - 15, rough, rough + 15))


def rf_batch(job):
    name, linac, phases, k = job
    coils = positions(name)[1]
    entrance = rf_entrance(coils, linac, load(name, [k]))
    return [rf_linac(coils, linac, entrance, p) for p in phases]


TUNING = range(900, 904)


def store(kind, name, value):
    path = DATA / "results.json"
    results = json.loads(path.read_text()) if path.exists() else {}
    results.setdefault(kind, {})[name] = value
    path.write_text(json.dumps(results, indent=1) + "\n")
    print(kind, name, {k: v for k, v in value.items() if k != "counts"}, flush=True)


def position(target, distance):
    """The linac stays 280 mm after the centre of the coils. The disk uses the aperture, window and gradient of the 2022 study."""
    disk = target == "disk"
    coils, linac = [(c[0] + 30 - distance, *c[1:]) for c in magnets()["published"]["coils"]], 280 - distance
    parts = [shower_alone(coils, 7_700_000 + k, DISK if disk else CONE) for k in range(3)]
    h = np.concatenate([np.c_[p, np.zeros(len(p))] for p in parts])
    width, aperture, gradient = (9.33, 20.0, 20.0) if disk else (WINDOW, APERTURE, GRADIENT)
    fast = len(quick(coils, linac, h, gradient=gradient, width=width, bore=aperture, aperture=aperture))
    entrance = rf_entrance(coils, linac, h, aperture)

    def at(phase, particles):
        return rf_choice([rf_linac(coils, linac, particles, phase, aperture, gradient)], width=width)[0]

    rough = max(range(0, 360, 30), key=lambda p: at(p, entrance[::20]))
    slow = max(at(p, entrance) for p in (rough - 15, rough, rough + 15))
    print(target, distance, "quick", round(fast / 3 / BATCH, 2), "rftrack", round(slow / 3 / BATCH, 2))


def report():
    results = json.loads((DATA / "results.json").read_text())
    for kind, table in results.items():
        targets = {n: v for n, v in table.items() if n == "baseline" or n.startswith("target-")}
        coils = {n: v for n, v in table.items() if not n.startswith("target-")}
        for design, rivals in (("reversed", coils), ("target-free", targets)):
            if design not in rivals:
                continue
            new = rivals[design]
            print(f"\n{kind}: {design} {new['mean']:.3f} +- {new['error']:.3f} accepted positrons per electron")
            for name, rival in rivals.items():
                if name != design:
                    sigma = (new["mean"] - rival["mean"]) / math.hypot(new["error"], rival["error"])
                    print(f"  against {name:12} {rival['mean']:7.3f} +- {rival['error']:.3f}  {new['mean'] / rival['mean'] - 1:+.1%}, {sigma:.1f} sigma")


def main(argv):
    command, *rest = argv
    if command == "limits":
        for name, magnet in magnets().items():
            used, peak, stress = limits(magnet["coils"])
            print(f"{name:12} conductor {used:.2f}  peak {peak:.1f} T  stress {stress:.0f} MPa  linac {magnet['linac']} mm")
    elif command == "batch":
        name, k, option = rest[0], int(rest[1]), int(rest[2])
        magnet = dict(coils=float(name[5:-1])) if name.startswith("cone-") else magnets()[name.removesuffix("-option4")]
        found = shower(magnet["coils"], 20_000_000 + k, option=option, target=magnet.get("target", CONE))
        WORK.mkdir(parents=True, exist_ok=True)
        np.save(WORK / f"{name}-{k}.npy", found)
        sys.stdout.flush()
        os._exit(0)  # Geant4 may crash while it closes
    elif command == "shower":
        name, first, count = rest[0], int(rest[1]), int(rest[2])
        parallel(make, [(name, k, 4 if name.endswith("-option4") else 0) for k in range(first, first + count)])
    elif command == "quick":
        name, count = rest[0], int(rest[1])
        tuned = {linac: quick_job((name, linac, TUNING, {}))["mean"] for linac in positions(name)[0]}
        linac = max(tuned, key=tuned.get)
        store("quick", name, dict(quick_job((name, linac, range(count), {})), linac=linac))
        for label, options in (("20 MV/m", dict(gradient=20.0)), ("window of 9.33 mm", dict(width=9.33)), ("steps of 2 mm", dict(step=2.0)), ("aperture of 20 mm", dict(bore=20.0, aperture=20.0))):
            store(label, name, dict(quick_job((name, linac, range(count), options)), linac=linac))
    elif command == "rftrack":
        name, count = rest[0], int(rest[1])
        _, phase, linac = max(parallel(rf_tune, [(name, linac) for linac in positions(name)[0]]))
        phases = (phase - 8, phase, phase + 8)
        runs = parallel(rf_batch, [(name, linac, phases, k) for k in range(count)])
        choices = [(rf_choice([run[i] for run in runs]), i) for i in range(3)]
        (_, setting), i = max(choices, key=lambda c: c[0][0])
        store("rftrack", name, dict(summary(rf_choice([run[i] for run in runs], setting), count), linac=linac, phase=phases[i]))
    elif command == "position":
        position(rest[0], float(rest[1]))
    elif command == "uniform":
        for k in range(2):
            make((f"cone-{int(rest[0])}T", k, 0))
    elif command == "report":
        report()
    elif command == "search":
        sys.path.insert(0, str(Path(__file__).parents[1] / "universal-form-discovery" / "tools"))
        from ufd_evolve import evolve

        banks = {b: load(f"cone-{b}T", range(2)) for b in range(3, 22, 3)}

        def value(coils, linac):
            """Particles made in seven uniform fields, interpolated at the mean field of the target."""
            b = min(max(abs(field(coils, np.zeros(4), np.array([-18.0, -12, -6, 0]))[1].mean()), 3), 21)
            low = min(int(b // 3) * 3, 18)
            f = (b - low) / 3
            return sum(w * len(quick(coils, linac, banks[k], step=2.0)) for w, k in ((1 - f, low), (f, low + 3))) / 2 / BATCH

        result = evolve(Magnet(value, 5 if rest[0] == "free" else 1), 250, int(rest[1]), population=16, injection=0.08)
        best = result["records"][result["best"]]
        print(-best["score"], best["genome"])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:] or ["help"])
