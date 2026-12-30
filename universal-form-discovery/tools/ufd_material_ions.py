#!/usr/bin/env python3
"""How an ion moves through a crystal, with a trained potential (needs ase, spglib and mace-torch).

  ufd_material_ions.py CASES.json --out IONS.jsonl --model FILE [--ion Li] [--only TAG ...] [--workers 4]

CASES holds one crystal for each tag: {"symbols": [...], "cell": [[..]*3]*3, "fractions": [[..]*3 ...]}. Every jump into an empty
neighbouring site that symmetry does not repeat is calculated as a path of images, and the answer is the lowest barrier with which
the ion crosses the whole crystal in one, two and three directions. A case with "start" and "end" crystals gives one given path.
It does not say how many empty sites the real crystal has, so a low barrier does not prove a good conductor.
"""
from __future__ import annotations

import argparse
import itertools
import json
import time
import warnings
from pathlib import Path
from typing import Any

import numpy as np

warnings.filterwarnings("ignore")
_calculators: dict[str, Any] = {}


def _calculator(model: str) -> Any:
    if model not in _calculators:
        import torch
        from mace.calculators import MACECalculator
        device = "cuda" if torch.cuda.is_available() else "cpu"
        if device == "cpu":
            torch.set_num_threads(1)
        _calculators[model] = MACECalculator(model_paths=model, device=device, default_dtype="float32")
    return _calculators[model]


def _crystal(raw: dict[str, Any]) -> Any:
    from ase import Atoms
    return Atoms(raw["symbols"], cell=raw["cell"], scaled_positions=raw["fractions"], pbc=True)


def span(edges: list, sites: list[int]) -> int:
    """In how many directions the jumps cross the whole crystal: the rank of the closed loops that end in another cell."""
    near: dict[int, list] = {}
    for i, j, v in edges:
        near.setdefault(i, []).append((j, np.array(v)))
    place: dict[int, Any] = {}
    best = 0
    for s in sites:
        if s in place:
            continue
        place[s], todo, loops = np.zeros(3, int), [s], []
        while todo:
            i = todo.pop()
            for j, v in near.get(i, []):
                q = place[i] + v
                if j in place:
                    loops.append(q - place[j])
                else:
                    place[j] = q
                    todo.append(j)
        loops = [w for w in loops if w.any()]
        if loops:
            best = max(best, int(np.linalg.matrix_rank(np.array(loops))))
    return best


def jumps(a: Any, ion: str, longest: float, tol: float = 1e-2) -> list[dict[str, Any]]:
    """Jumps between sites of the ion that symmetry does not repeat, each with all its copies as (from, to, cell)."""
    import spglib
    p, cell = a.get_scaled_positions(), a.cell.array
    sites = [i for i, s in enumerate(a.get_chemical_symbols()) if s == ion]
    symmetry = spglib.get_symmetry((cell, p, a.numbers), symprec=tol)
    reach = [int(np.ceil(longest * h)) + 1 for h in np.linalg.norm(np.linalg.inv(cell).T, axis=1)]
    cells = list(itertools.product(*(range(-k, k + 1) for k in reach)))
    length = {}
    for i in sites:
        for j in sites:
            for v in cells:
                d = float(np.linalg.norm((p[j] + v - p[i]) @ cell))
                if 0.3 < d <= longest:
                    length[(i, j, v)] = d

    def image(r, t, i, v):
        q = r @ (p[i] + v) + t
        for k in sites:
            w = q - p[k]
            if np.linalg.norm((w - np.round(w)) @ cell) < 10 * tol:
                return k, np.round(w).astype(int)
        raise ValueError("the symmetry does not carry the sites into each other")

    out, seen = [], set()
    for e in sorted(length, key=lambda e: (round(length[e], 3), e)):
        if e in seen:
            continue
        copies = set()
        for r, t in zip(symmetry["rotations"], symmetry["translations"]):
            (k, x), (m, y) = image(r, t, e[0], np.zeros(3)), image(r, t, e[1], np.array(e[2]))
            f = tuple(int(q) for q in y - x)
            copies |= {(k, m, f), (m, k, tuple(-q for q in f))}
        seen |= copies
        u = (p[e[1]] + e[2] - p[e[0]]) @ cell
        far = np.linalg.norm(u)
        crossed = False  # a jump that passes over another site is two jumps
        for k in sites:
            for v in cells:
                w = (p[k] + v - p[e[0]]) @ cell
                x = w @ u / far
                crossed |= bool(0.3 < x < far - 0.3 and np.linalg.norm(w - x * u / far) < 0.8)
        if not crossed:
            out.append({"from": e[0], "to": e[1], "cell": list(e[2]), "length": round(length[e], 4), "copies": sorted(copies)})
    return out


def _block(a: Any, far: float) -> list[int]:
    """How often to repeat the cell so that every copy of the empty site is at least this far away."""
    n = [1, 1, 1]
    around = [v for v in itertools.product((-1, 0, 1), repeat=3) if any(v)]
    while True:
        big = np.array(n)[:, None] * a.cell.array
        v = min(around, key=lambda v: np.linalg.norm(np.dot(v, big)))
        if np.linalg.norm(np.dot(v, big)) >= far:
            return n
        n[min((i for i in range(3) if v[i]), key=lambda i: np.linalg.norm(big[i]))] += 1


def _ends(a: Any, jump: dict[str, Any], far: float) -> tuple[Any, Any, int]:
    from ase import Atoms
    n, p, symbols = _block(a, far), a.get_scaled_positions(), a.get_chemical_symbols()
    cells = list(itertools.product(*map(range, n)))
    big = Atoms([s for _ in cells for s in symbols], positions=[(q + c) @ a.cell.array for c in cells for q in p],
                cell=np.array(n)[:, None] * a.cell.array, pbc=True)
    first = jump["from"]
    second = cells.index(tuple(int(x) % m for x, m in zip(jump["cell"], n))) * len(a) + jump["to"]
    if first == second:
        raise ValueError("the block is too small for this jump")
    start = big[[k for k in range(len(big)) if k != first]]
    end, moving = start.copy(), second - (first < second)
    step = np.linalg.solve(big.cell.array.T, big.positions[first] - big.positions[second])
    end.positions[moving] = start.positions[moving] + (step - np.round(step)) @ big.cell.array
    return start, end, moving


def path(start: Any, end: Any, model: str, images: int, force: float) -> dict[str, Any]:
    """Barrier of one path, seen from its start, with a climbing image."""
    from ase.mep import NEB
    from ase.optimize import BFGS, FIRE
    begun = time.time()
    for x in (start, end):
        x.calc = _calculator(model)
        BFGS(x, logfile=None).run(fmax=force, steps=150)
    zero = start.get_potential_energy()
    row = [start] + [start.copy() for _ in range(images)] + [end]
    for x in row[1:-1]:
        x.calc = _calculator(model)
    band = NEB(row, k=0.5, climb=False, allow_shared_calculator=True, method="improvedtangent")
    band.interpolate("idpp", mic=True)
    FIRE(band, logfile=None).run(fmax=0.15, steps=60)
    band.climb = True
    done = FIRE(band, logfile=None).run(fmax=force, steps=150)
    energies = [float(x.get_potential_energy() - zero) for x in row]
    return {"energies": [round(e, 4) for e in energies], "forward": round(max(energies), 4),
            "barrier": round(max(energies) - min(0.0, energies[-1]), 4), "converged": bool(done), "atoms": len(start),
            "seconds": round(time.time() - begun, 1)}


def _job(job: tuple) -> dict[str, Any]:
    kind, a, b, model, images, force, far = job
    try:
        if kind == "path":
            return path(a, b, model, images, force)
        start, end, moving = _ends(a, b, far)
        found = path(start, end, model, images, force)
        if np.linalg.norm(end.positions[moving] - start.positions[moving]) < 0.5 * b["length"]:
            found |= {"barrier": None, "error": "one end falls into the other: the empty site is not stable there"}
        return found
    except Exception as error:  # one broken jump must not lose the others
        return {"barrier": None, "error": repr(error)[:300]}


def through(found: list[dict[str, Any]], sites: list[int]) -> list[float | None]:
    """Lowest barrier with which the ion crosses the crystal in one, two and three directions."""
    out: list[float | None] = [None] * 3
    edges: list = []
    for j in sorted((j for j in found if j.get("barrier") is not None), key=lambda j: j["barrier"]):
        edges += j["copies"]
        for k in range(span(edges, sites)):
            out[k] = j["barrier"] if out[k] is None else out[k]
    return out


def relaxed(a: Any, model: str) -> Any:
    from ase.constraints import FixSymmetry
    from ase.filters import FrechetCellFilter
    from ase.optimize import FIRE
    a = a.copy()
    a.calc = _calculator(model)
    a.set_constraint(FixSymmetry(a, symprec=1e-2))
    FIRE(FrechetCellFilter(a), logfile=None).run(fmax=0.02, steps=200)
    a = a.copy()
    a.set_constraint()
    return a


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cases", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="one line is added for each crystal; the ones already there are skipped")
    parser.add_argument("--model", required=True, help="a MACE model file")
    parser.add_argument("--ion", default="Li")
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--images", type=int, default=5)
    parser.add_argument("--force", type=float, default=0.05, help="largest force left, eV per angstrom")
    parser.add_argument("--far", type=float, default=9.5, help="least distance between copies of the empty site, angstrom")
    parser.add_argument("--most", type=int, default=8, help="most jumps calculated for each crystal, the shortest first")
    args = parser.parse_args(argv)
    from multiprocessing import get_context
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    done = {json.loads(q)["tag"] for q in args.out.read_text(encoding="utf-8").splitlines()} if args.out.exists() else set()
    tags = [t for t in (args.only or cases) if t not in done]
    with get_context("spawn").Pool(args.workers) as pool:
        waiting = []
        for tag in tags:
            case, ion = cases[tag], cases[tag].get("ion", args.ion)
            if "start" in case:
                job = ("path", _crystal(case["start"]), _crystal(case["end"]), args.model, args.images, args.force, args.far)
                waiting.append((tag, ion, None, [], pool.map_async(_job, [job])))
                continue
            a = relaxed(_crystal(case), args.model)
            sites = [i for i, s in enumerate(case["symbols"]) if s == ion]
            for longest in np.arange(4.0, 6.51, 0.25):  # just far enough to cross the crystal in three directions
                found = jumps(a, ion, float(longest))
                if span([c for j in found for c in j["copies"]], sites) == 3:
                    break
            found = found[:args.most]
            waiting.append((tag, ion, a, found, pool.map_async(_job, [("jump", a, j, args.model, args.images, args.force, args.far) for j in found], 1)))
        for tag, ion, a, found, answer in waiting:
            rows = answer.get()
            row: dict[str, Any] = {"tag": tag, "ion": ion, "model": Path(args.model).name}
            if a is None:
                row |= rows[0]
            else:
                for j, r in zip(found, rows):
                    j.update(r)
                sites = [i for i, s in enumerate(a.get_chemical_symbols()) if s == ion]
                row |= {"through": through(found, sites), "cell": a.cell.tolist(), "fractions": a.get_scaled_positions().tolist(), "jumps": found}
            with args.out.open("a", encoding="utf-8") as out:
                out.write(json.dumps(row) + "\n")
            print(tag, row.get("through", row.get("forward")), row.get("error", ""), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
