"""Temperature of the strips behind the target: python -m benchmarks.slowpositrons.heat fill height(mm) first last file.dose.npy [more files]

The files come from shower.py with "dose": true, zmin 0 and zmax 20; first and last are the limits of the stack in z (mm). Each strip is 10 mm long, held at both ends,
and loses heat only along itself. Radiation and the neighbours, which would cool it, are ignored, and so is the resistance of the supports.
"""
import json
import math
import sys
import numpy as np

CURRENT, CONDUCTIVITY, CELL, SLICE = 286e-6, 100., .5e-3, .5e-3        # A; W/m/K, tungsten near 1500 K, the lowest of the range used; m; m


def rise(dose, fill, length=10):
    """Temperature over the supports for every cell (x, y, z). Length in mm."""
    dose = ((dose + dose[::-1] + dose[:, ::-1] + dose[::-1, ::-1]) / 4)[20 - length:20 + length]
    power = dose * CURRENT * 1e6 / (CELL * CELL * SLICE * fill)        # W/m3 of tungsten
    n = dose.shape[0]
    a = 2 * np.eye(n) - np.eye(n, k=1) - np.eye(n, k=-1)
    a[0, 0] = a[-1, -1] = 3                                            # the support is half a cell away
    return np.linalg.solve(a, (power * CELL**2 / CONDUCTIVITY).reshape(n, -1)).reshape(dose.shape)


if __name__ == "__main__":
    fill, height, first, last = map(float, sys.argv[1:5])
    dose = np.mean([np.load(f) for f in sys.argv[5:]], axis=0)
    rows, z = slice(round(20 - height), round(20 + height)), slice(math.floor(first * 2), math.ceil(last * 2))
    share = np.array([min(last, (k + 1) / 2) - max(first, k / 2) for k in range(z.start, z.stop)]) * 2      # part of each slice that has foils
    t = rise(dose, fill)[:, rows, z] / share
    watts = dose[:, rows, z].sum((0, 1)) * CURRENT * 1e6
    print(json.dumps(dict(watts=round(float(watts.sum()), 1), watts_first_slice=round(float(watts[0]), 2), highest_rise=round(float(t.max())),
                          along_z=[round(float(v)) for v in t.max((0, 1))])))
