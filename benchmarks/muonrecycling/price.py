"""Energy of the beam for each negative pion or muon that leaves a rod (Geant4 through geant4_pybind).

python -m benchmarks.muonrecycling.price BEAM GEV_TOTAL MATERIAL LENGTH_CM RADIUS_CM EVENTS SEED
Needs the Geant4 data folders under G4PK (conda-forge packages geant4-data-*).
"""
import glob
import json
import os
import sys

ROOT = os.environ.get("G4PK", "/tmp/w/pk")
FOLDERS = dict(G4LEDATA="EMLOW*", G4ABLADATA="ABLA*", G4ENSDFSTATEDATA="ENSDFSTATE*", G4PARTICLEXSDATA="*PARTICLEXS*",
               G4LEVELGAMMADATA="*hotonEvaporation*", G4INCLDATA="INCL*", G4SAIDXSDATA="*SAIDDATA*",
               G4RADIOACTIVEDATA="*adioactiveDecay*", G4PIIDATA="PII*")
for name, pattern in FOLDERS.items():
    found = glob.glob(f"{ROOT}/*/share/Geant4/data/{pattern}")
    os.environ[name] = found[0] if found else ROOT
for name in ("G4NEUTRONHPDATA", "G4REALSURFACEDATA", "G4CHANNELINGDATA", "G4NUDEXLIBDATA", "G4URRPTDATA"):
    os.environ[name] = ROOT
from geant4_pybind import *  # noqa: E402,F403

beam, energy, material, length, radius, events, seed = sys.argv[1:8]
energy, length, radius, events, seed = float(energy), float(length), float(radius), int(events), int(seed)
physics = sys.argv[8] if len(sys.argv) > 8 else "bert"
count = {"pi-": 0, "mu-": 0, "pi+": 0, "neutron": 0}


class Outside(G4VSensitiveDetector):
    def ProcessHits(self, step, history):
        track = step.GetTrack()
        name = track.GetDefinition().GetParticleName()
        if name in count:
            count[name] += 1
        track.SetTrackStatus(fStopAndKill)
        return True


class World(G4VUserDetectorConstruction):
    def Construct(self):
        nist = G4NistManager.Instance()
        vacuum = nist.FindOrBuildMaterial("G4_Galactic")
        if material in ("DT", "T2", "D2"):
            fuel = G4Material(material, dict(DT=.213, D2=.17, T2=.255)[material]*g/cm3, 1)
            element = G4Element(material + "e", material + "e", 2 if material == "DT" else 1)
            parts = dict(DT=((2, .5), (3, .5)), D2=((2, 1.),), T2=((3, 1.),))[material]
            self.keep = [element, fuel]
            for mass, share in parts:
                isotope = G4Isotope(f"H{mass}", 1, mass, {2: 2.014, 3: 3.016}[mass]*g/mole)
                self.keep.append(isotope)
                element.AddIsotope(isotope, share)
            fuel.AddElement(element, 1.)
        elif material == "Li7":
            fuel = G4Material("Li7", .534*g/cm3, 1)
            element = G4Element("Li7e", "Li7e", 1)
            isotope = G4Isotope("Li7", 3, 7, 7.016*g/mole)
            self.keep = [element, fuel, isotope]
            element.AddIsotope(isotope, 1.)
            fuel.AddElement(element, 1.)
        else:
            fuel = nist.FindOrBuildMaterial("G4_" + material)
        world = G4LogicalVolume(G4Box("w", 2*radius*cm + 1*m, 2*radius*cm + 1*m, length*cm + 1*m), vacuum, "w")
        place = G4PVPlacement(None, G4ThreeVector(), world, "w", None, False, 0)
        near = G4LogicalVolume(G4Tubs("n", 0, radius*cm + 1*mm, length*cm/2 + 2*mm, 0, twopi), vacuum, "n")
        G4PVPlacement(None, G4ThreeVector(), near, "n", world, False, 0)
        rod = G4LogicalVolume(G4Tubs("r", 0, radius*cm, length*cm/2, 0, twopi), fuel, "r")
        G4PVPlacement(None, G4ThreeVector(), rod, "r", near, False, 0)
        self.world = world
        return place

    def ConstructSDandField(self):
        self.outside = Outside("outside")
        G4SDManager.GetSDMpointer().AddNewDetector(self.outside)
        self.world.SetSensitiveDetector(self.outside)


class Gun(G4VUserPrimaryGeneratorAction):
    def __init__(self):
        super().__init__()
        self.gun = G4ParticleGun(1)
        self.gun.SetParticleDefinition(G4ParticleTable.GetParticleTable().FindParticle(beam))
        self.gun.SetParticleMomentumDirection(G4ThreeVector(0, 0, 1))
        self.gun.SetParticleEnergy(energy*GeV)

    def GeneratePrimaries(self, event):
        self.gun.SetParticlePosition(G4ThreeVector(0, 0, -length*cm/2 - 1*mm))
        self.gun.GeneratePrimaryVertex(event)


class Actions(G4VUserActionInitialization):
    def Build(self):
        self.gun = Gun()
        self.SetUserAction(self.gun)


manager = G4RunManager()
G4Random.setTheSeed(seed)
world = World()
actions = Actions()
manager.SetUserInitialization(world)
manager.SetUserInitialization(FTFP_BERT() if physics == "bert" else FTFP_INCLXX())
manager.SetUserInitialization(actions)
manager.Initialize()
manager.BeamOn(events)
negative = (count["pi-"] + count["mu-"])/events
print("RESULT " + json.dumps(dict(beam=beam, GeV=energy, material=material, length_cm=length, radius_cm=radius, events=events,
      seed=seed, physics=physics, negative=negative, error=(negative/events)**.5, positive=count["pi+"]/events,
      neutrons=count["neutron"]/events, GeV_each=energy/negative if negative else None)), flush=True)
os._exit(0)
