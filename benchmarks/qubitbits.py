"""Largest probability of reading one of four, five or six bits back from a qubit. See QUBIT_BITS.md.

python -m benchmarks.qubitbits check benchmarks/qubitbits/certificates.json.gz   exact proof, standard library only
python -m benchmarks.qubitbits second                                            second proof, needs rustc
python -m benchmarks.qubitbits cells 5                                           both proofs for five bits, needs rustc and gcc
python -m benchmarks.qubitbits search --out new.json.gz                          find the certificates again, needs NumPy
python -m benchmarks.qubitbits local                                             best known codes for 4 to 8 bits, needs NumPy
"""
import argparse
import gzip
import itertools
import json
import subprocess
import sys
import tempfile
from fractions import Fraction
from math import isqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent / "qubitbits"
SIGNS = [(1, *s) for s in itertools.product((1, -1), repeat=3)]
CORNERS = list(itertools.product((1, -1), repeat=3))
NEAR = Fraction(6, 100)  # the lemma covers |v1+v2|^2 <= NEAR
SCALE = 2 ** 20  # certificates are integers in units of 1/SCALE
MAX_DEPTH = 60


def root_below(n, digits=40):
    """A rational number just below sqrt(n)."""
    return Fraction(isqrt(int(n * 100 ** digits)), 10 ** digits)


TARGET = (root_below(2) + root_below(6)) / 2


# Boxes of kernel vectors w = (1, a, b, c)

def outside(lo, hi):
    """No sorted kernel vector: a < b, b < c, or 1 > a + b + c in the whole box."""
    return hi[0] < lo[1] or hi[1] < lo[2] or sum(hi) < 1


def halves(lo, hi):
    axis = max(range(3), key=lambda i: hi[i] - lo[i])
    middle = (lo[axis] + hi[axis]) / 2
    left, right = list(hi), list(lo)
    left[axis] = right[axis] = middle
    return (lo, tuple(left)), (tuple(right), hi)


# Exact check

def positive_definite(matrix):
    m = [list(row) for row in matrix]
    for k in range(len(m)):
        if m[k][k] <= 0:
            return False
        for i in range(k + 1, len(m)):
            f = m[i][k] / m[k][k]
            for j in range(k + 1, len(m)):
                m[i][j] -= f * m[k][j]
    return True


def certifies(certificate, lo, hi):
    """Exact test that F < TARGET for every w in the box, unless |v1+v2|^2 < NEAR.

    The certificate has 4 multipliers of |v_i| = 1, 8 weights e of the signed sums and 1 multiplier of
    |v1+v2|^2 >= NEAR, each with its slope along a, b, c, and the vector y.
    """
    values = [[Fraction(x, SCALE) for x in row] for row in certificate["z"]]
    y = [Fraction(x, SCALE) for x in certificate["y"]]
    if len(values) != 4 or any(len(row) != 13 for row in values) or len(y) != 4:
        return False
    for corner in CORNERS:
        d = [s * (b - a) / 2 for s, a, b in zip(corner, lo, hi)]
        w = [Fraction(1)] + [(a + b) / 2 + x for a, b, x in zip(lo, hi, d)]
        z = [values[0][k] + sum(d[i] * values[i + 1][k] for i in range(3)) for k in range(13)]
        diagonal, e, nu = z[:4], z[4:12], z[12]
        if min(e) <= 0 or nu < 0:
            return False
        if sum(diagonal) + sum(1 / x for x in e) / 16 - nu * NEAR >= TARGET:
            return False
        matrix = [[(diagonal[i] if i == j else 0) - sum(x * s[i] * s[j] for x, s in zip(e, SIGNS)) / 16
                   - (nu if i < 2 and j < 2 else 0) + w[i] * y[j] + w[j] * y[i]
                   for j in range(4)] for i in range(4)]
        if not positive_definite(matrix):
            return False
    return True


def check_certificates(certificates):
    """Walk the whole tree of boxes. Return the certificates used and the number of boxes left."""
    used, left = 0, 0
    zero, one = Fraction(0), Fraction(1)
    stack = [("", (zero,) * 3, (one,) * 3)]
    while stack:
        path, lo, hi = stack.pop()
        if outside(lo, hi):
            continue
        if path in certificates:
            used += 1
            left += not certifies(certificates[path], lo, hi)
        elif len(path) >= MAX_DEPTH:
            left += 1
        else:
            stack += [(path + bit, *box) for bit, box in zip("01", halves(lo, hi))]
    return used, left


def check_lemma():
    """Exact check of the two numerical inequalities at the end of the lemma, for 0 <= t <= NEAR."""
    r2, r6, t = root_below(2), root_below(6), NEAR
    up = Fraction(1, 10 ** 30)
    keep_q = (4 - t) * (Fraction(1, 2) - Fraction(3, 2) / (6 - t)) / (6 * (r6 + up))
    lose_q = t / (4 * r2)
    linear = 1 / (2 * r2) - 1 / (4 * (r2 + up)) - 1 / (2 * (r6 + up))
    square = Fraction(3, 4) / (4 * r2)
    cross = Fraction(5, 4) / (2 * r2)
    # (2+t)^(3/2) <= (2+t) * 1.4353, because 1.4353^2 > 2.06
    root = Fraction(14353, 10000)
    assert root * root > 2 + t
    keep_e = 1 / (2 * (2 + t) * root) + 1 / (12 * (r6 + up))
    return lose_q < keep_q and linear + (square + cross ** 2 / (4 * keep_e)) * t < 0


# Five and six bits: search over the axes, and a local lemma around the best known code

CODES = {  # axes, before dividing by their length
    5: ((1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 1, 1), (0, 1, -1)),
    6: ((0, 1, 1), (0, 1, -1), (1, 0, 1), (1, 0, -1), (1, 1, 0), (1, -1, 0)),
}
# A direction along which F is almost flat, before dividing by its length. Zero if there is none.
FLAT = {5: ((0, 0, 0),) * 5, 6: ((0, 1, -1), (0, 1, 1), (-1, 0, 1), (-1, 0, -1), (1, -1, 0), (1, 1, 0))}
RADIUS = {5: Fraction(50, 1000), 6: Fraction(40, 1000)}
GAMMA = {5: 4, 6: Fraction(3, 10)}  # any value is valid, these work


def inner(a, b):
    return sum(x * y for x, y in zip(a, b))


def cubic_vanishes(axes, flat):
    """Exact test that the cubic term has no part flat^3, nor flat^2 times a displacement perpendicular to the axes.

    The axes are integer vectors of equal length unless flat is zero. The terms are grouped by the length of the signed
    sum, so all the irrational factors are common to a group.
    """
    if not any(map(any, flat)):
        return True
    n, groups = len(axes), {}
    for s in itertools.product((1, -1), repeat=n):
        total = [inner(s, column) for column in zip(*axes)]
        move = [inner(s, column) for column in zip(*flat)]
        square, a = inner(total, total), inner(total, move)
        rest = [Fraction(m) - Fraction(a * t, square) for m, t in zip(move, total)]
        cube, linear = groups.setdefault(square, ([0], [[0] * 3 for _ in axes]))
        cube[0] += a * inner(rest, rest)
        for i, x in itertools.product(range(n), range(3)):
            linear[i][x] += s[i] * (total[x] * inner(rest, rest) + 2 * a * rest[x])
    return len({inner(v, v) for v in axes}) == 1 and all(inner(v, f) == 0 for v, f in zip(axes, flat)) and all(
        cube[0] == 0 and all(g[x] * v[y] == g[y] * v[x] for g, v in zip(linear, axes) for x in range(3) for y in range(x))
        for cube, linear in groups.values())


def check_neighbourhood(n, radius=None):
    """Exact test of the local lemma: F has no other maximizer within the radius of the best known code.

    The matrix of the lemma is rounded to multiples of 2^-80 and must be negative definite with a margin of 10^-7,
    far above the effect of the rounding.
    """
    radius = RADIUS[n] if radius is None else Fraction(radius)
    if not cubic_vanishes(CODES[n], FLAT[n]):
        return False
    axes = [[x / root_below(inner(v, v)) for x in v] for v in CODES[n]]
    size = root_below(sum(inner(v, v) for v in FLAT[n])) or 1
    flat = [[x / size for x in v] for v in FLAT[n]]
    e = [x for v in flat for x in v]
    signs = [(1, *s) for s in itertools.product((1, -1), repeat=n - 1)]
    every, wide = range(n), range(3 * n)
    main = [[Fraction(0)] * (3 * n) for _ in wide]  # acts on d
    side = [[Fraction(0)] * (3 * n) for _ in wide]  # acts on the part of d perpendicular to e
    along, normal = [Fraction(0)] * n, [Fraction(0)] * n
    for s in signs:
        total = [inner(s, column) for column in zip(*axes)]
        square = inner(total, total)
        m = root_below(square)
        reach = root_below(n) * radius
        if reach >= m:
            return False
        move = [inner(s, column) for column in zip(*flat)]
        a = inner(total, move) / m
        rest = [x - a * t / m for x, t in zip(move, total)]
        turn = root_below(inner(rest, rest))
        first = (1 / m + reach ** 2 / (m ** 2 * (m - reach))) / len(signs)
        for i in every:
            along[i] += s[i] * inner(axes[i], total) / m / len(signs)
            normal[i] += s[i] * (inner(axes[i], total) / m * inner(rest, rest) + 2 * a * inner(axes[i], rest)) / (2 * square) / len(signs)
        for x, y in itertools.product(range(3), repeat=2):
            project = (x == y) - total[x] * total[y] / square
            second = (reach * project + radius * turn * (x == y)) / square / len(signs)
            for i, j in itertools.product(every, repeat=2):
                main[3 * i + x][3 * j + y] += s[i] * s[j] * first * project
                side[3 * i + x][3 * j + y] += s[i] * s[j] * second
    # side becomes (1 - e e^T) side (1 - e e^T)
    image = [inner(row, e) for row in side]
    middle = inner(image, e)
    turns = [[a for part in v for a in part] for v in zip(*[((0, -z, y), (z, 0, -x), (-y, x, 0)) for x, y, z in axes])]
    matrix = [[main[i][j] + side[i][j] - e[i] * image[j] - image[i] * e[j] + middle * e[i] * e[j]
               - sum(t[i] * t[j] for t in turns) for j in wide] for i in wide]
    extra = (Fraction(GAMMA[n]) / 4 + max(map(abs, normal))) * radius ** 2
    for i, x in itertools.product(every, range(3)):
        matrix[3 * i + x][3 * i + x] += extra - along[i]
        for y in range(3):
            matrix[3 * i + x][3 * i + y] -= GAMMA[n] * axes[i][x] * axes[i][y]
    margin = Fraction(1, 10 ** 7)
    return positive_definite([[Fraction(-round(matrix[i][j] * 2 ** 80), 2 ** 80) - (margin if i == j else 0)
                               for j in wide] for i in wide])


def cells(n):
    """Run both searches over the axes. True if nothing is left and the local lemma holds."""
    lemma = check_neighbourhood(n)
    print(f"n {n}: local lemma within {float(RADIUS[n])} {'holds' if lemma else 'FAILS'}", flush=True)
    closed = lemma
    with tempfile.TemporaryDirectory() as folder:
        first, last, test = (str(Path(folder) / name) for name in ("cells", "lines", "test"))
        subprocess.run(["rustc", "-O", "--test", "-o", test, str(HERE / "cells.rs")], check=True)
        subprocess.run([test, "--quiet"], check=True)
        subprocess.run(["rustc", "-O", "-o", first, str(HERE / "cells.rs")], check=True)
        subprocess.run(["gcc", "-O3", "-march=native", "-fopenmp", "-o", last, str(HERE / "lines.c"), "-lm"], check=True)
        for command in ([first, str(n), str(float(RADIUS[n])), "0", "0.0003"], [last, str(n), str(int(RADIUS[n] * 1000))]):
            output = subprocess.run(command, check=True, capture_output=True, text=True).stdout
            print(output, end="", flush=True)
            closed = closed and output.rstrip().endswith("left 0")
    return closed


# Search for certificates

def search(report=print):
    import numpy as np

    n, signs = 4, np.array(SIGNS, float)
    atoms = np.vstack([np.eye(n), signs / 4, [[1, 1, 0, 0]]])
    side = np.r_[np.ones(n), -np.ones(9)]
    target, near = float(TARGET), float(NEAR)
    corners = np.array(CORNERS, float)
    directions = np.zeros((3, n))
    directions[range(3), range(1, 4)] = 1

    def matrix(z):
        return np.einsum("...z,zi,zj->...ij", z * side[:z.shape[-1]], atoms[:z.shape[-1]], atoms[:z.shape[-1]], optimize=True)

    def value(z):
        return z[..., :4].sum(-1) + (1 / z[..., 4:12]).sum(-1) / 16 - near * z[..., 12:].sum(-1)

    def barrier(z, basis, tau):
        eigen = np.linalg.eigvalsh(basis.swapaxes(1, 2) @ matrix(z) @ basis)
        good = (z[:, 4:] > 0).all(1) & (eigen[:, 0] > 0)
        logs = np.log(np.where(eigen > 0, eigen, 1)).sum(1) + np.log(np.where(z[:, 12:] > 0, z[:, 12:], 1)).sum(1)
        with np.errstate(all="ignore"):
            return np.where(good, value(z) - tau * logs, np.inf)

    def newton(z, w, tau):
        """Minimize the dual bound at fixed w with a barrier of weight tau. Also return slopes along a, b, c."""
        size = z.shape[1]
        a, s, diag = atoms[:size], side[:size], np.arange(size)
        basis = np.linalg.qr(w[..., None], mode="complete")[0][..., 1:]
        f = barrier(z, basis, tau)
        for _ in range(30):
            inverse = basis @ np.linalg.inv(basis.swapaxes(1, 2) @ matrix(z) @ basis) @ basis.swapaxes(1, 2)
            x = a @ inverse @ a.T
            gradient = -tau[:, None] * s * x[:, diag, diag]
            gradient[:, :4] += 1
            gradient[:, 4:12] -= 1 / (16 * z[:, 4:12] ** 2)
            gradient[:, 12:] -= near + tau[:, None] / z[:, 12:]
            hessian = tau[:, None, None] * x * x * np.outer(s, s)
            hessian[:, diag[4:12], diag[4:12]] += 1 / (8 * z[:, 4:12] ** 3)
            hessian[:, diag[12:], diag[12:]] += tau[:, None] / z[:, 12:] ** 2
            hessian[:, diag, diag] *= 1 + 1e-11
            step = -np.linalg.solve(hessian, gradient[..., None])[..., 0]
            decrement = -(gradient * step).sum(1)
            length = np.where((decrement > 1e-9 * tau) & (value(z) > target - 0.3), 1.0, 0.0)
            for _ in range(40):
                trial = barrier(z + length[:, None] * step, basis, tau)
                bad = (trial > f - 0.1 * length * decrement + 1e-13) & (length > 0)
                if not bad.any():
                    break
                length[bad] /= 2
                length[length < 1e-9] = 0
            if not length.any():
                break
            z = z + length[:, None] * step
            f = np.where(length > 0, trial, f)
        unit = w / (w * w).sum(1)[:, None]
        cross = unit - np.einsum("bij,bjk,bk->bi", inverse, matrix(z), unit)
        slopes = []
        for d in directions:
            turn = np.einsum("bi,bj->bij", inverse @ d, cross)
            change = tau[:, None] * s * np.einsum("zi,bij,zj->bz", a, turn + turn.swapaxes(1, 2), a, optimize=True)
            slopes.append(-np.linalg.solve(hessian, change[..., None])[..., 0])
        return z, np.stack(slopes, 1)

    def candidates(z, slopes, w, half, kappa):
        """Round a certificate, repair it at the eight corners and return its bound."""
        unit = w / (w * w).sum(1)[:, None]
        image = np.einsum("bij,bj->bi", matrix(z), unit)
        y = -image + unit * (unit * image).sum(1)[:, None] * (w * w).sum(1)[:, None] / 2 + kappa / 2 * w
        table = np.concatenate([z[:, None], slopes], 1)
        table = np.concatenate([table, np.zeros((*table.shape[:2], 13 - table.shape[2]))], 2)
        table, y = np.round(table * SCALE) / SCALE, np.round(y * SCALE) / SCALE
        d = corners[None] * half[:, None]
        zs = table[:, :1] + d @ table[:, 1:]
        ws = w[:, None] + d @ directions
        outer = np.einsum("bvi,bj->bvij", ws, y)
        lowest = np.linalg.eigvalsh(matrix(zs) + outer + outer.swapaxes(2, 3))[..., 0].min(1)
        shift = np.ceil((2e-6 - lowest) * SCALE) / SCALE
        table[:, 0, :4] += shift[:, None]
        zs[..., :4] += shift[:, None, None]
        good = (zs[..., 4:12] > 0).all((1, 2)) & (zs[..., 12] >= 0).all(1)
        with np.errstate(all="ignore"):
            return np.where(good, value(zs).max(1), np.inf), table, y

    certificates = {}
    boxes = [("", (Fraction(0),) * 3, (Fraction(1),) * 3)]
    for depth in range(MAX_DEPTH):
        boxes = [box for box in boxes if not outside(*box[1:])]
        if not boxes:
            return certificates
        lo, hi = (np.array([[float(x) for x in box[k]] for box in boxes]) for k in (1, 2))
        centre, half = (lo + hi) / 2, (hi - lo) / 2
        w = np.c_[np.ones(len(boxes)), centre]
        # Solve at a nearby vector for which unit vectors with that kernel exist.
        solved = w.copy()
        solved[:, 1] = np.minimum(1, np.maximum(w[:, 1], 1 - 0.9 * (w[:, 2] + w[:, 3])))
        smallest = np.maximum(0.1 * (half ** 2).max(1), 1e-7)
        done = np.zeros(len(boxes), bool)
        for size in (12, 13):  # without and with the condition |v1+v2|^2 >= NEAR
            z = np.tile(np.r_[np.full(4, 2.0), np.full(8, 0.5), 0.1][:size], (len(boxes), 1))
            for tau in (1, .3, .1, .03, .01, .003, 1e-3, 1e-4, 1e-5, 1e-6):
                active = np.flatnonzero(~done & (tau > 0.3 * smallest)
                                        & ((size == 12) | (np.abs(centre - [1, 0, 0]).max(1) < 0.3)))
                if not len(active):
                    break
                z[active], slopes = newton(z[active], solved[active], np.maximum(tau, smallest[active]))
                moved = z[active] + np.einsum("bp,bpz->bz", (w - solved)[active, 1:], slopes)
                for kappa, (point, slope) in itertools.product((.3, 3., 30.), ((moved, slopes), (z[active], 0 * slopes))):
                    bound, table, y = candidates(point, slope, w[active], half[active], kappa)
                    for k in np.flatnonzero((bound < target - 1e-9) & ~done[active]):
                        certificates[boxes[active[k]][0]] = {
                            "z": np.rint(table[k] * SCALE).astype(int).tolist(), "y": np.rint(y[k] * SCALE).astype(int).tolist()}
                    done[active] |= bound < target - 1e-9
        report(f"depth {depth}: {len(boxes)} boxes, {done.sum()} closed")
        boxes = [(path + bit, *half_box) for (path, a, b), closed in zip(boxes, done) if not closed
                 for bit, half_box in zip("01", halves(a, b))]
    raise SystemExit(f"{len(boxes)} boxes left")


def local_search(n, starts=200, seed=0):
    """Best mean length of the signed sums found from random starts, as a success probability."""
    import numpy as np

    signs = np.array([(1, *s) for s in itertools.product((1, -1), repeat=n - 1)], float)
    v = np.random.default_rng(seed).normal(size=(starts, n, 3))
    v /= np.linalg.norm(v, axis=2, keepdims=True)
    for _ in range(3000):
        # F is convex in each v_i, so replacing v_i by the direction of its gradient never decreases F.
        for i in range(n):
            sums = signs @ v
            unit = sums / np.maximum(np.linalg.norm(sums, axis=2, keepdims=True), 1e-300)
            g = signs[:, i] @ unit
            v[:, i] = g / np.linalg.norm(g, axis=1, keepdims=True)
    return 0.5 + np.linalg.norm(signs @ v, axis=2).mean(1).max() / (2 * n)


def second():
    with tempfile.TemporaryDirectory() as folder:
        program = str(Path(folder) / "check")
        subprocess.run(["rustc", "-O", "-o", program, str(HERE / "check.rs")], check=True)
        output = "".join(subprocess.run([program, *arguments], check=True, capture_output=True, text=True).stdout
                         for arguments in (["test"], []))
    print(output, end="")
    return "wrong 0" in output and output.rstrip().endswith("left 0")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check").add_argument("file", type=Path)
    commands.add_parser("search").add_argument("--out", type=Path, required=True)
    commands.add_parser("second")
    commands.add_parser("local")
    commands.add_parser("cells").add_argument("n", type=int, choices=(5, 6))
    options = parser.parse_args()
    if options.command == "check":
        used, left = check_certificates(json.loads(gzip.decompress(options.file.read_bytes())))
        lemma = check_lemma()
        print(f"{used} boxes with an exact certificate, {left} left, lemma {'holds' if lemma else 'FAILS'}")
        if left or not lemma:
            sys.exit(1)
        print(f"proved: the largest probability for 4 bits is 1/2 + (1+sqrt(3))/(8 sqrt(2)) = {float(TARGET) / 8 + 0.5:.12f}")
    elif options.command == "search":
        data = json.dumps(search(), separators=(",", ":"), sort_keys=True).encode()
        options.out.write_bytes(gzip.compress(data, mtime=0))
    elif options.command == "second":
        sys.exit(not second())
    elif options.command == "cells":
        sys.exit(not cells(options.n))
    else:
        for n in range(4, 9):
            print(n, f"{local_search(n):.6f}")


if __name__ == "__main__":
    main()
