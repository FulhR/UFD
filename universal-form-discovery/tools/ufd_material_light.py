#!/usr/bin/env python3
"""Which light a crystal absorbs: its energy gap with three descriptions of the electrons (needs GPAW).

  GPAW_MPI_BACKEND=cgpaw mpiexec -n 4 python ufd_material_light.py CASES.json --out LIGHT.jsonl [--only TAG ...]

CASES holds one crystal for each tag: {"symbols": [...], "cell": [[..]*3]*3, "fractions": [[..]*3 ...]}. For closed shells only: magnetic
crystals and heavy atoms whose levels split by spin-orbit are outside. The gap is given as [lowest, lowest without change of
momentum], in eV. PBE is the usual description and falls short; TB09 and GLLB-SC were made for gaps.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

import numpy as np


def gap(a: Any, name: str, cutoff: float, spacing: float) -> dict[str, Any]:
    from gpaw import GPAW, PW, FermiDirac
    begun = time.time()
    sides = np.linalg.norm(np.array(a.cell.reciprocal()), axis=1)
    mesh = tuple(int(max(2, np.ceil(q / spacing - 0.05))) for q in sides)
    probe = GPAW(mode=PW(200), kpts=(1, 1, 1), txt=None)
    probe.initialize(a)
    electrons = int(round(probe.wfs.nvalence))
    if electrons % 2:
        raise ValueError("an odd number of electrons: not a closed shell")
    full = electrons // 2
    c = GPAW(mode=PW(cutoff), xc=name, kpts={"size": mesh, "gamma": True}, nbands=int(full * 1.2) + 6, occupations=FermiDirac(0.01),
             convergence={"energy": 1e-3, "density": 1e-3, "eigenstates": 1e-5, "bands": full + 1}, maxiter=250, txt=None)
    b = a.copy()
    b.calc = c
    b.get_potential_energy()
    levels = np.array([c.get_eigenvalues(kpt=k) for k in range(len(c.get_ibz_k_points()))])
    up, down = levels[:, full], levels[:, full - 1]
    found = [float(up.min() - down.max()), float((up - down).min())]
    if name == "GLLBSC":
        if found[0] <= 0.02:
            raise ValueError("no gap, so there is no discontinuity to add")
        response = c.hamiltonian.xc.response
        extra = response.calculate_discontinuity(response.calculate_discontinuity_potential(down.max(), up.min()))[1]
        found = [g + float(extra) for g in found]
    return {"gap": [round(g, 3) for g in found], "mesh": mesh, "seconds": round(time.time() - begun, 1)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cases", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="one line is added for each crystal; the ones already there are skipped")
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--with", dest="names", nargs="*", default=["PBE", "TB09", "GLLBSC"])
    parser.add_argument("--cutoff", type=float, default=450.0, help="plane waves, eV")
    parser.add_argument("--spacing", type=float, default=0.06, help="distance between points of momentum, 1/angstrom without 2 pi")
    args = parser.parse_args(argv)
    from ase import Atoms
    from gpaw.mpi import world
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    done = {json.loads(q)["tag"] for q in args.out.read_text(encoding="utf-8").splitlines()} if args.out.exists() else set()
    for tag in (args.only or cases):
        if tag in done:
            continue
        case, row = cases[tag], {"tag": tag, "cutoff": args.cutoff}
        a = Atoms(case["symbols"], cell=case["cell"], scaled_positions=case["fractions"], pbc=True)
        for name in args.names:
            try:
                row[name] = gap(a, name, args.cutoff, args.spacing)
            except Exception as error:  # a description that fails must not lose the others
                row[name] = {"gap": None, "error": repr(error)[:300]}
        if world.rank == 0:
            with args.out.open("a", encoding="utf-8") as out:
                out.write(json.dumps(row) + "\n")
            print(tag, {n: row[n]["gap"] for n in args.names}, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
