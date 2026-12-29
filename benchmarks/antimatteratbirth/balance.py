"""Energy balance of ways to make antimatter and use it at once. Every line says how much energy comes back for each unit spent."""
import json
import math
from pathlib import Path
from benchmarks.element115 import decay

J = 1.602176634e-13          # J in one MeV
MP, ME = 938.27209, .51099895
G, C, HBAR, KB, E, EPS = 6.6743e-11, 299792458., 1.054571817e-34, 1.380649e-23, 1.602176634e-19, 8.8541878e-12
YEAR = 3.15576e7


def positron_share(A, qp, total_log):
    """Part of the decays of an isotope of element 115 that give a positron, not an electron capture."""
    both = decay.beta(115, A, qp, 1)
    saved = math.pi
    # the capture part alone: recompute with the positron phase space removed
    az = decay.ALPHA*115
    g = math.sqrt(1-az*az)
    R = 1.2*A**(1/3)/386.159
    dens = (2*az)**(2*g+1)*(1+g)/(2*math.gamma(2*g+1))*R**(2*g-2)
    f = saved/2*dens*max(qp/ME-(1-g), 0)**2+.2*saved/2*dens*max(qp/ME-az*az/8, 0)**2
    pos = 10**(4.7-both)-f
    return max(pos, 0)*10**-4.7*10**total_log


def black_hole(M):
    """Lifetime ignoring the kinds of particles is not used: the table of Crane and Westmoreland is."""
    return dict(radius_m=2*G*M/C**2, kT_MeV=HBAR*C**3/(8*math.pi*G*M)/E/1e6, energy_to_make_J=M*C**2)


def main():
    out = {}
    out["1 pair made by the ideal machine and burnt at once"] = dict(spent_MeV=2*ME, back_MeV=2*ME, ratio=1.)
    out["2 positrons from 1 GeV electrons on tungsten"] = dict(spent_MeV=1000, back_MeV=2.7*2*ME, ratio=2.7*2*ME/1000)
    out["3 positrons with the Omega EP laser"] = dict(spent_J=1450, back_J=6e11*2*ME*J, ratio=6e11*2*ME*J/1450)
    k = 6*MP
    out["4 antiproton, least energy in a fixed target"] = dict(spent_MeV=k, back_MeV=2*MP, ratio=2*MP/k)
    cost = 50e6/1e13/J
    out["5 antiproton, best published design"] = dict(spent_MeV=cost, back_MeV=2*MP, ratio=2*MP/cost)
    k_eff, nu, n0 = .95, 2.5, 16
    amp = 2*MP+200+n0/nu*k_eff/(1-k_eff)*200
    out["6 that antiproton inside uranium that multiplies neutrons 20 times"] = dict(spent_MeV=cost, back_MeV=amp, ratio=amp/cost,
                                                                               antimatter_part=2*MP/amp)
    protons = 1e-7*3*3600/E
    atoms = 1.4e5*2.602*YEAR/math.log(2)
    out["7 sodium-22, which gives positrons by itself"] = dict(spent_MeV=68*protons/atoms, back_MeV=2.843, ratio=2.843/(68*protons/atoms),
        watts_per_gram=math.log(2)/(2.602*YEAR)*6.022e23/22*(2.843-.546*.6)*J, antimatter_part=2*ME/2.843)
    out["8 muons used at birth for fusion"] = dict(spent_MeV=5000, back_MeV=150*20.4, ratio=150*20.4/5000)
    out["9 hydrogen fusion in a star, for scale"] = dict(part_of_mass=(4*1.00782503-4.00260325)/(4*1.00782503))
    out["10 matter that falls into a black hole"] = dict(part_of_mass=[1-math.sqrt(8/9), 1-1/math.sqrt(3)])
    M = 6.73e9
    out["11 a small black hole that evaporates"] = dict(black_hole(M), mass_kg=M, power_W=1.11e15, matter_burnt_kg_per_s=1.11e15/C**2,
                                                       world_years_to_make=M*C**2/6.2e20)
    s = ME*1e6*E/(E*HBAR/(ME*1e6*E/C**2*C))
    out["12 pairs from empty space with a strong field"] = dict(field_V_per_m=s, energy_density_J_per_m3=EPS*s*s/2, ratio=1.)
    iso = json.load(open(Path(__file__).parents[1]/"element115"/"results"/"isotopes.json"))["main"]
    share = {}
    for r in iso:
        q = sorted(x for x in r["q_plus"].values() if x is not None)
        if q and q[len(q)//2] > 1.1:
            share[r["A"]] = positron_share(r["A"], q[len(q)//2], r["life"][1])
    best = max(share, key=share.get)
    out["13 element 115 as a source of positrons"] = dict(best_isotope=best, positrons_per_decay=share[best],
        part_of_mass=share[best]*2*ME/(best*931.494), alpha_part_of_mass=10/(best*931.494))
    out["forces"] = dict(proton_electron_electric_over_gravity=E*E/(4*math.pi*EPS*G*1.67262192e-27*9.1093837e-31),
                         proton_antiproton_electric_over_gravity=E*E/(4*math.pi*EPS*G*1.67262192e-27**2),
                         antihydrogen_fall_g=[.75, math.hypot(.13, .16)], sigmas_from_minus_one=1.75/math.hypot(.13, .16))
    for k, v in out.items():
        print(k, {a: (f"{b:.3g}" if isinstance(b, float) else b) for a, b in v.items()})
    json.dump(out, open(Path(__file__).parent/"balance.json", "w"), indent=1)


if __name__ == "__main__":
    main()
