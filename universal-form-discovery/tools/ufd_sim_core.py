#!/usr/bin/env python3
"""What every UFD simulator shares: expressions with units, and an error bar from three levels of detail.

A library for ufd_simulate and the ufd_sim_* models. It uses only the standard library.
"""
from __future__ import annotations

import ast
import math
from typing import Any, Callable, Iterable

try:
    from . import ufd_reader
except ImportError:
    import ufd_reader

# Units that a description of a machine does not need but a simulator does.
for _name, _unit in {"eV": (1.602176634e-19, {"kg": 1, "m": 2, "s": -2}), "meV": (1.602176634e-22, {"kg": 1, "m": 2, "s": -2}),
                     "mol": (1.0, {"mol": 1}), "uT": (1e-6, {"kg": 1, "s": -2, "A": -1}), "uN": (1e-6, {"kg": 1, "m": 1, "s": -2}),
                     "mN": (1e-3, {"kg": 1, "m": 1, "s": -2}), "year": (31557600.0, {"s": 1}), "C": (1.0, {"A": 1, "s": 1}),
                     "Wb": (1.0, {"kg": 1, "m": 2, "s": -2, "A": -1}), "pm": (1e-12, {"m": 1})}.items():
    ufd_reader.BASE.setdefault(_name, _unit)

FUNCTIONS: dict[str, Callable] = {"sin": math.sin, "cos": math.cos, "tan": math.tan, "asin": math.asin, "acos": math.acos, "atan": math.atan,
                                  "atan2": math.atan2, "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh, "exp": math.exp, "log": math.log,
                                  "sqrt": math.sqrt, "abs": abs, "min": min, "max": max, "hypot": math.hypot, "erf": math.erf}
CONSTANTS = {"pi": math.pi}
_OPERATORS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.USub, ast.UAdd)


class Refused(ValueError):
    """The input is not something that the simulator can calculate."""


def number(value: Any, name: str, low: float = -math.inf, high: float = math.inf, open_low: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise Refused(f"{name} must be a finite number")
    if value < low or value > high or (open_low and value == low):
        raise Refused(f"{name} must be {'more than' if open_low else 'at least'} {low:g}" + (f" and at most {high:g}" if high < math.inf else ""))
    return float(value)


def quantity(value: Any, name: str) -> tuple[float, dict | None]:
    """2, "2 mm" or "3.5e3 kg/m^3": the value in SI, and its dimensions, or None when no unit was given."""
    if isinstance(value, str):
        first, _, rest = value.strip().partition(" ")
        try:
            amount = float(first)
        except ValueError:
            raise Refused(f"{name}: '{value}' is not a number with a unit") from None
        found = ufd_reader.unit(rest) if rest.strip() else (1.0, None)
        if found is None:
            raise Refused(f"{name}: the unit '{rest}' is not known")
        return number(amount * found[0], name), found[1]
    return number(value, name), None


def keys(raw: Any, name: str, required: Iterable[str], optional: Iterable[str] = ()) -> dict:
    if not isinstance(raw, dict):
        raise Refused(f"{name} must be an object")
    missing, extra = set(required) - set(raw), set(raw) - set(required) - set(optional)
    if missing or extra:
        raise Refused(f"{name}: " + "; ".join(filter(None, (missing and "missing " + ", ".join(sorted(missing)), extra and "unknown " + ", ".join(sorted(map(str, extra)))))))
    return raw


def point(raw: Any, name: str, size: int) -> list[float]:
    if not isinstance(raw, (list, tuple)) or len(raw) != size:
        raise Refused(f"{name} must be a list of {size} numbers")
    return [number(v, name) for v in raw]


# ------------------------------------------------------------------ expressions

def parse(text: Any, allowed: Iterable[str], name: str = "expression") -> ast.expr:
    """An arithmetic expression that uses only the allowed names. Nothing else can be written in it."""
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        text = repr(float(text))
    if not isinstance(text, str) or not text.strip() or len(text) > 4000:
        raise Refused(f"{name} must be a formula of at most 4000 characters")
    try:
        body = ast.parse(text.strip().replace("^", "**"), mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        raise Refused(f"{name}: '{text[:80]}' is not a formula") from error
    allowed = set(allowed)
    for node in ast.walk(body):
        if isinstance(node, ast.Name):
            if node.id not in allowed and node.id not in FUNCTIONS and node.id not in CONSTANTS:
                raise Refused(f"{name}: '{node.id}' has no value")
        elif isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS or node.keywords or not node.args:
                raise Refused(f"{name}: only these functions can be used: " + ", ".join(sorted(FUNCTIONS)))
        elif isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise Refused(f"{name}: only numbers can be written")
        elif not isinstance(node, (ast.BinOp, ast.UnaryOp, ast.expr_context) + _OPERATORS):
            raise Refused(f"{name}: '{text[:80]}' uses something that is not arithmetic")
    return body


def compiled(trees: list[ast.expr], order: list[str], values: dict[str, float], unpack: str | None = None) -> Callable:
    """A fast function of the names in `order`, or of one list when `unpack` is true, with the other names fixed."""
    space = {"__builtins__": {}, **FUNCTIONS, **CONSTANTS, **{k: v for k, v in values.items() if k not in order}}
    renamed = {n: f"v_{i}" for i, n in enumerate(order)}  # Any name of the user is safe as an argument.

    class Rename(ast.NodeTransformer):
        def visit_Name(self, node):
            return ast.Name(renamed.get(node.id, node.id), ast.Load())

        def visit_Constant(self, node):  # 10**400 must overflow as a float, not grow as an integer.
            return ast.Constant(float(node.value))
    text = [ast.unparse(Rename().visit(ast.parse(ast.unparse(t), mode="eval").body)) for t in trees]
    if unpack:
        head = "lambda t, y: " + "(lambda " + ", ".join(renamed[n] for n in order) + ": [" + ", ".join(text) + "])(t, *y)"
    else:
        head = "lambda " + ", ".join(renamed[n] for n in order) + ": " + (text[0] if len(text) == 1 else "[" + ", ".join(text) + "]")
    return eval(compile(head, "<formula>", "eval"), space)  # noqa: S307 - the tree was checked by parse


def dimensions(tree: ast.expr, known: dict[str, dict | None], name: str) -> dict | None:
    """The dimensions of an expression. None when it uses a value whose unit was not given. Refuses 'metres plus seconds'."""
    def tidy(d):
        return {k: v for k, v in d.items() if abs(v) > 1e-12 and k != "angle"}

    def show(d):
        return "no unit" if not d else " ".join(k if v == 1 else f"{k}^{v:g}" for k, v in sorted(d.items()))

    def same(a, b, what):
        if a is None or b is None:
            return a if b is None else b
        if a != b:
            raise Refused(f"{name}: {what} joins {show(a)} and {show(b)}")
        return a

    def go(node):
        if isinstance(node, ast.Constant):
            return {} if node.value else None  # Zero can have any unit.
        if isinstance(node, ast.Name):
            found = known.get(node.id, {})
            return None if found is None else tidy(found)
        if isinstance(node, ast.UnaryOp):
            return go(node.operand)
        if isinstance(node, ast.Call):
            parts, word = [go(a) for a in node.args], node.func.id
            if word in ("abs", "min", "max", "hypot", "atan2"):
                out = parts[0]
                for p in parts[1:]:
                    out = same(out, p, word)
                return {} if word == "atan2" else out
            if word == "sqrt":
                return None if parts[0] is None else {k: v / 2 for k, v in parts[0].items()}
            same(parts[0], {}, word)
            return {}
        a, b = go(node.left), go(node.right)
        if isinstance(node.op, (ast.Add, ast.Sub)):
            return same(a, b, "a sum")
        if isinstance(node.op, ast.Pow):
            same(b, {}, "a power")
            if a is None or not a:
                return a
            try:
                power = float(ast.literal_eval(node.right))
            except (ValueError, TypeError):
                try:
                    power = float(eval(compile(ast.Expression(node.right), "<power>", "eval"), {"__builtins__": {}}))  # noqa: S307 - checked by parse
                except Exception:
                    raise Refused(f"{name}: a value with a unit is raised to a power that is not a number") from None
            return tidy({k: v * power for k, v in a.items()})
        if a is None or b is None:
            return None
        sign = 1 if isinstance(node.op, ast.Mult) else -1
        return tidy({k: a.get(k, 0) + sign * b.get(k, 0) for k in {*a, *b}})
    return go(tree)


# ------------------------------------------------------------------ the error bar

def settle(levels: list[float], floor: float = 0.0, caution: float = 1.0) -> tuple[float, float, bool]:
    """The finest of three values, each with twice the detail of the one before, its error, and whether it has settled.

    When every step is smaller than the last by a factor q, what is left after the finest is at most step*q/(1-q). The bar is
    one and a half times the larger of that and the last step, and never less than a tenth of the step before, because
    two values can also agree by accident. `caution` widens it for a simulator whose steps are not so regular.
    """
    a, b, c = levels
    rounding = max(1e-13 * max(abs(a), abs(b), abs(c)), floor)
    first, last = abs(b - a), abs(c - b)
    if not math.isfinite(first + last):
        return c, math.inf, False
    if max(first, last) <= 100 * rounding:
        return c, 3 * max(first, last) + rounding, True
    q = last / first if first else math.inf
    if q <= 0.75:
        return c, caution * max(1.5 * last * max(1.0, q / (1 - q)), 0.1 * first) + rounding, True
    return c, caution * 3 * max(first, last) + rounding, False


def legendre(n: int) -> tuple[list[float], list[float]]:
    """Points and weights of Gauss and Legendre between -1 and 1."""
    xs, ws = [0.0] * n, [0.0] * n
    for i in range((n + 1) // 2):
        x = math.cos(math.pi * (i + 0.75) / (n + 0.5))
        for _ in range(100):
            p, q = 1.0, 0.0
            for j in range(n):
                p, q = ((2 * j + 1) * x * p - j * q) / (j + 1), p
            slope = n * (x * p - q) / (x * x - 1)
            step = p / slope
            x -= step
            if abs(step) < 1e-15:
                break
        xs[i], xs[n - 1 - i] = -x, x
        ws[i] = ws[n - 1 - i] = 2 / ((1 - x * x) * slope * slope)
    return xs, ws
