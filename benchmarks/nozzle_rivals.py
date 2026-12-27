"""The real mistake of ANTIMATTER_NOZZLE.md: the first rival was one cone. Does ufd_rivals find by itself that one cone was too little?

python -m benchmarks.nozzle_rivals [CASE] [BUDGET] [SEED]     needs NumPy, SciPy and g++
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "universal-form-discovery"))
from benchmarks import nozzle  # noqa: E402
from tools import ufd_rivals as rivals  # noqa: E402


def problem(case):
    def score(design, mesh):
        x = [v for _, values in design for v in values]
        value = nozzle.score("parts", x, case, 40, 80, count=300, step=.08) if mesh == 1 else nozzle.final("parts", x, case)
        if not value > 0:
            raise ValueError("it cannot be built")
        return value
    cone = {"radius": [0.1, 5], "start": [-4, 3], "end radius": [0.1, 5], "end": [-4, 5], "current": [-0.2, 1, 1], "end current": [-0.2, 1, 1]}
    return {"name": f"magnetic nozzle, case {case}", "parts": {"cone": cone}, "score": score, "meshes": [1, 2], "ordered": True,
            "rivals": [[["cone", {"current": 1}]]], "numbers": 9, "most": 3}


if __name__ == "__main__":
    name, budget, seed = (sys.argv[1:] + ["B", "12000", "0"][len(sys.argv) - 1:])[:3]
    started = time.time()
    print(rivals.explain(rivals.hunt(problem(name), int(budget), int(seed))))
    print(f"{time.time() - started:.0f} s. Earlier, by hand: cone in two parts {nozzle.final('double_cone', nozzle.json.loads((nozzle.HERE / 'designs.json').read_text())[name]['rival']['x'], name):.4f}")
