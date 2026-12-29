"""How often the muon stuck to a helium nucleus is freed, in plain fuel and with hot electrons.

Units: MeV, cm, microseconds. Density is counted in liquid hydrogen units (4.25e22 atoms per cm3).
"""
import numpy as np

ATOMS = 4.25e22
LIGHT = 2.998e4                      # cm per microsecond
MASS_ION, MASS_MUON = 3727.38 + 105.66, 105.66
START = 3.47                         # MeV
REDUCED = 105.66*3727.38/(105.66 + 3727.38)/.511
SPECIES = dict(                      # Andersen and Ziegler (1977) coefficients for protons
    H=(1.262, 1.44, 242.6, 12000., .1159), Be=(2.248, 2.59, 966., 153.8, .03475), C=(2.631, 2.989, 1445., 957.2, .02819))


def stopping(energy, mass, species="H"):
    """Energy lost by a unit charge, in MeV cm2 per atom."""
    keV = np.maximum(np.asarray(energy, float)/mass*938.27*1000/1.00728, 1.)   # energy of a proton of equal speed
    a1, a2, a3, a4, a5 = SPECIES[species]
    low, high = a2*keV**.45, a3/keV*np.log(1 + a4/keV + a5*keV)
    return np.where(keV < 10, a1*np.sqrt(keV), low*high/(low + high))*1e-21


def ionization(energy, nuclear=1.):
    """Cross section to free the muon from its ground state by a bare charge, cm2.

    The measured curve for protons on hydrogen (Janev and Smith fit) scaled to a muon around helium.
    """
    keV = np.maximum(np.asarray(energy, float)/MASS_ION*938.27*1000/4, .5)     # equal speed relative to the orbit
    fast = np.exp(-61.897/keV)*np.log(1 + 9.2731e3*keV)/keV
    slow = 4.9749e-4*np.exp(-3.989e-2*keV)/(keV**-1.59 + 3.1834*keV**-3.7154)
    return 1e-16*12.899*(fast + slow)*nuclear**2/16/REDUCED**2


def electron_factor(energy, kelvin_eV):
    """Part of the cold stopping that remains with electrons at a temperature (Chandrasekhar function)."""
    from scipy.special import erf
    if not kelvin_eV:
        return np.ones_like(np.asarray(energy, float))
    speed = np.sqrt(2*np.asarray(energy, float)/MASS_ION)
    x = speed/np.sqrt(2*kelvin_eV*1e-6/.511)
    return erf(x) - 2/np.sqrt(np.pi)*x*np.exp(-x*x)


def recovered(constant, heat=0., scale=1., start=START, points=4000):
    """Part of the stuck muons freed while the ion slows to rest."""
    energy = np.linspace(.02, start, points)
    integrand = constant*ionization(energy)/(stopping(energy, MASS_ION)*scale*electron_factor(energy, heat))
    return 1 - np.exp(-np.trapezoid(integrand, energy))


def constant_for(part):
    return -np.log(1 - part)/-np.log(1 - recovered(1.))


BRANCHES = dict(theory=1 - .557/.857, measured=1 - .45/.857)

if __name__ == "__main__":
    speed = lambda v: MASS_ION*(v/137.036)**2/2
    for v, table in ((2, 249.2), (4, 100.6), (6, 52.9)):
        print("stopping at", v, "atomic units:", round(float(stopping(speed(v), MASS_ION)*ATOMS), 1), "published", table, "(dense:", {2: 176.6, 4: 92.35, 6: 48.55}[v], ")")
    print("range at density 1, cm:", np.trapezoid(1/stopping(np.linspace(.01, START, 5000), MASS_ION)/ATOMS, np.linspace(.01, START, 5000)))
    print("cross section at birth, cm2:", ionization(START))
    print("recovered by ionization alone:", recovered(1.))
    k = constant_for(.363)
    print("fit to cold fuel: constant", k)
    for heat, table in ((100, .417), (200, .461), (500, .543), (1000, .619)):
        print(" electrons at", heat, "eV:", round(float(recovered(k, heat)), 3), "published", table)
    for name, part in BRANCHES.items():
        print(name, "constant", constant_for(part), "fusions, solid:", 1/(.455/193 + .00857*(1 - part)))
