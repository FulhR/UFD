"""Concentrating a weak magnetic field on a tiny sensor. See FLUX_CONCENTRATOR.md.

python -m benchmarks.fluxconcentrator     score the stored shapes and write the inputs of the reality filter

Each shape is the upper one of two equal pieces of soft ferrite that face each other, as points (r, z) around the axis. Needs NumPy and SciPy.
"""
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.vacuumforce import Surface

DATA = Path(__file__).with_name("fluxconcentrator")
FERRITE, LOSS = 6500, 26  # relative permeability of MN60, real and imaginary parts, from arXiv 1911.05070
# The two meshes of a shape differ by less than these shares.
GAIN_ERROR, NOISE_ERROR = 0.01, 0.005


class Pair:
    def __init__(self, points, shift=0.0):
        upper = np.array(points) + [0, shift]
        self.surface = Surface([upper, upper[::-1] * [1, -1]])

    def field(self, mu, potential):
        """Field that the pieces add at the centre, along the axis, for an outer potential given on their surface."""
        s, k = self.surface, (mu - 1) / (4 * math.pi)
        double, around = s.matrix(0)
        phi = np.linalg.solve(k * double + np.diag(1 - k * around), potential)
        every, total = np.arange(len(s.a)), 0.0
        for t, r, z, w in s._rule(every, every, np.zeros(len(every)), np.ones(len(every))):
            q = r * r + z * z
            slope = s.normal[:, 0] * -3 * r * z / q ** 2.5 + s.normal[:, 1] * (q ** -1.5 - 3 * z * z / q ** 2.5)
            total += (w * r * 2 * math.pi * (phi[s.first] * (1 - t) + phi[s.second] * t) * slope).sum()
        return -k * total

    def gain(self, mu=FERRITE):
        return 1 + self.field(mu, self.surface.points[:, 1])

    def noise(self, mu=FERRITE):
        """Thermal magnetic noise at 1 Hz as an equivalent outer field, in pT for lengths in mm.

        It follows from the loss when the sensor is replaced by a small loop. The integral of its field squared over the ferrite
        is the derivative, with permeability, of the field that the loop gets back.
        """
        r, z = self.surface.points.T
        source, step = z / np.hypot(r, z) ** 3, 0.02 * mu
        loss = (self.field(mu - step, source) - self.field(mu + step, source)) / (2 * step) * 1e9 / (4 * math.pi)
        return 1e12 * math.sqrt(4 * 1.380649e-23 * 295 * 4e-7 * math.pi * LOSS * loss / (2 * math.pi)) / self.gain(mu)


def main():
    shapes = json.loads((DATA / "shapes.json").read_text())
    print(f"{'shape':27s} {'gain':>8s} {'finer':>8s} {'noise':>8s} {'finer':>8s}")
    for name, shape in shapes.items():
        coarse, fine = (Pair(p) for p in shape["meshes"])
        values = coarse.gain(), fine.gain(), coarse.noise(), fine.noise()
        print(f"{name:27s} " + " ".join(f"{v:8.4g}" for v in values))

    def row(name, kind, a, b, score, error):
        x, y = score(a), score(b)
        return {"name": name, "kind": kind, "design": x, "rival": y, "design_error": error * x, "rival_error": error * y}

    def spec(name, question, rows):
        print(name, *(f"\n  {r['name']}: {r['design']:.4g} against {r['rival']:.4g}" for r in rows))
        text = json.dumps({"name": name, "domain": "magnetic sensors", "question": question, "cases": rows}, indent=1)
        (DATA / f"{name}.json").write_text(text + "\n")

    needle, cone = (shapes[n]["meshes"] for n in ("compact ideal needle", "compact cone"))
    spec("ideal-needle", "Does the best shape of the ideal model concentrate more than a cone?", [
        row("nearly infinite permeability", "simple", needle[1], cone[1], lambda p: Pair(p).gain(1e8), 0.03),
        row("real ferrite", "realistic", needle[0], cone[0], lambda p: Pair(p).gain(), GAIN_ERROR),
        row("finer mesh", "mesh", needle[1], cone[1], lambda p: Pair(p).gain(), GAIN_ERROR)])
    free, rod = (shapes[n]["meshes"] for n in ("long free, least noise", "long T, least noise"))
    spec("quiet-profile", "Does the free profile detect weaker fields than a rod with a disc? Scores are 1 / noise.", [
        row("real ferrite", "realistic", free[0], rod[0], lambda p: 1 / Pair(p).noise(), NOISE_ERROR),
        row("finer mesh", "mesh", free[1], rod[1], lambda p: 1 / Pair(p).noise(), NOISE_ERROR),
        row("permeability 3000", "variation", free[0], rod[0], lambda p: 1 / Pair(p).noise(3000), NOISE_ERROR),
        row("permeability 15000", "variation", free[0], rod[0], lambda p: 1 / Pair(p).noise(15000), NOISE_ERROR),
        row("gap 20 % wider", "variation", free[0], rod[0], lambda p: 1 / Pair(p, 0.0043).noise(), NOISE_ERROR)])


if __name__ == "__main__":
    main()
