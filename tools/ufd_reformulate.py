"""Compile equations and robust box constraints to a rational linear system."""
from itertools import product
import re

if __package__:
    from . import ufd_affine as affine, ufd_models
else:
    import ufd_affine as affine, ufd_models


def _relations(text):
    if not isinstance(text, str) or not 1 <= len(text) <= 4096:
        raise ValueError("expected a constraint string of at most 4096 characters")
    parts = re.split(r"(<=|>=|==)", text)
    if len(parts) != 3:
        raise ValueError("use a single <=, >= or == per constraint")
    lhs, op, rhs = (s.strip() for s in parts)
    absolute = re.fullmatch(r"abs\s*\((.*)\)", lhs, re.DOTALL)
    if absolute:
        if op != "<=":
            raise ValueError("absolute values require an upper bound")
        return [(absolute[1], rhs, 1, "abs+"), (absolute[1], rhs, -1, "abs-")]
    if op == "==":
        return [(lhs, rhs, 1, "eq+"), (rhs, lhs, 1, "eq-")]
    if op == ">=":
        return [(rhs, lhs, 1, "ge")]
    return [(lhs, rhs, 1, "le")]


def build(spec):
    """Unknowns are fixed before independent uncertain parameters take values.

    For fixed unknowns each signed residual is affine in each parameter
    separately. Repeated interval interpolation makes every interior value
    a convex combination of values at the corners. Checking corners is exact.
    """
    if not isinstance(spec, dict) or spec.keys() - {"variables", "constraints", "parameters"}:
        raise ValueError("expected variables, constraints and optional parameters")
    variables = spec.get("variables")
    affine.validate_variables(variables)
    constraints, params = spec.get("constraints"), spec.get("parameters", {})
    if not isinstance(constraints, list) or not 1 <= len(constraints) <= 128:
        raise ValueError("expected 1 to 128 constraints")
    if not isinstance(params, dict) or len(params) > 7:
        raise ValueError("expected at most 7 independent parameter intervals")
    if "abs" in variables or "abs" in params:
        raise ValueError("abs is reserved")
    box = {}
    for name, bounds in params.items():
        affine.validate_variables([name])
        if name in variables or not isinstance(bounds, list) or len(bounds) != 2:
            raise ValueError("expected distinct parameter names and pairs of endpoints")
        low, high = map(ufd_models._number, bounds)
        if low > high:
            raise ValueError("parameter bounds reversed")
        box[name] = (low, high) if low < high else (low,)

    rows, rhs_values, labels = [], [], []
    for i, text in enumerate(constraints):
        branches = _relations(text)
        used = sorted(set(affine._tokens(text.replace("<=", " ").replace(">=", " ")
                                        .replace("==", " "))) & box.keys())
        for corner in product(*(box[key] for key in used)):
            values = dict(zip(used, corner))
            suffix = "".join(f" {name}={v}" for name, v in values.items())
            for lhs, rhs, sign, tag in branches:
                if len(rows) >= 128:
                    raise ValueError("reformulation exceeds 128 inequalities")
                x, c = affine.parse_box(lhs, variables, values)
                y, d = affine.parse_box(rhs, variables, values)
                rows.append([sign*a-b for a, b in zip(x, y)])
                rhs_values.append(d-sign*c)
                labels.append(f"constraint[{i}].{tag}{suffix}")
    return rows, rhs_values, variables, labels
