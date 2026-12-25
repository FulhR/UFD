"""Constant-weight codes from the Miquelian inversive plane, with an exact checker.

A binary constant-weight code with length n, weight w and distance d is a family of
w-subsets of {0..n-1} in which any two share at most w - d/2 points.

    python -m benchmarks.cwcodes plane Q OUT          # S(3, q+1, q^2+1) for q = Q
    python -m benchmarks.cwcodes derive PLANE V N W OUT [--trials T]
    python -m benchmarks.cwcodes check N D W FILE     # exact, independent of the search

Deriving deletes V-N points and keeps every block with at least W points left,
trimmed to W points. See CW_CODES.md for the result and its limits.
"""
import argparse
import itertools
import random
import sys


def field(p, e):
    """Multiplication table of GF(p^e) on tuples, from a primitive monic polynomial."""
    for coeffs in itertools.product(range(p), repeat=e):
        poly = list(coeffs) + [1]

        def mul(a, b, poly=poly):
            r = [0] * (2 * e - 1)
            for i, x in enumerate(a):
                for j, y in enumerate(b):
                    r[i + j] = (r[i + j] + x * y) % p
            for k in range(2 * e - 2, e - 1, -1):
                if r[k]:
                    c = r[k]
                    for i in range(e + 1):
                        r[k - e + i] = (r[k - e + i] - c * poly[i]) % p
            return tuple(r[:e])

        x = tuple([0, 1] + [0] * (e - 2)) if e > 1 else ((-coeffs[0]) % p,)
        one = tuple([1] + [0] * (e - 1))
        cur, order = one, 0
        for k in range(1, p**e):
            cur = mul(cur, x)
            if cur == one:
                order = k
                break
        if order == p**e - 1:
            return mul
    raise ValueError("no primitive polynomial")


def plane(q):
    """Blocks of S(3, q+1, q^2+1): images of PG(1,q) under PGL(2,q^2) on PG(1,q^2)."""
    Q = q * q
    p = next(d for d in range(2, Q + 1) if Q % d == 0)
    e = round(__import__("math").log(Q, p))
    mul = field(p, e)
    elems = list(itertools.product(range(p), repeat=e))
    idx = {x: i for i, x in enumerate(elems)}
    one = tuple([1] + [0] * (e - 1))
    M = [[idx[mul(a, b)] for b in elems] for a in elems]
    A = [[idx[tuple((x + y) % p for x, y in zip(a, b))] for b in elems] for a in elems]
    N = [idx[tuple((-x) % p for x in a)] for a in elems]
    I = {}
    for a in range(Q):
        for b in range(Q):
            if M[a][b] == idx[one]:
                I[a] = b
    def power(a, k):
        r = idx[one]
        for _ in range(k):
            r = M[r][a]
        return r
    base = [a for a in range(Q) if power(a, q) == a] + [Q]
    zero, inf = idx[tuple([0] * e)], Q
    want = Q * (Q * Q - 1) // (q * (q * q - 1))
    blocks = set()
    for a, b, c, d in itertools.product(range(Q), repeat=4):
        if A[M[a][d]][N[M[b][c]]] == zero:
            continue
        image = []
        for z in base:
            if z == inf:
                image.append(inf if c == zero else M[a][I[c]])
            else:
                den = A[M[c][z]][d]
                image.append(inf if den == zero else M[A[M[a][z]][b]][I[den]])
        blocks.add(frozenset(image))
        if len(blocks) == want:
            break
    return sorted(sorted(b) for b in blocks)


def derive(blocks, v, n, w, trials=300, seed=1):
    """Delete v-n points to keep as many blocks with >= w points as a local search finds."""
    rng = random.Random(seed)
    B = [frozenset(b) for b in blocks]
    r = v - n
    score = lambda D: sum(len(b - D) >= w for b in B)
    best, bs = frozenset(), -1
    for trial in range(trials):
        if trial % 2 == 0 and r <= len(B[0]):
            D = frozenset(rng.sample(sorted(rng.choice(B)), r))
        else:
            D = frozenset(rng.sample(range(v), r))
        s, improved = score(D), True
        while improved:
            improved = False
            for x in sorted(D):
                for y in rng.sample(range(v), 20):
                    if y not in D and score((D - {x}) | {y}) > s:
                        D = (D - {x}) | {y}
                        s, improved = score(D), True
                        break
                if improved:
                    break
        if s > bs:
            bs, best = s, D
    keep = {p: i for i, p in enumerate(sorted(set(range(v)) - best))}
    return [sorted(keep[p] for p in sorted(b - best)[:w]) for b in B if len(b - best) >= w]


def check(n, d, w, rows):
    """Return the number of codewords; raise if any word or pair breaks the definition."""
    sets = [frozenset(r) for r in rows]
    if any(len(r) != w or len(s) != w or not all(0 <= x < n for x in r) for r, s in zip(rows, sets)):
        raise ValueError("a word has the wrong weight or a coordinate out of range")
    if len(set(sets)) != len(sets):
        raise ValueError("repeated word")
    limit = w - d // 2
    for a, b in itertools.combinations(sets, 2):
        if len(a & b) > limit:
            raise ValueError(f"distance below {d}: {sorted(a)} {sorted(b)}")
    return len(sets)


def read(path):
    with open(path) as f:
        return [list(map(int, line.split())) for line in f if line.strip()]


def write(path, rows):
    with open(path, "w") as f:
        f.writelines(" ".join(map(str, r)) + "\n" for r in rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("plane"); a.add_argument("q", type=int); a.add_argument("out")
    a = sub.add_parser("derive"); a.add_argument("plane"); a.add_argument("v", type=int)
    a.add_argument("n", type=int); a.add_argument("w", type=int); a.add_argument("out")
    a.add_argument("--trials", type=int, default=300)
    a = sub.add_parser("check"); a.add_argument("n", type=int); a.add_argument("d", type=int)
    a.add_argument("w", type=int); a.add_argument("file")
    args = ap.parse_args(argv)
    if args.cmd == "plane":
        blocks = plane(args.q)
        q = args.q
        check(q * q + 1, 2 * (q + 1 - 2), q + 1, blocks)
        write(args.out, blocks)
        print(len(blocks), "blocks")
    elif args.cmd == "derive":
        rows = derive(read(args.plane), args.v, args.n, args.w, args.trials)
        write(args.out, rows)
        print(len(rows), "codewords")
    else:
        print(check(args.n, args.d, args.w, read(args.file)), "codewords, all distances >=", args.d)


if __name__ == "__main__":
    sys.exit(main())
