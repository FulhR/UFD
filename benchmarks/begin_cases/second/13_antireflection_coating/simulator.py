"""Reflection of a thin-film stack on glass at normal incidence (characteristic matrices)."""
import numpy as np

_INDEX = {"magnesium_fluoride": 1.38, "titania": 2.35}      # taken constant over the visible


def coating(films, band_start=450.0, band_end=650.0, glass_index=1.52, points=41):
    """Reflectance of the coated face, seen from air.

    films        list of dicts from the air side to the glass, each with
                   "material"      "magnesium_fluoride" or "titania"
                   "thickness_nm"  physical thickness in nm
    band_start, band_end   wavelengths of interest, nm
    glass_index  refractive index of the substrate
    points       wavelengths sampled evenly in the band

    Returns a dict, fractions of the incoming power:
      mean_reflectance   average over the band
      worst_reflectance  highest value in the band
      centre_reflectance value in the middle of the band
    Absorption, dispersion and the back face of the glass are left out.
    """
    waves = np.linspace(band_start, band_end, points)
    b = np.ones(points, complex)
    c = np.full(points, glass_index, complex)
    for film in reversed(films):
        n = _INDEX.get(film["material"])
        if n is None:
            raise ValueError("no data for " + str(film["material"]))
        phase = 2 * np.pi * n * film["thickness_nm"] / waves
        cos, sin = np.cos(phase), 1j * np.sin(phase)
        b, c = cos * b + sin / n * c, n * sin * b + cos * c
    r = np.abs((b - c) / (b + c)) ** 2
    return {"mean_reflectance": float(r.mean()),
            "worst_reflectance": float(r.max()),
            "centre_reflectance": float(r[points // 2])}
