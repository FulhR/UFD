"""Search beam, energy, rod material and size for the cheapest negative muon, in two nuclear models.

python -m benchmarks.muonrecycling.price_search WORKER WORKERS TRIALS FILE
"""
import json
import subprocess
import sys

import numpy as np


def run(beam, energy, material, length, radius, events, seed, physics):
    command = [sys.executable, "-m", "benchmarks.muonrecycling.price", beam, energy, material, length, radius, events, seed, physics]
    try:
        text = subprocess.run([str(part) for part in command], capture_output=True, text=True, timeout=60).stdout
    except subprocess.TimeoutExpired:
        return None
    lines = [line for line in text.splitlines() if line.startswith("RESULT ")]
    return json.loads(lines[-1][7:]) if lines else None


DENSITY = dict(Li7=.534, Be=1.848, C=2., Al=2.7, Cu=8.96, W=19.3, DT=.213)

if __name__ == "__main__":
    worker, workers, trials, path = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    rng = np.random.default_rng(7)
    for trial in range(trials):
        beam = str(rng.choice(["deuteron", "triton", "proton", "alpha"], p=[.35, .4, .1, .15]))
        material = str(rng.choice(list(DENSITY)))
        nucleons = dict(proton=1, deuteron=2, triton=3, alpha=4)[beam]
        energy = round(float(nucleons*np.exp(rng.uniform(np.log(.6), np.log(4)))), 2)
        length = round(float(np.exp(rng.uniform(np.log(60), np.log(350)))/DENSITY[material]**.8), 1)
        radius = round(float(np.exp(rng.uniform(np.log(1.), np.log(25)))/DENSITY[material]/2), 3)
        if trial % workers != worker:
            continue
        for physics in ("bert", "incl"):
            if physics == "incl" and material == "DT":
                continue
            result = run(beam, energy, material, length, radius, 300, trial + 1, physics)
            if result:
                with open(path, "a") as handle:
                    handle.write(json.dumps(result) + "\n")
