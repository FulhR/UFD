"""Exact observation cells for finite scenarios with ambiguous sensor readings.

An exact sensor is the special case of one possible signal per scenario.
"""
from __future__ import annotations

if __package__:
    from . import ufd_models
else:
    import ufd_models


def _signals(readings):
    groups: dict[str, list[int]] = {}
    count = 0
    for i, labels in enumerate(readings):
        if not isinstance(labels, list) or not labels:
            raise ValueError(f"possible_signals[{i}] must be a nonempty list")
        count += len(labels)
        if count > 128:
            raise ValueError("at most 128 scenario-signal incidences are allowed")
        seen = set()
        for label in labels:
            if (not isinstance(label, str) or len(label) > 80
                    or not label.strip() or not label.isprintable()):
                raise ValueError("each signal must be a nonblank printable string of at most 80 characters")
            if label in seen:
                raise ValueError(f"duplicate signal in possible_signals[{i}]")
            seen.add(label)
            groups.setdefault(label, []).append(i)
    return [({"signal": label}, indices) for label, indices in groups.items()]


def _intervals(readings):
    intervals = [ufd_models._vector(pair, 2) for pair in readings]
    if any(lo > hi for lo, hi in intervals):
        raise ValueError("reversed reading interval")
    endpoints = sorted({x for pair in intervals for x in pair})
    cells = []
    for j, x in enumerate(endpoints):
        # Closed intervals can meet at a single point with a distinct active set.
        active = [i for i, (lo, hi) in enumerate(intervals) if lo <= x <= hi]
        cells.append(({"point": str(x)}, active))
        if j + 1 < len(endpoints):
            y = endpoints[j + 1]
            # No interval starts or ends strictly between consecutive endpoints.
            interior = [i for i in active if y <= intervals[i][1]]
            if interior:
                cells.append(({"open": [str(x), str(y)]}, interior))
    return cells


def cover(spec: dict) -> list[tuple[dict, list[int]]]:
    """Return each attainable reading cell and all compatible scenario indices."""
    required = ("bounds", "tolerance", "scenarios")
    if not isinstance(spec, dict) or set(spec) not in (
            {*required, "possible_signals"}, {*required, "reading_intervals"}):
        raise ValueError("expected bounds, tolerance, scenarios and exactly one of possible_signals or reading_intervals")
    ufd_models.build("shared_control", {key: spec[key] for key in required})
    field = "possible_signals" if "possible_signals" in spec else "reading_intervals"
    readings = spec[field]
    if not isinstance(readings, list) or len(readings) != len(spec["scenarios"]):
        raise ValueError(f"{field} must contain one entry per scenario")
    return _signals(readings) if field == "possible_signals" else _intervals(readings)


def groups(spec):
    """Yield (key, scenario indices, subproblem, reading) for each level of information.

    One action must serve all the scenarios of a group: every scenario without a
    sensor, those compatible with a reading, or a single identified scenario.
    """
    cells = cover(spec)
    data = {key: spec[key] for key in ("bounds", "tolerance", "scenarios")}
    indices = list(range(len(data["scenarios"])))
    yield "common", indices, data, None
    for j, (reading, cell) in enumerate(cells):
        yield f"observed[{j}]", cell, dict(data, scenarios=[data["scenarios"][i] for i in cell]), reading
    for i in indices:
        yield f"individual[{i}]", [i], dict(data, scenarios=[data["scenarios"][i]]), None


def classify(common: str, observed: str, individual: str) -> str:
    """Classify three aggregate decisions, in order of increasing information."""
    statuses = (common, observed, individual)
    for i, status in enumerate(statuses):
        if status not in ("feasible", "infeasible", "inconclusive"):
            raise ValueError("unknown feasibility status")
        # Refining a partition preserves every feasible policy by copying it.
        if status == "infeasible" and "feasible" in statuses[:i]:
            raise ValueError("inconsistent decisions under refinement of observations")
    if "inconclusive" in statuses:
        return "inconclusive"
    if common == "feasible":
        return "common_suffices"
    if observed == "feasible":
        return "observations_suffice"
    if individual == "feasible":
        return "more_information_needed"
    return "individual_impossible"
