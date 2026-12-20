"""Bounded parser for affine arithmetic, using exact decimal source text.

Each intermediate form tracks decision and parameter occurrences as well
as its value at an endpoint. Even a zero factor or exact cancellation
cannot erase syntactic dependencies and hide a nonlinear expression.
"""
from __future__ import annotations

import re
from fractions import Fraction
from typing import NamedTuple


_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z_0-9]{0,63}")
_TOKEN = re.compile(
    r"[A-Za-z_][A-Za-z_0-9]*|(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,2})?"
    r"|[()+*/-]|[ \t\r\n]+"
)
_LIMIT = 10**64


def validate_variables(variables: list[str]) -> None:
    """Require an ordered list of distinct ASCII names, case sensitive."""
    if (not isinstance(variables, list) or not 1 <= len(variables) <= 10
            or any(not isinstance(v, str) or not _IDENTIFIER.fullmatch(v) for v in variables)
            or len(set(variables)) != len(variables)):
        raise ValueError("supply 1 to 10 distinct ASCII identifiers of up to 64 characters")


def _tokens(expression):
    if not isinstance(expression, str) or not 1 <= len(expression) <= 4096:
        raise ValueError("expected an expression of up to 4096 characters")
    pos = 0
    tokens = []
    while pos < len(expression):
        match = _TOKEN.match(expression, pos)
        if match is None:
            raise ValueError(f"unexpected character at position {pos}")
        pos = match.end()
        token = match.group()
        if not token.isspace():
            if len(tokens) >= 512 or len(token) > 80:
                raise ValueError("expression exceeds token size or count limit")
            tokens.append(token)
    return tokens + [None]


def _bounded(form):
    if any(max(abs(q.numerator), q.denominator) >= _LIMIT for q in form):
        raise ValueError("rational components must have at most 64 digits")
    return form


class _Form(NamedTuple):
    values: list[Fraction]  # decision coefficients, then the constant offset
    has_variable: bool
    parameters: frozenset[str]


def _combine(left: _Form, op: str, right: _Form) -> _Form:
    x, y = left.values, right.values
    if op == "+":
        values = [a + b for a, b in zip(x, y)]
    elif op == "-":
        values = [a - b for a, b in zip(x, y)]
    elif op == "/":
        if right.has_variable or right.parameters or not y[-1]:
            raise ValueError("division requires a nonzero constant divisor")
        values = [q / y[-1] for q in x]
    else:
        if left.has_variable and right.has_variable:
            raise ValueError("nonlinear decision product")
        if left.parameters & right.parameters:
            raise ValueError("a parameter appears on both sides of a product")
        if right.has_variable:
            x, y = y, x
        values = [q * y[-1] for q in x]
    return _Form(_bounded(values), left.has_variable or right.has_variable,
                 left.parameters | right.parameters)


def parse(expression: str, variables: list[str]) -> tuple[list[Fraction], Fraction]:
    """Return (coefficients, offset) in the given variable order or raise ValueError."""
    return parse_box(expression, variables, {})


def parse_box(expression: str, variables: list[str],
              parameters: dict[str, Fraction]) -> tuple[list[Fraction], Fraction]:
    """Require affine decisions and multi-affine parameters. Evaluate one endpoint."""
    validate_variables(variables)
    if not isinstance(parameters, dict) or len(parameters) > 64:
        raise ValueError("expected a dictionary of at most 64 parameter values")
    for name, value in parameters.items():
        if (not isinstance(name, str) or not _IDENTIFIER.fullmatch(name)
                or name in variables or type(value) is not Fraction):
            raise ValueError("expected distinct parameter identifiers and exact Fraction values")
        _bounded([value])
    tokens = _tokens(expression)
    position = 0
    columns = {v: i for i, v in enumerate(variables)}

    def factor(depth):
        nonlocal position
        sign = 1
        while tokens[position] in ("+", "-"):
            if tokens[position] == "-":
                sign = -sign
            position += 1
        token = tokens[position]
        if token is None:
            raise ValueError("expected a number, variable or parenthesized expression")
        position += 1
        if token == "(":
            if depth >= 32:
                raise ValueError("expression nesting exceeds 32")
            form = additive(depth + 1)
            if tokens[position] != ")":
                raise ValueError("expected closing parenthesis")
            position += 1
        else:
            values = [Fraction(0)] * (len(variables) + 1)
            if token in columns:
                values[columns[token]] = Fraction(1)
            elif token in parameters:
                values[-1] = parameters[token]
            elif token[0] in ".0123456789":
                values[-1] = Fraction(token)
            else:
                raise ValueError(f"unexpected token or unknown variable: {token}")
            used = frozenset([token]) if token in parameters else frozenset()
            form = _Form(_bounded(values), token in columns, used)
        if sign == -1:
            return _Form([-v for v in form.values], form.has_variable, form.parameters)
        return form

    def product(depth):
        nonlocal position
        form = factor(depth)
        while tokens[position] in ("*", "/"):
            op = tokens[position]
            position += 1
            form = _combine(form, op, factor(depth))
        return form

    def additive(depth):
        nonlocal position
        form = product(depth)
        while tokens[position] in ("+", "-"):
            op = tokens[position]
            position += 1
            form = _combine(form, op, product(depth))
        return form

    result = additive(0)
    if tokens[position] is not None:
        raise ValueError(f"unexpected trailing token: {tokens[position]}")
    return result.values[:-1], result.values[-1]
