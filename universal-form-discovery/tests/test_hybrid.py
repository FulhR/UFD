import json
import math
import random
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools import ufd_hybrid as H, ufd_search as S, ufd_transform as T

ROOT = Path(__file__).resolve().parent.parent


def v(i): return {"var": i}
def c(x): return {"const": x}
def op(name, *args): return {"op": name, "args": list(args)}
def sq(x): return op("pow", x, c(2))


def outcome(f):
    try:
        return struct.pack("<d", f())
    except (ValueError, ArithmeticError):
        return "failure"


def random_tree(rng, depth):
    if depth == 0 or rng.random() < .2:
        return v(rng.randrange(3)) if rng.random() < .6 else c(rng.choice([0.0, -0.0, 1.0, -1.5, 2.0, .5, 1e200]))
    name = rng.choice(
        ["add", "sum", "sub", "mul", "div", "pow", "neg", "sin", "cos", "tan", "exp", "log", "sqrt", "abs", "min", "max"])
    count = 1 if name in {"neg", "sin", "cos", "tan", "exp", "log", "sqrt", "abs"} else (
        2 if name in {"sub", "div", "pow"} else rng.choice([2, 3]))
    return op(name, *[random_tree(rng, depth-1) for _ in range(count)])


class CompileTests(unittest.TestCase):
    def test_same_bits_and_same_failures_as_the_interpreter(self):
        rng, finite, failed = random.Random(4), 0, 0
        for _ in range(1500):
            tree = random_tree(rng, 4)
            f = S.compile_expression(tree, 3)
            for _ in range(3):
                x = [rng.choice([0.0, -0.0, 1.0, rng.uniform(-3, 3), 1e160]) for _ in range(3)]
                expected = outcome(lambda: S.evaluate_expression(tree, x))
                self.assertEqual(outcome(lambda: f(x)), expected, tree)
                finite, failed = finite+(expected != "failure"), failed+(expected == "failure")
        self.assertGreater(finite, 500)
        self.assertGreater(failed, 500)

    def test_hidden_infinity_is_still_a_failure(self):
        tree = op("div", c(1), op("mul", v(0), v(0)))
        self.assertEqual(outcome(lambda: S.compile_expression(tree, 1)([1e200])), "failure")

    def test_rejects_unknown_operators(self):
        with self.assertRaises(ValueError):
            S.compile_expression(op("__import__", c(1)), 1)


class HybridTests(unittest.TestCase):
    def test_every_point_is_counted_and_inside_the_box(self):
        seen = []
        state = H.HybridState(3, 5, lambda x: seen.append(x[:]) or sum((t-.9)**2 for t in x))
        state.advance(150)
        state.advance(250)
        self.assertEqual((state.evaluations, len(seen)), (400, 400))
        self.assertTrue(all(0 <= t <= 1 for x in seen for t in x))
        self.assertLess(state.best_score, 1e-12)

    def test_pausing_does_not_change_the_trajectory(self):
        def f(x): return math.sin(9*x[0]) + (x[1]-x[0]**2)**2
        a, b = H.HybridState(2, 3, f), H.HybridState(2, 3, f)
        a.advance(300)
        for _ in range(30):
            b.advance(10)
        self.assertEqual((a.best_score, a.best_vector), (b.best_score, b.best_vector))

    def test_corner_and_boundary_optima(self):
        for f, best in ((lambda x: abs(x[0]-.3)+2*abs(x[1]-.7), 0.0), (lambda x: x[0]+2*x[1], 0.0)):
            state = H.HybridState(2, 1, f)
            state.advance(1000)
            self.assertAlmostEqual(state.best_score, best, delta=1e-8)

    def test_narrow_bowl_is_not_taken_for_a_corner(self):
        def corner(f, x):
            points = H._corner(x, f(x))
            try:
                y = next(points)
                while True:
                    y = points.send(f(y))
            except StopIteration as end:
                return end.value
        self.assertFalse(corner(lambda x: 1e6*(x[0]+x[1]-.9)**2+(x[0]-x[1])**2, [.45, .45]))
        self.assertTrue(corner(lambda x: abs(x[0]-.45)+x[1]**2, [.45, .45]))

        def rosenbrock(x):
            y = [4*t-2 for t in x]
            return 40+sum(100*(b-a*a)**2+(1-a)**2 for a, b in zip(y, y[1:]))
        for seed in range(5):
            state = H.HybridState(8, seed, rosenbrock)
            state.advance(4000)
            self.assertLess(state.best_score, 40+1e-9)

    def test_steps_and_jumping_slopes(self):
        # Gradients are zero on the first function and jump by a factor of 100 on the second.
        def steps(x):
            return sum(math.floor(20*abs(t-.31))**2 for t in x)

        def sector(x):
            y = [x[0]+x[1]-.5, x[1]-x[2]+.2, x[2]+x[0]-.7]
            return sum((100*t if t > 0 else t)**2 for t in y)**.9
        for f, limit in ((steps, 1e-9), (sector, 1e-6)):
            state = H.HybridState(3, 4, f)
            state.advance(3000)
            self.assertLess(state.best_score, limit)

    def test_adaptation_learns_a_rotated_narrow_ellipse(self):
        def f(x): return 1e4*(x[0]+x[1]-.9)**2+(x[0]-x[1])**2
        points = H._adapt([.8, .3], .1, 8, random.Random(1))
        try:
            y = next(points)
            while True:
                self.assertTrue(all(0 <= t <= 1 for t in y))
                y = points.send(f(y))
        except StopIteration as end:
            self.assertLess(end.value[1], 1e-10)

    def test_rounded_objective(self):
        # Nine digits hide the forward difference, so central ones must take over.
        state = H.HybridState(3, 1, lambda x: float("%.9g" % (1+sum((t-.3)**2 for t in x))))
        state.advance(1500)
        self.assertLess(state.best_score, 1+1e-7)

    def test_invalid_points_are_counted_and_never_returned(self):
        def f(x):
            if x[0] < .5:
                raise ValueError("outside")
            return math.nan if x[0] > .9 else x[0]
        state = H.HybridState(1, 2, f)
        state.advance(400)
        self.assertGreater(state.invalid, 0)
        self.assertGreaterEqual(state.best_vector[0], .5)

    def test_all_invalid(self):
        state = H.HybridState(2, 2, lambda x: math.nan)
        state.advance(500)
        self.assertEqual((state.invalid, state.best_vector), (500, None))


class SolveTests(unittest.TestCase):
    # Styblinski-Tang in eight variables. The division by two must not hide the sum.
    EXPRESSION = op("div", op("add", *[op("add", op("pow", v(i), c(4)), op("mul", c(-16), sq(v(i))),
                                          op("mul", c(5), v(i))) for i in range(8)]), c(2))
    SPEC = dict(expression=EXPRESSION, dimension=8, bounds=[[-5, 5]]*8, budget=2000)

    def test_split_through_a_division_reaches_the_known_optimum(self):
        result = T.solve(self.SPEC)
        self.assertEqual(len(result["blocks"]), 8)
        self.assertAlmostEqual(result["best_value"], -39.16616570377142*8, places=6)
        self.assertEqual(result["best_value"], S.evaluate_expression(self.EXPRESSION, result["best_vector"]))
        self.assertLessEqual(result["evaluations"], 2000)

    def test_maximize(self):
        spec = dict(self.SPEC, expression=op("neg", self.EXPRESSION), direction="maximize")
        self.assertAlmostEqual(T.solve(spec)["best_value"], 39.16616570377142*8, places=6)

    def test_rejects_race_fields_and_unknown_methods(self):
        for extra in ({"race_runs": 3}, {"method": "magic"}):
            with self.assertRaises(ValueError):
                T.solve(dict(self.SPEC, **extra))

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as folder:
            spec, out = Path(folder)/"spec.json", Path(folder)/"out.json"
            spec.write_text(json.dumps(self.SPEC), encoding="utf-8")
            done = subprocess.run([sys.executable, str(ROOT/"tools/ufd_transform.py"), "solve", str(spec),
                                   "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")), T.solve(self.SPEC))

    def test_hybrid_race_replays(self):
        artifact = T.discover(dict(self.SPEC, budget=256, race_runs=5, confirm_runs=5, method="hybrid"))
        self.assertEqual(artifact["spec"]["method"], "hybrid")
        self.assertEqual(T.verify(artifact), [])


class ExactDerivativeTests(unittest.TestCase):
    def test_derivatives_match_central_differences(self):
        rng, checked = random.Random(9), 0
        for _ in range(1500):
            # Next to 1e200 a central difference sees no change at all.
            tree = json.loads(json.dumps(random_tree(rng, 4)).replace("1e+200", "3.0"))
            f, (gradient, cost) = S.compile_expression(tree, 3), S.compile_gradient(tree, 3)
            self.assertGreaterEqual(cost, 1)
            x = [rng.uniform(-2, 2) for _ in range(3)]
            try:
                value, slopes = gradient(x)
                estimates = []
                for h in (1e-5, 1e-6):
                    row = []
                    for i in range(3):
                        up, down = x[:], x[:]
                        up[i] += h
                        down[i] -= h
                        row.append((f(up)-f(down))/(up[i]-down[i]))
                    estimates.append(row)
            except (ValueError, ArithmeticError):
                continue
            self.assertEqual(value, f(x))
            for exact, a, b in zip(slopes, *estimates):
                if abs(value) < 1e3 and abs(a-b) <= 1e-5*max(1, abs(a)):  # the differences agree with each other
                    self.assertAlmostEqual(exact/max(1, abs(a)), a/max(1, abs(a)), delta=1e-3, msg=tree)
                    checked += 1
        self.assertGreater(checked, 1000)

    def test_cost_does_not_grow_with_the_dimension(self):
        ratios = []
        for n in (5, 80):
            tree = op("add", *[op("mul", sq(op("sub", v(i), v(i+1))), op("exp", v(i))) for i in range(n-1)])
            ratios.append(S.compile_gradient(tree, n, 20_000)[1])
        self.assertLess(ratios[1], 1.1*ratios[0])

    def test_undefined_derivative_is_a_failure(self):
        gradient, _ = S.compile_gradient(op("sqrt", v(0)), 1)
        with self.assertRaises((ValueError, ArithmeticError)):
            gradient([0.0])

    def test_solves_a_valley_in_many_variables(self):
        n = 40
        spec = dict(dimension=n, bounds=[[-5, 5]]*n, budget=4000, seed=3, expression=op("add", *[
            term for i in range(n-1) for term in (
                op("mul", c(100), sq(op("sub", v(i+1), op("pow", v(i), c(4))))), sq(op("sub", c(1), v(i))))]))
        exact, values = (T.solve(dict(spec, method=m)) for m in ("exact", "hybrid"))
        self.assertLessEqual(exact["evaluations"], 4000)
        self.assertLess(exact["best_value"], values["best_value"]/10)

    def test_warped_and_solved_variables_keep_the_right_slopes(self):
        spec = T.normalize_spec(dict(dimension=3, bounds=[[.1, 10], [.5, 4], [-3, 3]], method="exact", expression=op(
            "add", sq(op("sub", op("mul", v(2), op("log", v(0))), v(1))), sq(op("sub", v(0), v(1))), sq(v(2)))))
        for warp in ("none", "log", "reciprocal"):
            run = T.ArmRun(spec, T.build_arm(spec, False, True, warp), 1)
            for part in run.parts:
                size = len(part["block"]["search"])
                z = [.37, .61, .44][:size]
                for i, slope in enumerate(run._gradient(part, z)):
                    up, down = z[:], z[:]
                    up[i] += 1e-6
                    down[i] -= 1e-6
                    estimate = (run._evaluate(part, up)-run._evaluate(part, down))/2e-6
                    self.assertAlmostEqual(slope, estimate, delta=1e-4*max(1, abs(slope)))


if __name__ == "__main__":
    unittest.main()
