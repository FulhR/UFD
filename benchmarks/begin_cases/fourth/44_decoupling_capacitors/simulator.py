# Supply rail impedance with ceramic capacitors. Fits are for X5R 6.3 V parts,
# good to maybe 20 %, taken from vendor curves; no DC bias derating.
import numpy as np


def rail(caps, f_lo, f_hi, r_reg=0.005, l_reg=15e-9, points=300):
    """caps: list of dicts, one for each capacitor on the board, e.g.
           {"uF": 4.7, "case": 1.6}     # case = body length in mm, 1.6 is an 0603
    f_lo, f_hi: band to look at, Hz
    r_reg, l_reg: output resistance and inductance of the regulator, ohm and H

    returns dict with
      z_peak  highest impedance seen by the chip in the band, ohm
      f_peak  where that is, Hz
      area    board area taken by all the capacitors with their pads, mm^2
    """
    f = np.geomspace(f_lo, f_hi, points)
    jw = 2j * np.pi * f
    y = 1 / (r_reg + jw * l_reg)
    area = 0.0
    for cap in caps:
        c, size = cap["uF"], cap["case"]
        if c <= 0 or size <= 0:
            raise ValueError("capacitance and case must be positive")
        if c > 10 * size ** 2.2:
            raise ValueError("nobody makes %.3g uF in a %.2g mm case" % (c, size))
        esr = 0.010 * c ** -0.35                 # ohm
        esl = (0.30 + 0.25 * size) * 1e-9        # H, with vias
        y = y + 1 / (esr + jw * esl + 1 / (jw * c * 1e-6))
        area += (size + 0.6) * (0.5 * size + 0.4)
    z = np.abs(1 / y)
    k = int(np.argmax(z))
    return {"z_peak": float(z[k]), "f_peak": float(f[k]), "area": area}
