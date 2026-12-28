import numpy as np

# Sellmeier terms (B, C) with n^2 = 1 + A + sum B L^2 / (L^2 - C), L in micrometres.
# quartz: Ghosh 1999, mgf2: Dodge 1984, both at room temperature. (ordinary, extraordinary)
_GLASS = {
    "quartz": ((0.28604141, ((1.07044083, 0.0100585997), (1.10202242, 100.0))),
               (0.28851804, ((1.09509924, 0.0102101864), (1.15662475, 100.0)))),
    "mgf2": ((0.0, ((0.48755108, 0.04338408**2), (0.39875031, 0.09461442**2), (2.3120353, 23.793604**2))),
             (0.0, ((0.41344023, 0.03684262**2), (0.50497499, 0.09076162**2), (2.4904862, 23.771995**2)))),
}


def _index(terms, um):
    a, poles = terms
    return np.sqrt(1 + a + sum(b * um**2 / (um**2 - c) for b, c in poles))


def stack_to_circular(plates, band_start, band_end, n_wavelengths=41):
    """Send horizontally polarised white light through a pile of birefringent plates and see how circular it comes out.

    Args:
        plates: list of (crystal, thickness, angle) in the order the light meets them.
            crystal is "quartz" or "mgf2", thickness is in millimetres, angle is that of the
            extraordinary axis from the horizontal, in degrees. Axes lie in the plane of the plate.
        band_start: shortest wavelength, nm.
        band_end: longest wavelength, nm.
        n_wavelengths: how many wavelengths to look at, evenly spaced.

    Returns:
        dict with
            wrong_hand: worst share of the light, over the band, that ends up in the unwanted
                circular polarisation (0 is perfect, 0.5 is what linear light gives)
            average_wrong_hand: the same, averaged over the band
            thickness: of the whole pile, mm

    Normal incidence, plates cemented so that reflections do not matter.
    """
    um = np.linspace(band_start, band_end, n_wavelengths) / 1000.0
    ex = np.ones(n_wavelengths, complex)
    ey = np.zeros(n_wavelengths, complex)
    for crystal, thickness, angle in plates:
        if crystal not in _GLASS:
            raise ValueError(f"unknown crystal {crystal!r}")
        if thickness < 0:
            raise ValueError("negative thickness")
        no, ne = (_index(t, um) for t in _GLASS[crystal])
        delay = np.exp(-2j * np.pi * (ne - no) * thickness * 1000.0 / um)
        c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
        slow = delay * (c * ex + s * ey)
        fast = -s * ex + c * ey
        ex, ey = c * slow - s * fast, s * slow + c * fast
    wrong = np.abs(ex - 1j * ey) ** 2 / 2
    return {"wrong_hand": float(wrong.max()),
            "average_wrong_hand": float(wrong.mean()),
            "thickness": float(sum(p[1] for p in plates))}
