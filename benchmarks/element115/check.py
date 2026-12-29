"""Test A: published energies of SLy4 and a finer mesh."""
from .nucleus import ground, solve
from .survey import PAIR

# Ev8 on a fine mesh, no pairing (arXiv 1405.1897, table 2)
PUBLISHED = {(20, 20): -344.2642, (50, 82): -1103.5558, (82, 126): -1635.6997}

if __name__ == "__main__":
    for (Z, N), e in PUBLISHED.items():
        got = solve(Z, N, "SLy4")["E"]
        print(Z, N, round(got, 3), e, f"{abs(got/e-1):.4%}")
    for force in ("SLy4", "SkP"):
        q = [ground(115, 184, force, PAIR[force], 1, g)["E"]-ground(113, 182, force, PAIR[force], 1, g)["E"]+28.29566
             for g in ((18., 9, 10), (20., 14, 10))]
        print(force, "alpha energy of Mc-299 with two meshes", [round(x, 4) for x in q])
