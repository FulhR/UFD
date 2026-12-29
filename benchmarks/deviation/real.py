"""Real public data, read from their own sources and not stored here.

  python -m benchmarks.deviation.real supernovae FOLDER    Pantheon+ (needs Pantheon+SH0ES.dat and Pantheon+SH0ES_STAT+SYS.cov)
  python -m benchmarks.deviation.real des FOLDER           DES-Dovekie, and the test of what it finds in Pantheon+
  python -m benchmarks.deviation.real nuclei -             AME2020 masses, as printed in the Python package periodictable

Sources: https://github.com/PantheonPlusSH0ES/DataRelease (Pantheon+_Data/4_DISTANCES_AND_COVAR) and
https://github.com/des-science/DES-SN5YR (4_DISTANCES_COVMAT/DES-Dovekie_Metadata.csv).
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "universal-form-discovery" / "tools"))
import ufd_deviation as tool  # noqa: E402

NODES, WEIGHTS = np.polynomial.legendre.leggauss(24)


def expanding(x, p):
    """Brightness against redshift in a flat universe with matter and a cosmological constant."""
    z = x["z"]
    q = z[:, None] * (NODES + 1) / 2
    distance = (WEIGHTS / 2 / np.sqrt(p["matter"] * (1 + q) ** 3 + 1 - p["matter"])).sum(axis=1) * z
    return p["M"] + 5 * np.log10((1 + z) * distance)


def only_matter(x, p):
    return p["M"] + 5 * np.log10((1 + x["z"]) * 2 * (1 - 1 / np.sqrt(1 + x["z"])))


def pantheon(folder):
    lines = [r.split() for r in (folder / "Pantheon+SH0ES.dat").read_text().split("\n") if r.strip()]
    column = lambda n: np.array([float(r[lines[0].index(n)]) for r in lines[1:]])
    n = len(lines) - 1
    c = np.loadtxt(folder / "Pantheon+SH0ES_STAT+SYS.cov", skiprows=1).reshape(n, n)
    keep = (column("zHD") > 0.01) & (column("IS_CALIBRATOR") == 0)
    return column, (c + c.T) / 2, keep


def show(name, case):
    found = tool.search({"name": name, **case})
    for q in [found] + found.get("next_rounds", []):
        s = q["search"]
        print(f"{name}: {q['verdict']}, {len(case['y'])} rows, {s['hypotheses']} hypotheses, chance {s['chance']:.3g}, "
              f"after the instruments {s.get('chance_after_the_instruments')}, typical miss {q['theory']['typical_miss']:.4g}, "
              f"constants {({k: round(v, 4) for k, v in q['theory']['constants'].items()})}\n    {q.get('form', {}).get('law')}")
    return found


def supernovae(folder):
    column, c, keep = pantheon(folder)
    base = {"y": column("m_b_corr")[keep], "covariance": c[np.ix_(keep, keep)], "group": column("IDSURVEY")[keep]}
    z, start = column("zHD")[keep], {"M": [24, 20, 28], "matter": [0.3, 0.05, 0.95]}
    out = [show("only matter", {**base, "x": {"z": z}, "theory": only_matter, "parameters": {"M": start["M"]}}),
           show("matter and dark energy", {**base, "x": {"z": z}, "theory": expanding, "parameters": start})]
    known = column("HOST_LOGMASS")[keep] > 5
    more = {"z": z, "hostmass": column("HOST_LOGMASS")[keep], "colour": column("c")[keep] + 0.5, "stretch": column("x1")[keep] + 5}
    out.append(show("dark energy, with the galaxy and the light curve", {"x": {k: v[known] for k, v in more.items()}, "y": base["y"][known],
                    "covariance": base["covariance"][np.ix_(known, known)], "group": base["group"][known], "theory": expanding, "parameters": start}))
    ra, dec = np.radians(column("RA"))[keep], np.radians(column("DEC"))[keep]
    out.append(show("dark energy, with the direction in the sky", {**base, "x": {"z": z, "X": np.cos(dec) * np.cos(ra), "Y": np.cos(dec) * np.sin(ra),
                    "Z": np.sin(dec), "dust": column("MWEBV")[keep]}, "theory": expanding, "parameters": start}))
    return out


def step(name, z, y, covariance, mass, at):
    """Size of one step, chosen beforehand, with the constants free."""
    case = tool.Case({"x": {"z": z}, "y": y, "covariance": covariance, "theory": expanding,
                      "parameters": {"M": [float(np.median(y)), 15, 50], "matter": [0.3, 0.05, 0.95]}})
    r = case.whiten(case.y - case.predict(case.best[0]))
    a = case.whiten(np.column_stack([case.slopes(case.best[0]), (mass > at).astype(float)]))
    c = np.linalg.inv(a.T @ a)
    size, error = float((c @ a.T @ r)[-1]), float(c[-1, -1] ** 0.5)
    print(f"{name}: {len(y)} rows, step of {size:.4f} +- {error:.4f} mag at 10^{at}")
    return {"name": name, "rows": len(y), "at": at, "step": size, "error": error}


def des(folder):
    lines = [r.split() for r in (folder / "DES-Dovekie_Metadata.csv").read_text().split("\n") if r.strip()]
    head, rows = next(r for r in lines if r[0] == "VARNAMES:"), [r for r in lines if r[0] == "SN:"]
    column = lambda n: np.array([float(r[head.index(n)]) for r in rows])
    keep = (column("IDSURVEY") == 10) & (column("HOST_LOGMASS") > 5) & (column("PROBCC_BEAMS") < 0.1)
    z, y, error, mass = (column(n)[keep] for n in ("zHD", "MU", "MUERR", "HOST_LOGMASS"))
    base = {"y": y, "error": error, "theory": expanding, "parameters": {"M": [43, 38, 47], "matter": [0.3, 0.05, 0.95]}}
    out = [show("DES", {**base, "x": {"z": z}}),
           show("DES, with the galaxy and the light curve", {**base, "order": column("PKMJD")[keep], "x": {
               "z": z, "hostmass": mass, "colour": column("c")[keep] + 0.5, "stretch": column("x1")[keep] + 5}})]
    out.append(step("DES, where it was found", z, y, np.diag(error**2), mass, 10.71))
    other, c, good = pantheon(folder)
    good &= (other("IDSURVEY") != 10) & (other("HOST_LOGMASS") > 5)
    out.append(step("Pantheon+ without DES", other("zHD")[good], other("m_b_corr")[good], c[np.ix_(good, good)], other("HOST_LOGMASS")[good], 10.71))
    return out


def drop(x, p):
    """Binding energy of a drop of nuclear liquid (MeV). It knows nothing of shells."""
    n, z = x["N"], x["Z"]
    a = n + z
    odd = np.round(n) % 2 + np.round(z) % 2
    return (p["volume"] * a - p["surface"] * a ** (2 / 3) - p["charge"] * z * (z - 1) / a ** (1 / 3)
            - p["asymmetry"] * (n - z) ** 2 / a + p["pairs"] * (1 - odd) / np.sqrt(a))


def nuclei(_):
    import periodictable.mass as table
    rows = []
    for line in table.isotope_mass.strip().split("\n"):
        name, mass = line.split(",")[:2]
        z, _, a = name.split("-")
        value = re.match(r"[\d.]+", mass)
        if value and "#" not in mass and int(z) >= 8 and int(a) - int(z) >= 8:  # '#' marks estimates that nobody measured
            rows.append((int(a) - int(z), int(z), float(value[0])))
    n, z, m = np.array(rows).T
    energy = (z * 1.00782503190 + n * 1.00866491590 - m) * 931.49410242
    return [show("liquid drop", {"x": {"N": n, "Z": z}, "y": energy, "error": np.ones(len(n)), "theory": drop, "rounds": 8, "parameters": {
        "volume": [15.8, 10, 20], "surface": [18, 10, 30], "charge": [0.7, 0.3, 1.2], "asymmetry": [23, 10, 40], "pairs": [12, 0, 30]}})]


if __name__ == "__main__":
    found = {"supernovae": supernovae, "des": des, "nuclei": nuclei}[sys.argv[1]](Path(sys.argv[2]))
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text(json.dumps(found, indent=1) + "\n")
