#!/usr/bin/env python3
"""Read goals, limits, ranges and counts from a plain English description. Every fact keeps the words it comes from.

A library for ufd_begin. It reads by fixed rules and does not guess: a number or a rule that it cannot place is returned as such.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

# ------------------------------------------------------------------ units

BASE = {  # symbol: (factor in SI, dimensions as kg m s A K, plus other counters)
    "kg": (1, {"kg": 1}), "g": (1e-3, {"kg": 1}), "mg": (1e-6, {"kg": 1}), "t": (1e3, {"kg": 1}), "tonne": (1e3, {"kg": 1}), "tonnes": (1e3, {"kg": 1}),
    "m": (1, {"m": 1}), "cm": (1e-2, {"m": 1}), "mm": (1e-3, {"m": 1}), "um": (1e-6, {"m": 1}), "µm": (1e-6, {"m": 1}), "nm": (1e-9, {"m": 1}), "km": (1e3, {"m": 1}),
    "s": (1, {"s": 1}), "ms": (1e-3, {"s": 1}), "us": (1e-6, {"s": 1}), "ns": (1e-9, {"s": 1}), "min": (60, {"s": 1}), "h": (3600, {"s": 1}), "day": (86400, {"s": 1}),
    "N": (1, {"kg": 1, "m": 1, "s": -2}), "kN": (1e3, {"kg": 1, "m": 1, "s": -2}), "MN": (1e6, {"kg": 1, "m": 1, "s": -2}),
    "Pa": (1, {"kg": 1, "m": -1, "s": -2}), "kPa": (1e3, {"kg": 1, "m": -1, "s": -2}), "MPa": (1e6, {"kg": 1, "m": -1, "s": -2}), "GPa": (1e9, {"kg": 1, "m": -1, "s": -2}),
    "Nm": (1, {"kg": 1, "m": 2, "s": -2}), "kNm": (1e3, {"kg": 1, "m": 2, "s": -2}), "MNm": (1e6, {"kg": 1, "m": 2, "s": -2}), "dioptre": (1, {"m": -1}),
    "bar": (1e5, {"kg": 1, "m": -1, "s": -2}), "J": (1, {"kg": 1, "m": 2, "s": -2}), "kJ": (1e3, {"kg": 1, "m": 2, "s": -2}), "MJ": (1e6, {"kg": 1, "m": 2, "s": -2}),
    "kWh": (3.6e6, {"kg": 1, "m": 2, "s": -2}), "mW": (1e-3, {"kg": 1, "m": 2, "s": -3}), "W": (1, {"kg": 1, "m": 2, "s": -3}), "kW": (1e3, {"kg": 1, "m": 2, "s": -3}),
    "MW": (1e6, {"kg": 1, "m": 2, "s": -3}), "V": (1, {"kg": 1, "m": 2, "s": -3, "A": -1}), "kV": (1e3, {"kg": 1, "m": 2, "s": -3, "A": -1}), "mV": (1e-3, {"kg": 1, "m": 2, "s": -3, "A": -1}),
    "A": (1, {"A": 1}), "mA": (1e-3, {"A": 1}), "kA": (1e3, {"A": 1}), "T": (1, {"kg": 1, "s": -2, "A": -1}), "mT": (1e-3, {"kg": 1, "s": -2, "A": -1}),
    "ohm": (1, {"kg": 1, "m": 2, "s": -3, "A": -2}), "F": (1, {"kg": -1, "m": -2, "s": 4, "A": 2}), "uF": (1e-6, {"kg": -1, "m": -2, "s": 4, "A": 2}),
    "nF": (1e-9, {"kg": -1, "m": -2, "s": 4, "A": 2}), "pF": (1e-12, {"kg": -1, "m": -2, "s": 4, "A": 2}), "H": (1, {"kg": 1, "m": 2, "s": -2, "A": -2}),
    "mH": (1e-3, {"kg": 1, "m": 2, "s": -2, "A": -2}), "uH": (1e-6, {"kg": 1, "m": 2, "s": -2, "A": -2}), "K": (1, {"K": 1}),
    "Hz": (1, {"s": -1}), "kHz": (1e3, {"s": -1}), "MHz": (1e6, {"s": -1}), "GHz": (1e9, {"s": -1}), "rpm": (1 / 60, {"s": -1}),
    "L": (1e-3, {"m": 3}), "l": (1e-3, {"m": 3}), "mL": (1e-6, {"m": 3}), "ml": (1e-6, {"m": 3}), "ha": (1e4, {"m": 2}),
    "rad": (1, {"angle": 1}), "deg": (0.017453292519943295, {"angle": 1}), "°": (0.017453292519943295, {"angle": 1}),
    "%": (0.01, {}), "percent": (0.01, {}), "dB": (1, {"dB": 1}), "°C": (1, {"celsius": 1}), "degC": (1, {"celsius": 1}), "eur": (1, {"eur": 1}), "€": (1, {"eur": 1}),
    "$": (1, {"usd": 1}), "usd": (1, {"usd": 1}), "wavelength": (1, {"wavelength": 1}),
}
WORDS = {"kilogram": "kg", "gram": "g", "milligram": "mg", "metre": "m", "meter": "m", "centimetre": "cm", "centimeter": "cm", "millimetre": "mm", "millimeter": "mm",
         "micrometre": "um", "micrometer": "um", "micron": "um", "nanometre": "nm", "nanometer": "nm", "kilometre": "km", "kilometer": "km", "second": "s", "millisecond": "ms",
         "microsecond": "us", "minute": "min", "hour": "h", "hr": "h", "day": "day", "newton": "N", "kilonewton": "kN", "pascal": "Pa", "kilopascal": "kPa", "megapascal": "MPa", "joule": "J",
         "kilojoule": "kJ", "watt": "W", "kilowatt": "kW", "megawatt": "MW", "volt": "V", "amp": "A", "ampere": "A", "milliamp": "mA", "tesla": "T", "millitesla": "mT", "kelvin": "K",
         "hertz": "Hz", "litre": "L", "liter": "L", "radian": "rad", "degree": "deg", "euro": "eur", "dollar": "usd", "wavelength": "wavelength", "ton": "t", "decibel": "dB",
         "celsius": "°C", "centigrade": "°C", "hectare": "ha", "farad": "F", "henry": "H", "ohm": "ohm", "diopter": "dioptre", "dioptre": "dioptre"}
UNIT = r"(?:°C|1/[A-Za-z]+|Pa s\b|N m\b|A s\b|[Dd]egrees? (?:[Cc]elsius|C\b)|(?:[Ss]quare|[Cc]ubic) [a-z]+|[A-Za-zµ°Ω%€$]+)(?:\s?(?:\^|\*\*)\s?-?\d|[²³]|[234](?!\d|\.\d))?(?:\s?[/·*]\s?\(?[A-Za-zµ°]+(?:(?:\^|\*\*)-?\d|[²³]|[234](?!\d|\.\d))?\)?|\sper\s(?:square |cubic )?[a-z]+)*"


PREFIXES = {"nano": 1e-9, "micro": 1e-6, "milli": 1e-3, "centi": 1e-2, "kilo": 1e3, "mega": 1e6, "giga": 1e9}


def _prefixed(word: str) -> str:
    """"milliohm" and "microfarads", written as words, become units."""
    low = word.lower()
    for name, factor in PREFIXES.items():
        rest = low[len(name):]
        if low.startswith(name) and rest:
            base = next((b for b in (rest, rest.rstrip("s")) if b in WORDS or b in ("ohm", "rad", "bar")), None)
            symbol = WORDS.get(base, base) if base else None
            if symbol:
                BASE.setdefault(low, (BASE[symbol][0] * factor, BASE[symbol][1]))
                return low
    return word


def unit(text: str | None) -> tuple[float, dict] | None:
    """The factor and dimensions of a unit, or None if it is not one that is known."""
    if not text:
        return None
    text = re.sub(r"\bsquare (\w+)", r"\1^2", re.sub(r"\bcubic (\w+)", r"\1^3", text.strip(), flags=re.I), flags=re.I).replace("²", "^2").replace("³", "^3").replace("**", "^").replace("·", "*").replace(" per ", "/")
    text = re.sub(r"\b(Pa|N|A) (s|m)\b", r"\1*\2", text)
    text = re.sub(r"\bdegrees? (?:celsius|centigrade|C)\b|\bdeg C\b", "°C", text, flags=re.I)
    text = re.sub(r"^per ", "1/", text, flags=re.I)
    if text in ("1", "-", "dimensionless", "unitless", "none"):
        return 1.0, {}
    factor, dims, sign = 1.0, {}, 1
    for piece in re.split(r"([/*])", re.sub(r"[()\s]", "", text)):
        if piece in ("/", "*"):
            sign = -1 if piece == "/" else sign
            continue
        if piece == "1":
            continue
        found = re.fullmatch(r"([A-Za-zµ°Ω%€$]+?)\^?(-?\d)?", piece)
        if not found:
            return None
        symbol = found[1].replace("Ω", "ohm")
        if symbol not in BASE:
            symbol = WORDS.get(symbol.lower(), WORDS.get(symbol.lower().rstrip("s"), symbol))
        if symbol not in BASE:
            symbol = _prefixed(symbol)
        if symbol not in BASE:
            return None
        power = sign * int(found[2] or 1)
        factor *= BASE[symbol][0] ** power
        for d, p in BASE[symbol][1].items():
            dims[d] = dims.get(d, 0) + p * power
    return factor, {d: p for d, p in dims.items() if p}


def convert(value: float, theirs: str | None, ours: str | None) -> tuple[float | None, str]:
    """A value of the text in the unit of the simulator. The first item is None if that cannot be known."""
    a, b = unit(theirs), unit(ours)
    if a is None:  # no unit in the text: it is read in the unit of the simulator
        return value, ""
    if b is None and theirs.strip().lower().rstrip("s") in ("wavelength", "eur", "euro", "€", "$", "usd", "dollar", "db", "decibel"):  # written in only one way
        return value, ""
    if b is None:
        return None, f"the text gives it in {theirs} and the simulator does not say its unit"
    if a[1] != b[1]:
        if {tuple(a[1]), tuple(b[1])} == {("celsius",), ("K",)}:
            return value + (273.15 if "celsius" in a[1] else -273.15), ""
        return None, f"the text gives it in {theirs} and the simulator in {ours}"
    return float(f"{value * a[0] / b[0]:.12g}"), ""


# ------------------------------------------------------------------ words and names

IRREGULAR = {"radii": "radius", "indices": "index", "axes": "axis", "masses": "mass", "losses": "loss", "maximum": "max", "maximal": "max", "largest": "max", "highest": "max", "peak": "max",
             "greatest": "max", "minimum": "min", "minimal": "min", "smallest": "min", "lowest": "min", "worst": "worst", "average": "mean", "overall": "total", "whole": "total", "combined": "total",
             "temp": "temperature", "freq": "frequency", "efficiencies": "efficiency", "pos": "position", "num": "number", "diam": "diameter", "vol": "volume", "vel": "velocity"}
QUALIFIERS = {"max", "min", "total", "mean", "tip", "net", "worst"}
DULL = {"the", "a", "an", "of", "in", "at", "to", "per", "for", "and", "or", "with", "by", "on", "is", "be", "value", "number", "list", "each", "from", "its", "it", "one", "all", "that", "over", "unit", "sum"}
SYNONYMS = [{"mass", "weight", "weigh"}, {"cost", "price", "expense", "budget", "spend", "spending"}, {"deflection", "sag", "displacement"}, {"thickness", "thick"}, {"speed", "velocity"}, {"position", "place", "location"},
            {"stiffness", "rigidity"}, {"power", "wattage"}, {"field", "induction"}, {"loss", "losses"}, {"material", "volume"}, {"height", "depth"}, {"time", "duration"}, {"quantity", "amount"}]
ADJECTIVES = {"thick": "thickness", "long": "length", "tall": "height", "high": "height", "wide": "width", "heavy": "mass", "deep": "depth", "hot": "temperature", "apart": "gap", "across": "diameter"}
LESS = {"lower", "less", "fewer", "smaller", "thinner", "lighter", "shorter", "narrower", "cooler", "colder", "slower", "cheaper", "closer", "earlier", "weaker", "shallower"}
COMPARATIVES = {"thicker": ("thickness",), "thinner": ("thickness",), "hotter": ("temperature",), "cooler": ("temperature",), "colder": ("temperature",), "warmer": ("temperature",), "heavier": ("mass", "weight"),
                "lighter": ("mass", "weight"), "longer": ("length", "time", "duration"), "shorter": ("length", "time", "duration"), "wider": ("width", "diameter"), "narrower": ("width", "gap"), "taller": ("height",),
                "deeper": ("depth",), "faster": ("speed", "velocity"), "slower": ("speed", "velocity"), "cheaper": ("cost", "price"), "closer": ("gap", "spacing", "distance", "separation"), "dearer": ("cost", "price")}
KNOWN_UNITS = {k.lower() for k in BASE if len(k) > 1} | set(WORDS)


def stem(word: str) -> str:
    w = word.lower()
    if w in IRREGULAR:
        return IRREGULAR[w]
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith(("sses", "ches", "shes", "xes")):
        return w[:-2]
    return w[:-1] if w.endswith("s") and not w.endswith(("ss", "us", "is")) and len(w) > 2 else w


def pieces(name: str) -> tuple[str, ...]:
    """tipDeflection_mm -> (tip, deflection)."""
    rows = [p for p in re.split(r"[^A-Za-z]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", name)) if p]
    if len(rows) > 1 and unit(rows[-1]) and (rows[-1].lower() in KNOWN_UNITS or len(rows[-1]) <= 2):
        rows = rows[:-1]
    return tuple(stem(p) for p in rows)


def _family(a: str, b: str) -> bool:
    same = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return same >= 5 and same >= 0.6 * max(len(a), len(b))


class Names:
    """The names of the simulator, and the ways in which a text can call them."""

    def __init__(self, names: dict[str, dict]):
        self.names, ways = names, {}

        def add(words, name, weight):
            if words and names[name]["role"] == "kind" or words and not all(w in DULL or w in QUALIFIERS for w in words):
                row = ways.setdefault(tuple(words), {})
                row[name] = max(weight, row.get(name, 0))
        for name, about in names.items():
            full = pieces(about.get("name", name))
            plain = tuple(w for w in full if w not in QUALIFIERS)
            add(full, name, 4)
            add(plain, name, 3)
            heads = [plain[-1:]] if plain else []
            for w in plain:
                add((w,), name, 2 if (w,) in heads else 1.5)
            said = tuple(stem(w) for w in re.findall(r"[A-Za-z]+", re.split(r"[,.;:(\[]| in | from | between ", about.get("words") or "")[0]))
            said = tuple(w for w in said if w not in ("the", "a", "an", "each", "of"))
            if len(said) <= 5:
                add(said, name, 2.5)
                add(tuple(w for w in said if w not in QUALIFIERS), name, 2.2)
                for w in said[:3]:
                    add((w,), name, 1.2)
            for group in SYNONYMS:
                for w in set(full[-1:]) & group:
                    for other in group - {w}:
                        add((other,), name, 1)
        self.ways, self.longest = ways, max(map(len, ways), default=0)

    def find(self, text: str) -> list[dict]:
        """Mentions in order. More than one name means that the text is ambiguous."""
        words = [(stem(m[0]), m.start(), m.end()) for m in re.finditer(r"[A-Za-z]+(?:_[A-Za-z]+)*", text)]
        flat = []
        for w, a, b in words:
            if "_" in w:  # the exact name of the simulator
                exact = [n for n in self.names if n.lower() == text[a:b].lower()]
                if exact:
                    flat.append((None, a, b, exact))
                    continue
            flat.append((w, a, b, None))
        out, i = [], 0
        while i < len(flat):
            if flat[i][3]:
                out.append({"names": flat[i][3], "start": flat[i][1], "end": flat[i][2]})
                i += 1
                continue
            step, w = 1, flat[i][0]
            if (w,) not in self.ways and len(w) >= 5:  # efficient and efficiency, stiff and stiffness
                near = {n for (t, *more) in self.ways if not more for n in self.ways[(t,)] if _family(w, t)}
                if near and not any(tuple(r[0] for r in flat[i:i + n]) in self.ways for n in range(2, self.longest + 1)):
                    out.append({"names": sorted(near), "start": flat[i][1], "end": flat[i][2], "total": any(x == "total" for x, *_ in flat[max(0, i - 3):i])})
                    i += 1
                    continue
            for n in range(self.longest, 0, -1):
                rows = flat[i:i + n]
                bare = [w for w, *_ in flat[i:i + n + 2] if w not in ("of", "the", "a")]
                if len(rows) == n and tuple(r[0] for r in rows) in self.ways:
                    found = self.ways[tuple(r[0] for r in rows)]
                elif n > 1 and len(bare) >= n and rows[0][0] not in ("of", "the", "a") and tuple(bare[:n]) in self.ways:  # "temperature of the wall" and "wall temperature"
                    found, rows = self.ways[tuple(bare[:n])], flat[i:i + n]
                else:
                    continue
                top = max(found.values())
                names = [k for k, v in found.items() if v == top]
                total = any(w == "total" for w, *_ in flat[max(0, i - 3):i])
                if len(names) > 1 and total:
                    names = [k for k in names if "total" in pieces(k)] or names
                out.append({"names": names, "start": rows[0][1], "end": rows[-1][2], "total": total or any(r[0] == "total" for r in rows)})
                step = n
                break
            i += step
        return out


# ------------------------------------------------------------------ sentences

COUNTS = {w: i + 1 for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split())}
NUMBER = re.compile(r"(?<![\w.])(?:(?<![\d)])[-+−])?(?:\d{1,3}(?:,\d{3})+|\d+)?(?:\.\d+)?(?<=\d)(?:[eE][-+]?\d+)?(?:\s?[x×*]\s?10\s?\^?\s?([-+−]?\d+))?(?![\w]*\d)|\b(?:" + "|".join(COUNTS) + r")\b", re.I)
MOST = r"at most|exceeds?|exceeding|go(?:es)? (?:over|above)|rises? above|up to|below|under|" \
       r"max(?:imum)?(?: of| is|:)?|(?:is |are )?limited to|within|<=|≤|<|capped at|upper limit of|budget of|budget is"
LEAST = r"at least|above|over|beyond|min(?:imum)?(?: of| is|:)?|>=|≥|>|reach(?:es)?|lower limit of|falls? below|drops? below"
EXACT = r"exactly|equals?(?: to)?|fixed (?:at|to)|set (?:at|to)|kept at|held at|=|\bis\b|\bare\b|\bof\b|:|weighs|measures|\bat\b|carries|add(?:s)? up to|sums? to"
COMPARE = re.compile(rf"\b(?P<than>(?:\w+er|less|more) than)\b|(?P<most>{MOST})|(?P<least>{LEAST})|(?P<exact>{EXACT})", re.I)
NOT = re.compile(r"\b(?:not|no|none|never|nothing|neither|cannot|can't|mustn't|shouldn't|won't|don't|nor|without)\b[^,;]*$", re.I)
UNDONE = re.compile(r"[^,;.\d]{0,40}?\b(?:cannot|can't|not (?:possible|allowed|acceptable|permitted|feasible)|impossible|forbidden|kills?|destroys?|fails?|breaks?|damages?|ruins?|cracks?|melts?|unacceptable|out of the question|no use|no good|useless|worthless|not enough|too (?:little|much|few|many))\b", re.I)
BAD = re.compile(r"\b(?:kills?|dies|destroy(?:s|ed)|fails?|breaks?|damaged?|ruins?|cracks?|melts?|burns?|collapses?|useless|impossible|forbidden|unsafe|dangerous)\b[^,;]*$", re.I)
AFTER = re.compile(r"\s*,?\s*(?:(or (?:less|fewer|below|lower|smaller|shorter|thinner)|at (?:the )?most|max(?:imum)?\b)|(or (?:more|above|higher|larger|longer|thicker)|at (?:the )?least|min(?:imum)?\b))", re.I)
MUST = re.compile(r"\b(?:must|cannot|can't|never|should|shall|not allowed|forbidden|has to|have to|needs? to|may not|no more|limit(?:ed|s)?|requir\w+)\b", re.I)
CAN = r"(?:possible|(?:we|you|it|they|i|one) (?:possibly )?can)"
UP = rf"maximi[sz]es?|maximi[sz]ing|as (?:large|high|great|big|strong|long|much|many|fast|efficient|uniform|deep|far) as {CAN}|increase|raise"
DOWN = rf"minimi[sz]es?|minimi[sz]ing|as (?:small|low|little|light|cheap|short|few|slow|thin|quiet|cool) as {CAN}|reduce|lower"
VERBS = re.compile(rf"\b(?:(?P<up>{UP}|the (?:higher|larger|greater|bigger) the better)|(?P<down>{DOWN}|the (?:lower|smaller|less) the better))\b", re.I)
AMOUNT = re.compile(rf"\bas (?:(?P<up>much|many|high|large|great)|(?P<down>little|few|low|small)) (?:an? )?((?:\w+ ){{1,4}}?)as {CAN}", re.I)
SUPER = re.compile(r"\b(?:(?P<up>most|largest|highest|greatest|biggest|best|maximum|strongest)|(?P<down>least|smallest|lowest|minimum|weakest))\b", re.I)
SINGLE = {"lightest": (("mass", "weight"), "min"), "cheapest": (("cost", "price"), "min"), "stiffest": (("stiffness",), "max"), "fastest": (("time", "duration"), "min"), "quickest": (("time", "duration"), "min"),
          "strongest": (("strength", "load", "field", "force"), "max"), "shortest": (("length", "distance", "time"), "min"), "quietest": (("noise",), "min"), "longest": (("length", "range", "distance"), "max"),
          "heaviest": (("load", "mass", "payload"), "max"), "coolest": (("temperature",), "min"), "smallest": (("size", "volume", "area"), "min")}
STOP = re.compile(r"[,;:.]| (?:while|with|for|subject|without|under|using|keeping|that|which|when|given|per|but|so|if|as long|provided|in order|and keep|at the same|by) ", re.I)
SAME = re.compile(r"\b(?:for|with|at|using|keeping|holding|of|on)\s+(?:the|a|an)?\s*(?:same|fixed|given|constant|equal|certain)\s+(?:amount of\s+|total\s+)?|\bper (?:unit (?:of )?)?", re.I)
CHOOSE = re.compile(r"\b(?:choose|vary|change|pick|adjust|decide|select|free to|tune|designer sets)\b", re.I)


def sentences(text: str) -> list[str]:
    text = re.sub(r"\be\.g\.|\bi\.e\.|\bapprox\.", lambda m: m[0].replace(".", ""), text)
    rows = re.split(r"\n\s*\n|\n\s*(?:[-*•]|\d+[.)])\s+|(?<=[.!?;])\s+", text)
    return [re.sub(r"\s+", " ", r).strip() for r in rows if r.strip()]


def number(found: re.Match) -> float:
    text = found[0].lower().replace("−", "-")
    if text in COUNTS:
        return float(COUNTS[text])
    text = text.replace(",", "")
    if found[1]:
        return float(re.split(r"\s?[x×*]", text)[0]) * 10.0 ** int(found[1].replace("−", "-"))
    return float(text)


SCALE = {"thousand": 1e3, "million": 1e6, "billion": 1e9}


def numbers(sentence: str) -> list[dict]:
    rows = []
    for m in NUMBER.finditer(sentence):
        if not m[0].strip("+- "):
            continue
        scale = re.match(r"\s(thousand|million|billion)\b", sentence[m.end():], re.I)
        name, end = None, m.end() + (scale.end() if scale else 0)
        after = re.match(r"\s?-?(per [a-z]+|" + UNIT + ")", sentence[end:])
        if after:
            text = after[1]
            while text and unit(text) is None:  # "kg of", "m/s and": drop the end until it is a unit
                shorter = re.sub(r"(?:\s?[/·*]\s?|\sper\s|\s)?[^\s/·*]+$", "", text)
                text = shorter if shorter != text else ""
            whole = not text or not re.match(r"[A-Za-z]", sentence[end + after.start(1) + len(text):] or " ")
            if text and whole and text not in ("a", "at", "in"):
                name, end = text, end + after.start(1) + len(text)
        rows.append({"value": number(m) * (SCALE[scale[1].lower()] if scale else 1), "word": m[0].lower() in COUNTS and not scale, "start": m.start(), "end": end, "unit": name})
        if sentence[:m.start()].endswith(("$", "€")):
            rows[-1]["unit"] = sentence[m.start() - 1]
    return rows


def read(text: str, names: Names, goals: bool = True) -> dict[str, list[dict]]:
    """Goals, limits, ranges, exact values and counts, each with its words. `unplaced` and `vague` say what was not understood."""
    out: dict[str, list[dict]] = {k: [] for k in ("goals", "limits", "same", "chosen", "unplaced", "vague")}
    for sentence in sentences(text):
        mentions, rows = names.find(sentence), numbers(sentence)
        roles = {n: a["role"] for n, a in names.names.items()}
        taken, last_end, last_subject = set(), 0, None
        limited = set()
        used = False
        for k, row in enumerate(rows):
            if k in taken:
                continue
            before, low, high, kind = sentence[last_end:row["start"]], None, None, None
            following = rows[k + 1] if k + 1 < len(rows) else None
            joint = sentence[row["end"]:following["start"]].strip().lower() if following else None
            compare = list(COMPARE.finditer(before))
            start = row["start"]
            between = re.search(r"\b(?:between|from|range(?:s|d)?(?: of| from)?|in|within)\s*[\[(]?$", before.rstrip() + "", re.I)
            if following and (joint in ("to", "–", "-", "—") or (joint in ("and", ",") and between and "between" in between[0].lower()) or (joint == "," and before.rstrip().endswith("["))):
                low, high, kind = row["value"], following["value"], "range"
                name, end = following["unit"] or row["unit"], following["end"]
                if row["unit"] and following["unit"] and row["unit"] != following["unit"]:
                    changed, _ = convert(low, row["unit"], following["unit"])
                    low = low if changed is None else changed
                taken.add(k + 1)
                start = last_end + between.start() if between else start
            else:
                name, end, tail = row["unit"], row["end"], AFTER.match(sentence[row["end"]:])
                if tail:
                    kind = "most" if tail[1] else "least"
                elif compare:
                    word = compare[-1]
                    kind, start = word.lastgroup, last_end + word.start()
                    text_of = word[0].lower()
                    negated = NOT.search(before[:word.start()])
                    if kind == "than":
                        kind = "most" if text_of.split()[0] in LESS else "least"
                    if re.search(r"exceed|go(es)? (over|above)|rises? above", text_of):
                        kind, negated = "most" if negated or not MUST.search(before) and re.search(r"\b(?:when|if|once|whenever|as soon as)\b", before, re.I) else "least", None
                    elif re.search(r"falls? below|drops? below", text_of):
                        kind, negated = "least", None
                    if negated and kind in ("most", "least"):
                        kind = "least" if kind == "most" else "most"
                    if kind in ("most", "least") and not negated and not MUST.search(before) and re.search(r"than|below|under|above|over|beyond", text_of) and (UNDONE.match(sentence[row["end"]:]) or BAD.search(before[:word.start()])):
                        kind = "least" if kind == "most" else "most"  # "less than 1 mm cannot be made"
                else:
                    kind = "plain"
                if kind in ("exact", "plain") and re.search(r"\bbudget\b|\bspend", before + sentence[row["end"]:row["end"] + 12], re.I):
                    kind = "most"
                if kind == "most":
                    high = row["value"]
                elif kind == "least":
                    low = row["value"]
                else:
                    low = high = row["value"]
            # who is it about?
            earlier = [m for m in mentions if last_end <= m["start"] and m["end"] <= row["start"]]
            next_start = next((r["start"] for j, r in enumerate(rows) if j > k and j not in taken), len(sentence))
            tail_text = sentence[end:next_start]
            word = re.match(r"[\s-]*([a-z]+)\b", tail_text)
            adjective = word and word[1] in ADJECTIVES and next((n for n in names.names if ADJECTIVES[word[1]] in pieces(names.names[n].get("name", n))), None)
            close = next((m for m in mentions if m["start"] >= end and m["end"] <= next_start and re.fullmatch(r"[\s-]*(?:of |in |for |to )?(?:the |a |total |more |different |such |identical |equal |separate |\w+ )?", sentence[end:m["start"]])), None)
            is_kind = lambda m: m is not None and all(roles[n] == "kind" for n in m["names"])  # noqa: E731
            subject = ([m for m in earlier if not is_kind(m)] or earlier or [None])[-1]
            if adjective:
                subject = {"names": [n for n in names.names if ADJECTIVES[word[1]] in pieces(names.names[n].get("name", n))], "start": end, "end": end, "total": bool(re.search(r"\b(?:total|altogether|together)\b", sentence[last_end:next_start], re.I))}
            elif is_kind(close) and name is None:
                subject = close
            elif close and (subject is None or is_kind(subject)) and not is_kind(close):
                subject = close
            elif subject is None and last_subject and re.search(r"\b(?:and|but|or)\b|,", before):
                subject = last_subject
            if is_kind(subject) and (name is not None or subject is not close) and not (subject["end"] <= row["start"] and re.search(r"number of|count of", before)):
                subject = None  # a kind of part can be counted, not measured
            quote, by = sentence, None
            meant = re.search(r"\b(\w+er) than\W*$", before, re.I)
            if meant and meant[1].lower() in COMPARATIVES and (subject is None or is_kind(subject)):
                able = [n for n in names.names if set(pieces(names.names[n].get("name", n))) & set(COMPARATIVES[meant[1].lower()]) and roles[n] != "kind"]
                if able:
                    subject = {"names": able, "start": row["start"], "end": row["start"], "total": False}
            # the unit says what the number can be about
            size = unit(name)
            if size and size[1]:
                def suits(n):
                    own = unit(names.names[n].get("unit"))
                    return own is None or own[1] == size[1] or {tuple(own[1]), tuple(size[1])} == {("celsius",), ("K",)}
                if subject and not is_kind(subject) and not any(suits(n) for n in subject["names"]):
                    others = [m for m in mentions if any(suits(n) and unit(names.names[n].get("unit")) for n in m["names"])]
                    subject = others[0] if len(others) == 1 else None
                    if subject is None:
                        by = "the unit"
                elif subject and len(subject["names"]) > 1:
                    subject = subject | {"names": [n for n in subject["names"] if suits(n)]}
                if subject is None or is_kind(subject):
                    same = [n for n in names.names if roles[n] != "kind" and unit(names.names[n].get("unit")) and suits(n)]
                    if len(same) == 1 and (kind in ("most", "least", "range") or roles[same[0]] == "setting"):
                        subject, by = {"names": same, "start": row["start"], "end": row["start"], "total": False}, "the unit"
            fact = {"kind": kind, "low": low, "high": high, "unit": name, "quote": quote} | ({"by": by} if by else {})
            if row["word"] and row["value"] == 1 and not is_kind(subject):
                continue  # "one" is seldom a number
            if row["word"] and not is_kind(subject) and kind == "plain":
                continue
            if subject and k and not is_kind(subject) and subject["start"] >= row["start"] and re.match(r"\W*(?:but|and|or|to|nor)?\b", before):  # "at least 1 mm but not more than 4 mm thick"
                for u in [u for u in out["unplaced"] if u["quote"] == sentence and u["kind"] in ("most", "least") and "names" not in u and (unit(u["unit"]) or (0, 0))[1] == (unit(name) or (0, 0))[1]]:
                    if len(subject["names"]) == 1:
                        out["unplaced"].remove(u)
                        one = subject["names"][0]
                        out["limits"].append({q: v for q, v in u.items() if q != "why"} | {"name": one, "role": roles[one], "each": bool(re.search(r"\b(?:each|every|any|no)\b", sentence, re.I)), "total": subject.get("total", False)})
            last_end, last_subject = end, subject or last_subject
            if subject and len(subject["names"]) > 1:  # the same word for a result and for a property of each part
                each = re.search(r"\b(?:each|every|any|individual)\b", sentence[:row["start"]], re.I)
                wanted = "number" if each else "output" if subject.get("total") else None
                rows_ = [n for n in subject["names"] if roles[n] == wanted]
                subject = subject | {"names": rows_} if len(rows_) == 1 else subject
            if subject is None:
                out["unplaced"].append(fact | {"why": "no name of the simulator is near it"})
            elif len(subject["names"]) > 1:
                out["unplaced"].append(fact | {"why": "it could be " + " or ".join(subject["names"]), "names": subject["names"]})
            else:
                used = True
                name = subject["names"][0]
                limited.add(name)
                near = sentence[max(0, subject["start"] - 30):next_start]
                fact |= {"name": name, "role": roles[name], "each": bool(re.search(r"\b(?:each|every|any|individual|all|no)\b", sentence[:row["start"]], re.I)),
                         "total": subject.get("total", False) or bool(re.search(r"\b(?:total|altogether|together|combined|overall|sum of|add(?:s)? up|sums? to)\b", near, re.I))}
                out["limits"].append(fact)
        for m in re.finditer(r"(?:not|never) (?:be |become |go )?negative|must be positive|non-negative|only positive", sentence, re.I):
            near = [x for x in mentions if x["end"] <= m.start()] or mentions
            if near and len(near[-1]["names"]) == 1:
                name = near[-1]["names"][0]
                out["limits"].append({"kind": "least", "low": 0.0, "high": None, "unit": None, "quote": sentence, "name": name, "role": roles[name], "each": True, "total": False})
                used = True
        if goals:
            found = _goal(sentence, mentions, roles, limited, names)
            out["goals"] += found
            same = []
            for m in SAME.finditer(sentence):
                near = next((x for x in mentions if x["start"] >= m.end() - 1 and x["start"] <= m.end() + 12), None)
                if near and not set(near["names"]) & limited and all(roles[n] in ("output", "number") for n in near["names"]) and not (found and near["names"] == found[0]["names"]):
                    same.append({"names": near["names"], "quote": sentence})
            out["same"] += same
            if CHOOSE.search(sentence):
                out["chosen"] += [{"names": m["names"], "quote": sentence} for m in mentions if m["start"] > CHOOSE.search(sentence).start()]
            if MUST.search(sentence) and not (used or found or same) and not CHOOSE.search(sentence):
                if not any(u["quote"] == sentence for u in out["unplaced"]):
                    out["vague"].append({"quote": sentence, "names": sorted({n for m in mentions for n in m["names"] if roles[n] == "output"})})
    return out


def _goal(sentence, mentions, roles, limited, names) -> list[dict]:
    """What the sentence wants to be as large or as small as possible."""
    rows = []
    outputs = [m for m in mentions if any(roles[n] == "output" for n in m["names"])]

    def add(m, way, strong):
        found = [n for n in m["names"] if roles[n] == "output"]
        if not (set(found) & limited and not strong):
            rows.append({"names": found, "way": way, "strong": strong, "quote": sentence})
    for m in VERBS.finditer(sentence):
        way = "max" if m["up"] else "min"
        if re.search(r"possible|better| can$", m[0], re.I):
            near = [x for x in outputs if x["end"] <= m.start()][-1:]
        else:
            rest = sentence[m.end():]
            stop = STOP.search(rest, 4)
            near = [x for x in outputs if m.end() <= x["start"] < m.end() + (stop.start() if stop else len(rest))][:1]
        if near:
            add(near[0], way, True)
        elif not re.match(r"(?:increase|raise|reduce|lower)", m[0], re.I):
            rows.append({"names": [], "way": way, "strong": True, "quote": sentence})
    for m in AMOUNT.finditer(sentence):
        near = [x for x in outputs if m.start() <= x["start"] < m.end()][:1]
        if near:
            add(near[0], "max" if m["up"] else "min", True)
    if rows:
        return [r for r in rows if r["names"]][:1] or rows[:1]
    for m in SUPER.finditer(sentence):
        near = [x for x in outputs if m.start() <= x["start"] <= m.end() + 30 and not STOP.search(sentence[m.end():x["start"]])][:1]
        if near and (not MUST.search(sentence) or re.search(r"\b(?:want|find|need|goal|aim|objective|look)", sentence, re.I)) and not re.search(r"\bat (?:the )?(?:most|least)$", sentence[:m.end()], re.I):
            bad = m[0].lower() == "best" and set(pieces(near[0]["names"][0])) & {"cost", "price", "mass", "weight", "loss", "error", "time", "noise"}
            add(near[0], "max" if m["up"] and not bad else "min", False)
    for m in re.finditer(r"[a-z]+est\b", sentence, re.I):
        words, way = SINGLE.get(m[0].lower(), ((), ""))
        found = [n for w in words for n, r in roles.items() if r == "output" and w in pieces(n)]
        if found and not rows:
            found = [n for n in found if any(w in pieces(n) for w in words[:1])] or found
            rows.append({"names": found, "way": way, "strong": False, "quote": sentence})
    return rows[:1]


# ------------------------------------------------------------------ the plain form

FILLER = set("""the a an each every any all has have having is are be must may can cannot not to should of total overall between and from up with its it stay stays kept keep at for than more less same
design consists made largest smallest greatest highest lowest maximum minimum most least find as possible in or no per part parts under below above over within limited amount we want number""".split())


def plain(text: str, names: Names, goals: bool = True) -> dict[str, list[dict]]:
    """Only the sentences written in the plain form, such as "The mass is at most 3 kg" or "Maximize the stiffness for the same mass".

    A sentence with any word that is not a name, a unit, a comparison or a filler is returned in `prose`, because a rule for reading free
    text gives false facts: in our first test 14 of 37 were wrong.
    """
    out: dict[str, list[dict]] = {k: [] for k in ("goals", "limits", "same", "chosen", "unplaced", "vague", "prose")}
    for sentence in sentences(text):
        rest = list(sentence)
        spans = [(m["start"], m["end"]) for m in names.find(sentence)] + [(n["start"], n["end"]) for n in numbers(sentence)]
        spans += [m.span() for r in (COMPARE, VERBS, SAME) for m in r.finditer(sentence)]
        for a, b in spans:
            rest[a:b] = " " * (b - a)
        strange = [w for w in re.findall(r"[A-Za-z]+", "".join(rest)) if w.lower() not in FILLER]
        found = read(sentence, names, goals)
        if strange or found["unplaced"] or len(re.findall(r"[,;]", sentence)) > 1:
            out["prose"].append({"quote": sentence, "why": "words outside the plain form: " + ", ".join(dict.fromkeys(strange))} if strange else {"quote": sentence, "why": "it is not clear what a number is about"})
            continue
        if not any(found.values()):
            out["prose"].append({"quote": sentence, "why": "nothing was understood"})
        for k, rows in found.items():
            out[k] += rows
    return out


# ------------------------------------------------------------------ what an agent read

OF = ("goal", "result", "property", "total", "count", "condition", "same", "none", "unclear")


def squeeze(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def verify(raw: Any, text: str) -> tuple[list[dict], list[dict]]:
    """Check what an agent read against the text: the quote must be there word for word and contain the numbers. Returns (accepted, refused)."""
    if not isinstance(raw, list) or not all(isinstance(c, dict) for c in raw):
        raise ValueError("the claims must be a list of objects")
    good, bad, whole = [], [], squeeze(text)
    for c in raw:
        def refuse(why, c=c):
            bad.append({"claim": c, "why": why})
        quote = squeeze(str(c.get("quote") or ""))
        extra = set(c) - {"of", "name", "kind", "low", "high", "unit", "way", "quote", "why"}
        if extra or c.get("of") not in OF:
            refuse(f"a claim has of ({', '.join(OF)}), name, kind, low, high, unit, way, quote and why")
        elif not quote or quote not in whole:
            refuse("the quote is not in the description, word for word")
        elif c["of"] in ("none", "unclear"):
            good.append(c | {"quote": quote})
        elif c["of"] == "goal":
            if c.get("way") not in ("max", "min") or not c.get("name"):
                refuse("a goal needs name and way, max or min")
            else:
                good.append(c | {"quote": quote})
        elif c["of"] != "count" and not c.get("name"):
            refuse("it needs a name")
        elif c["of"] == "same":
            good.append(c | {"quote": quote})
        else:
            raw_claim, c = c, _written(c)
            values = [c.get("low"), c.get("high")]
            if values == [None, None] or any(v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))) for v in values) or None not in values and values[0] > values[1] and "ends" not in c:
                refuse("it needs low, high or both, as written in the text: 5 or \"5 mm\"")
                continue
            here = numbers(quote)
            if not c.get("unit") and "ends" not in c or not any(c.get("ends", {1: 1}).values()):  # the text gives the unit and the claim forgot it
                near = {n["unit"] for n in here if n["value"] in values}
                if len(near) == 1 and None not in near and not c.get("why") and c["of"] != "count":
                    c = c | {"unit": near.copy().pop()}
                    c.pop("ends", None)
            lone = [v for v in values if v is not None and not any(abs(n["value"] - v) <= 1e-9 * max(1.0, abs(v)) for n in here)]
            strange = _strange(raw_claim)
            if strange:
                refuse(f"the unit {strange} is not known. Write the number as the simulator uses it, and say in why how it follows from the words")
            elif c.get("why") and not (c.get("unit") and unit(c["unit"]) is None):
                # the number is a reading of the agent: "either side" gives -4, and a diameter gives a radius. The plan says that it is proposed
                ends = c.pop("ends", {})
                for i, e in enumerate(("low", "high")):
                    if values[i] is not None and ends.get(e) and ends[e] != c["unit"]:
                        values[i] = convert(values[i], ends[e], c["unit"])[0]
                if None not in values and values[0] > values[1]:
                    refuse("low is larger than high")
                    continue
                good.append(c | {"quote": quote, "low": values[0], "high": values[1], "raw": [n["value"] for n in here]})
            elif lone and not (lone == [0] and re.search(r"negative|positive", quote, re.I)):
                refuse(f"{lone[0]:g} is not in the quote. If it follows from the words, say how in why")
            elif c.get("unit") and unit(c["unit"]) is None:
                refuse(f"the unit {c['unit']} is not known")
            elif c["of"] != "count" and (other := _other_unit(c, here, quote)):
                refuse(other)
            elif (wrong := _against(c, quote)):
                refuse(wrong)
            else:
                ends = c.pop("ends", {})
                for i, e in enumerate(("low", "high")):  # one unit for both ends
                    if values[i] is not None and ends.get(e) and ends[e] != c["unit"]:
                        values[i] = convert(values[i], ends[e], c["unit"])[0]
                if None not in values and values[0] > values[1]:
                    refuse("low is larger than high")
                    continue
                good.append(c | {"quote": quote, "low": values[0], "high": values[1], "raw": [c.get("low"), c.get("high")]})
    return good, bad


def _strange(claim: dict) -> str | None:
    """Words after a number that are not a known unit. Without this "30 furlongs" would count as 30."""
    for e in ("low", "high"):
        if isinstance(claim.get(e), str):
            rows = numbers(claim[e])
            rest = claim[e][rows[0]["end"]:].strip() if len(rows) == 1 else ""
            if rest and not rows[0]["unit"] and claim["of"] != "count" and unit(rest) is None:
                return rest
    return None


def _written(claim: dict) -> dict:
    """Ends written as text, "5 mm" and "10 cm", become numbers in one unit."""
    ends = {}
    for e in ("low", "high"):
        if isinstance(claim.get(e), str):
            rows = numbers(claim[e])
            if len(rows) != 1:
                return claim | {"low": None, "high": None}
            rest = claim[e][rows[0]["end"]:].strip()
            ends[e] = rows[0] | ({"unit": rest} if not rows[0]["unit"] and unit(rest) else {})
    if not ends:
        return claim
    own = [ends[e]["unit"] if e in ends else claim.get("unit") for e in ("low", "high") if claim.get(e) is not None]
    out = claim | {e: r["value"] for e, r in ends.items()} | {"ends": {e: r["unit"] or next((u for u in own if u), None) for e, r in ends.items()}}
    out["unit"] = claim.get("unit") or next((u for u in own if u), None)
    return out


def _other_unit(claim: dict, rows: list[dict], quote: str) -> str | None:
    """Each number must have in the text the unit that the claim gives it. "40 to 160 mm" gives its unit to both."""
    for e in ("low", "high"):
        value = claim.get(e)
        if value is None or not any(n["value"] == value for n in rows):
            continue
        wanted = claim.get("ends", {}).get(e, claim.get("unit"))
        found = [n["unit"] or next((m["unit"] for m in rows[i + 1:i + 2] if re.fullmatch(r"\W*(?:to|and|or|by|up to)?\W*", quote[n["end"]:m["start"]])), None) for i, n in enumerate(rows) if n["value"] == value]
        if not any(unit(f) == unit(wanted) for f in found):
            return f"{value:g} is in {found[0]} in the text, and the claim says {wanted}. Write each end with its unit, as in \"low\": \"5 mm\", \"high\": \"10 cm\""
    return None


def _against(claim: dict, quote: str) -> str | None:
    """Whether the words beside the number say the opposite: "at most" claimed as the lowest value."""
    low, high = claim.get("low"), claim.get("high")
    if (low is None) == (high is None):
        return None
    value = high if low is None else low
    rows = numbers(quote)
    at = [i for i, n in enumerate(rows) if n["value"] == value]
    if len(at) != 1:
        return None
    before = quote[rows[at[0] - 1]["end"] if at[0] else 0:rows[at[0]]["start"]][-25:].lower()
    most = re.search(r"\b(?:at most|up to|no more than|not more than|maximum of|must not exceed|cannot exceed|no higher than)\W*$", before)
    least = re.search(r"\b(?:at least|no less than|not less than|minimum of|no fewer than|never (?:fall|drop) below)\W*$", before)
    if most and low is not None or least and high is not None:
        return f"the text says \"{(most or least)[0].strip()}\" and the claim gives it as the {'lowest' if low is not None else 'highest'} value"
    return None


def forgotten(claims: list[dict], text: str) -> list[dict]:
    """Numbers of the text that no claim explains."""
    out = []
    for sentence in sentences(text):
        for n in numbers(sentence):
            if n["word"]:
                continue
            about = [c for c in claims if c["quote"] in squeeze(sentence) or squeeze(sentence) in c["quote"] or any(c["quote"] in squeeze(text) and squeeze(sentence)[:30] in c["quote"] for _ in (0,))]
            if not any(c["of"] in ("none", "unclear") and any(m["value"] == n["value"] for m in numbers(c["quote"])) or n["value"] in c.get("raw", (c.get("low"), c.get("high"))) for c in about):
                out.append({"value": n["value"], "unit": n["unit"], "quote": sentence})
    return out
