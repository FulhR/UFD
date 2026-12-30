#!/usr/bin/env python3
"""Begin by itself: from an ordinary simulator and a description, propose the question, the kinds of part and the rules.

  ufd_begin.py SIMULATOR.py [--function NAME] [--about DESCRIPTION.txt] --out FOLDER [--budget 40000] [--seed 0]
  ufd_begin.py --about DESCRIPTION.txt --out FOLDER        without a simulator: what the text says, and an empty simulator to fill in

SIMULATOR.py is your own Python file, and it is run. It does not need to know anything about Arje. It needs one function that receives
the parts of a design and returns a number or a dictionary of named results. The parts can come as
  several lists of numbers, one for each property      beam(lengths, heights, load=1.0)
  one list of tuples or dictionaries                   for length, height in segments
  one list of objects                                  parts: list[Tank | Tube]
  plain numbers, for a design with no parts            spring(wire, coil, turns)
The description is plain English: what should be as large or as small as possible, the limits and the ranges.

Every fact in the plan has a label
  said        it is in the text or in the documentation of the simulator, and the plan keeps the words
  measured    it comes from running the simulator: which values it refuses, whether the order matters, what has no effect
  proposed    a choice of this tool, with its reason. Confirm it or write what you want instead
  missing     it cannot be known from what was given. The tool does not fill it in: it says which sentence to add to the description

FOLDER receives plan.json, begin.md and, when nothing is missing, field.py, which both ufd_investigate.py and ufd_rivals.py accept.
Exit code: 0 ready, 1 something is missing, 2 error.
"""
from __future__ import annotations

import argparse
import ast
import dataclasses
import enum
import hashlib
import importlib.util
import inspect
import itertools
import json
import math
import random
import re
import sys
import textwrap
import time
import types
import typing
from pathlib import Path
from typing import Any, Callable

try:
    from . import ufd_investigate as investigate, ufd_reader as reader, ufd_rivals as rivals
except ImportError:
    import ufd_investigate as investigate
    import ufd_reader as reader
    import ufd_rivals as rivals

SCHEMA = "ufd.begin.v1"
MOST = 6            # parts that a design may have if nobody says it
SPAN = 20.0         # largest part over smallest when only the proportions matter
WIDENINGS = 7       # times that a range which nobody gave can grow
FLAT = 5e-3         # relative change of the goal that does not count when a range grows
STEEP = 50.0        # how fast the score falls when a rule is broken
MAGNITUDES = {"length", "height", "thickness", "radius", "diameter", "width", "depth", "mass", "weight", "area", "volume", "density", "duration", "gap", "spacing", "size", "distance", "wall", "stiffness",
              "conductivity", "resistance", "capacitance", "inductance", "turn", "share", "fraction", "dose", "amount", "cost", "price", "damping", "frequency", "side", "bore", "perimeter", "modulus"}
MESHES = {"n", "mesh", "steps", "step", "points", "samples", "resolution", "grid", "nodes", "slices", "divisions", "cells", "bins", "terms", "intervals", "elements", "integration", "quadrature", "rays"}


class Refused(ValueError):
    """The simulator does not accept this design."""


# ---------------------------------------------------------------- the simulator

class Simulator:
    """An ordinary function, seen as something that receives parts and gives named results."""

    def __init__(self, path: str | Path, function: str | None = None):
        self.path = Path(path).resolve()
        spec = importlib.util.spec_from_file_location("ufd_simulator_" + hashlib.sha256(str(self.path).encode()).hexdigest()[:8], self.path)
        self.module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.module  # dataclasses need it
        spec.loader.exec_module(self.module)
        self.source = self.path.read_text(encoding="utf-8")
        own = {n: f for n, f in vars(self.module).items() if inspect.isfunction(f) and f.__module__ == spec.name and not n.startswith("_")}
        if function is None:
            called = {n.func.id for f in own.values() for n in ast.walk(ast.parse(textwrap.dedent(inspect.getsource(f)))) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id != f.__name__}
            top = [n for n in own if n not in called and n != "main" and inspect.signature(own[n]).parameters]
            if len(top) != 1:
                raise ValueError("name the function to use with --function: " + ", ".join(top or own) if own else "the file has no function")
            function = top[0]
        if function not in own:
            raise ValueError(f"the file has no function {function}")
        self.name, self.function = function, own[function]
        self.tree = ast.parse(textwrap.dedent(inspect.getsource(self.function))).body[0]
        try:
            self.hints = typing.get_type_hints(self.function)
        except Exception:  # noqa: BLE001  annotations are optional
            self.hints = {}
        self.parameters = {n: p for n, p in inspect.signature(self.function).parameters.items() if p.kind not in (p.VAR_KEYWORD, p.VAR_POSITIONAL)}
        self.kinds: dict[str, list[str]] = {}
        self.usual: dict[tuple[str, str], float] = {}
        self.whole: set[tuple[str, str]] = set()
        self.settings: dict[str, Any] = {}
        self.calls, self.seconds, self.refusals = 0, 0.0, {}
        self.without: tuple | None = None

    # how the parts are written in the call -----------------------------------------

    def shapes(self) -> list[dict]:
        """The ways in which the parts may enter, the most likely first."""
        out, needed = [], [n for n, p in self.parameters.items() if p.default is p.empty]
        for name in self.parameters:  # one list of tuples, dictionaries or objects
            classes = self._classes(self.hints.get(name)) or self._items(name)
            if classes:
                out.append({"shape": "objects", "parameter": name, "classes": classes})
                continue
            fields, how = self._fields(name)
            if fields:
                out.append({"shape": how, "parameter": name, "fields": fields})
        listed = [n for n in self.parameters if self._listed(n)]
        if out and not [n for n in listed if n != out[0]["parameter"]]:
            return out
        if listed:
            out.append({"shape": "lists", "fields": listed})
        rest = [n for n in needed if n not in listed and self.hints.get(n) not in (int, float)]
        for count in range(1, len(rest) + 1):
            if len(rest) <= 6:
                out += [{"shape": "lists", "fields": listed + list(more)} for more in itertools.combinations(rest, count)]
        return out + [{"shape": "numbers", "fields": needed}] if needed else out

    @staticmethod
    def _classes(hint) -> list[type]:
        inner = typing.get_args(hint)[:1]
        if not inner or typing.get_origin(hint) in (types.UnionType, typing.Union):
            return []
        options = typing.get_args(inner[0]) if typing.get_origin(inner[0]) in (types.UnionType, typing.Union) else inner
        return [c for c in options if inspect.isclass(c) and c.__module__ not in ("builtins", "typing") and not issubclass(c, enum.Enum)] if all(inspect.isclass(c) for c in options) else []

    def _items(self, name: str) -> list[type]:
        """Classes of the file whose objects the function goes through: the ones it asks about by name, or the ones with every attribute it uses."""
        own = {n: c for n, c in vars(self.module).items() if inspect.isclass(c) and c.__module__ == self.module.__name__ and not issubclass(c, enum.Enum) and (dataclasses.is_dataclass(c) or hasattr(c, "_fields") or "__init__" in vars(c))}
        asked, used = {}, set()
        for tree, target in self._loops(name):
            if not isinstance(target, ast.Name):
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == target.id:
                    used.add(node.attr)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "isinstance" and isinstance(node.args[0], ast.Name) and node.args[0].id == target.id:
                    asked |= {n.id: own[n.id] for n in ast.walk(node.args[1]) if isinstance(n, ast.Name) and n.id in own}

        def has(c):
            return set(inspect.signature(c).parameters)
        if not used and not asked:
            return []
        rest = used - {a for c in asked.values() for a in has(c)}
        return list(asked.values()) + [c for c in own.values() if c not in asked.values() and has(c) & used and (used <= has(c) if not asked else has(c) & rest)]

    def _trees(self) -> list[ast.AST]:
        """The function and the ones that receive its lists with the same names, directly or through another one."""
        rows, seen = [self.tree], {self.function}
        for tree in rows:
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    other = vars(self.module).get(node.func.id)
                    if inspect.isfunction(other) and other not in seen and other.__module__ == self.module.__name__:
                        seen.add(other)
                        rows.append(ast.parse(textwrap.dedent(inspect.getsource(other))).body[0])
        return rows

    def _loops(self, name: str):
        """Targets of the loops over a parameter."""
        for tree in self._trees():
            alias = {name}
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Call) and node.value.args and isinstance(node.value.func, ast.Name) \
                        and node.value.func.id in ("list", "tuple", "sorted", "reversed") and isinstance(node.value.args[0], ast.Name) and node.value.args[0].id in alias:
                    alias.add(node.targets[0].id)
            for node in ast.walk(tree):
                if isinstance(node, (ast.For, ast.comprehension)):
                    target, over = node.target, node.iter
                    while isinstance(over, ast.Call) and isinstance(over.func, ast.Name) and over.func.id in ("enumerate", "reversed", "list", "sorted") and over.args:
                        if over.func.id == "enumerate" and isinstance(target, ast.Tuple) and len(target.elts) == 2:
                            target = target.elts[1]
                        over = over.args[0]
                    if isinstance(over, ast.Subscript):
                        over = over.value
                    if isinstance(over, ast.Name) and over.id in alias:
                        yield tree, target

    def _fields(self, name: str) -> tuple[list[str], str]:
        best: list[str] = []
        unpacked = [(tree, node.targets[0]) for tree, target in self._loops(name) if isinstance(target, ast.Name) for node in ast.walk(tree)  # for zone in zones: medium, length, setting = zone
                    if isinstance(node, ast.Assign) and isinstance(node.value, ast.Name) and node.value.id == target.id and isinstance(node.targets[0], ast.Tuple)]
        for tree, target in [*self._loops(name), *unpacked]:
            if isinstance(target, ast.Tuple) and all(isinstance(e, ast.Name) for e in target.elts):
                names = [e.id for e in target.elts]
                if len(names) > len(best) or len(names) == len(best) and (sum(n.startswith("_") for n in names) < sum(n.startswith("_") for n in best) or sum(map(len, names)) > sum(map(len, best))):
                    best = names
        if best:
            for m in re.finditer(rf"\b{re.escape(name)}\b[^()]*?\(([^()]+)\)", (ast.get_docstring(self.tree) or "") + "\n" + " ".join(re.findall(r"^\s*#(.*)$", inspect.getsource(self.function), re.M))):  # the documentation has better names: (thickness [m], density [kg/m3])
                told = [re.match(r"\s*([A-Za-z_]\w*)", p) for p in m[1].split(",")]
                if len(told) == len(best) and all(told):
                    best = [t[1] for t in told]
                    break
            return [n.strip("_") or f"value_{i + 1}" for i, n in enumerate(best)], "tuples"
        for tree, target in self._loops(name):
            if isinstance(target, ast.Name):
                keys = {}
                for node in self._reach(tree, target.id):
                    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
                        keys[node.slice.value] = True
                if keys:
                    best += [k for k in keys if k not in best]
        return best, "dictionaries"

    def _reach(self, tree, name: str):
        """Every use of a variable as `name[...]`, also in the functions that receive it."""
        for node in ast.walk(tree):
            if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id == name:
                yield node
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                other = vars(self.module).get(node.func.id)
                at = next((i for i, a in enumerate(node.args) if isinstance(a, ast.Name) and a.id == name), None)
                if at is not None and inspect.isfunction(other) and other.__module__ == self.module.__name__ and at < len(inspect.signature(other).parameters):
                    yield from self._reach(ast.parse(textwrap.dedent(inspect.getsource(other))).body[0], list(inspect.signature(other).parameters)[at])

    def needed(self, probe: "Probe") -> None:
        """Dictionaries of different kinds may have different keys: the ones without which the simulator still gives the same result are not of that kind."""
        if self.shape["shape"] != "dictionaries" or not self.labels:
            return
        for kind in list(self.kinds):
            rows = [d for d, _ in probe.some(6, None, 60, [kind])]
            idle = []
            for n in self.kinds[kind]:
                self.without = (kind, n)
                same = [probe.works(d) for d in rows]
                self.without = None
                if rows and all(b is not None and close(probe.works(d), b) for d, b in zip(rows, same)):
                    idle.append(n)
            self.kinds[kind] = [n for n in self.kinds[kind] if n not in idle]

    def _listed(self, name: str) -> bool:
        hint = str(self.hints.get(name, ""))
        if hint:
            return bool(re.search(r"list|List|Sequence|Iterable|tuple|ndarray", hint))
        if self.parameters[name].default is not inspect.Parameter.empty:
            return isinstance(self.parameters[name].default, (list, tuple)) and bool(self.parameters[name].default)
        for tree in self._trees():
            if any(True for _ in self._loops(name)):
                return True
            for node in ast.walk(tree):
                if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id == name:
                    return True
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("asarray", "array", "atleast_1d", "cumsum", "asfarray") and node.args and isinstance(node.args[0], ast.Name) and node.args[0].id == name:
                    return True
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("len", "sum", "zip", "min", "max", "sorted", "enumerate") and any(isinstance(a, ast.Name) and a.id == name for a in node.args) \
                        and not (node.func.id in ("min", "max") and len(node.args) > 1):
                    return True
        return False

    def adopt(self, shape: dict, label: str | None) -> None:
        """Take one way of writing the parts."""
        self.shape, self.labels, self.label = shape, None, None
        self.kinds, self.usual, self.whole = {}, {}, set()
        if shape["shape"] == "objects":
            for c in shape["classes"]:
                own = inspect.signature(c).parameters
                kind = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", c.__name__).lower()
                self.kinds[kind] = list(own)
                hints = typing.get_type_hints(c)
                for n, p in own.items():
                    if isinstance(p.default, (int, float)) and not isinstance(p.default, bool):
                        self.usual[kind, n] = float(p.default)
                    if hints.get(n) is int:
                        self.whole.add((kind, n))
            return
        fields = [f for f in shape["fields"]]
        kind = label or self._kind(shape)
        if shape["shape"] == "lists":
            self.whole = {(kind, reader_singular(f)) for f in fields if "int" in str(self.hints.get(f, ""))}
            self.kinds = {kind: [reader_singular(f) for f in fields]}
        else:
            self.whole = {(kind, f) for f in fields if shape["shape"] == "numbers" and self.hints.get(f) is int}
            self.kinds = {kind: fields}

    def _kind(self, shape: dict) -> str:
        if shape["shape"] in ("tuples", "dictionaries"):
            word = reader_singular(shape["parameter"])
            return "part" if word in ("design", "item", "d", "x", "component", "element", "part") else word
        if shape["shape"] == "numbers":
            return "design"
        heads = [f.split("_") for f in shape["fields"]]
        return reader_singular(heads[0][0]) if len(heads[0]) > 1 and all(len(h) > 1 and h[0] == heads[0][0] for h in heads) else "part"

    def categories(self) -> list[tuple[str, list[str]]]:
        """Properties that may be a word, such as a material, with the words that the file knows."""
        if self.shape["shape"] in ("objects", "numbers"):
            return []
        (kind, names), = self.kinds.items()
        words = [[k for k in v if isinstance(k, str)] for n, v in vars(self.module).items() if isinstance(v, dict) and not n.startswith("__") and v]
        found = []
        for tree in self._trees():
            for node in ast.walk(tree):
                if isinstance(node, ast.Compare):
                    sides = [node.left, *node.comparators]
                    flat = [c for s in sides for c in (s.elts if isinstance(s, (ast.Tuple, ast.List, ast.Set)) else [s])]
                    found += [c.value for c in flat if isinstance(c, ast.Constant) and isinstance(c.value, str)]
                if isinstance(node, ast.Dict):
                    keys = [k.value for k in node.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
                    if keys:
                        words.append(keys)
        for hint in self.hints.values():
            for one in typing.get_args(hint):
                if typing.get_origin(one) is typing.Literal:
                    words.append([w for w in typing.get_args(one) if isinstance(w, str)])
        words.append(list(dict.fromkeys(found)))
        return [(n, w) for n in names for w in words if w]

    def label_by(self, name: str, words: list[str]) -> None:
        """One property names the kind of part."""
        (kind, names), = self.kinds.items()
        self.label, self.labels = names.index(name), words
        rest = [n for n in names if n != name]
        self.kinds = {w: list(rest) for w in words}
        if self.shape["shape"] == "tuples" and self.label == 0:  # the documentation may name the numbers of each kind: ("lens", P)
            for w in words:
                told = re.search(rf"\(\s*[\"'`]{re.escape(w)}[\"'`]\s*,([^()\"']+)\)", (inspect.getdoc(self.function) or "") + "\n" + (self.module.__doc__ or ""))
                own = [n.strip() for n in told[1].split(",")] if told else []
                if len(own) == len(rest) and all(re.fullmatch(r"[A-Za-z_]\w*", n) for n in own):
                    self.kinds[w] = own
        self.whole = {(w, n) for w in words for _, n in self.whole if n != name}

    def run(self, design: list, settings: dict | None = None) -> dict[str, list[float]]:
        """Every result as a list of numbers. Refused if the simulator fails or gives something that is not a number."""
        shape = self.shape["shape"]
        rows = []
        for kind, values in design:
            values = [round(v) if (kind, n) in self.whole else v for n, v in zip(self.kinds[kind], values)]
            if shape == "dictionaries":
                values = {n: v for n, v in zip(self.kinds[kind], values) if (kind, n) != self.without} | ({self.shape["fields"][self.label]: kind} if self.labels else {})
            elif self.labels:
                values.insert(self.label, kind)
            rows.append((kind, values))
        if shape == "objects":
            classes = dict(zip(self.kinds, self.shape["classes"]))
        given = dict(self.settings)
        given.update(settings or {})
        self.calls += 1
        started = time.perf_counter()
        try:
            if shape == "objects":
                given[self.shape["parameter"]] = [classes[k](*v) for k, v in rows]
            elif shape == "tuples":
                given[self.shape["parameter"]] = [tuple(v) for _, v in rows]
            elif shape == "dictionaries":
                given[self.shape["parameter"]] = [v for _, v in rows]
            elif shape == "lists":
                given.update({f: [v[i] for _, v in rows] for i, f in enumerate(self.shape["fields"])})
            else:
                if len(rows) != 1:
                    raise Refused("one design")
                given.update(zip(self.shape["fields"], rows[0][1]))
            result = self.function(**given)
            out = self.results(result)
        except (ArithmeticError, ValueError, LookupError, TypeError, AttributeError, AssertionError) as error:
            text = f"{type(error).__name__}: {error}"
            self.refusals[text] = self.refusals.get(text, 0) + 1
            raise Refused(text) from None
        finally:
            self.seconds += time.perf_counter() - started
        if not out or not all(math.isfinite(v) for row in out.values() for v in row):
            raise Refused("a result is not a finite number")
        return out

    def results(self, value: Any) -> dict[str, list[float]]:
        if dataclasses.is_dataclass(value):
            value = dataclasses.asdict(value)
        elif hasattr(value, "_asdict"):
            value = value._asdict()
        if not isinstance(value, dict):
            if isinstance(value, (tuple, list)) and not isinstance(value, str) and self.tuple_names() and len(value) == len(self.tuple_names()):
                value = dict(zip(self.tuple_names(), value))
            else:
                value = {self.single_name(): value}
        out = {}
        for name, v in value.items():
            if isinstance(v, bool) or isinstance(v, str) or v is None:
                continue
            if isinstance(v, complex):
                raise Refused("a result is a complex number")
            out[str(name)] = [float(x) for x in v] if hasattr(v, "__iter__") else [float(v)]
        return {k: v for k, v in out.items() if v}

    def tuple_names(self) -> list[str]:
        for node in reversed(list(ast.walk(self.tree))):
            if isinstance(node, ast.Return) and isinstance(node.value, ast.Tuple) and all(isinstance(e, ast.Name) for e in node.value.elts):
                return [e.id for e in node.value.elts]
        return []

    def single_name(self) -> str:
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Return) and isinstance(node.value, ast.Name) and len(node.value.id) > 3 and node.value.id not in ("result", "total", "value", "output"):
                return node.value.id
        return self.name

    # documentation ------------------------------------------------------------------

    def unit_in(self, kind: str, name: str) -> str | None:
        """The unit of a number that depends on the kind of part: a line that begins with the kind and says it."""
        for m in re.finditer(rf"^[ \t]*[-*]?[ \t]*[\"'`]{re.escape(kind)}[\"'`][ \t:-]+([^\n]*)", self.source, re.M):
            found = re.search(rf"\b{re.escape(name)}\b[^,;\n]*?(?:\bin |[\[(])({reader.UNIT})", m[1])
            if found and _shorten(found[1]):
                return _shorten(found[1])
        return None

    def about(self, name: str) -> dict[str, str | None]:
        """What the documentation says of a name: a few words and its unit. Only lines that are about that name are read."""
        docs = [ast.get_docstring(n) or "" for n in ast.walk(ast.parse(self.source)) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))]
        comments = [line for line in self.source.splitlines() if "#" in line]
        words, unit, u = None, None, reader.UNIT
        for n in {name, *(f for f in self.shape.get("fields", []) if reader_singular(f) == name)}:
            e = re.escape(n)
            tail = re.search(r"_([A-Za-z0-9]+)$", n)
            if tail and len(tail[1]) <= 3 and reader.unit(tail[1]) and reader.unit(tail[1])[1]:
                unit = unit or tail[1]
            rows = []
            for doc in docs:  # "name: words", "name   words" and "a, b: words", with the lines that follow further to the right
                for m in re.finditer(rf"^([ \t]*)(?:[-*] |:param |:return )?[\"'`]*(?:[\w\"'`]+, *)*{e}[\"'`]*(?:, *[\w\"'`]+)*(?: *\([^)\n]*\)| *\[[^\]\n]*\])?(?: *:| *--| *–|[ \t]{{2,}})(.*(?:\n\1[ \t]+\S.*)*)", doc, re.M):
                    head = m[0][:m.start(2) - m.start()]
                    rows.append((re.search(r"[\[(][^\])]*[\])]", head) or [""])[0] + " " + m[2])
            for line in comments:
                code, _, note = line.partition("#")
                if re.search(rf"[\"']{e}[\"'] *:|^\s*{e} *[:=,)]|\b{e} *=", code):
                    rows.append(note)
            for row in rows:
                row = re.sub(r"\s+", " ", row).strip()
                found = re.findall(rf"[\[(]({u})(?: of \w+)?[\])]", row) or re.findall(rf"^({u})(?=[.,;]|$)", row) or re.findall(rf"\bin ({u})", row)
                unit = unit or next((x for x in map(_shorten, found) if x), None) or _between_commas(row)
                plain = re.sub(r"[\[(].*?[\])]", "", row).strip()
                if plain and reader.unit(plain.strip(" .")) is None and not plain.startswith("in "):
                    words = words or plain
            for doc in docs:  # in the middle of the text: "thickness [m]", "focal_length in mm", {"length": m}
                for pattern in (rf"\b{e}\b[\"'`]*[ \t]*[\[(]({u})[\])]", rf"\b{e}\b[\"'`]*:?(?:(?: and |, |\.\.)\w+)?(?: is| are)?(?: given)? in ({u})", rf"[\"']{e}[\"'] *: *({u}) *[,}}]", rf"\b{e}: [^;:\n]*? in ({u})"):
                    unit = unit or next((x for x in map(_shorten, re.findall(pattern, doc)) if x), None)
            for doc in docs:  # a list of tuples: "(mass, frequency, damping): kg, Hz, ..."
                for m in re.finditer(r"\(([\w, ]+)\) *: *([^\n]*(?:\n[ \t]{8,}\S[^\n]*)*)", doc):
                    told, units = [w.strip() for w in m[1].split(",")], re.split(r"[,;] ", re.sub(r"\s+", " ", m[2]))
                    if n in told and told.index(n) < len(units) and unit is None:
                        unit = _between_commas(units[told.index(n)]) or _shorten((re.match(reader.UNIT, units[told.index(n)]) or [""])[0])
        return {"words": words, "unit": unit}


def _between_commas(row: str) -> str | None:
    """A unit that stands alone between commas: "length of each step, m" or "Hz, from the pole of each node"."""
    for piece in re.split(r"[,;:(] *", row.strip().rstrip(".")):
        piece = re.sub(r" (?:absolute|gauge|each|per part)$", "", piece.strip().rstrip(")."))
        if piece and len(piece) <= 14 and re.fullmatch(reader.UNIT.replace("|[A-Za-z", "|[A-Za-z", 1) + r"(?: [A-Za-z]{1,3}/[A-Za-z]+\d?)?", piece) and piece not in ("a", "in", "at", "min", "max") and piece.lower() not in ("day", "second", "minute", "degree", "ton"):
            if reader.unit(piece):
                return piece
            if len(piece.split()) == 2 and reader.unit(piece.replace(" ", "*")):  # Pa s/m2
                return piece.replace(" ", "*")
    return None


def _shorten(text: str) -> str | None:
    while text and reader.unit(text) is None:
        shorter = re.sub(r"(?:\s?[/·*]\s?|\sper\s|\s)?[^\s/·*]+$", "", text)
        text = shorter if shorter != text else ""
    return text if text and text not in ("a", "A", "at", "in") else None


def reader_singular(name: str) -> str:
    """lengths -> length, layer_thicknesses -> layer_thickness."""
    head, _, last = name.rpartition("_")
    if reader.unit(last) and head and len(last) <= 3:
        return name
    word = {"radii": "radius", "indices": "index", "masses": "mass"}.get(last) or (last[:-3] + "y" if last.endswith("ies") and len(last) > 4 else last[:-2] if last.endswith(("sses", "ches", "shes", "xes")) else
                                                                                  last[:-1] if last.endswith("s") and not last.endswith(("ss", "us", "is")) and len(last) > 1 else last)
    return f"{head}_{word}" if head else word


# ---------------------------------------------------------------- the plan

class Plan:
    """What is known, with its label, and what is not."""

    def __init__(self):
        self.facts: list[dict] = []
        self.missing: list[dict] = []
        self.data: dict[str, Any] = {}

    def add(self, topic: str, text: str, label: str, quote: str | None = None, **more) -> None:
        row = {"topic": topic, "text": text, "label": label} | ({"quote": quote} if quote else {}) | more
        if row not in self.facts:
            self.facts.append(row)

    def lack(self, topic: str, text: str, add: str | None = None, names: list[str] | None = None) -> None:
        if not any(m["text"] == text for m in self.missing):
            self.missing.append({"topic": topic, "text": text, "add": add, "names": names or []})


# ---------------------------------------------------------------- measuring the simulator

class Probe:
    """Runs of the simulator that show what it accepts and what matters."""

    def __init__(self, sim: Simulator, seed: int):
        self.sim, self.rng = sim, random.Random(seed)
        self.ranges: dict[tuple[str, str], tuple[float, float]] = {}
        self.centre: dict[tuple[str, str], float] = {}
        self.sign: set[tuple[str, str]] = set()
        self.counts = [1, 2, 3]

    def value(self, key, width=1.0):
        if key in self.ranges:
            low, high = self.ranges[key]
            return self.rng.uniform(low, high)
        value = self.centre.get(key, 1.0) * 10 ** self.rng.uniform(-width, width)
        return value

    def design(self, count=None, width=1.0, kinds=None):
        count = self.rng.choice(self.counts) if count is None else count
        shift = {n: 10 ** self.rng.uniform(-width, width) for names in self.sim.kinds.values() for n in names}
        out = []
        for _ in range(count):
            kind = self.rng.choice(kinds or list(self.sim.kinds))
            out.append((kind, [self.value((kind, n), 0.4) * (shift[n] if (kind, n) not in self.ranges else 1) for n in self.sim.kinds[kind]]))
        return out

    def works(self, design, settings=None):
        try:
            return self.sim.run(design, settings)
        except Refused:
            return None

    def some(self, wanted: int, count=None, tries: int = 400, kinds=None) -> list[tuple[list, dict]]:
        """Designs that run, looking further away if none does."""
        out = []
        for width in (0.5, 1.5, 3, 6, 9):
            for _ in range(tries):
                d = self.design(count, width, kinds)
                r = self.works(d)
                if r:
                    out.append((d, r))
                    if len(out) == wanted:
                        return out
            if out:
                return out
        return out


def close(a: dict, b: dict, names=None, tolerance: float = 1e-9) -> bool:
    for n in names or a:
        if len(a[n]) != len(b.get(n, [])):
            return False
        for x, y in zip(a[n], b[n]):
            if abs(x - y) > tolerance * max(abs(x), abs(y), 1e-300) and abs(x - y) > 1e-13 * max(map(abs, a[n])):
                return False
    return True


def adopt_shape(sim: Simulator, probe: Probe, fixed: dict[str, float]) -> bool:
    """Find a way to call the simulator. `fixed` are the settings whose value is known."""
    for shape in sim.shapes():
        if any(f in fixed for f in shape.get("fields", [])) and shape["shape"] != "numbers":
            continue
        if shape["shape"] == "numbers":
            shape = {**shape, "fields": [f for f in shape["fields"] if f not in fixed]}
            if not shape["fields"]:
                continue
        sim.adopt(shape, None)
        used = set(shape.get("fields", [])) if shape["shape"] in ("lists", "numbers") else {shape["parameter"]}
        loose = [n for n, p in sim.parameters.items() if p.default is p.empty and n not in used and n not in fixed]
        for word, trial in ([(None, None)] + [c for c in sim.categories()]):
            sim.adopt(shape, None)
            if word:
                sim.label_by(word, trial)
            for scale in (1.0, 100.0, 0.01, 10):
                sim.settings = {**fixed, **{n: scale if sim.hints.get(n) is not int else max(1, int(scale)) for n in loose}}
                probe.counts = [1] if shape["shape"] == "numbers" else [1, 2, 3, 4, 5, 6]
                if probe.some(1, tries=60):
                    if word:  # keep the words that it accepts
                        good = [w for w in trial if _accepts(sim, probe, w)]
                        good = [w for w in trial if w in good or good and _accepts(sim, probe, w, good)]  # a steel plate may need a rubber one beside it
                        sim.adopt(shape, None)
                        sim.label_by(word, good)
                        sim.needed(probe)
                    sim.placeholders = {n: sim.settings[n] for n in loose}
                    return True
                if not loose:
                    break
    return False


def _accepts(sim, probe, word, others=()) -> bool:
    for width in (0.5, 2, 5):
        for _ in range(120):
            design = probe.design(None, width, [word, *others])
            if any(k == word for k, _ in design) and probe.works(design):
                return True
    return False


def edges(sim: Simulator, probe: Probe, key: tuple[str, str], base: list) -> tuple[tuple[float, float], bool, bool]:
    """The interval of one number that the simulator accepts, whether zero is accepted, and whether the ends depend on the rest of the design."""
    index, lows, highs, zero = sim.kinds[key[0]].index(key[1]), [], [], True
    for design, _ in base:
        places = [i for i, (k, _) in enumerate(design) if k == key[0]]
        if not places:
            continue
        at = probe.rng.choice(places)

        def runs(v):
            trial = [(k, list(x)) for k, x in design]
            trial[at][1][index] = v
            return probe.works(trial) is not None
        here = design[at][1][index]

        def limit(sign):
            step, good = abs(here) or 1.0, here
            for _ in range(30):
                far = here + sign * step
                if not runs(far):
                    bad = far
                    if sign < 0 and not runs(0.0) and here > 0 and runs(here * 1e-9):
                        return 0.0
                    for _ in range(60):
                        middle = (good + bad) / 2
                        good, bad = (middle, bad) if runs(middle) else (good, middle)
                    return good
                good, step = far, step * 4
            return sign * math.inf
        lows.append(limit(-1))
        highs.append(limit(1))
        zero = zero and runs(0.0)
        if len(lows) == 8:
            break

    def agree(rows):
        if not rows:
            return None, True
        if any(math.isinf(r) for r in rows):
            return (rows[0], True) if all(math.isinf(r) for r in rows) else (rows[0] if math.isinf(rows[0]) else math.copysign(math.inf, 1), False)
        middle = sorted(rows)[len(rows) // 2]
        same = all(abs(r - middle) <= 1e-6 * max(1e-9, abs(middle)) for r in rows)
        return middle, same
    (low, a), (high, b) = agree(lows), agree(highs)
    if not a and lows and min(lows) >= 0:  # the rest of the design moves the lower end, but no negative value was ever accepted
        return (0.0, high if b and high is not None else math.inf), zero, True
    return (low if a and low is not None else -math.inf, high if b and high is not None else math.inf), zero, not (a and b)


def period(sim, probe, key, base) -> float | None:
    """A shift that changes nothing, such as a whole turn."""
    index = sim.kinds[key[0]].index(key[1])
    for shift in (1.0, math.pi, 2 * math.pi, 180.0, 360.0):
        seen = moved = 0
        for design, result in base[:8]:
            at = next((i for i, (k, _) in enumerate(design) if k == key[0]), None)
            if at is None:
                continue
            trial, other = [(k, list(v)) for k, v in design], [(k, list(v)) for k, v in design]
            trial[at][1][index] += shift
            other[at][1][index] += shift * 0.37
            a, b = probe.works(trial), probe.works(other)
            if a is None or not close(result, a, tolerance=1e-7):
                break
            seen, moved = seen + 1, moved + (b is None or not close(result, b, tolerance=1e-5))
        else:
            if seen >= 4 and moved >= 3:
                return shift
    return None


# ---------------------------------------------------------------- the score

def placed(sim: Simulator, plan: dict, design: list) -> list:
    """The design that the numbers of a search stand for. An exact result and an exact total are reached by scaling one number of every part, which is easier to search than a penalty."""
    way = plan.get("reach")
    if not plan.get("shares") and not way:
        return design
    out = [(k, list(v)) for k, v in design]
    if way and str(len(out)) in way["power"]:
        now = sim.run(out)[way["result"]][0]
        if not now / way["value"] > 0:
            raise ValueError("the exact result cannot be reached by scaling")
        by = (way["value"] / now) ** (1 / way["power"][str(len(out))])
        out = [(k, [v * by if n == way["number"] else v for n, v in zip(sim.kinds[k], values)]) for k, values in out]
    for name, total in plan["shares"].items():
        rows = [(v, sim.kinds[k].index(name)) for k, v in out if name in sim.kinds[k]]
        whole = sum(v[i] for v, i in rows)
        for v, i in rows:
            v[i] *= total / whole
    return out


def _excess(margin: float, sign: int) -> float:
    """How far a rule is broken, relative to its limit. A result that falls to nothing counts ever more, so breaking a rule cannot pay."""
    if sign > 0 and margin < -0.9:
        return 0.9 + math.log(0.1 / (1 + margin)) if margin > -0.999 else 6 - margin
    return -margin


def scorer(sim: Simulator, plan: dict) -> tuple[Callable, Callable]:
    """The score and the terms of a plan, in the form that ufd_rivals needs."""
    goal, mesh_name = plan["goal"], (plan.get("mesh") or {}).get("name")
    steep, unit = plan.get("steep", STEEP), plan.get("unit", 1.0)

    def parts(d, mesh=None):
        return measure(d, mesh)[:2]

    def measure(d, mesh=None):
        if not plan["count"][0] <= len(d) <= plan["count"][1]:
            raise ValueError("the count of parts is not allowed")
        d = placed(sim, plan, d)
        found = sim.run(d, {mesh_name: mesh} if mesh_name and mesh else None)
        rows = found[goal["name"]]
        if goal["way"] == "min":
            if goal["inverse"]:
                if min(rows) <= 0:
                    raise ValueError("the goal was positive everywhere until now")
                rows = [1 / v for v in rows]
            else:
                rows = [-v for v in rows]
        for same in plan["same"]:
            size = found[same["name"]][0]
            if size <= 0:
                raise ValueError("nothing to compare with")
            rows = [v * size ** -same["power"] for v in rows]
        rules, signs = [], []
        for rule in plan["rules"]:
            if rule["of"] == "count":  # of one kind
                here = sum(k == rule["name"] for k, _ in d)
                if not (rule["low"] or 0) <= here <= (math.inf if rule["high"] is None else rule["high"]):
                    raise ValueError("the count of parts of a kind is not allowed")
                continue
            if rule["of"] == "sum":
                values = [sum(v[sim.kinds[k].index(rule["name"])] for k, v in d if rule["name"] in sim.kinds[k] and k in rule.get("kinds", [k]))]
            else:
                values = found[rule["name"]]
            for limit, sign in ((rule["low"], 1), (rule["high"], -1)):
                if limit is not None:
                    rules += [sign * (v - limit) / (abs(limit) or rule.get("scale") or 1.0) for v in values]
                    signs += [sign * (1 if limit > 0 else -1 if limit < 0 else 0)] * len(values)
        for kind, name, low, high in plan.get("inside", []):  # a part keeps its own limits after it receives its share of a total
            for k, v in d:
                if k == kind:
                    x = v[sim.kinds[k].index(name)]
                    for limit, sign in ((low, 1), (high, -1)):
                        if limit is not None:
                            rules.append(sign * (x - limit) / (abs(limit) or 1.0))
                            signs.append(sign * (1 if limit > 0 else -1 if limit < 0 else 0))
        return rows, rules, signs

    def score(d, mesh=None):
        rows, rules, signs = measure(d, mesh)
        value, broken = min(rows), sum(_excess(r, sign) for r, sign in zip(rules, signs) if r < 0)
        if not broken:
            return value
        if value > 0:
            return value * math.exp(-steep * broken) if broken < 2 else -broken
        return value - steep * broken * (abs(value) + unit)
    return score, parts


def problem(sim: Simulator, plan: dict, terms: bool = False) -> dict[str, Any]:
    score, parts = scorer(sim, plan)
    out = {"name": plan["name"], "parts": plan["parts"], "score": score, "rivals": plan["rivals"], "most": plan["count"][1], "numbers": plan.get("numbers"), "ordered": plan["ordered"],
           "meshes": plan["mesh"]["levels"] if plan.get("mesh") else [1]}
    if terms and (plan["rules"] or plan.get("inside")):
        out["terms"] = parts
    return out


def reopen(path: str | Path) -> tuple[Simulator, dict]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not raw["ready"]:
        raise ValueError("the plan is not ready: " + "; ".join(m["text"] for m in raw["missing"]))
    sim, call = Simulator(Path(path).parent / raw["simulator"]["file"] if not Path(raw["simulator"]["file"]).is_absolute() else raw["simulator"]["file"], raw["simulator"]["function"]), raw["simulator"]["call"]
    if hashlib.sha256(sim.path.read_bytes()).hexdigest() != raw["simulator"]["sha256"]:
        raise ValueError("the simulator changed after the plan was written. Run ufd_begin again")
    shape = dict(call["shape"])
    if shape["shape"] == "objects":
        shape["classes"] = [getattr(sim.module, c) for c in shape["classes"]]
    sim.adopt(shape, call["kind"])
    if call["label"]:
        sim.label_by(call["label"], call["labels"])
    sim.kinds, sim.settings = call["kinds"], call["settings"]
    return sim, raw["plan"]


def real_design(path: str | Path, design: list) -> list:
    """What to build: a design of a search on the plan, with the parts scaled to give the exact totals and results that the text fixes."""
    return placed(*reopen(path), [(k, list(v)) for k, v in design])


def load(path: str | Path) -> dict[str, Any]:
    """The field for ufd_investigate, from a plan that is ready."""
    sim, plan = reopen(path)
    try:
        import scipy  # noqa: F401
        terms = True
    except ImportError:
        terms = False
    return {"name": plan["name"], "questions": [{"name": plan["question"], "problem": problem(sim, plan, terms)}]}


# ---------------------------------------------------------------- from the text to facts

COSTS = {"mass", "weight", "cost", "price", "loss", "stress", "temperature", "drop", "deflection", "error", "noise", "time", "drag", "ripple", "leakage", "reflection", "risk", "waste"}
GOODS = {"stiffness", "efficiency", "power", "profit", "strength", "gain", "lift", "capacity", "field", "yield", "payload", "range", "uniformity", "transmission", "life", "revenue"}


def noun_of_parts(text: str, taken: set[str]) -> str | None:
    """How the text calls the parts: "at most six layers", "each layer", "made of layers"."""
    seen: dict[str, int] = {}
    count = "|".join(reader.COUNTS)
    for pattern in (r"\b(?:each|every) (?:of the )?([a-z]+)", rf"\b(?:\d+|{count})(?: or (?:more|fewer))? (?:[a-z]+ )?([a-z]+s)\b", r"\b(?:made (?:up )?of|built from|consists? of|composed of|stack of|series of|chain of|set of|row of|number of|sequence of|train of)(?: the)?(?: [a-z]+)? ([a-z]+s)\b"):
        for m in re.finditer(pattern, text, re.I):
            word = reader.stem(m[1])
            if word not in taken and reader.unit(m[1]) is None and word not in reader.DULL and re.search(rf"\b{re.escape(word)}\w{{0,3}}\b", text, re.I) and word not in ("time", "case", "way", "one", "result", "position", "end", "side", "list"):
                seen[word] = seen.get(word, 0) + 1
    return max(seen, key=seen.get) if seen else None


def vocabulary(sim: Simulator, outputs: list[str], noun: str | None) -> dict[str, dict]:
    """Every name with its role, its words in the documentation and its unit."""
    names: dict[str, dict] = {}

    def add(name, role):
        key = name if name not in names else f"{name} ({role})"
        names[key] = {"role": role, "name": name} | sim.about(name)
    for n in outputs:
        add(n, "output")
    for n in dict.fromkeys(n for row in sim.kinds.values() for n in row):
        add(n, "number")
    for n in sim.settings:
        add(n, "setting")
    for n in sim.kinds:
        add(n, "kind")
    for word in {noun, reader_singular(sim.shape["parameter"]) if "parameter" in sim.shape else None} - {None, *(reader.stem(k) for k in sim.kinds)}:  # any part, of whatever kind
        names[f"{word} (kind)"] = {"role": "kind", "name": word, "words": None, "unit": None, "any": True}
    return names


def clean(text: str) -> str:
    """Without the sentences that begin with Note:."""
    return "\n".join(line for line in text.splitlines() if not re.match(r"\s*note\s*:", line, re.I))


def tell(value: float) -> str:
    return f"{value:.6g}"


class Beginning:
    """All the steps, from the files to a plan."""

    def __init__(self, sim: Simulator, text: str, budget: int, seed: int, claims: list | dict | None = None):
        self.sim, self.text, self.budget, self.seed = sim, clean(text), budget, seed
        self.plan, self.probe = Plan(), Probe(sim, seed)
        self.data: dict[str, Any] = {"rules": [], "same": [], "shares": {}, "mesh": None}
        self.noted: list[dict] = []
        self.stated, self.untaken = [], []
        self.told: set[str] = set()  # names whose unit the agent gave
        if isinstance(claims, dict):
            if set(claims) - {"claims", "units"} or not isinstance(claims.get("units", []), list) or not all(isinstance(u, dict) for u in claims.get("units", [])):
                raise ValueError("the file of claims has claims and, if needed, units")
            claims, self.stated = claims.get("claims"), claims.get("units", [])
        self.claims, self.refused = reader.verify(claims, self.text) if claims is not None else (None, [])

    # 1 ------------------------------------------------------------------ how to call it
    def call(self) -> bool:
        sim, plan = self.sim, self.plan
        scalars = {n: {"role": "setting", "name": n, "words": None, "unit": None} for n in sim.parameters if not sim._listed(n)}
        sim.shape = {"shape": "none"}
        for n in scalars:
            scalars[n] |= sim.about(n)
        fixed, ranged = {}, set()
        if self.claims is not None:
            for c in self.claims:
                if c["of"] == "condition" and c["low"] == c["high"] and c["name"] in scalars:
                    changed = reader.convert(c["low"], c.get("unit"), scalars[c["name"]]["unit"])[0]
                    size = reader.unit(c.get("unit"))
                    fixed[c["name"]] = changed if changed is not None else c["low"] * size[0] if size else c["low"]  # only to find a call that works
            ranged = {c["name"] for c in self.claims if c["of"] == "property" and c["name"] in scalars}
        else:
            for f in reader.plain(self.text, reader.Names(scalars), goals=False)["limits"]:
                if f["kind"] in ("exact", "plain"):
                    fixed.setdefault(f["name"], f["low"])
                else:
                    ranged.add(f["name"])
        for n, v in list(fixed.items()):
            fixed[n] = float(v) or 1.0
            if n in ranged:
                del fixed[n]
        if not adopt_shape(sim, self.probe, fixed):
            why = max(sim.refusals, key=sim.refusals.get, default="no answer")
            plan.lack("simulator", f"No call of {sim.name} was found that works. The most frequent answer is: {why}", None)
            return False
        if sim.shape["shape"] == "numbers":  # a number with a usual value is also part of the design if the text gives it a range
            more = [n for n in ranged if n not in sim.shape["fields"] and sim.parameters[n].default is not inspect.Parameter.empty]
            if more:
                keep = sim.settings
                sim.adopt({**sim.shape, "fields": sim.shape["fields"] + more}, None)
                sim.settings = {k: v for k, v in keep.items() if k not in more}
                for n in more:
                    if isinstance(sim.parameters[n].default, (int, float)):
                        sim.usual["design", n] = float(sim.parameters[n].default)
        used = set(sim.shape.get("fields", [])) if sim.shape["shape"] in ("lists", "numbers") else {sim.shape["parameter"]}
        self.defaults = {n: p.default for n, p in sim.parameters.items() if n not in used and isinstance(p.default, (int, float)) and not isinstance(p.default, bool)}
        for n, v in self.defaults.items():
            sim.settings.setdefault(n, v)
        self.base = base = self.probe.some(6)
        self.outputs = list(base[0][1])
        taken = {w for n in [*self.outputs, *(n for row in sim.kinds.values() for n in row), *sim.settings] for w in reader.pieces(n)}
        doc = inspect.getdoc(sim.function) or ""
        self.noun = noun_of_parts(self.text, taken) or noun_of_parts(doc, taken) if sim.shape["shape"] != "numbers" and self.claims is None else None
        if self.noun and list(sim.kinds) == ["part"]:
            sim.adopt(sim.shape, self.noun)
        self.names = vocabulary(sim, self.outputs, self.noun)
        self.units()
        shape = {"lists": "one list for each property", "tuples": f"a list of tuples in `{sim.shape.get('parameter')}`", "dictionaries": f"a list of dictionaries in `{sim.shape.get('parameter')}`",
                 "objects": f"a list of objects in `{sim.shape.get('parameter')}`", "numbers": "plain numbers, one whole design"}[sim.shape["shape"]]
        plan.add("parts", f"{sim.name} receives {shape}: " + "; ".join(f"{k} ({', '.join(v)})" for k, v in sim.kinds.items()), "measured")
        plan.add("results", "It returns " + ", ".join(n + (f" ({self.names[n]['unit']})" if self.names[n]["unit"] else "") + (f", {len(base[0][1][n])} values" if len(base[0][1][n]) > 1 else "") for n in self.outputs), "measured")
        if sim.shape["shape"] == "numbers":
            plan.add("parts", "The simulator takes one whole design, so Arje can tune it but not add or remove parts", "measured")
        return True

    def units(self) -> None:
        """Units that an agent found in the simulator. The words must be there, and they do not replace a unit that this tool read."""
        for row in self.stated:
            name, unit, where = str(row.get("name")), str(row.get("unit")), reader.squeeze(str(row.get("quote") or ""))
            mine = [k for k, a in self.names.items() if a["name"] in (name, reader_singular(name))]
            if not where or where not in reader.squeeze(self.sim.source) or reader.unit(unit) is None or not mine or not (unit in where or row.get("why")):
                self.untaken.append({"quote": where or name, "why": f"the unit of {name} was not taken: the quote must be in the simulator, word for word, and contain the unit, or say in why how it follows"})
                continue
            for k in mine:
                if self.names[k]["unit"] is None or reader.unit(self.names[k]["unit"]) != reader.unit(unit):  # the agent quotes the simulator, which is safer than reading its documentation by rules
                    self.names[k]["unit"] = unit
                    self.told.add(self.names[k]["name"])
                    self.plan.add("units", f"{name} is in {unit}" + (f" ({row['why']})" if row.get("why") else ""), "proposed" if row.get("why") else "measured", where, name=name)

    # 2 ------------------------------------------------------------------ what the text says
    def statements(self) -> list[dict]:
        """Every fact of the text in one form, from the claims of an agent or from sentences in the plain form."""
        sim, plan, out = self.sim, self.plan, []
        lexicon = reader.Names(self.names)
        self.goals, self.equal = [], []
        numbers = {n for row in sim.kinds.values() for n in row}
        if self.claims is not None:
            for r in self.refused:
                plan.lack("claims", f"A claim was refused: {r['why']}. Claim: {json.dumps(r['claim'])[:300]}", "Correct the claim, or leave it out if the text does not say it", [str(r["claim"].get("name") or "")])
            for f in reader.forgotten(self.claims, self.text):
                plan.lack("claims", f"No claim explains {tell(f['value'])}{' ' + f['unit'] if f['unit'] else ''} in \"{f['quote']}\"", "Add a claim for it, with of: none if it is not a rule")
            for c in self.claims:
                of, name, quote = c["of"], c.get("name"), c["quote"]
                if of == "none":
                    self.noted.append({"quote": quote, "why": "the agent says that it is not a rule"})
                    continue
                if of == "unclear":
                    plan.lack("rules", f"A rule could not be expressed with the numbers of the simulator: \"{quote}\"", None, [name] if name else [])
                    continue
                if name and of in ("property", "total"):
                    name = next((n for n in (name, reader_singular(name)) if n in numbers), name)
                kind = next((k for k in sim.kinds if c.get("kind") and _same(k, c["kind"])), None)
                known = {"goal": self.outputs, "result": self.outputs, "same": self.outputs, "property": numbers, "total": numbers, "condition": sim.settings, "count": [name]}[of]
                if name not in known or c.get("kind") and kind is None and len(sim.kinds) > 1:
                    plan.lack("claims", f"The simulator has no {of} called {name if name not in known else c['kind']}. Claim: {json.dumps(c)[:300]}", "Use one of: " + ", ".join(sorted(map(str, known))) + ("" if len(sim.kinds) < 2 else ". Kinds: " + ", ".join(sim.kinds)), [str(name)])
                elif of == "goal":
                    self.goals.append({"names": [name], "way": c["way"], "strong": True, "quote": quote})
                elif of == "same":
                    self.equal.append({"names": [name], "quote": quote})
                else:
                    out.append({"of": of, "name": name, "kinds": [kind] if kind else [k for k in sim.kinds if of not in ("property", "total") or name in sim.kinds[k]], "one": kind if len(sim.kinds) > 1 else None,
                                "low": c["low"], "high": c["high"], "unit": c.get("unit"), "quote": quote, "source": "text", "by": f" ({c['why']})" if c.get("why") else "", "label": "proposed" if c.get("why") else "said"})
        else:
            read = reader.plain(self.text, lexicon)
            self.goals, self.equal = read["goals"], read["same"]
            for f in read["prose"]:
                if reader.numbers(f["quote"]) or reader.MUST.search(f["quote"]) or reader.VERBS.search(f["quote"]) or reader.SUPER.search(f["quote"]):
                    plan.lack("text", f"This was not understood, {f['why']}: \"{f['quote']}\"", "Write it in the plain form, such as \"The mass is at most 3 kg\", begin it with \"Note:\" if it is not a rule, or give the claims of an agent (--claims)")
                else:
                    self.noted.append(f)
            out += [self._plain(f, "text") for f in read["limits"]]
        doc = reader.plain(_doc_sentences(inspect.getdoc(sim.function) or ""), lexicon, goals=False)["limits"]
        return out + [self._plain(f, "documentation") for f in doc if f["role"] in ("number", "kind") and f["kind"] not in ("exact", "plain")]

    def _plain(self, f: dict, source: str) -> dict:
        about, sim = self.names[f["name"]], self.sim
        name, of = about["name"], {"output": "result", "setting": "condition", "kind": "count", "number": "total" if f["total"] and sim.shape["shape"] != "numbers" else "property"}[f["role"]]
        named = [k for k in sim.kinds if len(sim.kinds) > 1 and re.search(rf"\b{re.escape(k.replace('_', ' '))}\w{{0,3}}\b", f["quote"], re.I)]
        one = name if of == "count" and not about.get("any") and len(sim.kinds) > 1 else named[0] if len(named) == 1 else None
        if of == "property" and f["kind"] in ("exact", "plain") and not f["each"] and sim.shape["shape"] != "numbers":
            of = "unclear"
        return {"of": of, "name": "count" if of == "count" else name, "kinds": [one] if one else [k for k in sim.kinds if f["role"] != "number" or name in sim.kinds[k]], "one": one, "low": f["low"], "high": f["high"], "unit": f["unit"],
                "quote": f["quote"], "source": source, "by": f" (recognized by {f['by']})" if f.get("by") else ""}

    def facts(self) -> None:
        sim, plan, data = self.sim, self.plan, self.data
        self.said: dict[tuple[str, str], dict] = {}
        count: list = [None, None]
        for f in self.statements():
            of, name, quote, exact = f["of"], f["name"], f["quote"], f["low"] == f["high"]
            unit = None if of == "count" else (sim.unit_in(f["kinds"][0], name) if f["one"] and name not in self.told else None) or self.names.get(name if of not in ("condition",) or f"{name} (setting)" not in self.names else f"{name} (setting)", {}).get("unit")
            if of in ("property", "total") and f"{name} (number)" in self.names:
                unit = self.names[f"{name} (number)"]["unit"] or unit
            values, failed = [], False
            for v in (f["low"], f["high"]):
                if v is not None and f["unit"] in ("%", "percent") and unit is None and of == "result":  # its size shows how it is written
                    small = max(abs(x) for _, r in self.base for x in r[name]) <= 1.0 + 1e-9
                    changed, why = (v / 100, "") if small else (None, "the text gives it in % and the simulator does not say whether it returns 40 or 0.4. Give the number as the simulator uses it, with why")
                else:
                    changed, why = (None, "") if v is None else reader.convert(v, f["unit"], unit) if of != "count" else (v, "")
                if v is not None and changed is None and of == "condition" and unit is None and self.defaults.get(name):  # the usual value shows in which unit it is
                    usual, size = self.defaults[name], reader.unit(f["unit"])
                    changed = next((x for x in (v, v * size[0]) if abs(x - usual) <= 1e-9 * abs(usual)), None)
                if v is not None and changed is None:
                    plan.lack("units", f"{name}: {why}", f"State the unit of {name} in the documentation of the simulator, for example \"{name}: in {f['unit']}\"" + ("" if self.claims is None else ", or give it in units with the words of the simulator that say it"), [name])
                    failed = True
                values.append(changed)
            if failed:
                continue
            low, high = values
            only = f" of {f['one']}" if f["one"] else ""
            same = {"name": name, "low": low, "high": high} | ({"kind": f["one"]} if f["one"] else {})
            if of == "unclear":
                plan.lack("rules", f"{name} is {tell(low)}: it is not clear whether this is each part or the total", f"The total {_words(name)} is {tell(low)}.  or  Each {self.noun or 'part'} has a {_words(name)} of {tell(low)}.", [name])
            elif of == "count":
                if f["one"]:
                    data["rules"].append({"of": "count", "name": f["one"], "low": low, "high": high})
                else:
                    count = [low if low is not None else count[0], high if high is not None else count[1]]
                plan.add("parts", f"Count of parts{only}: {_range(low, high)}" + f["by"], f.get("label", "said"), quote, **(same | {"name": "count"}))
            elif of == "condition":
                if not exact:
                    plan.lack("settings", f"{name} is one value for the whole design, and the text gives {_range(low, high)}", f"The {_words(name)} is ....", [name])
                    continue
                sim.settings[name] = int(low) if sim.hints.get(name) is int else low
                sim.placeholders.pop(name, None)
                plan.add("settings", f"{name} = {tell(low)}" + f["by"], f.get("label", "said"), quote, name=name, value=low)
            elif of == "result":
                rule = {"of": "output", "name": name, "low": low * (1 - 5e-3 * math.copysign(1, low)) if exact else low, "high": high * (1 + 5e-3 * math.copysign(1, high)) if exact else high}
                if rule not in data["rules"]:
                    data["rules"].append(rule)
                    plan.add("rules", f"{name} {_range(low, high)}" + (", within 0.5%" if exact else "") + f["by"], f.get("label", "said"), quote, **same)
            elif of == "total":
                if exact:
                    data["shares"][name] = low
                    self.share_kinds = f["kinds"]
                    plan.add("rules", f"The {name}{only} of all parts adds up to {tell(low)}. Each part receives its share" + f["by"], f.get("label", "said"), quote, total=low, **{k: v for k, v in same.items() if k not in ("low", "high")})
                    if any(name in row for k, row in sim.kinds.items() if k not in f["kinds"]):
                        plan.lack("rules", f"The total {name} of one kind of part only cannot be fixed when others have a {name} too", None, [name])
                else:
                    data["rules"].append({"of": "sum", "name": name, "low": low, "high": high, "kinds": f["kinds"]})
                    plan.add("rules", f"Sum of {name}{only} {_range(low, high)}" + f["by"], f.get("label", "said"), quote, sum=True, **same)
            else:
                for kind in f["kinds"]:
                    key, new = (kind, name), {"low": low, "high": high}
                    old = self.said.get(key)
                    if old:
                        first, second = (old, new) if f["source"] == "documentation" else (new, old)
                        new = {e: first[e] if first[e] is not None else second[e] for e in ("low", "high")}
                    self.said[key] = new | {"source": f["source"], "exact": exact}
                plan.add("ranges", f"{name}{only} {_range(low, high)}" + f["by"], f.get("label", "said"), quote, **same)
        for r in data["rules"]:
            if r["low"] is not None and r["high"] is not None and r["low"] > r["high"]:
                plan.lack("rules", f"The limits of {r['name']} contradict each other", None, [r["name"]])
        # settings that nobody gave
        self.count = count
        for n in list(sim.placeholders):
            if self.matters(n):
                unit = self.names.get(n, {}).get("unit") or ""
                plan.lack("settings", f"The value of {n} is not given and it changes which design is best", f"The {_words(n)} is ... {unit}".rstrip() + ".", [n])
            else:
                plan.add("settings", f"The value of {n} is not given. It multiplies the results equally for every design, or does nothing, so {tell(sim.settings[n])} is used", "measured", name=n)
        for n, v in self.defaults.items():
            if not any(f["topic"] == "settings" and f.get("name") == n for f in plan.facts) and sim.settings.get(n) == v:
                plan.add("settings", f"{n} = {tell(v)}, the usual value in the simulator", "said", f"{n}={v}", name=n, value=v)

    def matters(self, name: str) -> bool:
        """Whether a setting changes the comparison between designs, and not only the scale of a result."""
        ratios: dict[str, list[float]] = {}
        here, asked = self.sim.settings[name], {r["name"] for r in self.data["rules"]}
        for d, r in self.probe.some(8):
            other = self.probe.works(d, {name: here * 2 if self.sim.hints.get(name) is int else here * 1.7})
            if other is None or any(len(other[n]) != len(r[n]) for n in r):
                return True
            for n in r:
                for a, b in zip(r[n], other[n]):
                    if a == b == 0:
                        continue
                    if a == 0:
                        return True
                    ratios.setdefault(n, []).append(b / a)
        return any(max(v) - min(v) > 1e-7 * abs(max(v)) or v[0] <= 0 or (n in asked and abs(v[0] - 1) > 1e-9) for n, v in ratios.items())

    # 3 ------------------------------------------------------------------ what the simulator shows
    def measure(self) -> None:
        sim, plan, probe, data = self.sim, self.plan, self.probe, self.data
        for (kind, n), v in sim.usual.items():
            probe.centre[kind, n] = v or 1.0
        for key, r in self.said.items():
            if r["low"] is not None and r["high"] is not None and r["low"] < r["high"]:
                probe.ranges[key] = (r["low"], r["high"])
            elif r["high"] or r["low"]:
                probe.centre[key] = (r["high"] or r["low"]) / (3 if r["high"] else 1 / 3)
        # how many parts
        if sim.shape["shape"] == "numbers":
            probe.counts, data["count"] = [1], [1, 1]
        else:
            allowed = []
            probe.counts = list(range(1, 13))
            for n in range(1, 13):
                if probe.some(1, n, 40):
                    allowed.append(n)
            low, high = self.count
            if not allowed:
                allowed = [1]
            if allowed != list(range(1, 13)):
                plan.add("parts", f"The simulator accepts {', '.join(map(str, allowed))} parts, out of 1 to 12 tried", "measured")
            rows = [n for n in allowed if (low is None or n >= low) and (high is None or n <= high)]
            if not rows and high and high > 12:
                rows = [int(high)]
            if not rows:
                plan.lack("parts", f"The text asks for {_range(low, high)} parts and the simulator accepts {allowed}", None)
                rows = allowed
            top = int(high) if high is not None and (max(allowed) == 12 or max(rows) == high) else min(max(rows), MOST if max(allowed) == 12 else max(rows))
            data["count"] = [min(rows), max(top, min(rows))]
            if high is None and max(allowed) == 12:
                plan.add("parts", f"A design may have up to {data['count'][1]} parts. Nobody gave a limit", "proposed")
            probe.counts = [n for n in rows if n <= max(3, min(rows))] or rows[:1]
        self.base = base = probe.some(16)
        # accepted values
        self.domain = {}
        for kind, names in sim.kinds.items():
            for n in names:
                key = (kind, n)
                (low, high), zero, joint = edges(sim, probe, key, base)
                found = period(sim, probe, key, base) if low == -math.inf and high == math.inf else None
                self.domain[key] = {"low": low, "high": high, "zero": zero, "period": found}
                if found:
                    plan.add("ranges", f"{n} repeats every {tell(found)}, so 0 to {tell(found)} covers everything", "measured", name=n, low=0.0, high=found)
                elif math.isfinite(low) or math.isfinite(high):
                    plan.add("ranges", f"The simulator accepts {n} {_range(low if math.isfinite(low) else None, high if math.isfinite(high) else None)}" + (f" for {kind}" if len(sim.kinds) > 1 else ""), "measured", name=n,
                             low=low if math.isfinite(low) else None, high=high if math.isfinite(high) else None)
                if joint:
                    plan.add("rules", f"Which values of {n} are accepted depends on the rest of the design. The simulator itself refuses the others", "measured", name=n)
        for kind, n in sorted(sim.whole):
            plan.add("ranges", f"{n} of {kind} is a whole number. The search moves it in small steps and the simulator receives it rounded", "measured", name=n)
        said = [t for t in sim.refusals if t.startswith(("ValueError", "AssertionError")) and "math domain" not in t and "refused" not in t.lower() and len(t) > 14]
        for t in sorted(said, key=lambda t: -sim.refusals[t])[:4]:
            plan.add("rules", "The simulator refuses some designs with: " + t.split(": ", 1)[1], "measured")
        data["ordered"] = sim.shape["shape"] != "numbers" and data["count"][1] > 1
        self.mesh()

    def order(self, found: dict | None) -> None:
        """Whether the order of the parts matters. A difference proves it. No difference counts only in the ranges of the search."""
        sim, probe, data = self.sim, self.probe, self.data
        if sim.shape["shape"] == "numbers" or data["count"][1] < 2:
            return
        if found:
            probe.ranges = {k: (w["low"], w["high"]) for k, w in found["windows"].items()}
        same, started = 0, time.perf_counter()
        for i in range(3000):  # some simulators refuse most designs
            if i > 200 and time.perf_counter() - started > 5:
                break
            d = probe.design(probe.rng.choice([n for n in (2, 3, 4, 5) if data["count"][0] <= n <= data["count"][1]] or [data["count"][0]]), 0.5)
            a, b = probe.works(d), probe.works(d[1:] + d[:1])
            if a is None and b is None:
                continue
            if a is None or b is None or not close(a, b, tolerance=1e-7):
                self.plan.add("parts", "The order of the parts matters", "measured", ordered=True)
                return
            same += 1
            if same == 30:
                break
        if found and same >= 12:
            data["ordered"] = found["plan"]["ordered"] = False
            self.plan.add("parts", "The order of the parts does not matter", "measured", ordered=False)

    def mesh(self) -> None:
        """A whole number that only sets the level of detail: the results settle when it grows."""
        sim, plan = self.sim, self.plan
        for n, v in self.defaults.items():
            if not (isinstance(v, int) and v >= 4 and (set(re.split(r"[^a-z]+", n.lower())) & MESHES) and not any(f["topic"] == "settings" and f.get("name") == n and f["quote"] != f"{n}={v}" for f in plan.facts)):
                continue
            first = second = 0.0
            for d, _ in self.base[:8]:
                rows = [self.probe.works(d, {n: v * k}) for k in (1, 2, 4)]
                if None in rows:
                    continue
                for name in rows[0]:
                    a, b, c = (min(r[name]) for r in rows)
                    size = max(abs(c), 1e-300)
                    first, second = first + abs(a - b) / size, second + abs(b - c) / size
            if first == 0:
                continue
            if second < first:
                self.data["mesh"] = {"name": n, "levels": [v, 4 * v]}
                plan.facts = [f for f in plan.facts if not (f["topic"] == "settings" and f.get("name") == n)]
                plan.add("settings", f"{n} sets the level of detail: the results settle when it grows. The search uses {v} and the check {4 * v}", "measured", name=n)
                return

    # 4 ------------------------------------------------------------------ the goal
    def goal(self) -> bool:
        plan, rows = self.plan, []
        for g in self.goals:
            if g not in rows:
                rows.append(g)
        strong = [g for g in rows if g["strong"]] or rows
        named = [g for g in strong if g["names"]]
        different = {(tuple(sorted(g["names"])), g["way"]) for g in named}
        if len(different) == 1 and len(named[0]["names"]) == 1:
            name, g = named[0]["names"][0], named[0]
            real, way = self.names[name]["name"], g["way"]
            values = [v for _, r in self.base for v in r[real]]
            positive = min(values) > 0
            self.data["goal"] = {"name": real, "way": way, "inverse": way == "min" and positive}
            plan.add("goal", ("Largest" if way == "max" else "Smallest") + f" {real}", "said", g["quote"], name=real, way=way)
            if len(self.base[0][1][real]) > 1:
                plan.add("goal", f"{real} is a list, so its worst value counts", "proposed", name=real)
            return True
        if not named:
            text = "The text does not say what should be as large or as small as possible" if not rows else f"The goal does not match any result of the simulator: \"{rows[0]['quote']}\""
        elif len(different) > 1:
            text = "The text gives several goals: " + "; ".join(f"{'largest' if w == 'max' else 'smallest'} {' or '.join(n)}" for n, w in sorted(different))
        else:
            text = "The goal could be " + " or ".join(named[0]["names"])
        good = [n for n in self.outputs if set(reader.pieces(n)) & GOODS] or [n for n in self.outputs if not set(reader.pieces(n)) & COSTS]
        cost = [n for n in self.outputs if set(reader.pieces(n)) & COSTS]
        questions = [f"Maximize the {_words(a)} for the same {_words(b)}." for a in good for b in cost if {"mass", "weight", "cost", "price"} & set(reader.pieces(b))] or \
                    [f"Maximize the {_words(a)}." for a in good] + [f"Minimize the {_words(b)}." for b in cost]
        plan.lack("goal", text, "One of these, or your own: " + "  ".join(questions[:4]), self.outputs)
        return False

    # 5 ------------------------------------------------------------------ ranges by growing them, and what is missing
    def windows(self) -> dict:
        """The range of every number, and which ends nobody gave."""
        out = {}
        for key, d in self.domain.items():
            said = self.said.get(key, {"low": None, "high": None})
            magnitude = bool(set(reader.pieces(key[1])) & MAGNITUDES)
            low, high, open_low, open_high = said["low"], said["high"], False, False
            if said.get("exact"):
                pad = abs(low) * 1e-9 or 1e-12
                out[key] = {"low": low - pad, "high": high + pad, "open_low": False, "open_high": False, "signed": False, "fixed": low}
                continue
            if d["period"] and low is None and high is None:
                out[key] = {"low": 0.0, "high": d["period"], "open_low": False, "open_high": False, "signed": False}
                continue
            if low is None:
                if d["low"] > -math.inf:
                    low, open_low = d["low"], d["low"] == 0 and not d["zero"]
                elif magnitude or (high is not None and high > 0 and key in self.said and magnitude):
                    low, open_low = 0.0, not d["zero"]
                    self.plan.add("ranges", f"{key[1]} is not negative. The simulator accepts negative values", "proposed", name=key[1])
                else:
                    open_low = True
            if high is None:
                high, open_high = (d["high"], False) if d["high"] < math.inf else (None, True)
            out[key] = {"low": low, "high": high, "open_low": open_low, "open_high": open_high, "signed": low is None}
        return out

    def scout(self, windows: dict, score: Callable, terms: Callable) -> list | None:
        """The order of magnitude of the best simple designs, from a search in logarithms."""
        rng, sim, counts = self.probe.rng, self.sim, [n for n in range(self.data["count"][0], self.data["count"][1] + 1)][:3]
        same: dict = {}
        for key in windows:
            u = reader.unit(self.names.get(key[1], {}).get("unit"))
            same[key] = [abs(v) for n, v in sim.settings.items() if isinstance(v, (int, float)) and v and u and u[1] and (reader.unit(self.names.get(n, {}).get("unit")) or (0, 0))[1] == u[1]]

        def draw(key, bases):
            w = windows[key]
            if w["low"] is not None and w["high"] is not None and not w["open_low"]:
                return rng.uniform(w["low"], w["high"])
            if key[1] not in bases:
                if w["high"] is not None and w["high"] > 0:
                    bases[key[1]] = w["high"] * 10 ** -rng.uniform(0, 4)
                elif w["low"]:
                    bases[key[1]] = abs(w["low"]) * 10 ** rng.uniform(0, 4)
                else:
                    near = rng.random()
                    centre = self.probe.centre.get(key, 1.0)
                    bases[key[1]] = rng.choice(same[key]) * 10 ** rng.uniform(-1.5, 1.5) if same[key] and near < 0.5 else abs(centre) * 10 ** (rng.uniform(-1.5, 1.5) if near < 0.7 else rng.uniform(-7, 7))
            v = bases[key[1]] * 10 ** rng.uniform(-0.3, 0.3) * (rng.choice((1, -1)) if w["signed"] and w["high"] is None else 1)
            return clip(w, v)

        def clip(w, v):
            v = v if w["high"] is None else min(v, w["high"])
            return v if w["low"] is None else max(v, w["low"] if not w["open_low"] else max(w["low"], 1e-30))

        def value(d):
            try:
                v = score(d)
                return v if math.isfinite(v) else -math.inf
            except (ValueError, ArithmeticError):
                return -math.inf
        def order_kept(d):
            """How well the rules are kept, each as a logarithm, so that a tight one does not hide the others."""
            try:
                return -sum(math.log1p(-r) if r > -1 else 1 + math.log(-r) for r in terms(d)[1] if r < 0)
            except (ValueError, ArithmeticError):
                return -math.inf
        turns = self.alternating()
        drawn = []
        for _ in range(max(600, self.budget // 10)):
            bases: dict = {}
            row = rng.choice(turns) if turns and rng.random() < 0.4 else [rng.choice(list(sim.kinds)) for _ in range(rng.choice(counts))]
            drawn.append([(k, [draw((k, n), bases) for n in sim.kinds[k]]) for k in row])

        def best_of(aim, designs, group, most):
            """The best few of each group, so that one simple design does not hide the rest."""
            pool, seen, out = sorted(((v, i, d) for i, d in enumerate(designs) if (v := aim(d)) > -math.inf), key=lambda p: -p[0]), {}, []
            for v, _, d in pool:
                seen[group(d)] = seen.get(group(d), 0) + 1
                if seen[group(d)] <= most:
                    out.append((v, d))
            return out

        def climb(aim, best, d, enough=math.inf, steps=1):
            width = 0.5
            for _ in range(steps * max(100, self.budget // 200)):
                if best >= enough:
                    break
                trial = []
                for k, values in d:
                    row = []
                    for n, v in zip(sim.kinds[k], values):
                        w = windows[k, n]
                        if rng.random() < 0.6:
                            v = v * 10 ** rng.gauss(0, width) if v else 0.01
                            if w["low"] is not None and w["high"] is not None and not w["open_low"] and rng.random() < 0.5:
                                v = v + (w["high"] - w["low"]) * rng.gauss(0, width / 4)
                        row.append(clip(w, v))
                    trial.append((k, row))
                new = aim(trial)
                if new > best:
                    best, d, width = new, trial, min(1.0, width * 1.3)
                else:
                    width = max(0.02, width * 0.97)
            return best, d
        pool = [climb(value, v, d) for v, d in best_of(value, drawn, len, max(2, 6 // len(counts)))]
        if pool and all(order_kept(d) < 0 for _, d in pool):  # no design keeps the rules yet: look for one that does, whatever its goal
            kept = [climb(order_kept, v, d, 0.0, 3) for v, d in best_of(order_kept, drawn, lambda d: tuple(k for k, _ in d), 1)[:20]]
            good = [climb(value, value(d), d) for v, d in kept if v >= 0]
            pool = [p for p in good if order_kept(p[1]) >= 0] or [(value(d), d) for v, d in kept if v >= 0] or pool
        return max(pool, key=lambda p: p[0])[1] if pool else None

    def idle(self, score, windows) -> dict[str, str]:
        """Numbers of which only the proportions matter, and numbers with no effect at all."""
        out, names = {}, dict.fromkeys(n for _, n in windows)
        rows = []
        for _ in range(200):
            d = self.probe.design(None, 0.6)
            try:
                rows.append((d, score(d)))
            except (ValueError, ArithmeticError):
                continue
            if len(rows) == 10:
                break
        for n in names:
            if self.sim.shape["shape"] == "numbers" or any(w["signed"] or w.get("fixed") for k, w in windows.items() if k[1] == n):
                continue
            good = len(rows) >= 4
            for d, v in rows:
                try:
                    other = score([(k, [x * 0.61 if m == n else x for m, x in zip(self.sim.kinds[k], values)]) for k, values in d])
                except (ValueError, ArithmeticError):
                    good = False
                    break
                if abs(other - v) > 1e-9 * abs(v):
                    good = False
                    break
            if good:
                out[n] = "proportions"
        return out

    def alternating(self) -> list[list[str]]:
        """Two kinds of part in turns, short and as long as allowed: a stage and a cooler, a lens and a gap."""
        kinds, (low, high) = list(self.sim.kinds), self.data["count"]
        lengths = {n for n in (3, high if high % 2 else high - 1) if max(low, 2) <= n <= high}
        rows = [[(a, b)[i % 2] for i in range(n)] for n in sorted(lengths) for a, b in itertools.permutations(kinds, 2)]
        return rows[:6]

    def families(self, windows, score) -> list:
        """The plainest rivals: one part of each kind, or the smallest count with equal parts, and two kinds in turns with equal parts of each."""
        out, low = [], self.data["count"][0]
        for kind, names in self.sim.kinds.items():
            fixed = {}
            for n in names:
                w = windows[kind, n]
                if w.get("fixed") is not None:
                    fixed[n] = w["fixed"]
                elif low == 1 and self.sim.shape["shape"] != "numbers" and self.no_effect(kind, n, w, score):
                    fixed[n] = w["high"]
            out.append([[kind, fixed]] + [[kind, {n: fixed.get(n, "=1") for n in names}]] * (low - 1))
        for row in self.alternating():
            out.append([[k, {n: "=" + str(i % 2 + 1) for n in self.sim.kinds[k]} if i > 1 else {}] for i, k in enumerate(row)])
        return out

    def no_effect(self, kind, name, w, score) -> bool:
        index, seen = self.sim.kinds[kind].index(name), 0
        for _ in range(60):
            d = self.probe.design(1, 0.5, [kind])
            other = [(kind, list(d[0][1]))]
            other[0][1][index] = min(w["high"], max(w["low"], other[0][1][index] * 1.9 + 0.01 * (w["high"] - w["low"])))
            try:
                a, b = score(d), score(other)
            except (ValueError, ArithmeticError):
                continue
            if abs(a - b) > 1e-9 * abs(a):
                return False
            seen += 1
            if seen == 8:
                return True
        return False

    def grow(self) -> dict:
        """Search in a window, and widen each end that nobody gave until the best design no longer leans on it."""
        data, sim = self.data, self.sim
        plan = {"name": self.sim.name, "goal": data["goal"], "same": data["same"], "rules": data["rules"], "shares": data["shares"], "count": data["count"], "mesh": data["mesh"], "ordered": data["ordered"], "steep": STEEP}
        rows = [abs(v) for _, r in self.base for v in r[data["goal"]["name"]]]
        if self.data.get("reach") is None:
            self.data["reach"] = self.reach() or {}
            if self.data["reach"]:
                way = self.data["reach"]
                self.plan.add("search", f"{way['result']} is a pure power of a common factor of every {way['number']}, so each design is scaled to give exactly {tell(way['value'])}", "measured")
        plan["reach"] = self.data["reach"]
        plan["inside"] = [[k, n, r["low"], r["high"]] for (k, n), r in self.said.items() if n in data["shares"]]
        plan["unit"] = sorted(rows)[len(rows) // 2] or 1.0
        for r in plan["rules"]:
            if r["of"] == "output":
                values = sorted(abs(v) for _, b in self.base for v in b[r["name"]])
                r["scale"] = values[len(values) // 2] or 1.0
        score, terms = scorer(sim, plan)
        windows = self.windows()
        for n in data["shares"]:
            for key in windows:
                if key[1] == n:
                    windows[key] = {"low": 1 / SPAN, "high": 1.0, "open_low": True, "open_high": False, "signed": False, "share": True}
        relative = self.idle(score, windows)
        if plan["reach"] and all(not w["signed"] for k, w in windows.items() if k[1] == plan["reach"]["number"]):
            relative[plan["reach"]["number"]] = "proportions"
        for key, w in windows.items():
            if key[1] in relative and (w["open_high"] or w["open_low"]) and key[1] not in data["shares"]:
                top = w["high"] if not w["open_high"] and w["high"] else (w["low"] or 0.01) * 100
                windows[key] = {"low": top / SPAN if w["open_low"] or not w["low"] else w["low"], "high": top, "open_low": w["open_low"] or not w["low"], "open_high": False, "signed": False, "share": True}
        first = self.scout(windows, score, terms)
        if first is None:
            return {"state": "none"}
        rows, rules = terms(first)
        if rules and min(rules) >= 0 and min(rows) < -plan["unit"]:  # a broken rule has to cost more than the goal of a design that keeps them
            plan["unit"] = -min(rows)
            score, terms = scorer(sim, plan)

        def alike(key, d):
            """The sizes in a design that have the same unit as a number."""
            return [abs(v[i]) for k, v in d for i, n in enumerate(sim.kinds[k]) if self.names[n].get("unit") and self.names[n]["unit"] == self.names[key[1]].get("unit")]

        def around(key, d):
            w = windows[key]
            if w.get("share") and "at" not in w:
                w["at"] = True
                return
            values = [abs(v[sim.kinds[k].index(key[1])]) for k, v in d if key[1] in sim.kinds[k] and (k == key[0] or key[0] not in [q for q, _ in d])]
            values = [v for v in values if v] or [self.probe.centre.get(key, 1.0)]
            if w["signed"]:
                size = 4 * max(values + alike(key, d))
                w["low"], w["high"] = -size, size if w["open_high"] else w["high"]
                if w["low"] >= w["high"]:
                    w["low"] = w["high"] - 2 * size
                return
            if w["open_high"]:
                w["high"] = max(10 * max(values), (w["low"] or 0) * 2, 1e-30)
            if w["open_low"]:
                w["low"] = min(values) / 10
                if w["low"] >= w["high"]:
                    w["low"] = w["high"] / 100
        for key, w in windows.items():
            if w["open_low"] or w["open_high"]:
                around(key, first)
        each, log, best, before = max(1500, self.budget // (WIDENINGS + 1)), [], None, None
        for turn in range(WIDENINGS + 1):
            plan["parts"] = {k: {n: [windows[k, n]["low"], windows[k, n]["high"]] + ([sim.usual[k, n]] if (k, n) in sim.usual and windows[k, n]["low"] <= sim.usual[k, n] <= windows[k, n]["high"] else []) for n in names}
                             for k, names in sim.kinds.items()}
            self.probe.ranges = {k: (w["low"], w["high"]) for k, w in windows.items()}
            plan["rivals"] = self.families(windows, score)
            found = None
            start = [[k, {n: min(windows[k, n]["high"], max(windows[k, n]["low"], v)) for n, v in zip(sim.kinds[k], values)}] for k, values in (best["design"] if best else first)]
            for rows in (plan["rivals"] + [start], [start], [[[k, {}] for k, _ in start]]):
                try:
                    found = rivals.hunt(problem(sim, plan | {"rivals": rows, "mesh": None}), each, self.seed + turn)["strongest"]
                    break
                except (ValueError, OverflowError):  # these rivals have no allowed point
                    continue
            if found is None:
                return {"state": "none"}
            best = found if best is None or found["score"] >= best["score"] else best | {"design": found["design"]}
            touched = {}
            for (k, n), w in windows.items():
                values = [v[sim.kinds[k].index(n)] for q, v in best["design"] if q == k]
                span = w["high"] - w["low"]
                if values and w["open_high"] and max(values) > w["high"] - 0.02 * span:
                    touched[k, n] = "larger"
                elif values and w["open_low"] and min(values) < (w["low"] + 0.02 * span if w["signed"] else w["low"] * 1.6):
                    touched[k, n] = "smaller"
            log.append({"score": best["score"], "touched": sorted({f"{n} {way}" for (_, n), way in touched.items()})})
            change = math.inf if before is None else (best["score"] - before) / max(abs(before), 1e-300)
            if not touched:
                state = "settled"
                break
            if before is not None and change < FLAT:
                state = "flat"
                break
            state, before = "growing", best["score"]
            for key, way in touched.items():
                w = windows[key]
                values = [abs(v[sim.kinds[k].index(key[1])]) for k, v in best["design"] if k == key[0]]
                if w["signed"]:
                    size = 4 * max(map(abs, (w["low"], w["high"])))
                    w["low"], w["high"] = -size, size if w["open_high"] else w["high"]
                elif way == "larger":
                    w["high"] *= 10
                    if w["open_low"]:
                        w["low"] = max(w["low"], min(values) / 10)
                else:
                    w["low"] /= 10
                    if w["open_high"]:
                        w["high"] = min(w["high"], max(values) * 10)
        free = {}
        if state == "settled":
            best, free = self.smaller(plan, windows, best, each)
        idle, again_at = 0, best["score"]
        for turn in range(12):  # each better design can narrow the ranges again
            before = best["score"]
            limits = {k: dict(w) for k, w in windows.items()}
            for key, w in windows.items():  # a range much wider than needed makes every later search weaker
                # one kind may hardly appear in the best design of a short search, so all kinds with this number decide together
                values = [abs(v[sim.kinds[k].index(key[1])]) for k, v in best["design"] if key[1] in sim.kinds[k]]
                if state == "settled" and w["open_high"] and not w.get("share") and values and max(values) > 0:
                    if w["signed"]:  # near zero says nothing about its size, but the other sizes in the same unit do
                        size = 2 * max(values + alike(key, best["design"]))
                        w["high"] = min(w["high"], size)
                        w["low"] = max(w["low"], -size) if w["high"] > -size else w["low"]
                    else:
                        w["high"] = min(w["high"], max(3 * max(values), 2 * w["low"]))
                        if w["open_low"]:
                            own = [v[sim.kinds[k].index(key[1])] for k, v in best["design"] if key[1] in sim.kinds[k]]
                            w["low"] = min(w["low"], min(v for v in own if v > 0) / 10)
            if limits != windows or turn:
                narrow = {k: {n: [windows[k, n]["low"], windows[k, n]["high"]] + [u for u in plan["parts"][k][n][2:] if windows[k, n]["low"] <= u <= windows[k, n]["high"]] for n in names} for k, names in sim.kinds.items()}
                try:
                    rows = [[[k, {n: min(windows[k, n]["high"], max(windows[k, n]["low"], v)) for n, v in zip(sim.kinds[k], values)}] for k, values in best["design"]]]
                    if all(slot[0] != "fixed" for _, slots in best["layout"] for slot in slots):  # the same family with its numbers free
                        rows.append(investigate.space_spec(rivals.Space(problem(sim, plan | {"mesh": None}), 0), best["layout"]))
                    again = rivals.hunt(problem(sim, plan | {"parts": narrow, "rivals": self.families(windows, score) + rows, "mesh": None}), each, self.seed + 99 + turn)["strongest"]
                except (ValueError, OverflowError):
                    again = {"score": -math.inf, "design": []}
                leaning = any(windows[k, n]["open_high"] and not windows[k, n].get("share") and v > windows[k, n]["high"] - 0.02 * (windows[k, n]["high"] - windows[k, n]["low"]) for k, values in again["design"] for n, v in zip(sim.kinds[k], values))
                if again["score"] > -math.inf and not leaning:
                    plan["parts"], best = narrow, again if again["score"] > best["score"] else best
                    plan["rivals"] = self.families(windows, score)
                else:
                    windows = limits
            idle = 0 if best["score"] - before > 0.01 * abs(before) else idle + 1
            if state == "settled" and idle == 2 and not free and best["score"] - again_at > 0.1 * abs(again_at):  # it moved far, so the sizes deserve another look
                best, free = self.smaller(plan, windows, best, each)
                idle, again_at = 0, best["score"]
            if state != "settled" or idle == 2 or not any((w["open_high"] or w["open_low"]) and not w.get("share") for w in windows.values()):
                break
        try:  # the best simple family of the first look is a better start than the plainest one
            space = rivals.Space(problem(sim, plan | {"mesh": None}), 0)
            plan["numbers"] = space.numbers
            for mine in [investigate.space_spec(space, best["layout"])]:
                if mine not in plan["rivals"] and best["numbers"] <= space.numbers:
                    rivals.Space(problem(sim, plan | {"rivals": [mine], "mesh": None}), 0)
                    plan["rivals"] = plan["rivals"] + [mine]
        except (ValueError, KeyError):
            pass
        stuck = self.saturated(best, windows, score) | free
        if state in ("settled", "flat") and stuck:
            touched, state = stuck, "flat"
        if (data["rules"] or plan["inside"]) and min(terms(best["design"])[1], default=0.0) < -1e-3:  # settle it a little deeper before saying that the rules cannot be kept
            try:
                spec = investigate.space_spec(rivals.Space(problem(sim, plan | {"mesh": None}), 0), best["layout"])
                again = rivals.hunt(problem(sim, plan | {"mesh": None, "steep": 10 * STEEP, "rivals": plan["rivals"] + [spec]}), 3 * each, self.seed + 400)["strongest"]
                if min(terms(again["design"])[1], default=0.0) >= -1e-3:
                    best = again | {"score": score(again["design"])}
            except (ValueError, KeyError, OverflowError):
                pass
        # does the best design respect the rules?
        rows, rules = terms(best["design"])
        if rules and min(rules) < -1e-3:
            if plan["steep"] < 1e4 and data.get("tries", 0) < 2:
                data["tries"] = data.get("tries", 0) + 1
            state = "broken" if state != "growing" else state
        return {"state": state, "plan": plan, "windows": windows, "best": best, "touched": touched, "log": log, "relative": relative}

    def smaller(self, plan, windows, best, each) -> tuple[dict, dict]:
        """Try a tenth of each size that nobody limits. A better design there is taken. If the goal hardly notices, the size is free and a limit is missing."""
        sim, free, tried = self.sim, {}, 0
        scales = {n for s in self.data["same"] for n in (s.get("scaled") or "").split(" and ")}  # the amount was set aside, so its size is free on purpose
        names = [n for n in dict.fromkeys(n for _, n in windows) if n not in scales and any(w["open_high"] and not w["signed"] and not w.get("share") for k, w in windows.items() if k[1] == n)]
        queue = list(names)
        while queue and tried < 8 * len(names):
            n, tried = queue.pop(0), tried + 1
            top = max((v[sim.kinds[k].index(n)] for k, v in best["design"] if n in sim.kinds[k]), default=0.0) / 10
            floor, whole = max((windows[k, n]["low"] for k in plan["parts"] if n in plan["parts"][k] and not windows[k, n]["open_low"]), default=0.0), True
            if top < 1.5 * floor and 10 * top > 2 * floor:  # not a tenth, but part of the way to the smallest size allowed
                top, whole = math.sqrt(10 * top * floor), False
            parts = {k: {m: list(r) for m, r in row.items()} for k, row in plan["parts"].items()}
            for k, row in parts.items():
                w = windows.get((k, n))
                if w is None or not w["open_high"]:
                    continue
                low = min(w["low"], top / 100) if w["open_low"] else w["low"]
                if top <= low:
                    break
                row[n] = [low, top]
                for m in row:  # the other sizes that nobody limits may have to follow
                    o = windows[k, m]
                    if m != n and o["open_low"] and not o.get("share") and not o["signed"]:
                        row[m] = [o["low"] / 10, *row[m][1:]]
            else:
                start = [[k, {m: min(parts[k][m][1], max(parts[k][m][0], v)) for m, v in zip(sim.kinds[k], values)}] for k, values in best["design"]]
                found = None
                for rows in (plan["rivals"] + [start], [[[k, {}] for k in sim.kinds][:1] * max(1, plan["count"][0])]):
                    try:
                        found = rivals.hunt(problem(sim, plan | {"parts": parts, "rivals": rows, "mesh": None}), each, self.seed + 200 + tried)["strongest"]
                        break
                    except (ValueError, OverflowError):
                        continue
                if found is None or not found["score"] > -math.inf:
                    continue
                gain = (found["score"] - best["score"]) / max(abs(best["score"]), 1e-300)
                if gain > 0.01:
                    best, free, queue = found, {}, list(names)
                elif gain > -2e-4 and any(w["low"] == 0 and not w["open_low"] for k, w in windows.items() if k[1] == n):
                    continue  # it may well be zero, and a range around almost nothing would hide the useful sizes
                elif gain > -2e-4:  # it costs nothing, so the modest size is as good, and smaller ones may be too
                    best = found if gain > 0 else best | {q: found[q] for q in ("design", "layout", "numbers", "family")}
                    queue.append(n)
                elif gain > -0.01 and whole and self.larger(plan, windows, best, n, each, tried):
                    free |= {k: "larger" for k, w in windows.items() if k[1] == n and w["open_high"]}
        for i, n in enumerate(names):
            if any(k[1] == n for k in free) or any(w["low"] == 0 and not w["open_low"] for k, w in windows.items() if k[1] == n) or not any(n in self.sim.kinds[k] for k, _ in best["design"]):
                continue
            if self.larger(plan, windows, best, n, each, 50 + i):  # no size is large enough
                free |= {k: "larger" for k, w in windows.items() if k[1] == n and w["open_high"]}
        return best, free

    def larger(self, plan, windows, best, n, each, seed) -> bool:
        """Whether designs with a number from two to twenty times larger in every part are at least as good, and only a little better."""
        top = max(v[self.sim.kinds[k].index(n)] for k, v in best["design"] if n in self.sim.kinds[k])
        parts = {k: {m: list(r) for m, r in row.items()} for k, row in plan["parts"].items()}
        for k, row in parts.items():
            for m in row:
                w = windows[k, m]
                if m == n and w["open_high"]:
                    row[m] = [2 * top, 20 * top]
                elif w["open_high"] and not w.get("share") and not w["signed"]:
                    row[m] = [row[m][0], row[m][1] * 20, *row[m][2:]]
        try:
            found = rivals.hunt(problem(self.sim, plan | {"parts": parts, "rivals": [[[k, {}] for k, _ in best["design"]]], "mesh": None}), each, self.seed + 300 + seed)["strongest"]
        except (ValueError, OverflowError):
            return False
        gain = (found["score"] - best["score"]) / max(abs(best["score"]), 1e-300)
        return -2e-4 <= gain <= 0.05

    def reach(self) -> dict | None:
        """An exact result that is a pure power of a common factor of one number that nobody limits, for each count of parts."""
        for rule in self.data["rules"]:
            if rule["of"] != "output" or rule["low"] is None or rule["high"] is None or not rule["low"] or not 0 <= rule["high"] / rule["low"] - 1 < 0.02 and not 0 <= rule["low"] / rule["high"] - 1 < 0.02:
                continue
            for n in dict.fromkeys(n for row in self.sim.kinds.values() for n in row):
                if any(k[1] == n and (r["low"] is not None or r["high"] is not None) for k, r in self.said.items()) or n in self.data["shares"] or any(q["of"] != "output" and q["name"] == n for q in self.data["rules"]) or not all(n in row for row in self.sim.kinds.values()):
                    continue
                powers: dict[str, float] = {}
                for count in range(self.data["count"][0], self.data["count"][1] + 1):
                    rows = []
                    for d, r in self.probe.some(6, count, 60):
                        for by in (1.3, 0.8):
                            other = self.probe.works([(k, [v * by if m == n else v for m, v in zip(self.sim.kinds[k], values)]) for k, values in d])
                            if other and r[rule["name"]][0] and other[rule["name"]][0] / r[rule["name"]][0] > 0:
                                rows.append(math.log(other[rule["name"]][0] / r[rule["name"]][0]) / math.log(by))
                    if len(rows) < 5 or max(rows) - min(rows) > 1e-6 or abs(rows[0]) < 1e-3:
                        break
                    powers[str(count)] = round(rows[0], 9)
                else:
                    return {"result": rule["name"], "value": (rule["low"] + rule["high"]) / 2, "number": n, "power": powers}
        return None

    def saturated(self, best, windows, score) -> dict:
        """Numbers that can grow as much as one likes with almost no change in the goal, although making them small spoils it."""
        out = {}

        def value(d):
            try:
                return score(d)
            except (ValueError, ArithmeticError):
                return -math.inf
        design, i = list(best["design"]), 0
        while i < len(design):  # a part that does nothing can take any size, and that says nothing about the rules
            fewer = design[:i] + design[i + 1:]
            if fewer and value(fewer) >= best["score"] - FLAT * abs(best["score"]):
                design = fewer
            else:
                i += 1

        def scaled(n, s):
            return value([(k, [v * s if m == n else v for m, v in zip(self.sim.kinds[k], values)]) for k, values in design])
        for n in dict.fromkeys(n for _, n in windows):
            rows = [w for k, w in windows.items() if k[1] == n]
            if any(w.get("share") or w["signed"] or not w["open_high"] for w in rows):
                continue
            least = best["score"] - FLAT * abs(best["score"])
            good = [scaled(n, 4.0 ** p) >= least for p in range(-24, 5)]
            first = good.index(True) if True in good else 0
            if first > 0 and len(good) > first + 2 and all(good[first:first + 3]):
                out |= {k: "larger" for k in windows if k[1] == n}
        return out

    def explain_growth(self, found: dict) -> bool:
        """The goal improves without end. Look for the result that should be limited. True if a rule is proposed."""
        sim, data, goal = self.sim, self.data, self.data["goal"]
        ways = sorted({(n, way) for (_, n), way in found["touched"].items()})
        score, _ = scorer(sim, found["plan"] | {"rules": [], "count": [1, 10 ** 9]})
        for n in dict.fromkeys(n for (_, n), w in found["windows"].items() if (w["open_low"] or w["open_high"]) and not w.get("share") and not w["signed"]):
            if n in dict(ways) or found["state"] == "flat":
                continue
            for way, s in (("larger", 3.0), ("smaller", 1 / 3.0)):  # another number may be the real cause: moving it alone also improves every design
                rows = []
                for d, _ in self.base:
                    try:
                        rows.append([score([(k, [v * s ** p if m == n else v for m, v in zip(sim.kinds[k], values)]) for k, values in d]) for p in (0, 1, 2)])
                    except (ValueError, ArithmeticError):
                        continue
                if len(rows) >= 6 and all(a < b < c for a, b, c in rows):
                    ways.append((n, way))
        words = " and ".join(f"{n} gets {way}" for n, way in ways)
        used = {goal["name"]} | {r["name"] for r in data["rules"] if r["of"] == "output"} | {s["name"] for s in data["same"]}
        candidates = []
        for name in [n for n in self.outputs if n not in used]:
            moves, order = [], []
            for d, r in self.base:
                changed = [(k, [v * ((1.5 if dict(ways)[n] == "larger" else 1 / 1.5) if n in dict(ways) else 1) for n, v in zip(sim.kinds[k], values)]) for k, values in d]
                other = self.probe.works(changed)
                if other:
                    moves.append(max(other[name]) - max(r[name]))
                order.append((min(r[goal["name"]]), max(r[name])))
            if len(moves) < 4 or not (all(m > 0 for m in moves) or all(m < 0 for m in moves)):
                continue
            order.sort()
            rising = [b >= a for (_, a), (_, b) in zip(order, order[1:])]
            if len(rising) > 5 and (all(rising) or not any(rising)):
                continue  # it is the goal written in another way
            candidates.append((name, "grows" if moves[0] > 0 else "falls"))
        growing = [n for n, w in candidates if w == "grows"]
        if len(candidates) == 1 and growing and goal["way"] == "max":
            power = self.power(growing[0])
            if power:
                data["same"].append({"name": growing[0], "power": power[0], "scaled": power[1]})
                self.plan.add("rules", f"Designs are compared at the same {growing[0]}. Without this the {goal['name']} improves without end when {words}, and {growing[0]} is the only other result that grows. "
                              f"The amount does not matter: {goal['name']} grows as {growing[0]} to the power {power[0]:.4g} when {power[1]} is scaled", "proposed", name=growing[0])
                return True
        if found["state"] == "flat" and not growing and not any(w == "larger" for _, w in ways):
            return False  # making it smaller changes nothing that anybody asked for
        text = f"Nothing stops the goal: it keeps improving as {words}. A rule is missing" if found["state"] != "flat" else f"The goal approaches its best value as {words}, and nothing says how far to go. A rule is missing"
        if candidates:
            text += ". " + ", ".join(f"{n} {w}" for n, w in candidates) + " at the same time"
        many = sim.shape["shape"] != "numbers"
        add = "  or  ".join([f"The {_words(n)} must be at {'most' if w == 'grows' else 'least'} ... {self.names[n]['unit'] or ''}".rstrip() + "." for n, w in candidates[:3]] +
                            [(f"Each {self.noun or 'part'} has a" if many else "The design has a") + f" {_words(n)} of at {'most' if w == 'larger' else 'least'} ... {self.names.get(n, {}).get('unit') or ''}".rstrip() + "." for n, w in ways] +
                            ([f"The total {_words(n)} is ... {self.names.get(n, {}).get('unit') or ''}".rstrip() + "." for n, w in ways] if many else []))
        self.plan.lack("rules", text, add, sorted({n for n, _ in candidates} | {n for n, _ in ways}))
        return False

    def power(self, name: str) -> tuple[float, str] | None:
        """The exponent that makes the goal free of the amount of another result, if scaling one number changes both as pure powers."""
        goal, inverse, found = self.data["goal"]["name"], self.data["goal"]["way"] == "min", []
        free = [n for n in dict.fromkeys(n for row in self.sim.kinds.values() for n in row) if not (any(k[1] == n and (r["low"] is not None or r["high"] is not None) for k, r in self.said.items()) or any(r["name"] == n for r in self.data["rules"]) or n in self.data["shares"])]
        for group in [g for size in range(1, min(len(free), 5) + 1) for g in itertools.combinations(free, size)]:
            n = " and ".join(group)
            if found and len(group) > 1:
                break
            rows, moved = [], False
            for d, r in self.base:
                for s in (1.3, 0.55):
                    other = self.probe.works([(k, [v * s if m in group else v for m, v in zip(self.sim.kinds[k], values)]) for k, values in d])
                    if other is None:
                        continue
                    moved = moved or any(not close(r, other, [q["name"]], 1e-7) for q in self.data["rules"] if q["of"] == "output")
                    try:
                        rows += [(math.log(b / a) / math.log(s), math.log(other[name][0] / r[name][0]) / math.log(s)) for a, b in zip(r[goal], other[goal])]
                    except (ValueError, ZeroDivisionError):
                        return None
            if len(rows) < 8 or any(max(c) - min(c) > 1e-6 for c in zip(*rows)) or abs(rows[0][1]) < 1e-3:
                continue
            if moved:  # a limit in absolute terms makes the amount matter
                continue
            power = round((-1 if inverse else 1) * rows[0][0] / rows[0][1], 9)
            if power > 0:  # with a negative power more of it makes the goal worse: it is not what limits the design
                found.append((power, n))
        return found[0] if found and all(abs(f[0] - found[0][0]) < 1e-6 for f in found) else None

    def look(self) -> dict | None:
        plan, data = self.plan, self.data
        started = self.sim.seconds / max(1, self.sim.calls)
        if started * self.budget > 240:
            self.budget = max(4000, int(240 / started))
            plan.add("search", f"The simulator takes {started:.3g} s, so the first look uses only {self.budget} runs", "measured")
        for s in self.equal:
            names = [n for n in s["names"] if self.names[n]["role"] == "output"]
            if any(r["name"] in s["names"] for r in data["rules"]) or any(n in data["shares"] for n in s["names"]):
                continue
            if len(names) == 1 and names[0] != data["goal"]["name"]:
                power = self.power(names[0])
                if power is None:
                    plan.lack("rules", f"Designs are compared at the same {names[0]}, but the best design depends on how much it is, or a limit in absolute terms does", f"The {_words(names[0])} must be at most ... {self.names[names[0]]['unit'] or ''}".rstrip() + ".", names)
                elif not any(x["name"] == names[0] for x in data["same"]):
                    data["same"].append({"name": names[0], "power": power[0], "scaled": power[1]})
                    plan.add("rules", f"The same {names[0]} for every design. The amount does not matter: the goal grows as {names[0]} to the power {power[0]:.4g} when {power[1]} is scaled", "said", s["quote"], name=names[0])
            elif not names:
                number = self.names[s["names"][0]]["name"]
                if not self.free_of(number):
                    plan.lack("rules", f"Designs share the same total {number}, but its value changes which one is best", f"The total {_words(number)} is ....", [number])
            else:
                plan.lack("rules", f"\"{s['quote']}\" could mean {' or '.join(s['names'])}", None, s["names"])
        if plan.missing:
            return None
        found = self.grow()
        if (found["state"] == "growing" or found["state"] == "flat" and found["touched"]) and self.explain_growth(found):
            found = self.grow()
            if found["state"] == "growing":
                self.explain_growth(found)
        elif found["state"] == "none":
            plan.lack("rules", "No design that respects every rule was found. A rule or a range may be wrong, or the allowed designs are very few", None)
        elif found["state"] in ("settled", "flat"):
            margins = scorer(self.sim, found["plan"])[1](found["best"]["design"])[1]
            pushed = bool(margins) and min(margins) < 1e-2  # a rule is just met, so something does push back
            for n in dict.fromkeys(n for _, n in found["windows"]):
                rows = [(v[self.sim.kinds[k].index(n)], found["windows"][k, n]) for k, v in found["best"]["design"] if n in self.sim.kinds[k]]
                own = all(self.domain[k][e] > -math.inf for k in self.domain if k[1] == n for e in ("low",)) and not any(k[1] == n and r["low"] is not None for k, r in self.said.items())
                if rows and own and not pushed and not any(w.get("share") for _, w in rows) and all(v <= w["low"] + 1e-3 * (w["high"] - w["low"]) for v, w in rows) and n not in data["shares"]:
                    plan.lack("rules", f"The best design makes every {n} as small as the simulator accepts, {tell(rows[0][1]['low'])}, so it does nothing. A rule about what the design must achieve is missing",
                              "  or  ".join(f"The {_words(o)} must be at least (or at most) ... {self.names[o]['unit'] or ''}".rstrip() + "." for o in self.outputs if o != data["goal"]["name"]) or None, [n] + [o for o in self.outputs if o != data["goal"]["name"]])
        if found["state"] == "broken":
            plan.lack("rules", "The best design found breaks a rule by more than 0.1%. The rules may contradict each other", None)
        if plan.missing:
            return None
        return found if found["state"] in ("settled", "flat") else None

    def free_of(self, number: str) -> bool:
        score, _ = scorer(self.sim, {"goal": self.data["goal"], "same": [], "rules": self.data["rules"], "shares": {}, "count": self.data["count"], "mesh": None})
        return number in self.idle(score, {k: {"signed": False} for k in self.domain if k[1] == number})

    # 6 ------------------------------------------------------------------ close
    def finish(self, found: dict | None) -> dict[str, Any]:
        sim, plan, ready = self.sim, self.plan, found is not None and not self.plan.missing
        body = None
        if ready:
            body = found["plan"]
            for n in found["relative"]:
                if n not in self.data["shares"]:
                    plan.add("ranges", f"Only the proportions of {n} between the parts matter", "measured", name=n)
            for (k, n), w in found["windows"].items():
                if (w["open_low"] or w["open_high"]) or w.get("share"):
                    given = "" if len(sim.kinds) == 1 else f" of {k}"
                    leaned = any((k, n) == t for t in found["touched"])
                    why = "going further changes the goal by less than 0.5%" if leaned else "it was widened until the best design no longer leaned on an end that nobody gave"
                    plan.add("ranges", f"{n}{given} between {tell(w['low'])} and {tell(w['high'])}: {why}", "measured" if not w.get("share") else "proposed", name=n, search=[w["low"], w["high"]])
                if w["signed"] and any(v[sim.kinds[k].index(n)] < 0 for q, v in found["best"]["design"] if q == k):
                    plan.add("ranges", f"The best design uses a negative {n}. Nobody said whether that is allowed", "proposed", name=n)
            goal, results = self.data["goal"], self.probe.works(placed(self.sim, found["plan"], found["best"]["design"])) or {}
            design = placed(self.sim, found["plan"], found["best"]["design"])
            for n in dict.fromkeys(n for (_, n), w in found["windows"].items() if (w["open_low"] or w["open_high"]) and not w["signed"]):
                if n not in self.data["shares"] and n not in found["relative"] and not any(r["name"] == n for r in self.data["rules"]):
                    values = [v[sim.kinds[k].index(n)] for k, v in design if n in sim.kinds[k]]
                    if values:
                        unit = f" {self.names[n]['unit']}" if self.names.get(n, {}).get("unit") else ""
                        plan.add("ranges", f"Nobody limits {n}. In the best simple design it goes from {tell(min(values))} to {tell(max(values))}{unit}" + (f" and adds up to {tell(sum(values))}" if len(values) > 1 else "") + ". Check that this can be made", "proposed", name=n)
            limited = {r["name"] for r in self.data["rules"]} | {s["name"] for s in self.data["same"]} | {goal["name"]}
            for n in [n for n in self.outputs if n not in limited]:
                plan.add("rules", f"Nobody limits {n}. In the best simple design it is {tell(max(results[n]))}" if n in results else f"Nobody limits {n}", "measured", name=n)
            same = "".join(f" for the same {s['name']}" for s in self.data["same"])
            body["question"] = f"{'Largest' if goal['way'] == 'max' else 'Smallest'} {goal['name']}{same}"
            plan.add("checks", "No known result was supplied, so the investigation cannot check the simulator. Add `published` to the question if you have one", "proposed")
        shape = dict(sim.shape)
        if shape["shape"] == "objects":
            shape["classes"] = [c.__name__ for c in shape["classes"]]
        label = None
        if sim.labels:
            label = next(n for n in reader_fields(sim) if n not in next(iter(sim.kinds.values())))
        return {"schema": SCHEMA, "ready": ready, "simulator": {"file": str(sim.path), "function": sim.name, "sha256": hashlib.sha256(sim.path.read_bytes()).hexdigest(),
                                                               "call": {"shape": shape, "kind": None if sim.labels or shape["shape"] == "objects" else next(iter(sim.kinds)), "label": label, "labels": sim.labels, "kinds": sim.kinds, "settings": sim.settings}},
                "facts": plan.facts, "missing": plan.missing, "not_used": self.noted, "plan": body, "runs": sim.calls,
                "first_look": {"score": found["best"]["score"], "design": found["best"]["design"], "family": found["best"]["family"], "widenings": found["log"]} if ready else None}


def _same(a: str, b: str) -> bool:
    """The same kind, whatever its capitals and underscores."""
    def bare(n):
        return re.sub(r"[^a-z0-9]", "", reader_singular(str(n)).lower())
    return bare(a) == bare(b)


def reader_fields(sim: Simulator) -> list[str]:
    fields = sim.shape["fields"]
    return [reader_singular(f) for f in fields] if sim.shape["shape"] == "lists" else fields


def _doc_sentences(doc: str) -> str:
    """The lines of a documentation that describe a name become sentences of their own."""
    return re.sub(r"\n(?=\s*[\w\"'`]+\s*(?:\([^)\n]*\)|\[[^\]\n]*\])?\s*:)", "\n\n", doc)


def _words(name: str) -> str:
    return " ".join(reader.pieces(name)) or name


def _range(low, high) -> str:
    if low is not None and high is not None:
        return f"exactly {tell(low)}" if low == high else f"between {tell(low)} and {tell(high)}"
    return f"at most {tell(high)}" if low is None else f"at least {tell(low)}"


def begin(simulator: str | Path, text: str = "", function: str | None = None, budget: int = 40_000, seed: int = 0, claims: list | dict | None = None) -> dict[str, Any]:
    """From a simulator and a description to a plan. `ready` says whether an investigation can start."""
    if isinstance(budget, bool) or not isinstance(budget, int) or budget < 4000:
        raise ValueError("budget must be a whole number, 4000 or more")
    work = Beginning(Simulator(simulator, function), text, budget, seed, claims)
    if not work.call():
        return {"schema": SCHEMA, "ready": False, "simulator": {"file": str(work.sim.path), "function": work.sim.name}, "facts": work.plan.facts, "missing": work.plan.missing, "not_used": [], "plan": None, "runs": work.sim.calls, "first_look": None}
    work.facts()
    work.measure()
    aimed = work.goal()
    found = work.look() if aimed and not work.plan.missing else None
    work.order(found)
    return work.finish(found)


# ---------------------------------------------------------------- without a simulator

def outline(text: str) -> dict[str, Any]:
    """What a description says when there is no simulator yet: parts, properties, limits and goal, each with its words."""
    text = clean(text)
    flat = re.sub(r"\s+", " ", text)
    kinds, numbers, results = [], [], []
    made = re.search(r"\b(?:made (?:up )?of|built from|consists? of|composed of|(?:stack|series|chain|set|row|train|sequence) of)\s+(.+?)(?:[.;,]| each | with | whose | that )", flat, re.I)
    if made:
        kinds = [reader.stem(re.findall(r"[a-z]+", p, re.I)[-1]) for p in re.split(r",| and | or ", made[1]) if re.findall(r"[a-z]+", p, re.I)]
    noun = noun_of_parts(flat, set())
    kinds = list(dict.fromkeys([k for k in kinds if k not in reader.DULL] or ([noun] if noun else [])))
    for m in re.finditer(r"\b(?:each|every)(?: \w+)?,? (?:with|has|having|is described by|is defined by|needs)\s+(.+?)[.;]|\bwhose\s+(.+?)\s+(?:can|may|is|are|must)", flat, re.I):
        for p in re.split(r",| and | or ", m[1] or m[2]):
            words = re.findall(r"[a-z]+", re.split(r"\b(?:between|from|of|in|at|up)\b", p, maxsplit=1)[0], re.I)
            words = [w for w in words if w.lower() not in reader.DULL | {"own"} and reader.unit(w) is None]
            if words and len(words) <= 3 and not re.search(r"\d", " ".join(words)):
                numbers.append("_".join(reader.stem(w) for w in words))
    for pattern in (r"\b(?:maximi[sz]e|minimi[sz]e|(?:largest|smallest|highest|lowest|greatest|least|most))\s+(?:the |its )?([a-z]+(?: [a-z]+){0,2}?)(?= of | for | with | while | without | under | that | per | subject | and |[.,;]|$)",
                    r"\b(?:the|its|total) ([a-z]+(?: [a-z]+)?) (?:must|cannot|should|has to|may not|stays?|is limited)\b"):
        for m in re.finditer(pattern, flat, re.I):
            name = "_".join(reader.stem(w) for w in m[1].split() if w.lower() not in reader.DULL)
            if name and name not in numbers and name not in kinds:
                results.append(name)
    names = {n: {"role": r, "name": n, "words": None, "unit": None} for r, rows in (("output", results), ("number", numbers), ("kind", kinds)) for n in dict.fromkeys(rows)}
    read = reader.read(text, reader.Names(names))
    facts = [{"topic": "parts", "text": "Parts: " + ", ".join(kinds), "label": "said", "quote": made[0] if made else noun}] if kinds else []
    if numbers:
        facts.append({"topic": "parts", "text": "Each one has: " + ", ".join(dict.fromkeys(numbers)), "label": "said"})
    facts += [{"topic": "goal", "text": ("Largest " if g["way"] == "max" else "Smallest ") + g["names"][0], "label": "said", "quote": g["quote"], "name": g["names"][0], "way": g["way"]} for g in read["goals"] if g["names"]]
    facts += [{"topic": {"output": "rules", "number": "ranges", "kind": "parts"}[f["role"]], "text": f"{f['name']} {_range(f['low'], f['high'])}" + (f" {f['unit']}" if f["unit"] else ""), "label": "said", "quote": f["quote"], "name": f["name"], "low": f["low"], "high": f["high"]}
              for f in read["limits"]]
    missing = [{"topic": "simulator", "text": "There is no simulator, so nothing can be measured or searched", "add": "Fill in simulator.py with a known formula or program, and run this tool again with it", "names": []}]
    if not any(f["topic"] == "goal" for f in facts):
        missing.append({"topic": "goal", "text": "The text does not say what should be as large or as small as possible", "add": "Maximize the ....", "names": []})
    if not kinds or not numbers:
        missing.append({"topic": "parts", "text": "The text does not say what a design is made of", "add": "The design is made of ..., each with a ... and a ....", "names": []})
    missing += [{"topic": "rules", "text": f"A limit was read but {f['why']}: \"{f['quote']}\"", "add": None, "names": []} for f in read["unplaced"] if f["kind"] in ("most", "least", "range")]
    lists = ", ".join(f"{n}: list[float]" for n in dict.fromkeys(numbers)) or "parts: list"
    outs = ", ".join(f'"{n}": ...' for n in dict.fromkeys(results)) or '"result": ...'
    code = f'"""Fill in the physics. Every list has one value for each {kinds[0] if kinds else "part"}."""\n\n\ndef simulate({lists}):\n    raise NotImplementedError("write the formula or call your program")\n    return {{{outs}}}\n'
    return {"schema": SCHEMA, "ready": False, "simulator": None, "facts": facts, "missing": missing, "not_used": [{"quote": v["quote"], "why": "it sounds like a rule and was not understood"} for v in read["vague"]], "plan": None, "runs": 0,
            "first_look": None, "code": code}


# ---------------------------------------------------------------- report

def explain(r: dict[str, Any]) -> str:
    lines = ["# " + ("Ready to investigate" if r["ready"] else "Something is missing"), ""]
    if r["ready"]:
        lines += [f"**Question:** {r['plan']['question']}", ""]
    if r["missing"]:
        lines += ["## Missing", "", "These things cannot be known from what was given. Add the sentence to the description and run the tool again.", ""]
        for m in r["missing"]:
            lines.append(f"- {m['text']}." + (f"\n  Add: `{m['add']}`" if m["add"] else ""))
        lines.append("")
    titles = {"proposed": "Proposed by Arje: confirm it", "said": "Said in the description or in the simulator", "measured": "Measured by running the simulator"}
    for label, title in titles.items():
        rows = [f for f in r["facts"] if f["label"] == label]
        if rows:
            lines += ["## " + title, ""] + [f"- **{f['topic']}** {f['text']}." + (f" \"{f['quote']}\"" if f.get("quote") else "") for f in rows] + [""]
    if r["not_used"]:
        lines += ["## Read and not used", ""] + [f"- \"{n['quote']}\": {n['why']}." for n in r["not_used"]] + [""]
    if r["first_look"]:
        lines += ["## First look", "", f"Best simple design in {r['runs']} runs: score {tell(r['first_look']['score'])}, {r['first_look']['family']}. This is a quick look and not a result.", ""]
    return "\n".join(lines)


FIELD = '''"""Written by ufd_begin.py from plan.json. Run it from the folder of Arje: python tools/{tool}.py {file} --out ..."""
from pathlib import Path

try:
    import ufd_begin as begin
except ImportError:
    from tools import ufd_begin as begin

field = begin.load(Path(__file__).with_name("plan.json"))
problem = field["questions"][0]["problem"]
'''


def write(result: dict[str, Any], out: Path) -> None:
    out.mkdir(parents=True)
    code = result.pop("code", None)
    (out / "plan.json").write_text(json.dumps(result, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    (out / "begin.md").write_text(explain(result) + "\n", encoding="utf-8")
    if code:
        (out / "simulator.py").write_text(code, encoding="utf-8")
    if result["ready"]:
        (out / "field.py").write_text(FIELD.format(tool="ufd_investigate", file="field.py"), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("simulator", nargs="?", help="your own Python file. It is executed")
    parser.add_argument("--function", help="the function to use, if the file has several")
    parser.add_argument("--about", help="a text file with the description")
    parser.add_argument("--claims", help="a JSON file with what an agent read in the description. Every claim is checked against the text")
    parser.add_argument("--out", required=True, help="a new folder")
    parser.add_argument("--budget", type=int, default=40_000, help="runs of the simulator for the first look")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    try:
        if Path(args.out).exists():
            raise ValueError(f"{args.out} exists already")
        text = Path(args.about).read_text(encoding="utf-8") if args.about else ""
        if not args.simulator and not text.strip():
            raise ValueError("give a simulator, a description or both")
        result = begin(args.simulator, text, args.function, args.budget, args.seed, json.loads(Path(args.claims).read_text(encoding="utf-8")) if args.claims else None) if args.simulator else outline(text)
        write(result, Path(args.out))
        print(explain(result))
        return 0 if result["ready"] else 1
    except (OSError, ValueError, SyntaxError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
