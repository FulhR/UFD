"""Superconductor margin and stresses of the cages without a hole. See HOLE_FREE_FORCES.md.

python -m benchmarks.holefree_forces A         one case, both designs. Needs NumPy and SciPy.
python -m benchmarks.holefree_forces A wound   the same for the designs of HOLE_FREE_WINDING.md
python -m benchmarks.holefree_forces sphere    the elastic program against the exact thick sphere

Lengths in units of the wall radius (5 cm) and fields in units of the peak field. Stresses for 5 T scale with the square of the field.
"""
import json
import sys

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import cg

from benchmarks import holefree as h
from benchmarks.holefree_check import psi

MU0, METRE, TESLA = 4e-7 * np.pi, 0.05, 5.0
PRESSURE = TESLA ** 2 / MU0 / 1e6  # MPa for one unit of J x B times length
STEEL, WINDING_LIMIT, STEEL_LIMIT = 0.2, 120.0, 500.0  # shell of 1 cm


def field_and_current(cage, c, r, t, f, layer):
    """B and J in spherical components at radius r, c in natural units."""
    waves = cage.psi @ c.reshape(len(cage.layers), -1).T
    y, u, v = cage.modes.tables(t, f), 0, 0
    for k, (r0, r1) in enumerate(cage.layers):
        radial, along = cage.modes.radial(r, r0, r1)
        u, v = u + radial * waves[:, k], v + along * waves[:, k]
    slope = psi(cage.form, c, t, f)[layer]
    return np.c_[y[0] @ u, y[1] @ v, y[2] @ v], np.c_[0 * t, -slope[2] / np.sin(t) / r, slope[1] / r]


def wire(cage, c, directions=6000, levels=21, share=0.30, margin=0.8):
    """Scale of the 5 T design at which the worst point is at `margin` of the load line."""
    t, f = h.spiral(directions, cage.modes.fold)
    worst = 0.0
    for k, (r0, r1) in enumerate(cage.layers):
        for r in np.linspace(r0, r1, levels):
            b, j = field_and_current(cage, c, r, t, f, k)
            b, j = np.linalg.norm(b, axis=1) * TESLA, np.linalg.norm(j, axis=1) * TESLA / MU0 / METRE / 1e6
            worst = max(worst, ((j / (share * 500) + b) / 10 * (j > 0.5)).max())  # j s = share 500 (10 - b s)
    return margin / worst


# ---------------------------------------------------------------- elasticity, eight-node bricks on a spherical grid

def elastic(radii, polar, around, stiffness, force, inner_pressure=0.0, poisson=0.33):
    """Half shell, 0 <= phi <= pi, with mirror symmetry. force(r, t, f) in Cartesian components at the element centres.

    Returns von Mises stress at the element centres, displacement and the element forces."""
    nr, nt, nf = len(radii), len(polar), len(around)
    grid = np.stack(np.meshgrid(radii, polar, around, indexing="ij"), -1).reshape(-1, 3)
    place = h.frame(grid[:, 1], grid[:, 2])[0] * grid[:, :1]
    number = np.arange(nr * nt * nf).reshape(nr, nt, nf)
    corner = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    cells = np.stack([number[i:nr - 1 + i, j:nt - 1 + j, k:nf - 1 + k].ravel() for i, j, k in corner], 1)
    x, sign = place[cells], 2.0 * np.array(corner) - 1
    young = np.repeat(stiffness, (nt - 1) * (nf - 1))
    lame, shear = young * poisson / (1 + poisson) / (1 - 2 * poisson), young / 2 / (1 + poisson)
    base_l, base_m = np.zeros((6, 6)), np.diag([2., 2, 2, 1, 1, 1])
    base_l[:3, :3] = 1

    def strain(point):
        """Strain matrix and volume at a local point. Standard bricks with the volume part averaged by the caller."""
        shape = np.array([[sign[n, a] / 8 * np.prod([1 + sign[n, b] * point[b] for b in range(3) if b != a]) for a in range(3)] for n in range(8)])
        jac = np.einsum("na,enc->eac", shape, x)
        grad = np.einsum("eca,na->enc", np.linalg.inv(jac), shape)
        b = np.zeros((len(x), 6, 24))
        for n in range(8):
            gx, gy, gz = grad[:, n].T
            b[:, 0, 3 * n], b[:, 1, 3 * n + 1], b[:, 2, 3 * n + 2] = gx, gy, gz
            b[:, 3, 3 * n], b[:, 3, 3 * n + 1] = gy, gx
            b[:, 4, 3 * n + 1], b[:, 4, 3 * n + 2] = gz, gy
            b[:, 5, 3 * n], b[:, 5, 3 * n + 2] = gz, gx
        return b, np.abs(np.linalg.det(jac))
    matrix, volume = np.zeros((len(x), 24, 24)), np.zeros(len(x))
    for point in sign / np.sqrt(3):
        b, w = strain(point)
        d = lame[:, None, None] * base_l + shear[:, None, None] * base_m
        matrix += np.einsum("eai,eab,ebj,e->eij", b, d, b, w, optimize=True)
        volume += w
    dofs = (3 * cells[:, :, None] + np.arange(3)).reshape(len(x), 24)
    size = 3 * len(place)
    whole = coo_matrix((matrix.ravel(), (np.repeat(dofs, 24, 1).ravel(), np.tile(dofs, (1, 24)).ravel())), (size, size)).tocsr()
    middle = [(q[1:] + q[:-1]) / 2 for q in (radii, polar, around)]
    centre = np.stack(np.meshgrid(*middle, indexing="ij"), -1).reshape(-1, 3)
    push = force(*centre.T) * volume[:, None]
    load = np.zeros(size)
    np.add.at(load, dofs, np.tile(push / 8, (1, 8)))
    if inner_pressure:
        q = number[0]
        for a, b, c, d in zip(q[:-1, :-1].ravel(), q[1:, :-1].ravel(), q[1:, 1:].ravel(), q[:-1, 1:].ravel()):
            area = np.cross(place[c] - place[a], place[d] - place[b]) / 2
            area *= np.sign(area @ place[a])
            for n in (a, b, c, d):
                load[3 * n:3 * n + 3] += inner_pressure * area / 4
    free = np.ones(size, bool)
    free[3 * number[:, :, [0, -1]].ravel() + 1] = False  # mirror plane y = 0
    whole = whole + diags(np.full(size, 1e-7 * whole.diagonal().mean()))  # holds the free body in place
    keep = np.flatnonzero(free)
    small = whole[keep][:, keep]
    scale = 1 / np.sqrt(small.diagonal())
    answer, failed = cg(diags(scale) @ small @ diags(scale), scale * load[keep], rtol=1e-7, maxiter=20000)
    if failed:
        raise RuntimeError("the elastic solution did not converge")
    move = np.zeros(size)
    move[keep] = answer * scale
    b, _ = strain(np.zeros(3))
    e = np.einsum("eai,ei->ea", b, move[dofs])
    s = lame[:, None] * (e @ base_l) + shear[:, None] * (e @ base_m)
    mises = np.sqrt(((s[:, 0] - s[:, 1]) ** 2 + (s[:, 1] - s[:, 2]) ** 2 + (s[:, 2] - s[:, 0]) ** 2) / 2 + 3 * (s[:, 3:] ** 2).sum(1))
    return mises.reshape(nr - 1, nt - 1, nf - 1), s, move.reshape(-1, 3), push


def stresses(cage, c, stiffness=60.0, per_layer=4, polar=48, around=48):
    """Largest stress in the winding and in the steel in MPa, largest tension in any direction of the winding, largest movement in mm, and the balance of forces, at 5 T."""
    edges = [r0 for r0, _ in cage.layers] + [cage.layers[-1][1]]
    radii = np.concatenate([np.linspace(p, q, per_layer + 1)[:-1] for p, q in zip(edges[:-1], edges[1:])] + [np.linspace(edges[-1], edges[-1] + STEEL, 4)])
    inside = len(radii) - 4
    opening = np.radians(cage.form[4]) if len(cage.form) > 4 else h.OPENING
    young = np.where(np.arange(len(radii) - 1) < inside, stiffness, 200.0) * 1e3

    def force(r, t, f):
        out = np.zeros((len(r), 3))
        for radius in np.unique(r[r < edges[-1]]):
            here = r == radius
            layer = np.searchsorted(edges, radius) - 1
            b, j = field_and_current(cage, c, radius, t[here], f[here], layer)
            out[here] = np.einsum("pa,apx->px", np.cross(j, b), np.stack(h.frame(t[here], f[here])))
        return out * PRESSURE
    mises, s, move, push = elastic(radii, np.linspace(opening, np.pi - opening, polar + 1), np.linspace(0, np.pi, around + 1), young, force)
    tensor = s[:mises[:inside].size][:, [0, 3, 5, 3, 1, 4, 5, 4, 2]].reshape(-1, 3, 3)
    move = move - move.mean(0)  # the free body drifts a little on its weak springs
    net = push.sum(0) * [1, 0, 1]
    return {"winding": mises[:inside].max(), "steel": mises[inside:].max(), "tension": np.linalg.eigvalsh(tensor)[:, 2].max(),
            "move_mm": np.linalg.norm(move, axis=1).max() * METRE * 1e3, "net_force": np.linalg.norm(net) / np.linalg.norm(push, axis=1).sum()}


def sphere(n=8, m=32):
    """A thick sphere with an inner pressure of 1: the exact von Mises stress is 1.5 p a^3 b^3 / (b^3 - a^3) / r^3."""
    a, b = 1.1, 1.8
    radii = np.linspace(a, b, n + 1)
    mises, *_ = elastic(radii, np.linspace(.02, np.pi - .02, m + 1), np.linspace(0, np.pi, m + 1), np.full(n, 1e3), lambda r, t, f: np.zeros((len(r), 3)), 1.0)
    r = (radii[1:] + radii[:-1]) / 2
    exact = 1.5 * a ** 3 * b ** 3 / (b ** 3 - a ** 3) / r ** 3
    return np.abs(mises[:, m // 4:-m // 4].mean((1, 2)) / exact - 1).max()


def study(name, kinds=("free", "closed_smooth")):
    case, data = h.CASES[name], json.loads(h.DATA.read_text())
    out = {}
    for kind in kinds:
        design = data[kind][name]
        cage, c, got = h.fine_score(case, design["form"], design["numbers"])
        c = c / cage.size / np.linalg.norm(cage.limit @ c, axis=1).max()
        row = {"depth": got["depth"], "wire_scale": wire(cage, c)}
        for label, options in (("coarse", {"per_layer": 3, "polar": 32, "around": 32}), ("normal", {}), ("fine", {"per_layer": 5, "polar": 72, "around": 72}),
                               ("40 GPa", {"stiffness": 40.0}), ("95 GPa", {"stiffness": 95.0})):
            row[label] = {k: float(f"{v:.4g}") for k, v in stresses(cage, c, **options).items()}
        worst = max(row["normal"], row["fine"], key=lambda q: q["winding"])
        row["stress_scale"] = min(np.sqrt(WINDING_LIMIT / worst["winding"]), np.sqrt(STEEL_LIMIT / max(row["normal"]["steel"], row["fine"]["steel"])))
        row["scale"] = min(row["wire_scale"], row["stress_scale"])
        row["depth_tesla"] = row["depth"] * TESLA * row["scale"]
        out[kind] = row
        print(name, kind, json.dumps(row, default=float), flush=True)
    print(f"{name}: real gain of the smooth current {100 * (out[kinds[0]]['depth_tesla'] / out[kinds[1]]['depth_tesla'] - 1):.1f} %")


if __name__ == "__main__":
    if sys.argv[1:] == ["sphere"]:
        print(f"largest error against the exact sphere: {100 * sphere():.2f} %")
    else:
        chosen = (("wound_free", "wound_ioffe"),) if "wound" in sys.argv else ()
        for case_name in [q for q in sys.argv[1:] if q != "wound"] or h.CASES:
            study(case_name, *chosen)
