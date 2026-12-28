"""Where do the positrons stop? Geant4 (electromagnetic physics, standard option) for a set of coaxial targets and foils.

    G4PK=<folder with the geant4-data packages of conda-forge> python shower.py out.npz '<JSON, or a file with it>' < /dev/null

JSON, lengths in mm and energies in MeV:
  N, seed, E (9), spot (sigma, 2), zgun, zmin, zmax, wall (radius where particles are removed, 100), tag
  parts      [[name, z0, z1, inner radius, outer radius, material, relative density], ...]. A negative inner radius gives a box: minus the full width in x, then the full height in y.
             The material "foils:<thickness um>:<pitch um>" puts real tungsten foils, normal to the beam, in that box.
  fine       length in um of the last steps, needed with thin foils
  na22       true: positrons of a 22Na source instead of the beam (allowed spectrum, end point 0.546 MeV), with "particle": "e+"
  dose       true: also saves the energy left per electron, in 40 x 40 x 40 cells over +-10 mm and zmin to zmax

The file saves one row per stopped positron: x, y, z, part, part where it was created, energy at creation.
"""
import glob
import json
import os
import sys
import numpy as np

DATA = dict(G4LEDATA="EMLOW*", G4ABLADATA="ABLA*", G4ENSDFSTATEDATA="ENSDFSTATE*", G4PARTICLEXSDATA="*PARTICLEXS*", G4LEVELGAMMADATA="*hotonEvaporation*",
            G4INCLDATA="INCL*", G4SAIDXSDATA="*SAIDDATA*", G4RADIOACTIVEDATA="*adioactiveDecay*", G4PIIDATA="PII*")
UNUSED = ("G4NEUTRONHPDATA", "G4REALSURFACEDATA", "G4CHANNELINGDATA", "G4NUDEXLIBDATA", "G4URRPTDATA")
for variable, pattern in DATA.items():      # without these variables the import asks whether to download, and waits
    os.environ[variable] = glob.glob(f"{os.environ['G4PK']}/*/share/Geant4/data/{pattern}")[0]
for variable in UNUSED:
    os.environ[variable] = os.environ["G4PK"]
import geant4_pybind as g4
from geant4_pybind import G4ThreeVector as Vector, MeV, mm, twopi

case = json.loads(open(sys.argv[2], encoding="utf-8").read() if os.path.exists(sys.argv[2]) else sys.argv[2])
parts, zmin, zmax, wall = case["parts"], case["zmin"], case["zmax"], case.get("wall", 100.)
names, middle = [p[0] for p in parts], (zmin + zmax) / 2
rows, count, birth, dose = [], dict(created=0, wall=0), {}, np.zeros((40, 40, 40))


def positron(track):
    return track.GetDefinition().GetParticleName() == "e+"


class Wall(g4.G4VSensitiveDetector):
    def ProcessHits(self, step, history):
        track = step.GetTrack()
        track.SetTrackStatus(g4.fStopAndKill)
        count["wall"] += positron(track)
        return True


class Tracks(g4.G4UserTrackingAction):
    def PreUserTrackingAction(self, track):
        if positron(track):
            count["created"] += 1
            birth[track.GetTrackID()] = track.GetVolume().GetName(), track.GetKineticEnergy() / MeV

    def PostUserTrackingAction(self, track):
        if positron(track) and track.GetVolume() is not None and track.GetKineticEnergy() < 1e-6 * MeV:
            name, p = track.GetVolume().GetName(), track.GetPosition()
            where, energy = birth.get(track.GetTrackID(), ("?", 0))
            if name in names:
                rows.append((p.x / mm, p.y / mm, p.z / mm, names.index(name), names.index(where) if where in names else -1, energy))


class Dose(g4.G4UserSteppingAction):
    def UserSteppingAction(self, step):
        energy = step.GetTotalEnergyDeposit() / MeV
        if energy > 0:
            p = step.GetPostStepPoint().GetPosition()
            cell = int((p.x / mm + 10) * 2), int((p.y / mm + 10) * 2), int((p.z / mm + (zmax - zmin) / 2) / (zmax - zmin) * 40)
            if all(0 <= c < 40 for c in cell):
                dose[cell] += energy


class Detector(g4.G4VUserDetectorConstruction):
    def Construct(self):
        nist = g4.G4NistManager.Instance()
        vacuum, tungsten, length = nist.FindOrBuildMaterial("G4_Galactic"), nist.FindOrBuildMaterial("G4_W"), zmax - zmin

        def place(solid, material, name, z, mother):
            volume = g4.G4LogicalVolume(solid, material, name)
            return volume, g4.G4PVPlacement(None, Vector(0, 0, z), volume, name, mother, False, 0)

        self.world, world = place(g4.G4Box("world", wall + 20, wall + 20, length / 2 + 20), vacuum, "world", 0, None)
        inside, _ = place(g4.G4Tubs("inside", 0, wall, length / 2, 0, twopi), vacuum, "inside", 0, self.world)
        self.keep = []                                      # Python must not free what Geant4 still uses
        for name, z0, z1, inner, outer, material, density in parts:
            if material.startswith("foils"):
                foil, pitch = (float(v) * 1e-3 for v in material.split(":")[1:])
                n = round((z1 - z0) / pitch)
                stack, _ = place(g4.G4Box(name + "_all", -inner / 2, outer / 2, n * pitch / 2), vacuum, name + "_all", z0 + n * pitch / 2 - middle, inside)
                cell = g4.G4LogicalVolume(g4.G4Box(name + "_cell", -inner / 2, outer / 2, pitch / 2), vacuum, name + "_cell")
                self.keep.append(g4.G4PVReplica(name + "_cell", cell, stack, g4.kZAxis, n, pitch))
                place(g4.G4Box(name, -inner / 2, outer / 2, foil / 2), tungsten, name, 0, cell)
                continue
            m = nist.FindOrBuildMaterial("G4_" + material)
            if density != 1:
                m = nist.BuildMaterialWithNewDensity(f"{material}_{name}", "G4_" + material, m.GetDensity() * density)
            half = (z1 - z0) / 2
            place(g4.G4Tubs(name, inner, outer, half, 0, twopi) if inner >= 0 else g4.G4Box(name, -inner / 2, outer / 2, half), m, name, (z0 + z1) / 2 - middle, inside)
        return world

    def ConstructSDandField(self):
        self.wall = Wall("wall")
        g4.G4SDManager.GetSDMpointer().AddNewDetector(self.wall)
        self.world.SetSensitiveDetector(self.wall)


class Beam(g4.G4VUserPrimaryGeneratorAction):
    def __init__(self):
        super().__init__()
        self.gun, self.random = g4.G4ParticleGun(1), np.random.default_rng(case["seed"])
        self.gun.SetParticleDefinition(g4.G4ParticleTable.GetParticleTable().FindParticle(case.get("particle", "e-")))
        self.gun.SetParticleMomentumDirection(Vector(0, 0, 1))
        self.gun.SetParticleEnergy(case.get("E", 9) * MeV)

    def GeneratePrimaries(self, event):
        r = self.random
        x, y = r.normal(0, case.get("spot", 2), 2)
        if case.get("na22"):
            while True:
                kinetic = r.random() * .546
                e = kinetic + .511
                if r.random() * .06 < np.sqrt(e * e - .511**2) * e * (.546 - kinetic)**2:
                    break
            c = 2 * r.random() - 1
            a, s = 2 * np.pi * r.random(), np.sqrt(1 - c * c)
            self.gun.SetParticleEnergy(kinetic * MeV)
            self.gun.SetParticleMomentumDirection(Vector(s * np.cos(a), s * np.sin(a), c))
        self.gun.SetParticlePosition(Vector(x, y, case.get("zgun", zmin + .5) - middle))
        self.gun.GeneratePrimaryVertex(event)


class Actions(g4.G4VUserActionInitialization):
    def Build(self):
        self.actions = [Beam(), Tracks()] + ([Dose()] if case.get("dose") else [])
        for action in self.actions:
            self.SetUserAction(action)


class Physics(g4.G4VModularPhysicsList):
    def __init__(self):
        super().__init__()
        self.RegisterPhysics(g4.G4EmStandardPhysics())


if __name__ == "__main__":
    manager = g4.G4RunManager()
    g4.G4Random.setTheSeed(case["seed"])
    setup = Detector(), Physics(), Actions()
    for part in setup:
        manager.SetUserInitialization(part)
    commands = g4.G4UImanager.GetUIpointer()
    commands.ApplyCommand("/process/em/verbose 0")
    if case.get("fine"):
        commands.ApplyCommand(f"/process/eLoss/StepFunction 0.1 {case['fine']} um")
    manager.Initialize()
    manager.BeamOn(case["N"])
    if case.get("dose"):
        np.save(sys.argv[1] + ".dose.npy", dose / case["N"])
    table = np.array(rows).reshape(-1, 6)
    np.savez(sys.argv[1], r=table, z=middle, created=count["created"], N=case["N"], wall=count["wall"])
    stopped = {n: int((table[:, 3] == i).sum()) for i, n in enumerate(names)}
    print("RES", json.dumps(case.get("tag", "")), "created", count["created"], "wall", count["wall"], "stopped", json.dumps(stopped), flush=True)
    os._exit(0)                                             # Geant4 and Python free the same objects at the end
