"""Can it be made, what does it cost and what would it give back? Also the numbers of the story, by arithmetic."""
import json
import math
from pathlib import Path

EV = 1.602176634e-19
C = 299792458.
NA = 6.02214076e23
YEAR = 3.15576e7
# most neutron-rich nuclide of each element that is stable or lives at least about ten months: Z -> A
RICH = {1: 3, 2: 4, 3: 7, 4: 10, 5: 11, 6: 14, 7: 15, 8: 18, 9: 19, 10: 22, 11: 23, 12: 26, 13: 27, 14: 32, 15: 31, 16: 36,
        17: 37, 18: 42, 19: 41, 20: 48, 21: 45, 22: 50, 23: 51, 24: 54, 25: 55, 26: 60, 27: 60, 28: 64, 29: 65, 30: 70,
        31: 71, 32: 76, 33: 75, 34: 82, 35: 81, 36: 86, 37: 87, 38: 90, 39: 89, 40: 96, 41: 94, 42: 100, 43: 99, 44: 106,
        45: 103, 46: 110, 47: 109, 48: 116, 49: 115, 50: 126, 51: 125, 52: 130, 53: 129, 54: 136, 55: 137, 56: 138,
        57: 139, 58: 144, 59: 141, 60: 150, 61: 147, 62: 154, 63: 155, 64: 160, 65: 159, 66: 164, 67: 166, 68: 170, 69: 171,
        70: 176, 71: 176, 72: 182, 73: 181, 74: 186, 75: 187, 76: 194, 77: 193, 78: 198, 79: 197, 80: 204, 81: 205,
        82: 210, 83: 209, 84: 209, 88: 228, 89: 227, 90: 232, 91: 231, 92: 238, 93: 237, 94: 244, 95: 243, 96: 250,
        97: 249, 98: 252, 99: 254}


def reactions():
    out = [(RICH[a]+RICH[115-a]-115, a, RICH[a], 115-a, RICH[115-a]) for a in RICH if 115-a in RICH and a <= 115-a]
    return sorted(out, reverse=True)


def main():
    r = reactions()
    print("most neutrons in a compound nucleus:", r[:5])
    # Oganessian and others (2022): 17.1 pb at 240.9 MeV, calcium-48 on americium-243
    sigma, beam, foil = 17.1e-36, 240.9, .5e-3       # cm2, MeV, g/cm2 (thickness assumed)
    atoms_per_ion = sigma*foil*NA/243
    cost = beam*1e6*EV/atoms_per_ion
    rate = atoms_per_ion*6.2e12                       # one particle-microampere
    back = 250e6*EV                                   # generous: every alpha of the chain and a final fission
    grams = 223
    atoms = grams/299*NA
    annihilate = 2*grams/1000*C**2
    out = dict(best_reactions=r[:5], neutrons_after_one_leaves=r[0][0]-1, atoms_per_ion=atoms_per_ion,
               joules_per_atom=cost, atoms_per_day=rate*86400, joules_back_per_atom=back, ratio=cost/back,
               years_for_223g=atoms/rate/YEAR, energy_for_223g=atoms*cost,
               annihilation_223g=annihilate, watts_25_years=annihilate/(25*YEAR), decay_223g=atoms*back,
               part_of_mass=250/(299*931.494),
               antiproton_threshold_MeV=2*938.272)
    for name, t in (("1 minute", 60), ("1 hour", 3600), ("1 day", 86400), ("1 year", YEAR), ("20 years", 20*YEAR)):
        out["watts of 223 g, half-life "+name] = atoms*math.log(2)/t*9e6*EV
    for k, v in out.items():
        print(k, v if not isinstance(v, float) else f"{v:.4g}")
    json.dump(out, open(Path(__file__).parent/"results"/"making.json", "w"), indent=1)


if __name__ == "__main__":
    main()
