"""Check wind-farm layouts for IEA Wind Task 37 case study 1.

python -m benchmarks.windfarm                      check the stored layouts and their reported energy
python -m benchmarks.windfarm score FILE ...       score layouts ("x y" lines or official .yaml files)

Constraints are checked in exact rational arithmetic on the stored decimals. Energy uses ordinary
floating point and follows the published equations, not the search code. See WIND_FARM.md.
"""
import json
import math
import re
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).parent / "windfarm"
RADIUS = {16: 1300, 36: 2000, 64: 3000}
ROSE = (.025, .024, .029, .036, .063, .065, .100, .122,
        .063, .038, .039, .083, .213, .046, .032, .022)
DIAMETER, SPREAD, THRUST = 130.0, 0.0324555, 8 / 9


def read(path):
    """Return the hubs of a layout as pairs of decimal strings."""
    text = Path(path).read_text(encoding="utf-8")
    if Path(path).suffix in (".yaml", ".yml"):
        axes = [re.search(rf"\b{axis}:\s*\[([^\]]*)\]", text) for axis in ("xc", "yc")]
        if None in axes:
            raise ValueError(f"{path}: no xc/yc lists")
        columns = [[value.strip() for value in axis.group(1).split(",")] for axis in axes]
        if len(columns[0]) != len(columns[1]):
            raise ValueError(f"{path}: xc and yc differ in length")
        return list(zip(*columns))
    rows = [tuple(line.split()) for line in text.splitlines() if line.strip()]
    if any(len(row) != 2 for row in rows):
        raise ValueError(f"{path}: expected two numbers per line")
    return rows


def problems(hubs):
    """List every broken rule, using exact arithmetic."""
    if len(hubs) not in RADIUS:
        return [f"{len(hubs)} turbines is not a case-study size"]
    points = [(Fraction(x), Fraction(y)) for x, y in hubs]
    radius = RADIUS[len(hubs)]
    outside = [x * x + y * y for x, y in points if x * x + y * y > radius ** 2]
    found = []
    if outside:
        found.append(f"{len(outside)} turbines outside the boundary, "
                     f"by up to {math.sqrt(max(outside)) - radius:.2g} m")
    for i, (x, y) in enumerate(points):
        for j, (a, b) in enumerate(points[:i]):
            if (x - a) ** 2 + (y - b) ** 2 < 260 ** 2:
                found.append(f"turbines {j} and {i} are closer than two diameters")
    return found


def energy(hubs, directions=16):
    """Annual energy in MWh. More than 16 directions interpolate the official rose linearly."""
    if directions < 16 or directions % 16:
        raise ValueError("directions must be a multiple of 16")
    points = [(float(x), float(y)) for x, y in hubs]
    split, total = directions // 16, 0.0
    for k in range(directions):
        bin_, part = k // split, (k % split) / split
        weight = ((1 - part) * ROSE[bin_] + part * ROSE[(bin_ + 1) % 16]) / split
        angle = math.radians(270 - 360 * k / directions)
        c, s = math.cos(angle), math.sin(angle)
        frame = [(x * c + y * s, y * c - x * s) for x, y in points]
        for u, v in frame:
            squares = 0.0
            for a, b in frame:
                if u > a:
                    width = SPREAD * (u - a) + DIAMETER / math.sqrt(8)
                    deficit = 1 - math.sqrt(1 - THRUST / (8 * width ** 2 / DIAMETER ** 2))
                    squares += (deficit * math.exp(-0.5 * ((v - b) / width) ** 2)) ** 2
            speed = 9.8 * (1 - math.sqrt(squares))
            total += weight * max(0.0, (speed - 4.0) / 5.8) ** 3
    return total * 8760 * 3.35


def main(args):
    if args and args[0] == "score" and len(args) > 1:
        for name in args[1:]:
            hubs = read(name)
            broken = problems(hubs)
            print(f"{name}: {energy(hubs):.4f} MWh with 16 directions, "
                  f"{energy(hubs, 240):.4f} with 240, {'; '.join(broken) or 'all rules hold'}")
        return 0
    if args:
        print(__doc__)
        return 2
    failed = 0
    for name, row in json.loads((HERE / "layouts.json").read_text(encoding="utf-8")).items():
        hubs = read(HERE / name)
        broken = problems(hubs)
        for directions in (16, 240):
            value, stated = energy(hubs, directions), row[f"mwh_{directions}"]
            if abs(value - stated) > 0.001:
                broken.append(f"energy with {directions} directions is {value:.4f}, not {stated}")
        print(name, "; ".join(broken) or f"ok, {row['mwh_16']} and {row['mwh_240']} MWh")
        failed += bool(broken)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
