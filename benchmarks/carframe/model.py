"""The car as a problem for ufd_topology: where bars and panels may go, what they weigh and the loads of each crash. SI units.
x backwards from the nose, y to the side, z up from the road. Everything is symmetric except the loads."""
import math
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import Delaunay

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "universal-form-discovery" / "tools"))
import ufd_topology as topo  # noqa: E402

G = 9.81
SPACE = np.load(Path(__file__).with_name("space.npz"))
# Bars. allowed: yield of the metals; for carbon a design value for tubes with most fibres along them. joint: what the joint weighs at each end, as metres of the same tube.
MATERIALS = {
    "steel 4130": dict(E=205e9, rho=7850., pull=460e6, push=460e6, wall=.0009, joint=.03),
    "steel Docol 1000": dict(E=205e9, rho=7850., pull=700e6, push=700e6, wall=.0010, joint=.03),
    "aluminium 7075-T6": dict(E=71.7e9, rho=2810., pull=480e6, push=480e6, wall=.0015, joint=.12),
    "titanium Ti-6Al-4V": dict(E=113.8e9, rho=4430., pull=830e6, push=830e6, wall=.0009, joint=.04),
    "carbon tube": dict(E=100e9, rho=1570., pull=500e6, push=400e6, wall=.0010, joint=.20)}
SKIN = dict(E=52e9, G=20e9, nu=.3, rho=1550., allowed=200e6, extra=1.10, glue=.6)          # carbon fabric in all directions; 200 MPa keeps thin skins on foam from wrinkling
PANELS = {"floor": dict(core=.025, foam=80., least=.0012), "sill": dict(core=.040, foam=70., least=.00125), "rib": dict(core=0., foam=0., least=.0010), "wall": dict(core=.025, foam=80., least=.0010)}
CLOSE = 1.5                                      # kg/m2 of a plain sheet, where a wall must be closed and no panel does it
MASSES = [  # kg, centre, places that hold it. From vehicle.py of the car
    ("battery", 244., (2.69, 0, .286), "bolt"), ("person left", 90., (2.06, .325, .42), "seat+"), ("person right", 90., (2.06, -.325, .42), "seat-"),
    ("front axle", 129., (.95, 0, .33), "front"), ("rear axle and motor", 132., (3.65, 0, .34), "rear"),
    ("crash parts and nose", 45., (.86, 0, .45), "tubes front"), ("tail and wing", 45., (3.98, 0, .75), "tubes rear"), ("inverter and cooling", 40., (3.15, 0, .30), "back of the cell"),
    ("body, doors, glass, cabin and this structure", 250., (2.15, 0, .52), "cell")]


def clearance(p):
    p = np.atleast_2d(p).copy()
    p[:, 1] = np.abs(p[:, 1])
    i = np.round((p - SPACE["start"]) / SPACE["step"]).astype(int)
    ok = np.all((i >= 0) & (i < SPACE["mm"].shape), axis=1)
    out = np.zeros(len(p))
    out[ok] = SPACE["mm"][tuple(i[ok].T)] / 1000
    return out


SILL = (1.42, 1.63, 1.85, 2.10, 2.27, 2.44, 2.60, 2.78, 2.945)
FIXED = {  # nodes that every design has (right half)
    "tubes front": [(.86, .33, .345), (.86, .33, .435)], "tubes rear": [(3.90, .30, .42), (3.90, .30, .53)],
    "front": [(.86, .25, .304), (1.04, .25, .304), (.87, .25, .36), (1.03, .25, .36), (1.04, .25, .50)],
    "rear": [(3.55, .235, .324), (3.75, .235, .324), (3.55, .235, .40), (3.75, .235, .40), (3.55, .30, .56)],
    "bolt": [(2.567, .495, .115), (2.817, .495, .115)],
    "seat+": [(1.63, .56, .115), (2.10, .56, .115), (1.63, 0, .115), (2.10, 0, .115), (2.64, .20, .985)],
    "tunnel": [(1.42, 0, .28), (1.63, 0, .28), (2.10, 0, .28)],
    "roof": [(1.88, .43, .955), (2.39, .497, .978), (2.68, .445, .985)],
    "sill": [(x, y, z) for x in SILL for y in (.56, .64) for z in (.115, .42)],
    "floor": [(1.07, 0, .115), (1.07, .25, .115), (1.07, .46, .115), (1.42, .28, .115)] + [(x, y, .115) for x in (1.63, 2.10, 2.44, 2.69, 2.945) for y in (0, .30)] + [(1.42, 0, .115)],
    "bulkhead": [(2.945, 0, .55), (2.945, .30, .55), (2.945, .56, .55), (2.945, 0, .335), (2.945, .30, .335)],
    "front bulkhead": [(1.07, 0, .50), (1.07, .25, .50), (1.07, .46, .50), (1.07, 0, .30), (1.07, .46, .30)],
    "fire wall": [(2.44, 0, .58), (2.44, .30, .58), (2.44, .56, .58), (2.44, 0, .35), (2.44, .30, .35), (2.54, 0, .78), (2.54, .30, .78), (2.54, .52, .78), (2.64, 0, .985)],
    "neck": [(1.04, 0, .54), (.95, .30, .50), (1.05, .50, .34), (1.05, .50, .47), (1.05, .33, .23), (.92, .33, .23), (1.20, 0, .28), (1.20, 0, .50), (1.20, .15, .42), (1.22, .50, .34), (1.22, .50, .48), (1.32, .53, .46), (1.34, .53, .33), (1.32, .53, .56), (1.42, 0, .50), (1.42, .15, .14)],
    "pillar": [(1.22, .385, .585), (1.55, .395, .775), (2.68, .25, 1.068), (1.905, .25, 1.022)],
    "back": [(3.36, .40, .60), (3.30, .445, .43), (3.65, .445, .43), (3.20, .445, .15)]}


class Car:
    def __init__(self, step=None):
        half, self.sets = [], {}

        def add(p):
            for i, q in enumerate(half):
                if math.dist(p, q) < 1e-6:
                    return i
            half.append(tuple(map(float, p)))
            return len(half) - 1
        for k, v in FIXED.items():
            self.sets[k] = [add(p) for p in v]
        if step:  # free places in between, for the search
            X = [.86, 1.05, 1.20, 1.42, 1.62, 1.88, 2.13, 2.30, 2.44, 2.66, 2.945, 3.15, 3.40, 3.65, 3.90]
            Y, Z = np.arange(0, .87, step), np.arange(.28, 1.1, step)
            for x in X:
                for y in Y:
                    for z in Z:
                        p = (x, y, z)
                        if clearance(np.array([p]))[0] >= .025 and min(math.dist(p, q) for q in half) > .45 * step:
                            add(p)
        half = np.array(half)
        self.half = half
        off = np.flatnonzero(half[:, 1] > 1e-9)
        self.x = np.vstack([half, half[off] * [1, -1, 1]])
        self.mirror = np.arange(len(self.x))
        self.mirror[off] = len(half) + np.arange(len(off))
        self.mirror[len(half):] = off
        n = {k: sorted({*v, *(int(self.mirror[i]) for i in v)}) for k, v in self.sets.items()}
        n["seat-"] = [int(self.mirror[i]) for i in self.sets["seat+"]]
        n["seat+"] = list(self.sets["seat+"])
        n["cell"] = sorted({*n["sill"], *n["roof"], *(i for i in n["front bulkhead"] if abs(self.x[i, 1]) > .4)})
        n["back of the cell"] = [i for i in n["sill"] if self.x[i, 0] > 2.9]
        self.sets = n
        self._panels()
        self._loads()

    def index(self, p):
        i = int(np.argmin(((self.x - p) ** 2).sum(1)))
        assert np.linalg.norm(self.x[i] - p) < 1e-6, p
        return i

    def _panels(self):
        s, x = self.sets, self.x
        tri, kind, name = [], [], []

        def patch(nodes, flat, label, k, middle=None):
            """triangles over these nodes; flat: function to the plane. Symmetric about the middle by building one half."""
            nodes = np.array(sorted({i for i in nodes if x[i, 1] >= -1e-9}))
            q = np.array([flat(x[i]) for i in nodes])
            for t in Delaunay(q, qhull_options="QJ Qbb Qc Pp").simplices:
                a, b, c = q[t]
                if abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2 < 1e-4 or (middle and not middle(x[nodes[t]].mean(0))):
                    continue
                t = nodes[t]
                for one in {tuple(t), tuple(self.mirror[t])}:
                    tri.append(one)
                    kind.append(k)
                    name.append(label)
        low = [i for i in range(len(x)) if abs(x[i, 2] - .115) < 1e-9 and abs(x[i, 1]) < .57]
        patch(low, lambda p: p[:2], "floor", "floor")
        for y, one in ((.56, "inner side of the sill"), (.64, "outer side of the sill")):
            patch([i for i in s["sill"] if abs(x[i, 1] - y) < 1e-9], lambda p: p[[0, 2]], one, "sill")
        for z, one in ((.115, "bottom of the sill"), (.42, "top of the sill")):
            patch([i for i in s["sill"] if abs(x[i, 2] - z) < 1e-9], lambda p: p[:2], one, "rib")
        for q in SILL:
            patch([i for i in s["sill"] if abs(x[i, 0] - q) < 1e-9], lambda p: p[1:], "ribs of the sill", "rib")
        fb = [i for i in range(len(x)) if abs(x[i, 0] - 1.07) < 1e-9 and x[i, 2] <= .5001]
        patch(fb, lambda p: p[1:], "front bulkhead", "wall")
        rb = [i for i in range(len(x)) if abs(x[i, 0] - 2.945) < 1e-9 and x[i, 2] <= .5501 and abs(x[i, 1]) < .57 and any(i in s[k] for k in ("sill", "floor", "bulkhead"))]
        patch(rb, lambda p: p[1:], "rear bulkhead", "wall")
        fw = [i for i in range(len(x)) if abs(x[i, 0] - 2.44) < 1e-9 and abs(x[i, 1]) < .57 and any(i in s[k] for k in ("sill", "floor", "fire wall"))]
        patch(fw, lambda p: p[1:], "fire wall", "wall")
        up = [i for i in s["fire wall"] if x[i, 2] > .57] + [self.index((2.64, .20, .985))]
        patch(up, lambda p: p[1:], "upper fire wall", "wall")
        lid = [i for i in s["bulkhead"] if x[i, 2] > .5] + [i for i in s["fire wall"] if abs(x[i, 2] - .58) < 1e-9]
        patch(lid, lambda p: p[:2], "lid", "wall")
        self.tri, self.kind, self.patch = np.array(tri), np.array(kind), np.array(name)
        a, b, c = (x[self.tri[:, k]] for k in range(3))
        self.area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2

    # ---------------------------------------------------------------- loads
    def spread(self, force, at, nodes, moment=(0, 0, 0)):
        """Forces on the nodes, the smallest ones, with this total force and moment about `at`."""
        r = self.x[nodes] - np.asarray(at, float)
        A = np.zeros((6, 3 * len(nodes)))
        for i, (a, b, c) in enumerate(r):
            A[:3, 3 * i:3 * i + 3] = np.eye(3)
            A[3:, 3 * i:3 * i + 3] = [[0, -c, b], [c, 0, -a], [-b, a, 0]]
        f = np.linalg.pinv(A) @ np.r_[np.asarray(force, float), np.asarray(moment, float)]
        out = np.zeros_like(self.x)
        np.add.at(out, np.asarray(nodes), f.reshape(-1, 3))
        assert np.allclose(A @ f, np.r_[force, moment], atol=1e-6 * max(1, np.abs(force).max())), "these nodes cannot take it"
        return out

    def balance(self, f):
        """Adds the inertia of the car, which moves and turns freely."""
        M, S = 0., np.zeros(3)
        for _, m, c, _ in MASSES:
            M += m
            S += m * np.array(c)
        c0 = S / M
        inertia = np.zeros((3, 3))
        for _, m, c, _ in MASSES:
            d = np.array(c) - c0
            own = m * np.diag([.10, .15, .15]) if m > 200 else 0
            inertia += m * (d @ d * np.eye(3) - np.outer(d, d)) + own
        F, T = f.sum(0), np.cross(self.x - c0, f).sum(0)
        a, w = F / M, np.linalg.solve(inertia, T)
        out = f.copy()
        for name, m, c, held in MASSES:
            d = np.array(c) - c0
            own = -m * np.diag([.10, .15, .15]) @ w if m > 200 else np.zeros(3)
            out += self.spread(-m * (a + np.cross(w, d)), c, self.sets[held], own)
        assert np.abs(out.sum(0)).max() < 1e-3 * max(1, np.abs(f).max()) and np.abs(np.cross(self.x, out).sum(0)).max() < 1e-3 * max(1, np.abs(f).max())
        return out

    def _loads(self):
        s, x, half = self.sets, self.x, lambda k: [i for i in self.sets[k] if self.x[i, 1] > 0]
        front, rear = 232e3 * 1.08, 205e3 * 1.08
        L = {}
        zf, zr = .39, .475
        L["front wall"] = self.spread((front, 0, 0), (.86, 0, zf), s["tubes front"])
        L["front, one side"] = self.spread((.62 * front, 0, 0), (.86, .33, zf), half("tubes front"))
        L["rear"] = self.spread((-rear, 0, 0), (3.90, 0, zr), s["tubes rear"])
        stations = np.array(sorted({x[i, 0] for i in half("sill")}))

        def side(total, middle, width):
            f = np.zeros_like(x)
            for q in np.linspace(middle - width / 2, middle + width / 2, 41):
                j = np.clip(np.searchsorted(stations, q) - 1, 0, len(stations) - 2)
                t = (q - stations[j]) / (stations[j + 1] - stations[j])
                for u, w in ((stations[j], 1 - t), (stations[j + 1], t)):
                    for z in (.115, .42):
                        f[self.index((u, .64, z)), 1] -= total * w / 82
            return f
        pole = 1.05 * 3.2e6 * .29 * .254
        for q in (1.85, 2.25, 2.60):
            L[f"side pole at {q:.2f} m"] = side(pole, q, .254)
        L["side barrier"] = side(28 * 1065 * G, 2.25, .60)
        W, c25, s5 = 4 * 905 * G, math.radians(25), math.radians(5)
        n = np.array([math.sin(s5), -math.sin(c25) * math.cos(s5), -math.cos(c25) * math.cos(s5)])
        f = np.zeros_like(x)
        for i, h in zip(half("roof"), (.35, .30, .35)):
            f[i] += h * W * n
        # The car stands on its floor in this test: the rule holds it by the sills.
        f_sill = self.spread(-f.sum(0), (0, 0, 0), s["sill"], -np.cross(x, f).sum(0))
        L["roof"] = f + f_sill
        for name, way in (("forwards", (-1, 0, 0)), ("sideways", (0, 1, 0)), ("upwards", (0, 0, 1))):
            f = self.spread(244 * 50 * G * np.array(way), (2.69, 0, .286), s["bolt"])
            L[f"battery {name}, 50 g"] = self.balance(f)
        wheel = lambda a, y: ((.95, y, .0) if a == "front" else (3.65, y, .0))  # noqa: E731
        static = dict(front=502 * G / 2, rear=558 * G / 2)
        for a, y in (("front", .815), ("rear", .80)):
            L[f"3 g on one {a} wheel"] = self.spread((0, 0, 3 * static[a]), wheel(a, y), [i for i in s[a] if x[i, 1] > 0])
        f = np.zeros_like(x)
        g = np.zeros_like(x)
        for a, y, share_b, share_c in (("front", .815, .65, .47), ("rear", .80, .35, .53)):
            for sg in (1, -1):
                near = [i for i in s[a] if x[i, 1] * sg > 0]
                f += self.spread((1.5 * 1060 * G * share_b / 2, 0, 1060 * G * share_b / 2), wheel(a, sg * y), near)
                out = 1 if sg > 0 else 0
                g += self.spread((0, -2.0 * 1060 * G * share_c * (.75 if out else .25), 1060 * G * share_c * (.9 if out else .1)), wheel(a, sg * y), near)
        L["braking 1.5 g"], L["cornering 2 g"] = f, g
        for k in list(L):
            if not k.startswith("battery") and k != "roof":
                L[k] = self.balance(L[k])
        self.loads = L
        self.crash = [k for k in L if not (k.startswith("3 g") or k.startswith("braking") or k.startswith("cornering"))]

    # ---------------------------------------------------------------- bars
    def bars(self, reach=1.0, room=.018):
        """Every bar that fits, with the mirror image of each. Returns pairs and the number that ties each with its image."""
        x = self.x

        pairs = topo.connect(x, reach)
        a, b = x[pairs[:, 0]], x[pairs[:, 1]]
        L = np.linalg.norm(b - a, axis=1)
        good = np.ones(len(pairs), bool)
        for t in np.linspace(0, 1, int(reach / .02) + 1):  # The ends may touch what they hold.
            inside = (t * L > .05) & ((1 - t) * L > .05) & good
            good[inside] = clearance(a[inside] + t * (b - a)[inside]) >= room
        pairs = pairs[good]
        return self.tied(pairs)

    def tied(self, pairs):
        key = {}
        out, tie = [], []
        for i, j in pairs:
            a, b = tuple(sorted((int(i), int(j)))), tuple(sorted((int(self.mirror[i]), int(self.mirror[j]))))
            k = key.setdefault(min(a, b), len(key))
            for e in {a, b}:
                if (e, k) not in key:
                    key[(e, k)] = None
                    out.append(e)
                    tie.append(k)
                    key[min(a, b)] = k
        return np.array(out), np.unique(tie, return_inverse=True)[1]


if __name__ == "__main__":
    for st in (None, .15):
        c = Car(st)
        print("nodes", len(c.x), "triangles", len(c.tri), {k: round(float(c.area[c.patch == k].sum()), 3) for k in dict.fromkeys(c.patch)})
        b, t = c.bars()
        print("bars", len(b), "different", t.max() + 1)
    for k, f in c.loads.items():
        print(f"{k:32s} largest force on a node {np.abs(f).max() / 1e3:7.1f} kN, sum of sizes {np.linalg.norm(f, axis=1).sum() / 1e3:7.0f}")
