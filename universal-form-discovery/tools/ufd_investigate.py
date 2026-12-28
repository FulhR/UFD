#!/usr/bin/env python3
"""A whole investigation without help: choose the question, propose the rivals, freeze the rules, search, audit and conclude.

  ufd_investigate.py FIELD.py --out FOLDER [--budget 2000000] [--seed 0]

FIELD.py is your own Python file, and it is run. It defines `field`, a dictionary:

  name             text
  questions        list of dictionaries, one for each question that could be studied:
    name           text
    problem        a problem for ufd_rivals: parts, score, starting rivals, limits of size and meshes
    published      [{name, compute, value, tolerance}]: known results that the program must give
    optimum        [{name, compute, bounds, value, tolerance}]: where a known optimum lies. Optional
    second_score   the score of a design by another method that shares no code. Optional
    build          [{name, margin}]: margin(design) must not be negative for a design that can be made. Optional
    samples        [{name, score(design)}]: the score with data that the search does not see. Optional, [] if it uses none. Better still,
                   a function: samples(k) gives sample number k with new data, and the audit asks for as many as it needs
    samples_budget the most samples that the audit may ask for. Optional
    rules          [{name, score(design, mesh)}]: the score without a rule that you chose. Optional, [] if you chose none.
                   If the problem has terms or errors, add them without that rule
    ceiling        a proven upper limit of the score. Optional: a rival that reaches it leaves nothing to look for

Steps
  1 check     a question whose program does not give the known results is discarded
  2 choose    short searches measure how much a free design could win over simple rivals. The worst half is dropped each time
  3 freeze    the question, the limits, the budgets, the seeds and what counts as an advantage go to protocol.json, before the search
  4 rivals    ufd_rivals looks for the best simple family
  5 design    parts are added and split, with every number free, from the rival and from nothing. The best design is then simplified until
              it is a rival, which often gives a stronger one
  6 duel      a new search tries to improve the design and another one the rivals, in turns, until neither gets better
  7 audit     ufd_redteam attacks the result with other seeds. If it finds a stronger rival, that rival is adopted and the audit is repeated.
              With three meshes or more, both are settled on the finest one after the first audit, and measured again
  8 conclude  `advantage`, `no advantage` or `undecided`, with the gain that is left

A design is only compared with rivals that have at most as many free numbers as the protocol allows. The report gives the best score for
each count, so that a reader can see how simple a rival can be and still come close. A conclusion is about the program that was
supplied, not about nature, and it is not a proof.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import runpy
import sys
from pathlib import Path
from typing import Any, Callable

try:
    from . import ufd_redteam as redteam, ufd_rivals as rivals
except ImportError:
    import ufd_redteam as redteam
    import ufd_rivals as rivals

SCHEMA = "ufd.investigation.v1"
FIELDS = {"name", "problem", "published", "optimum", "second_score", "build", "samples", "samples_budget", "rules", "ceiling"}
SHARES = {"choose": 0.1, "rivals": 0.08, "design": 0.08, "duel": 0.62, "audit": 0.12}
RUNS = 3      # independent searches of the design
DUELS = 5     # rounds in which the design and the rivals answer each other, each with twice the effort. They stop when neither improves
HUNT = 100_000  # evaluations of each search of rivals in a duel
STILL = 1e-3  # relative improvement that counts in a duel
FOLD = 0.3  # with rules as constraints, part of the duel that is kept to fold the final design into a simple rival
CHANGE = 0.5  # share of the whole designs that change one part of an earlier one
SYMMETRIC = 0.25  # with rules as constraints, part of the duel that tries every symmetric family of rivals
ROUNDS = 3    # audits, each with the rivals that the earlier ones found


def grow(space: rivals.Space, budget: int, start: tuple | None) -> tuple[float, tuple, list[float]] | None:
    """A design with every number free: parts are added or split while that helps, then everything moves together."""
    space.used, end = 0, budget
    best = None

    def free(parts):
        count, rows = 0, []
        for kind in parts:
            rows.append((kind, tuple(("free", count + i) for i in range(len(space.names[kind])))))
            count += len(space.names[kind])
        return tuple(rows)

    def improve(design, effort, width=0.0):
        """Polish a design given as a list of (kind, unit values)."""
        layout = free([k for k, _ in design])
        u = [v for _, values in design for v in values]

        def cost(x):
            value = space.score(space.place(layout, x))
            return -value if value > -math.inf else math.inf
        value = cost(u)
        if space.terms and effort > 0 and u:
            value, u = space.patrol(layout, u, effort, 0.0) if width else space.ridge(layout, u, effort)
            value = -value
        elif math.isfinite(value) and effort > 0:
            value, u = (rivals.follow(cost, u, value, effort, width, space.rng) if width else rivals.climb(cost, u, value, effort))
        at, out = 0, []
        for k, values in design:
            out.append((k, u[at:at + len(values)]))
            at += len(values)
        return -value, out

    def scatter(improve, effort):
        """Whole designs drawn at random, and changes of one part in the best of them. The best lists of kinds then get more effort."""
        kinds, pool, stop = list(space.names), {}, space.used + effort
        trip = 30 * (space.most * max(map(len, space.names.values())) + 2)

        def rows(parts):
            return [(k, [pool[parts][1][i] for _, i in row]) for k, row in free(parts)]

        def go(parts, effort, u=None):
            layout = free(parts)
            value, u = space.patrol(layout, None, effort, 1.0) if u is None else space.ridge(layout, u, effort)
            if u is not None and value > pool.get(parts, (-math.inf, None))[0]:
                pool[parts] = (value, u)

        def changed(design):
            at, turn = space.rng.randrange(len(design)), space.rng.randrange(3)
            kind = space.rng.choice(kinds)
            if turn == 0 and len(design) > 1:
                return design[:at] + design[at + 1:]
            values = design[at][1] if turn == 1 and len(design[at][1]) == len(space.names[kind]) else [space.rng.random() for _ in space.names[kind]]
            return design[:at] + [(kind, values)] + design[at + (turn == 1 or len(design) == space.most):]
        while space.used < stop - effort // 3:
            if pool and space.rng.random() < CHANGE:
                ranked = sorted(pool, key=lambda k: -pool[k][0])
                design = changed(rows(ranked[min(len(ranked) - 1, int(space.rng.expovariate(0.5)))]))
                go(tuple(k for k, _ in design), trip, [v for _, values in design for v in values])
            else:
                go(tuple(space.rng.choice(kinds) for _ in range(space.rng.randint(1, space.most))), trip)
        kept = sorted(pool, key=lambda k: -pool[k][0])[:8]
        while kept and space.used < stop:
            share = max(trip, (stop - space.used) // (len(kept) * (1 + len(kept).bit_length() // 2)))
            for parts in kept:
                go(parts, share)
            kept = sorted(kept, key=lambda k: -pool[k][0])[:max(1, len(kept) // 2)]
        if not pool:
            return -math.inf, []
        return improve(rows(max(pool, key=lambda k: pool[k][0])), 0)
    if start:
        layout, u = start
        design = [(k, [rivals.Space._unit(b, v) for b, v in zip(space.bounds[k], values)]) for k, values in space.place(layout, u)]
        best = improve(design, budget // 20)
    else:  # from nothing: the best of many random parts
        kinds = list(space.names)
        for _ in range(200):
            design = [(k, [space.rng.random() for _ in space.names[k]]) for k in (space.rng.choice(kinds) for _ in range(space.rng.randint(1, space.most)))]
            trial = improve(design, 0)
            if best is None or trial[0] > best[0]:
                best = trial
        best = improve(best[1], budget // 10)
        if space.terms and not space.errors:  # parts added one by one seldom keep the rules, so whole designs are tried too
            best = max(best, scatter(improve, budget // 2), key=lambda t: t[0])
    current = best
    while len(current[1]) < space.most and space.used < end - budget // 3:
        trials = []
        for k in range(60):
            at = space.rng.randint(0, len(current[1]))
            if k % 2 and current[1]:  # split a part
                kind, values = current[1][min(at, len(current[1]) - 1)]
                part = (kind, [min(1.0, max(0.0, v + space.rng.gauss(0, 0.1))) for v in values])
            else:
                kind = space.rng.choice(list(space.names))
                part = (kind, [space.rng.random() for _ in space.names[kind]])
            trials.append(improve(current[1][:at] + [part] + current[1][at:], 0))
        trials.sort(key=lambda t: -t[0])
        effort = max(100, (end - space.used) // (6 * max(1, space.most - len(current[1])) + 6))
        current = max((improve(t[1], effort) for t in trials[:3]), key=lambda t: t[0])
        if current[0] > best[0]:
            best = current
    if best[0] == -math.inf:
        return None
    states: dict = {}
    turn = 0
    while space.used < end:  # shake and settle, or look for another summit with the same parts or with the largest count of them
        turn += 1
        if turn % 2 == 0:
            kinds = tuple(k for k, _ in (best if turn % 4 else current)[1])
            layout = free(kinds)
            if space.terms:
                value, u = space.patrol(layout, None, max(200, min(end - space.used, budget // 8)), 1.0)
                if u is not None and value > best[0]:
                    at, out = 0, []
                    for k in kinds:
                        out.append((k, list(u[at:at + len(space.names[k])])))
                        at += len(space.names[k])
                    best = (value, out)
                continue
            if kinds not in states:
                states[kinds] = rivals.hybrid.HybridState(rivals.size(layout), space.rng.randrange(2 ** 31),
                                                          lambda x, layout=layout: -v if (v := space.score(space.place(layout, x))) > -math.inf else math.inf)
            states[kinds].advance(max(200, min(end - space.used, budget // 8)))
            u = states[kinds].best_vector
            if u is not None and -states[kinds].best_score > best[0]:
                at, out = 0, []
                for k in kinds:
                    out.append((k, list(u[at:at + len(space.names[k])])))
                    at += len(space.names[k])
                best = (-states[kinds].best_score, out)
            continue
        near = [(k, [min(1.0, max(0.0, v + space.rng.gauss(0, 0.05))) if space.rng.random() < 0.4 else v for v in values]) for k, values in best[1]]
        effort = max(200, min((end - space.used), budget // 8))
        trial = improve(best[1], effort, space.rng.choice((0.02, 0.05, 0.15))) if turn % 4 != 1 else improve(near, effort)
        if trial[0] > best[0]:
            best = trial
    layout = free([k for k, _ in best[1]])
    value, u = space.polish(layout, [v for _, values in best[1] for v in values])
    return value, layout, u


def _judged(problem: dict) -> dict:
    """With three meshes or more, the last one is kept for the audit."""
    meshes = list(problem.get("meshes") or [1])
    return problem | {"meshes": meshes[:-1] if len(meshes) > 2 else meshes}


def _finer(question: dict, designs: list) -> dict | None:
    """The question searched on the next mesh, if some design has fooled the coarse one: a free design can pass exactly through a few points
    and fail between them. None if the meshes agree. The list keeps its length, so the last mesh is still kept for the audit."""
    space = rivals.Space(_judged(question["problem"]))
    if len(space.meshes) < 2 or space.meshes[0] == space.meshes[1]:
        return None
    for design in designs:
        coarse, fine = space.score(design, space.meshes[0]), space.score(design, space.meshes[1])
        if coarse > -math.inf and abs(coarse - fine) > space.margin * abs(fine):
            meshes = list(question["problem"]["meshes"])
            return question | {"problem": question["problem"] | {"meshes": [meshes[1], *meshes[1:]]}}
    return None


def _known(question: dict) -> list[str]:
    """Known results that the program does not give."""
    case = {"published": question.get("published"), "optimum": question.get("optimum")}
    status, found, _ = redteam.check_simulator(case, 0, 0)
    return [found] if status == "error" else []


def _look(question: dict, budget: int, seed: int) -> dict[str, Any]:
    """A short look at one question: the best simple rival and the best free design."""
    space = rivals.Space(_judged(question["problem"]), seed)
    design = grow(space, budget // 3, None)
    if design:  # simplifying the design is the quickest way to strong rivals, and without them every question looks good
        space.design = space.place(design[1], design[2])
    space.used = 0
    strong = rivals.hunt(space, max(1000, budget // 2), seed)["strongest"]
    space.used = 0
    again = grow(space, budget // 6, _flat(space, strong))
    design = max(filter(None, (design, again)), key=lambda d: d[0], default=None)
    top = max(design[0], strong["score"]) if design else strong["score"]
    if question.get("ceiling") is not None:
        top = min(top, question["ceiling"])
    return {"rival": strong["score"], "design": top, "gain": redteam.gain(top, strong["score"]), "best": space.place(*design[1:]) if design else None}


def _open(space, design):
    """A design as a family with every number free, and its unit values."""
    count, rows, u = 0, [], []
    for kind, values in design:
        rows.append((kind, tuple(("free", count + i) for i in range(len(values)))))
        count += len(values)
        u += [rivals.Space._unit(b, min(b[1], max(b[0], v))) for b, v in zip(space.bounds[kind], values)]
    return tuple(rows), u


def _flat(space, row):
    """The layout and unit values of a reported family."""
    layout, u = row["layout"], [0.5] * rivals.size(row["layout"])
    for (kind, slots), (_, values) in zip(layout, row["design"]):
        for s, v, b in zip(slots, values, space.bounds[kind]):
            if s[0] != "fixed":
                x = rivals.Space._unit(b, v)
                u[s[1]] = x if s[0] == "free" else 1 - x
    return layout, u


def _hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def investigate(field: Any, budget: int = 2_000_000, seed: int = 0, save: Callable[[str, Any], None] | None = None, source: str = "") -> dict[str, Any]:
    """`save` receives ("protocol", contents) before the final search starts."""
    if not isinstance(field, dict) or set(field) != {"name", "questions"} or not field["questions"]:
        raise ValueError("the field needs a name and a list of questions")
    for q in field["questions"]:
        if set(q) - FIELDS or not {"name", "problem"} <= set(q):
            raise ValueError("a question accepts " + ", ".join(sorted(FIELDS)) + ", and needs name and problem")
    if isinstance(budget, bool) or not isinstance(budget, int) or budget < 20_000:
        raise ValueError("budget must be a whole number, 20000 or more")
    log: list[dict[str, Any]] = []

    # 1 check
    alive = []
    for i, q in enumerate(field["questions"]):
        wrong = _known(q)
        log.append({"step": "check", "question": q["name"], "kept": not wrong, "why": wrong[0] if wrong else "it gives the known results" if q.get("published") or q.get("optimum") else "no known result was supplied"})
        if not wrong:
            alive.append(i)
    if not alive:
        return {"schema": SCHEMA, "field": field["name"], "conclusion": "undecided", "why": "no program gives the known results", "log": log}

    # 2 choose
    looks: dict[int, dict] = {}
    questions = list(field["questions"])
    rounds = max(1, math.ceil(math.log2(len(alive))))
    for k in range(rounds):
        each = int(budget * SHARES["choose"] / rounds / len(alive))
        for i in alive:
            looks[i] = _look(questions[i], each, seed + 1000 * k + i)
            best = looks[i].pop("best")
            finer = _finer(questions[i], [best] if best else [])
            if finer:  # its own search on the next mesh, so that the questions are compared fairly
                questions[i] = finer
                log.append({"step": "coarse", "question": finer["name"], "mesh": finer["problem"]["meshes"][0]})
                looks[i] = _look(finer, each, seed + 1000 * k + i)
                looks[i].pop("best")
            log.append({"step": "choose", "round": k + 1, "question": field["questions"][i]["name"], **looks[i]})
        alive = sorted(alive, key=lambda i: -looks[i]["gain"])[:max(1, len(alive) // 2)]
    chosen = alive[0]
    question = questions[chosen]
    space = rivals.Space(_judged(question["problem"]), seed + 1)

    # 3 freeze
    protocol = {"schema": SCHEMA + ".protocol", "field": field["name"], "question": question["name"], "chosen_for": looks[chosen],
                "field_sha256": source, "tools_sha256": {t.__name__.split(".")[-1]: hashlib.sha256(Path(t.__file__).read_bytes()).hexdigest() for t in (rivals, redteam, sys.modules[__name__])},
                "starting_rivals": [space.tell(r) for r in space.rivals], "free_numbers_of_a_rival": space.numbers, "parts_of_a_design": space.most,
                "meshes": question["problem"].get("meshes") or [1], "advantage": f"a gain above {space.margin:.2%} over every rival found, after the audit",
                "budget": budget, "seed": seed, "runs": RUNS, "audits": ROUNDS}
    protocol["sha256"] = _hash(protocol)
    if save:
        save("protocol", protocol)

    # 4 rivals, first from the starting ones and then by simplifying the best design
    found = rivals.hunt(space, max(1000, int(budget * SHARES["rivals"] / 2)), seed)
    best = found["strongest"]
    log.append({"step": "rivals", "families": found["families"], "missing": found["missing"], "given": found["given"], "strongest": best, "front": found["front"]})

    # 5 design
    designs, bare = [], None
    for k in range(RUNS):
        own = rivals.Space(_judged(question["problem"]), seed + 101 * (k + 1))
        one = grow(own, int(budget * SHARES["design"] / RUNS), _flat(own, best) if k % 2 == 0 else None)
        if one:
            designs.append((one[0], own.place(one[1], one[2])))
            if k % 2:
                bare = one[0]
    finer = _finer(question, [d for _, d in designs])
    log.append({"step": "design", "scores": [d[0] for d in designs], "alone": None if finer else bare})
    if finer:
        question = finer
        log.append({"step": "coarse", "question": finer["name"], "mesh": finer["problem"]["meshes"][0]})
    top = max(designs, key=lambda d: d[0], default=None)
    if top:
        again = rivals.hunt(_judged(question["problem"]) | {"design": top[1], "numbers": space.numbers}, max(1000, int(budget * SHARES["rivals"] / 2)), seed + 2)
        log.append({"step": "simplify", "families": again["families"], "strongest": again["strongest"], "front": again["front"]})
        if again["strongest"]["score"] > best["score"]:
            best = again["strongest"]

    # 6 duel
    calm, largest = 0, space.most * max(map(len, space.names.values()))
    pool = rivals.Space(_judged(question["problem"]), seed + 3) if space.terms else None  # it remembers every family between rounds
    duel = budget * SHARES["duel"] * (1 - FOLD - (0 if pool.errors else SYMMETRIC) if pool else 1)
    if pool and top and not pool.errors:
        for k in range(2):  # two short searches with other random points reach more than a long one
            again = rivals.symmetric(pool, int(budget * SHARES["duel"] * SYMMETRIC / 2))
            if again and again["score"] > best["score"]:
                best = again
        log.append({"step": "symmetric", "rival": best["score"], "family": best["family"]})
    for k in range(DUELS if top else 0):
        each, before = int(duel * 2 ** k / (2 ** DUELS - 1) / 2), (top[0], best["score"])
        own = rivals.Space(_judged(question["problem"]), seed + 5003 * (k + 1))
        first = _flat(own, best) if best["score"] > top[0] else _open(own, top[1])  # a rival can also be the start of a design
        # Equal and mirrored parts are a ladder towards the free design: families with twice the numbers of a rival, then every number free
        ladder = rivals.hunt(_judged(question["problem"]) | {"numbers": min(2 * space.numbers, largest), "rivals": [space_spec(space, best["layout"])]},
                             max(1000, each // 4), seed + 5003 * (k + 1) + 1)["strongest"]
        tries = [grow(own, each // 8, first), grow(own, each // 8, _flat(own, ladder)), grow(own, each // 2, None)]
        wide = rivals.widen(rivals.Space(_judged(question["problem"]), seed + 5003 * (k + 1) + 2), best["layout"], largest, each // 4)
        if wide:
            tries.append(grow(own, each // 8, _flat(own, wide)))
        for one in filter(None, tries):
            if one[0] > top[0]:
                top = (one[0], own.place(one[1], one[2]))
        hunts = max(1, each // HUNT)  # several short hunts reach more kinds of rival than a long one
        if pool:
            hunts, pool.design = 0, [(kind, list(v)) for kind, v in top[1]]
            for known in (best, ladder):
                if rivals.size(known["layout"]) <= space.numbers:
                    if known["layout"] not in pool.rivals:
                        pool.rivals.append(known["layout"])
                    pool.fit(known["layout"], [_flat(pool, known)[1]], 1, wide=False)
            again = rivals.hunt(pool, max(1000, each), seed)["strongest"]
            if again["score"] > best["score"]:
                best = again
        for j in range(hunts):
            again = rivals.hunt(_judged(question["problem"]) | {"design": top[1], "numbers": space.numbers, "rivals": question["problem"]["rivals"] + [space_spec(space, best["layout"])]},
                                max(1000, each // hunts), seed + 5003 * (k + 1) + 97 * j)["strongest"]
            if again["score"] > best["score"]:
                best = again
        moved = [(now - old) / abs(old) if old else 0.0 for now, old in zip((top[0], best["score"]), before)]
        log.append({"step": "duel", "round": k + 1, "design": top[0], "rival": best["score"], "alone": tries[2][0] if tries[2] else None})
        calm = 0 if max(moved) > STILL else calm + 1
        if calm == 2 and k >= 3 and not space.errors:  # with the errors known, the last and longest round often finds more
            break
    if pool and top:
        left, alone = int(budget * SHARES["duel"] * FOLD), None
        if not redteam.gain(top[0], best["score"]) > space.margin and not space.errors:  # nothing to fold yet, so most of it looks for a design from nothing
            for k in range(2):
                one = grow(rivals.Space(_judged(question["problem"]), seed + 9101 + k), int(left * 0.3), None)
                alone = max((v for v in (alone, one and one[0]) if v is not None), default=None)
                if one and one[0] > top[0]:
                    top = (one[0], pool.place(one[1], one[2]))
            left = int(left * 0.4)
        again = rivals.shortest(pool, top[1], int(left * 0.75))
        if again and again["score"] > best["score"]:
            best = again
        own = rivals.Space(_judged(question["problem"]), seed + 9001)  # what folding found can also improve the design
        one = grow(own, int(left * 0.25), _flat(own, best))
        if one and one[0] > top[0]:
            top = (one[0], own.place(one[1], one[2]))
        log.append({"step": "fold", "design": top[0], "rival": best["score"], "alone": alone})

    # 7 audit
    fine, audits, exact = space.meshes[-1], [], False
    result = {"schema": SCHEMA, "field": field["name"], "question": question["name"], "protocol": protocol, "log": log}
    for k in range(ROUNDS + 1):
        claim = redteam.gain(top[0], best["score"]) if top else 0.0
        if not claim > space.margin:
            text = "a simple rival does as well as the best free design found"
            alone = max((e["alone"] for e in log if e["step"] in ("design", "duel", "fold") and e["alone"] is not None), default=-math.inf)
            if top and alone > -math.inf and redteam.gain(best["score"], alone) > space.margin:  # a free design can copy the rival, so this search is not good enough
                text = "the searches of a free design from nothing did not even reach the best simple rival, so they can also miss better designs"
                return result | {"conclusion": "undecided", "gain": 0.0, "why": text, "design": top[1], "rival": best, "audits": audits}
            return result | {"conclusion": "no advantage", "gain": max(0.0, claim) if claim == claim else 0.0, "why": text, "design": top and top[1], "rival": best, "audits": audits}
        report = redteam.audit(_case(question, space, found, top[1], best, claim, [d[0] for d in designs], int(budget * SHARES["audit"] / ROUNDS)),
                               max(400, budget // 1000), seed + 7919 * (k + 1))
        audits.append(redteam._plain(report))
        if len(question["problem"].get("meshes") or [1]) > 2 and not exact:  # settle both on the finest mesh and measure them again
            exact, question = True, question | {"problem": question["problem"] | {"meshes": [question["problem"]["meshes"][0], question["problem"]["meshes"][-1]]}}
            space = rivals.Space(question["problem"], seed + 1)
            fine = space.meshes[-1]
            (layout, u), (simple, v) = _open(space, top[1]), _flat(space, best)
            value, u = space.polish(layout, u)
            top = (value, space.place(layout, u))
            value, v = space.polish(simple, v)
            best = best | {"score": value, "design": space.place(simple, v)}
            log.append({"step": "mesh", "changed": "mesh" in report["errors"], "design": top[0], "rival": best["score"]})
            continue
        stronger = _stronger(space, report, best, fine)
        if stronger is None or k == ROUNDS:
            break
        log.append({"step": "audit", "round": k + 1, "adopted": stronger})
        best = stronger
    # 8 conclude. What an audit corrects is adopted, and what it cannot correct leaves the question open.
    # A lucky run is reported but does not count: the design exists, and its own score was measured again.
    left = min(redteam.gain(top[0], best["score"]), report["gain_left"])
    broken = sorted(set(report["errors"]) & {"simulator", "gaps", "build", "mesh", "samples", "rules"})
    without = [row["gain"] for c in report["checks"] if c["check"] == "rules" for row in c["numbers"].get("rules", [])]
    if "rules" in broken and min(without) > space.margin:  # a rule changes the size of the advantage, and not whether there is one
        broken.remove("rules")
        result["without_rules"] = min(without)
        result["with_rules"] = redteam.gain(top[0], best["score"])
    if not left > space.margin:
        conclusion, why = "no advantage", "the audit leaves nothing of the advantage"
    elif broken:
        conclusion, why = "undecided", "the audit found errors that a stronger rival does not correct: " + ", ".join(broken)
    else:
        conclusion, why = "advantage", f"it beats every rival found with at most {space.numbers} free numbers"
    return result | {"conclusion": conclusion, "gain": max(0.0, left), "why": why, "design": top[1], "rival": best, "not_checked": report["not_checked"], "lucky": "runs" in report["errors"], "audits": audits}


def _case(question, space, found, design, rival, claim, runs, budget) -> dict[str, Any]:
    """The case for the red team, written by the program from the question."""
    layout, u = _flat(space, rival)
    shape, w = _open(space, design)
    problem = question["problem"]
    meshes = list(problem.get("meshes") or [1])

    def place(v):
        return space.place(layout, v)

    def whole(v):
        return space.place(shape, v)

    def plain(function, parts=place):
        return lambda v, mesh: function(parts(v), mesh)

    def score(d, mesh=None):
        return space.score(d, mesh)
    def free(rule, layout, u):  # the best without a rule, when the rule comes with its own terms
        own = rivals.Space(problem | {"score": rule["score"], "terms": rule.get("terms"), "errors": rule.get("errors"), "meshes": meshes[-1:]}, len(u))
        return own.patrol(layout, u, max(2000, budget // 4), 0.1)[0]
    build = question.get("build") and [b | {"margin": lambda v, b=b: b["margin"](whole(v))} for b in question["build"]]
    case = {"name": question["name"], "claim": claim, "design": w, "design_bounds": [[0, 1]] * len(w), "rival": u, "design_score": plain(score, whole), "rival_score": plain(score),
            "meshes": [space.meshes[-1]] + meshes[-1:] * (len(meshes) > 2), "published": question.get("published"), "optimum": question.get("optimum"), "build": build,
            "runs": runs, "families_budget": max(1000, budget), "rival_bounds": [[0, 1]] * len(u) if u else None,
            "families": problem | {"design": design, "rivals": problem["rivals"] + [space_spec(space, layout)], "numbers": space.numbers,
                                   "meshes": [meshes[0], meshes[-1]] if len(meshes) > 1 else meshes}}
    if question.get("second_score"):
        case |= {"second_design": lambda v: question["second_score"](whole(v)), "second_rival": lambda v: question["second_score"](place(v))}
    if question.get("samples") is not None:
        def sample(s):
            return {"name": s["name"], "design_score": lambda v: s["score"](whole(v)), "rival_score": lambda v: s["score"](place(v))}
        given = question["samples"]
        case["samples"] = (lambda k: sample(given(k))) if callable(given) else [sample(s) for s in given]
        if question.get("samples_budget"):
            case["samples_budget"] = question["samples_budget"]
    if question.get("rules") is not None:
        case["rules"] = [{"name": r["name"], "design_score": plain(r["score"], whole), "rival_score": plain(r["score"])} |
                         ({"best": lambda r=r: (free(r, shape, w), free(r, layout, u))} if r.get("terms") or r.get("errors") else {}) for r in question["rules"]]
    return case


def space_spec(space, layout) -> list:
    """A family in the form that a problem accepts."""
    first: dict = {}
    out = []
    for i, (kind, slots) in enumerate(layout):
        given = {}
        for j, (name, s, (a, b)) in enumerate(zip(space.names[kind], slots, space.bounds[kind])):
            if s[0] == "fixed":
                given[name] = a + (b - a) * s[1]
            elif s[1] in first:
                given[name] = ("=" if first[s[1]][1] == s[0] else "~") + str(first[s[1]][0])
            else:
                first[s[1]] = (i + 1, s[0])
        out.append([kind, given])
    return out


def _stronger(space, report, best, fine) -> dict | None:
    """A better rival found by the audit, if any."""
    rows = []
    for check in report["checks"]:
        if check["check"] == "rival" and check["numbers"].get("rival"):
            layout = best["layout"]
            design = space.place(layout, check["numbers"]["rival"])
            rows.append(best | {"design": design, "score": space.score(design, fine), "from": "the red team"})
        if check["check"] == "families" and check["numbers"].get("best"):
            row = check["numbers"]["best"]
            rows.append(row | {"score": space.score([(k, list(v)) for k, v in row["design"]], fine)})
    better = [r for r in rows if redteam.gain(r["score"], best["score"]) > 1e-4]
    return max(better, key=lambda r: r["score"]) if better else None


# -------------------------------------------------------------- report

def explain(r: dict[str, Any]) -> str:
    """The investigation step by step, in Markdown."""
    lines = [f"# {r['field']}", ""]
    if "question" not in r:
        return "\n".join(lines + [f"**Undecided**: {r['why']}."])
    lines += [f"**Question chosen:** {r['question']}", "", f"**Conclusion: {r['conclusion']}**" + (f", {r['gain']:.2%}" if r["conclusion"] == "advantage" else "") + f". {r['why'][0].upper() + r['why'][1:]}.", ""]
    dropped = [e for e in r["log"] if e["step"] == "check" and not e["kept"]]
    lines += ["## How it was reached", "", f"1. **Check.** {sum(e['step'] == 'check' for e in r['log'])} questions, {len(dropped)} discarded." + "".join(f" {e['question']}: {e['why']}." for e in dropped)]
    looks = [e for e in r["log"] if e["step"] == "choose"]
    for k in sorted({e["round"] for e in looks}):
        rows = sorted((e for e in looks if e["round"] == k), key=lambda e: -e["gain"])
        lines.append(("2. **Choose.** " if k == 1 else "   ") + f"Possible gain, round {k}: " + ", ".join(f"{e['question']} {e['gain']:.1%}" for e in rows) + ".")
    p = r["protocol"]
    lines.append(f"3. **Freeze.** Rivals with up to {p['free_numbers_of_a_rival']} free numbers and designs with up to {p['parts_of_a_design']} parts. It counts as an advantage only if there is {p['advantage']}. Protocol `{p['sha256'][:12]}`.")
    found = next(e for e in r["log"] if e["step"] == "rivals")
    lines.append(f"4. **Rivals.** {found['families']} families. " + (f"The starting rival was not the best kind: {found['given']['score']:.6g} against {found['strongest']['score']:.6g}." if found["missing"] else "None beats the starting one."))
    lines.append("5. **Design.** Scores of the independent searches: " + ", ".join(f"{s:.6g}" for s in next(e for e in r["log"] if e["step"] == "design")["scores"]) + ".")
    simple = next((e for e in r["log"] if e["step"] == "simplify"), None)
    if simple:
        lines[-1] += f" Simplified to the limit of a rival, the best one gives {simple['strongest']['score']:.6g}."
    duels = [e for e in r["log"] if e["step"] == "duel"]
    if duels:
        lines.append(f"6. **Duel.** {len(duels)} rounds. They end with {duels[-1]['design']:.6g} for the design and {duels[-1]['rival']:.6g} for the best rival.")
    folded = next((e for e in r["log"] if e["step"] == "fold"), None)
    if folded:
        lines[-1] += f" Folding the final design into simple rivals leaves {folded['design']:.6g} and {folded['rival']:.6g}."
    adopted = [e for e in r["log"] if e["step"] == "audit"]
    lines.append(f"{6 + bool(duels)}. **Audit.** {len(r['audits'])} audits" + (f", which found {len(adopted)} stronger rivals. Each one was adopted." if adopted else ", with no stronger rival.") +
                 (" Not checked, for lack of data: " + ", ".join(r["not_checked"]) + "." if r.get("not_checked") else ""))
    mesh = next((e for e in r["log"] if e["step"] == "mesh"), None)
    if mesh:
        lines[-1] += " Both were then settled and measured on the finest mesh" + (", because the gain changed with it." if mesh["changed"] else ".")
    if "without_rules" in r:
        lines[-1] += f" The size of the gain depends on a rule: {r['with_rules']:.2%} with every rule and {r['without_rules']:.2%} without one of them. The smallest is reported."
    if r.get("lucky"):
        lines[-1] += " Most of the independent searches did not reach this design, so there may be better ones."
    lines += ["", "## Best rival for each count of free numbers", "", "| Free numbers | Score | Family |", "|---:|---:|---|"]
    lines += [f"| {f['numbers']} | {f['score']:.6g} | {f['family']} |" for f in found["front"]]
    lines += ["", f"Final rival: {r['rival']['score']:.6g}, {r['rival']['family']}", ""]
    if r.get("design"):
        lines += ["## Design", ""] + [f"- {kind}: " + ", ".join(f"{v:.6g}" for v in values) for kind, values in r["design"]] + [""]
    return "\n".join(lines + ["The conclusion is about the program that was supplied. It is not a proof, and a kind of part that was not declared was never tried."])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("field", help="your own Python file. It is executed")
    parser.add_argument("--out", required=True, help="a new folder for protocol.json, report.json and report.md")
    parser.add_argument("--budget", type=int, default=2_000_000, help="largest number of evaluations of the score, approximately. It stops earlier if nothing improves")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    try:
        out = Path(args.out)
        out.mkdir(parents=True)

        def save(name, contents):
            with open(out / f"{name}.json", "x", encoding="utf-8") as handle:
                json.dump(redteam._plain(contents), handle, indent=1, allow_nan=False)
                handle.write("\n")
        result = investigate(runpy.run_path(args.field)["field"], args.budget, args.seed, save, hashlib.sha256(Path(args.field).read_bytes()).hexdigest())
        save("report", result)
        text = explain(result)
        (out / "report.md").write_text(text + "\n", encoding="utf-8")
        print(text)
        return 0 if result["conclusion"] != "undecided" else 1
    except (OSError, ValueError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
