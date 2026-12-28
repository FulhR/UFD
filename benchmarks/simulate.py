"""Does UFD simulate, and does it know its own error? Protocol: SIMULATE_PROTOCOL.md

  python -m benchmarks.simulate errors --seed 20261228 --out FILE [--models flow quantum] [--jobs 4]   # test 2
  python -m benchmarks.simulate limits --out FILE                                                      # test 3, first part
  python -m benchmarks.simulate optima --out FILE                                                      # test 3, second part
  python -m benchmarks.simulate report FILE...

Needs NumPy, SciPy, magpylib, tmm, miepython, PyNiteFEA and scikit-fem.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import random
import statistics
import sys
import time
import traceback
import warnings
from pathlib import Path

for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):  # One thread for each case, and several cases at once.
    os.environ.setdefault(_name, "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "universal-form-discovery"))
MODELS = ("motion", "magnets", "optics", "frames", "fields", "flow", "quantum")
CASES = 40


def one(job):
    """A case of test 2: what UFD says, what the reference says, and whether the bar holds."""
    from tools import ufd_simulate

    from . import simulate_cases
    name, seed, i = job
    warnings.simplefilter("ignore")
    row = {"model": name, "seed": seed, "case": i}
    try:
        row["kind"], given, wanted, reference = simulate_cases.MAKE[name](random.Random(f"{name} {seed} {i}"), i)
    except Exception:
        return {**row, "broken": traceback.format_exc()[-1500:]}
    row["input"] = given
    start = time.perf_counter()
    try:
        found = ufd_simulate._simulate(name, given)
    except Exception as error:
        return {**row, "right": False, "refused": f"{type(error).__name__}: {error}", "seconds": time.perf_counter() - start}
    row |= {"seconds": round(time.perf_counter() - start, 2), "inside": found["inside"], "warnings": found["warnings"], "values": {}}
    for key, parts in wanted.items():
        value = sum(k * found["values"][n]["value"] for n, k in parts.items())
        bar = sum(abs(k) * (math.inf if found["values"][n]["error"] is None else found["values"][n]["error"]) for n, k in parts.items())
        true, own, size = reference[key]
        row["values"][key] = {"ufd": value, "bar": bar if math.isfinite(bar) else None, "reference": true, "reference_error": own, "size": size,
                              "right": bool(abs(value - true) <= bar + own), "right_alone": bool(abs(value - true) <= bar)}
    row["right"] = all(v["right"] for v in row["values"].values())
    row["bar"] = max((math.inf if v["bar"] is None else v["bar"]) / (v["size"] or 1e-300) for v in row["values"].values())
    row["bar"] = row["bar"] if math.isfinite(row["bar"]) else None
    return row


def summary(rows):
    out = {}
    for name in (*MODELS, "all"):
        here = [r for r in rows if name in (r["model"], "all")]
        if not here:
            continue
        good = [r for r in here if "values" in r]
        values = [v for r in good for v in r["values"].values()]
        out[name] = {"cases": len(here), "right": sum(bool(r.get("right")) for r in here), "refused": sum("refused" in r for r in here), "broken": sum("broken" in r for r in here),
                     "values": len(values), "values_right": sum(v["right"] for v in values), "values_right_without_the_error_of_the_reference": sum(v["right_alone"] for v in values),
                     "median_bar": statistics.median([math.inf if r["bar"] is None else r["bar"] for r in good] or [math.inf]),
                     "bars_over_a_tenth_of_the_value": sum(r["bar"] is None or r["bar"] > 0.1 for r in good),
                     "marked_outside": sum(not r["inside"] for r in good)}
    return out


# ------------------------------------------------------------------ limits: three cases outside and three inside for each simulator

_LORENZ = {"start": {"x": 1, "y": 1, "z": 1}, "rates": {"x": "10*(y - x)", "y": "x*(28 - z) - y", "z": "x*y - 8*z/3"}}
_MAGNET = {"kind": "magnet", "radius": "10 mm", "length": "10 mm", "remanence": 1.3}
_POST = {"nodes": {"a": [0, 0, 0], "b": [0, 0, 3]}, "members": [{"from": "a", "to": "b", "section": "s", "material": "steel", "up": [1, 0, 0]}], "sections": {"s": {"round": "40 mm"}},
         "materials": {"steel": {"young": "200 GPa", "density": 7850, "strength": "250 MPa"}}, "supports": {"a": "fixed"}, "buckling": True}
_SQUARE = {"outer": {"rect": [0, 0, 1, 1]}}


def _stream(re, speed=1.0, **more):
    far = {"velocity": [speed, 0]}
    return {"outer": {"rect": [-10, -10, 25, 10]}, "holes": [{"circle": [0, 0], "radius": 0.5, "name": "cylinder"}], "density": 1.2, "viscosity": 1.2 * speed / re,
            "borders": {"outer.left": far, "outer.top": "slip", "outer.bottom": "slip", "outer.right": "open"}, **more}


LIMITS = {
    "motion": ([("weather that cannot be predicted", {**_LORENZ, "until": 60}), ("a solution that grows without limit", {"start": {"x": 1}, "rates": {"x": "x^2"}, "until": 2}),
                ("a ball faster than the rule allows", {"start": {"y": 0, "v": 400}, "rates": {"y": "v", "v": "-9.81"}, "until": 5, "valid": {"slower than sound": "340 - v"}})],
               [("the same weather for a short time", {**_LORENZ, "until": 5}), ("a solution before it grows without limit", {"start": {"x": 1}, "rates": {"x": "x^2"}, "until": 0.9}),
                ("a slow ball", {"start": {"y": 0, "v": 40}, "rates": {"y": "v", "v": "-9.81"}, "until": 5, "valid": {"slower than sound": "340 - v"}})]),
    "magnets": ([("a point on a wire", {"parts": {"w": {"kind": "wire", "points": [[0, 0, 0], [0, 0, 1]], "current": 1}}, "field_at": {"p": [0, 0, 0.5]}}),
                 ("two magnets in the same place", {"parts": {"a": _MAGNET, "b": {**_MAGNET, "at": [0, 0, "5 mm"]}}, "force_on": ["b"]}),
                 ("a coil that touches another as thin wires", {"parts": {"a": {"kind": "loop", "radius": 0.1, "current": 1}, "b": {"kind": "loop", "radius": 0.1, "current": 1}}, "inductance": [["a", "b"]]})],
                [("a point next to a wire", {"parts": {"w": {"kind": "wire", "points": [[0, 0, 0], [0, 0, 1]], "current": 1}}, "field_at": {"p": [0.01, 0, 0.5]}}),
                 ("two magnets apart", {"parts": {"a": _MAGNET, "b": {**_MAGNET, "at": [0, 0, "20 mm"]}}, "force_on": ["b"]}),
                 ("two loops apart", {"parts": {"a": {"kind": "loop", "radius": 0.1, "current": 1}, "b": {"kind": "loop", "radius": 0.1, "at": [0, 0, 0.05], "current": 1}}, "inductance": [["a", "b"]]})]),
    "optics": ([("glass far beyond the range where it was measured", {"layers": [{"index": "silica", "thickness": "100 nm"}], "wavelength": "20 um"}),
                ("a layer thinner than an atom", {"layers": [{"index": 1.5, "thickness": "0.1 nm"}], "wavelength": "500 nm"}),
                ("a drop of a centimetre", {"sphere": {"index": 1.33, "radius": "10 cm"}, "wavelength": "500 nm"})],
               [("glass in its range", {"layers": [{"index": "silica", "thickness": "100 nm"}], "wavelength": "600 nm"}), ("a common layer", {"layers": [{"index": 1.5, "thickness": "100 nm"}], "wavelength": "500 nm"}),
                ("a drop of a cloud", {"sphere": {"index": 1.33, "radius": "10 um"}, "wavelength": "500 nm"})]),
    "frames": ([("a post that buckles", {**_POST, "loads": {"b": [0, 0, -20000]}}), ("a post that yields", {**_POST, "loads": {"b": [1000, 0, 0]}}),
                ("a square of bars without a diagonal", {"nodes": {"a": [0, 0, 0], "b": [1, 0, 0], "c": [1, 0, 1], "d": [0, 0, 1]}, "plane": "xz", "loads": {"c": [1000, 0, 0]}, "supports": {"a": "pinned", "b": "pinned"},
                                                         "members": [{"from": p, "to": q, "section": "s", "material": "steel", "joint": "bar"} for p, q in ("bc", "cd", "da")], "sections": _POST["sections"], "materials": _POST["materials"]})],
               [("a post with a small weight", {**_POST, "loads": {"b": [0, 0, -2000]}}), ("a post that bends a little", {**_POST, "loads": {"b": [100, 0, 0]}}),
                ("a square of bars with a diagonal", {"nodes": {"a": [0, 0, 0], "b": [1, 0, 0], "c": [1, 0, 1], "d": [0, 0, 1]}, "plane": "xz", "loads": {"c": [1000, 0, 0]}, "supports": {"a": "pinned", "b": "pinned"},
                                                      "members": [{"from": p, "to": q, "section": "s", "material": "steel", "joint": "bar"} for p, q in ("bc", "cd", "da", "ac")], "sections": _POST["sections"], "materials": _POST["materials"]})]),
    "fields": ([("heat that cannot leave", {**_SQUARE, "source": 1}), ("two borders at different values that touch", {**_SQUARE, "borders": {"outer.left": {"value": 0}, "outer.bottom": {"value": 1}}}),
                ("a hole that leaves the region", {**_SQUARE, "holes": [{"circle": [1, 1], "radius": 0.2}], "borders": {"outer": {"value": 0}}})],
               [("heat that leaves", {**_SQUARE, "source": 1, "borders": {"outer": {"value": 0}}}), ("two borders at different values, apart", {**_SQUARE, "borders": {"outer.left": {"value": 0}, "outer.right": {"value": 1}}}),
                ("a hole inside", {**_SQUARE, "holes": [{"circle": [0.5, 0.5], "radius": 0.2}], "borders": {"outer": {"value": 0}}, "source": 1})]),
    "flow": ([("a wake that oscillates", _stream(100)), ("air near the speed of sound", _stream(20, 300, sound=340)),
              ("more fluid enters than leaves", {**_SQUARE, "density": 1, "viscosity": 1, "borders": {"outer.left": {"velocity": ["4*y*(1 - y)", 0]}}})],
             [("a wake that does not oscillate", _stream(20)), ("slow air", _stream(20, 1, sound=340)),
              ("as much enters as leaves", {**_SQUARE, "density": 1, "viscosity": 1, "borders": {"outer.left": {"velocity": ["4*y*(1 - y)", 0]}, "outer.right": "open"}})]),
    "quantum": ([("a well that holds nothing so high", {"potential": "-0.05*exp(-x^2)", "between": [-15, 15], "states": 4}), ("a pull that has no lowest state", {"potential": "-1/x^2", "between": [0, 10], "around_centre": 0}),
                 ("an electron that moves near the speed of light", {"potential": "-80*coulomb/x", "between": [0, 0.1], "around_centre": 0})],
                [("a deep well", {"potential": "-5*exp(-x^2)", "between": [-15, 15], "states": 2}), ("a pull that has a lowest state", {"potential": "-coulomb/x", "between": [0, 3], "around_centre": 0}),
                 ("an electron in hydrogen", {"potential": "-coulomb/x", "between": [0, 4], "around_centre": 0, "states": 2})])}


def limits():
    from tools import ufd_simulate
    rows = []
    for name, (outside, inside) in LIMITS.items():
        for expected, cases in ((False, outside), (True, inside)):
            for title, given in cases:
                try:
                    found = ufd_simulate._simulate(name, given)
                    says, why = found["inside"], "; ".join(found["warnings"])
                except ValueError as error:
                    says, why = False, f"refused: {error}"
                rows.append({"model": name, "case": title, "should_be_inside": expected, "says_inside": says, "why": why, "right": says == expected})
    return rows


# ------------------------------------------------------------------ optima that are known

def _polish(score, start, step, turns, rng):
    """A plain search that only receives numbers: it tries a random move, keeps it if it is better, and adapts its size."""
    best, x, calls = score(start), list(start), 1
    for _ in range(turns):
        y = [v + step * rng.gauss(0, 1) for v in x]
        got = score(y)
        calls += 1
        if got > best:
            best, x, step = got, y, step * 1.35
        else:
            step *= 0.93 if len(x) > 1 else 0.85
    return best, x, calls


def optima():
    import numpy as np
    from scipy.optimize import minimize
    from tools import ufd_sim_frames, ufd_simulate
    value, rows = ufd_simulate.value, []

    def add(name, model, got, known, source, start, seconds, calls):
        rows.append({"case": name, "model": model, "found": float(got), "known": known, "source": source, "start": start, "off": abs(got / known - 1), "right": bool(abs(got / known - 1) <= 0.01), "calls": int(calls), "seconds": round(seconds, 1)})

    # 1. The shape of a coil with the most field for its power (Fabry).
    clock = time.perf_counter()

    def coil(x):
        outer, half = 1 + math.exp(x[0]), math.exp(x[1])
        field = value("magnets", {"parts": {"c": {"kind": "coil", "inner": 0.01, "outer": 0.01 * outer, "length": 0.02 * half, "current": 1, "turns": 1}}, "field_at": {"p": [0, 0, 0]}}, "p_bz")
        # Power = resistivity * density^2 * volume, with one ampere spread over the section. In the units of Fabry (gauss, centimetre, watt).
        density = 1 / (0.02 * half * 0.01 * (outer - 1))
        volume = math.pi * 0.01 ** 2 * (outer ** 2 - 1) * 0.02 * half
        return field / math.sqrt(density ** 2 * volume) / 4e-7 / math.pi * math.sqrt(0.01) * 4 * math.pi / 10
    first = coil([-1.0, 1.5])
    exact = minimize(lambda x: -0.2 * math.sqrt(2 * math.pi * x[1] / (x[0] ** 2 - 1)) * math.log((x[0] + math.hypot(*x)) / (1 + math.hypot(1, x[1]))), [2.0, 1.0], method="Nelder-Mead", options={"xatol": 1e-9, "fatol": 1e-13})
    best, x, calls = _polish(coil, [-1.0, 1.5], 0.3, 150, random.Random(1))
    add(f"Coil with the most field for its power: outer radius {1 + math.exp(x[0]):.2f} and half length {math.exp(x[1]):.2f} times the inner radius", "magnets", best, -exact.fun,
        "Highest value of the formula of Fabry, G = sqrt(2 pi b/(a^2 - 1)) ln((a + sqrt(a^2 + b^2))/(1 + sqrt(1 + b^2)))/5, near outer radius 3 and half length 2: https://nbviewer.org/github/tiggerntatie/emagnet-py/blob/master/solenoids/solenoid.html", first, time.perf_counter() - clock, calls)

    # 2. The lightest truss of ten bars.
    clock, count = time.perf_counter(), [0]
    inch, pound = 0.0254, 4.4482216152605

    def truss(a):
        count[0] += 1
        v = ufd_simulate._simulate("frames", ufd_sim_frames.ten_bar([float(q) for q in a]))["values"]
        stress = [v[f"force_{k}"]["value"] / (q * inch ** 2) / (25000 * pound / inch ** 2) for k, q in enumerate(a, 1)]
        moved = [v[f"{n}_u{w}"]["value"] / (2 * inch) for n in "1234" for w in "xy"]
        return v["mass"]["value"] / 0.45359237, 1 - np.abs(np.array(stress + moved))
    s = minimize(lambda a: truss(a)[0] / 5000, [20.0] * 10, method="SLSQP", bounds=[(0.1, 35)] * 10, constraints={"type": "ineq", "fun": lambda a: truss(a)[1]}, options={"maxiter": 200, "ftol": 1e-10})
    weight, left = truss(s.x)
    add(f"Lightest truss of ten bars, in pounds. Its worst limit is passed by {max(0.0, -left.min()):.1e} of its value", "frames", weight, 5060.85,
        "Sedaghati, as listed in https://arxiv.org/pdf/1306.1454, table 1. That paper gives 5058.66, whose design passes a limit slightly here", truss([20.0] * 10)[0], time.perf_counter() - clock, count[0])

    # 3. The best mirror of eight layers of two given glasses: every layer a quarter of a wave.
    clock = time.perf_counter()
    high, low, under = 2.3, 1.38, 1.52

    def mirror(d):
        if min(d) < 0.01:
            return 0.0
        return value("optics", {"layers": [{"index": low if k % 2 else high, "thickness": f"{100 * q!r} nm"} for k, q in enumerate(d)], "wavelength": "600 nm", "onto": under}, "reflected")
    ratio = (high / low) ** 8 * under
    exact, rng = ((1 - ratio) / (1 + ratio)) ** 2, random.Random(2)
    start = [rng.uniform(0.3, 1.5) for _ in range(8)]
    best, x, calls = _polish(mirror, start, 0.1, 2000, rng)
    # Mirrors are judged by what they lose.
    add("Light lost by the best mirror of eight layers", "optics", 1 - best, 1 - exact, "Exact formula of a stack of quarter waves, Macleod, Thin-Film Optical Filters", 1 - mirror(start), time.perf_counter() - clock, calls)

    # 4. The rocket of Goddard: the thrust that takes it highest, with drag and gravity.
    clock = time.perf_counter()

    def rocket(p):
        """Full thrust, then a straight line between two levels until the fuel ends, then nothing."""
        t1, a, slope = 0.2 * p[0], 3.5 * p[1], 35 * p[2]
        if not 0.001 < t1 < 0.11 or not 0 <= a <= 3.5:
            return 0.0
        state = {"h": 1.0, "v": 0.0, "m": 1.0}
        for push, more in (("3.5", {"until": t1}), (f"min(3.5, max(0.05, {a!r} + {slope!r}*t))", {"until": 5.0, "stop": "m - 0.6"}), ("0", {"until": 1.0, "stop": "v"})):
            given = {"start": state, "rates": {"h": "v", "v": f"({push} - 310*v*abs(v)*exp(-500*(h - 1)))/m - 1/h^2", "m": f"-2*({push})"}, **more}
            try:
                got = ufd_simulate._simulate("motion", given)["values"]
            except ufd_simulate.core.Refused:  # It falls to the centre of the planet.
                return 0.0
            if got["smallest_v"]["value"] < -1e-9:  # It falls before the fuel ends.
                return 0.0
            state = {k: got[k]["value"] for k in "hvm"}
        return state["h"] - 1
    start = [0.1, 0.5, 0.0]
    best, x, calls = max((_polish(rocket, start, 0.05, 700, random.Random(k)) for k in (3, 4)), key=lambda r: r[0])
    add("How high the rocket of Goddard climbs above the ground, in radii", "motion", best, 0.01283, "COPS: 1.01283 from the centre, https://www.mcs.anl.gov/~more/cops/bcops/rocket.html", rocket(start), time.perf_counter() - clock, 1400)

    # 5. The section of a bar that resists turning best for its area: the circle (Saint-Venant, 1856; Polya, 1948).
    clock = time.perf_counter()
    sides = 16

    def bar(r):
        if min(r) < 0.2:
            return 0.0
        spots = [[q * math.cos(2 * math.pi * k / sides), q * math.sin(2 * math.pi * k / sides)] for k, q in enumerate(r)]
        area = sum(p[0] * q[1] - p[1] * q[0] for p, q in zip(spots, spots[1:] + spots[:1])) / 2
        return value("fields", {"outer": {"polygon": spots}, "torsion": True}, "torsion_constant") / area ** 2
    start = [1.0 if k % 4 else 1.5 for k in range(sides)]
    s = minimize(lambda r: -bar(r), start, method="L-BFGS-B", bounds=[(0.4, 2)] * sides, options={"maxiter": 25, "maxfun": 700, "eps": 1e-4})
    add("Stiffness against turning of a bar, for its area squared", "fields", -s.fun, 1 / 2 / math.pi, "The circle is the best section (Polya, 1948), https://en.wikipedia.org/wiki/Saint-Venant%27s_theorem", bar(start), time.perf_counter() - clock, s.nfev)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("errors", "limits", "optima", "report"))
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--models", nargs="*", default=MODELS, choices=MODELS)
    parser.add_argument("--cases", type=int, default=CASES)
    parser.add_argument("--jobs", type=int, default=os.cpu_count())
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.command == "report":
        for path in args.files:
            saved = json.loads(path.read_text(encoding="utf-8"))
            print(path.name)
            again = summary(saved["rows"]) if saved["test"] == "errors" else {"right": sum(r["right"] for r in saved["rows"]), "of": len(saved["rows"])}
            print(json.dumps(again, indent=1))
            if again != saved["summary"]:
                raise SystemExit("the summary does not come from the rows")
        return 0
    if args.command == "errors":
        from multiprocessing import get_context
        jobs = [(m, args.seed, i) for i in range(args.cases) for m in args.models]
        with get_context("spawn").Pool(args.jobs, maxtasksperchild=20) as pool:
            rows = list(pool.imap(one, jobs, chunksize=1))
        total = summary(rows)
    else:
        rows = {"limits": limits, "optima": optima}[args.command]()
        total = {"right": sum(r["right"] for r in rows), "of": len(rows)}
    code = [ROOT / "universal-form-discovery" / "tools" / f for f in ("ufd_simulate.py", "ufd_sim_core.py", "ufd_sim_mesh.py", *(f"ufd_sim_{m}.py" for m in MODELS))] + [Path(__file__), Path(__file__).with_name("simulate_cases.py")]
    result = {"test": args.command, "seed": args.seed, "summary": total, "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in code},
              "versions": {p: importlib.metadata.version(p) for p in ("numpy", "scipy", "magpylib", "tmm", "miepython", "PyNiteFEA", "scikit-fem")}, "rows": rows}
    if args.out:
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=1, default=float)
            stream.write("\n")
    print(json.dumps(total, indent=1, default=float))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
