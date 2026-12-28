"""Independent statics and certificate checks for the fixed beam geometry."""
import unittest
from fractions import Fraction as Q

from tools.ufd_certificate import check
from tools.ufd_linear import solve
from tools.ufd_wrench import build


C = 299792458


def beam(x=0, y=0, z=0, direction=(0, 0, -1), **options):
    return dict(position_m=[x, y, z], direction=list(direction), **options)


def spec(*beams, cap=C):
    return dict(mass_kg=1, gravity_m_s2=1, power_cap_w=str(cap), beams=list(beams))


class WrenchTests(unittest.TestCase):
    def decide(self, cfg, status):
        A, b, names, labels = build(cfg)
        self.assertEqual(len(names), len(cfg["beams"]))
        self.assertEqual(len(set(names)), len(A[0]))
        self.assertEqual(len(labels), len(A))
        self.assertEqual(len(set(labels)), len(A))
        result = solve(A, b)
        self.assertEqual(result["status"], status)
        self.assertTrue(check(A, b, result)["checked"])
        if status == "feasible":
            powers = list(map(Q, result["witness"]))
            self.check_statics(cfg, powers)
            return powers

    def check_statics(self, cfg, powers):
        # Compute moments in SI about a different pivot, including gravity.
        loads = [((0, 0, 0), (0, 0, -Q(cfg["mass_kg"])*Q(cfg["gravity_m_s2"])))]
        self.assertLessEqual(sum(powers), Q(cfg["power_cap_w"]))
        for ray, power in zip(cfg["beams"], powers):
            self.assertGreaterEqual(power, 0)
            if "max_power_w" in ray:
                self.assertLessEqual(power, Q(ray["max_power_w"]))
            recoil = [-power*Q(d)/C for d in ray["direction"]]
            loads.append((list(map(Q, ray["position_m"])), recoil))
        pivot = (2, -3, 5)
        for i in range(3):
            j, k = (i+1) % 3, (i+2) % 3
            self.assertEqual(sum(f[i] for r, f in loads), 0)
            self.assertEqual(sum((r[j]-pivot[j])*f[k] - (r[k]-pivot[k])*f[j]
                                 for r, f in loads), 0)

    def test_oriented_moment_labels(self):
        # Reversing all torque signs preserves feasibility but mislabels the rows.
        ray = beam(3, -2, 1, ["1/3", "2/3", "-2/3"])
        A, b, _, labels = build(spec(ray))
        for kind, components in (("recoil", [-1, -2, 2]), ("torque", [-2, -7, -8])):
            for axis, value in zip("xyz", components):
                for bound, sign in (("upper", 1), ("lower", -1)):
                    i = labels.index(f"{kind}_{axis}_times_c.{bound}")
                    self.assertEqual(A[i], [Q(sign*value, 3)])
                    self.assertEqual(b[i], sign*C if (kind, axis) == ("recoil", "z") else 0)

    def test_sign_and_exact_budget(self):
        self.assertEqual(self.decide(spec(beam()), "feasible"), [C])
        self.decide(spec(beam(), cap=C-Q(1, 10**20)), "infeasible")
        self.decide(spec(beam(direction=[0, 0, 1])), "infeasible")
        # A translated line of action through the COM remains admissible.
        self.decide(dict(spec(beam(z=7)), mass_kg="3/4", gravity_m_s2="4/3"), "feasible")

    def test_off_axis_force_or_moment_alone_prevents_balance(self):
        for sign in ("3/5", "-3/5"):
            for d in ([sign, 0, "-4/5"], [0, sign, "-4/5"]):
                self.decide(spec(beam(direction=d), cap=2*C), "infeasible")
            for ray in (beam(x=sign), beam(y=sign)):
                self.decide(spec(ray, cap=2*C), "infeasible")

    def test_yaw_only_conflict(self):
        cap = Q(5*C, 4)
        for s in (-1, 1):
            a, b = [str(Q(3*s, 5)), 0, "-4/5"], [str(Q(-3*s, 5)), 0, "-4/5"]
            self.decide(spec(beam(direction=a), beam(direction=b), cap=cap), "feasible")
            # Equal powers cancel lateral forces and roll. Both yaw moments
            # have the same sign. Increasing the available power cannot help.
            self.decide(spec(beam(y=1, direction=a), beam(y=-1, direction=b),
                             cap=10*C), "infeasible")

    def test_lever_ratio_and_channel_boundary(self):
        p, q = Q(2*C, 3), Q(C, 3)
        left = beam(x=-1, max_power_w=str(p))
        right = beam(x=2, max_power_w=str(q))
        self.assertEqual(self.decide(spec(left, right), "feasible"), [p, q])
        self.decide(spec(beam(x=-1, max_power_w=str(p-1)), beam(x=2), cap=2*C),
                    "infeasible")
        self.decide(spec(beam(max_power_w=0), beam(), beam()), "feasible")

    def test_oblique_lines_through_center(self):
        rays = [beam(s, 2*s, -2, [str(Q(s, 3)), str(Q(2*s, 3)), "-2/3"])
                for s in (-1, 1)]
        self.decide(spec(*rays, cap=Q(3*C, 2)), "feasible")
        rays[0]["position_m"][2] = 0  # break collinearity without changing thrust
        self.decide(spec(*rays, cap=Q(3*C, 2)), "infeasible")

    def test_invalid_or_missing_hypotheses(self):
        for cfg in (spec(*[beam()] * 11), dict(spec(beam()), external_torque=1),
                    spec(), spec({}), spec(dict(direction=[0, 0, -1])),
                    spec(dict(position_m=[0, 0, 0])), spec(beam(direction=[0, -1])),
                    spec(beam(direction=[0, 0, "-0.99999999999999999999"])),
                    spec(beam(direction=[1, 1, -1])), spec(beam(x=True)),
                    spec(dict(beam(), position_m=[0, 0])), spec(beam(max_power_w=-1)),
                    spec(beam(), cap=-1), dict(spec(beam()), mass_kg=0),
                    dict(spec(beam()), gravity_m_s2=0)):
            with self.subTest(cfg=cfg), self.assertRaises(ValueError):
                build(cfg)
