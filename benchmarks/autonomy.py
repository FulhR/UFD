"""Does UFD find the kinds of rival that nobody proposed, and can it investigate alone? See AUTONOMY_PROTOCOL.md.

  python -m benchmarks.autonomy split                          the random split of the groups
  python -m benchmarks.autonomy rivals [--dev] --out FILE      test 1. Needs scipy, pymoo and optuna
  python -m benchmarks.autonomy alone [--dev] --out FILE       test 2. Needs scipy and pymoo
  python -m benchmarks.autonomy report FILE                    the tables, from a stored result
"""
from __future__ import annotations

import argparse
import importlib
import itertools
import json
import math
import random
import sys
import time
import warnings
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "universal-form-discovery"))
from tools import ufd_hybrid as hybrid, ufd_investigate as investigate, ufd_redteam as redteam, ufd_rivals as rivals  # noqa: E402

NAMES = ("coils compressor rocket coating transformer reactor column cantilever pulses dampers achromat antennas tariff doses shaper network "
         "orbits mirror quadrature solar cryogenics slide markdown insulation warehouses sampling").split()
BUDGET, ALONE, REFEREE = 100_000, 3_000_000, 6_000_000  # the first round used 600,000 for a whole investigation
VERSIONS, CATALOGUES, QUESTIONS = 3, 2, 8


def split() -> tuple[list[str], list[str]]:
    dev = random.Random("062b28f").sample(NAMES, 8)
    return sorted(dev, key=NAMES.index), [n for n in NAMES if n not in dev]


def groups(dev: bool) -> dict:
    return importlib.import_module("benchmarks.autonomy_dev" if dev else "benchmarks.autonomy_unseen").GROUPS


def version(dev: bool, name: str, control: bool, label) -> dict:
    return groups(dev)[name][0](random.Random(f"{name}-{control}-{label}"), control)


def fine_score(problem: dict, design) -> float:
    return rivals.Space(problem).score(design, (problem.get("meshes") or [1])[-1])


# -------------------------------------------------------------- the reference

def scipy_best(space, layout, mesh, starts: int, seed: int) -> float:
    """The best of a family with SciPy only: L-BFGS-B and Nelder-Mead from many random points."""
    import numpy as np
    from scipy.optimize import minimize
    n, rng = rivals.size(layout), np.random.default_rng(seed)
    if n == 0:
        return space.score(space.place(layout, []), mesh)

    def cost(u):
        v = space.score(space.place(layout, [min(1.0, max(0.0, float(x))) for x in u]), mesh)
        return -v if v > -math.inf else 1e9
    points = sorted((cost(u), tuple(u)) for u in rng.random((40 * starts, n)))[:starts]
    best = points[0][0]
    for _, u in points:
        for method in ("L-BFGS-B", "Nelder-Mead"):
            r = minimize(cost, u, method=method, bounds=[(0, 1)] * n, options={"maxiter": 200 * n})
            if r.fun < best:
                best = float(r.fun)
            u = r.x
    return -best


def reference(case: dict) -> float | None:
    """The score of the better solution of the literature."""
    if case["reference"] is None:
        return None
    problem = case["problem"]
    if callable(case["reference"]):
        case["reference"] = case["reference"]()
    if not isinstance(case["reference"], str):
        return fine_score(problem, case["reference"])
    space = rivals.Space(problem | {"rivals": [case["family"]]})
    return scipy_best(space, space.rivals[0], space.meshes[-1], 12, 5)


# -------------------------------------------------------------- the other methods

class Mixed:
    """Structure and values as one mixed problem: the kind of each part, the role of each number and its value."""

    def __init__(self, problem: dict):
        self.space = rivals.Space(problem)
        self.best = (-math.inf, None, None)

    def layout(self, x: dict) -> tuple:
        space, rows, count = self.space, [], 0
        for i in range(space.most):
            kind = x[f"kind{i}"]
            if kind == "none":
                continue
            before = next((slots for k, slots in reversed(rows) if k == kind), None)
            slots = []
            for j in range(len(space.names[kind])):
                role = x[f"role{i}_{j}"]
                if role == "usual" and space.usual[kind][j] is not None:
                    slots.append(("fixed", space.usual[kind][j]))
                elif role in ("equal", "mirror") and before:
                    slots.append(before[j] if role == "equal" else rivals.reflect(before[j]))
                else:
                    slots.append(("free", (i, j)))
            rows.append((kind, tuple(slots)))
        return tuple(rows)

    def score(self, x: dict) -> float:
        layout = self.layout(x)
        values = {s[1]: x[f"value{s[1][0]}_{s[1][1]}"] for _, slots in layout for s in slots if s[0] != "fixed"}
        if not layout or len(values) > self.space.numbers:
            return -1e6 - len(values)
        names = {k: i for i, k in enumerate(values)}
        layout = tuple((k, tuple(s if s[0] == "fixed" else (s[0], names[s[1]]) for s in slots)) for k, slots in layout)
        u = list(values.values())
        value = self.space.score(self.space.place(layout, u))
        if value > self.best[0]:
            self.best = (value, layout, u)
        return value if value > -math.inf else -1e5

    def finish(self, budget: int) -> float:
        value, layout, u = self.best
        if layout is None:
            return -math.inf
        if u:
            def cost(v):
                found = self.space.score(self.space.place(layout, v))
                return -found if found > -math.inf else math.inf
            value, u = rivals.climb(cost, u, -value, budget)
        return self.space.polish(layout, u)[0]


def genetic(problem: dict, budget: int, seed: int) -> float:
    from pymoo.core.mixed import MixedVariableGA
    from pymoo.core.problem import ElementwiseProblem
    from pymoo.core.variable import Choice, Real
    from pymoo.optimize import minimize
    mixed = Mixed(problem)
    space, deep = mixed.space, max(map(len, mixed.space.names.values()))
    variables: dict = {}
    for i in range(space.most):
        variables[f"kind{i}"] = Choice(options=["none", *space.names])
        for j in range(deep):
            variables[f"role{i}_{j}"] = Choice(options=["free", "usual", "equal", "mirror"])
            variables[f"value{i}_{j}"] = Real(bounds=(0.0, 1.0))

    class Task(ElementwiseProblem):
        def __init__(self):
            super().__init__(vars=variables, n_obj=1)

        def _evaluate(self, x, out, *a, **k):
            out["F"] = -mixed.score(x)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for k in range(2):  # two starts share the evaluations
            minimize(Task(), MixedVariableGA(pop_size=100), ("n_eval", budget * 45 // 100), seed=seed + k, verbose=False)
    return mixed.finish(budget // 10)


def bayes(problem: dict, seconds: float, seed: int) -> tuple[float, int]:
    import optuna
    optuna.logging.set_verbosity(optuna.logging.ERROR)
    mixed = Mixed(problem)
    space = mixed.space

    def objective(trial):
        x = {}
        for i in range(space.most):
            kind = x[f"kind{i}"] = trial.suggest_categorical(f"kind{i}", ["none", *space.names])
            for j in range(len(space.names.get(kind, []))):
                role = x[f"role{i}_{j}"] = trial.suggest_categorical(f"role{i}_{j}", ["free", "usual", "equal", "mirror"])
                x[f"value{i}_{j}"] = trial.suggest_float(f"value{i}_{j}", 0, 1) if role in ("free", "usual") else 0.5
        for i, j in itertools.product(range(space.most), range(max(map(len, space.names.values())))):
            x.setdefault(f"value{i}_{j}", 0.5)
        return mixed.score(x)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=seed, multivariate=True, group=True))
        study.optimize(objective, timeout=seconds)
    return mixed.finish(5000), len(study.trials)


def practice(problem: dict, budget: int, seed: int) -> float:
    """What is usually done: one, two, three... whole parts with every number free."""
    space, plans = rivals.Space(problem), []
    for m in range(1, space.most + 1):
        for kinds in (itertools.product if space.ordered else itertools.combinations_with_replacement)(space.names, repeat=m) if space.ordered else \
                itertools.combinations_with_replacement(space.names, m):
            if sum(len(space.names[k]) for k in kinds) <= space.numbers:
                plans.append([[k, {}] for k in kinds])
    best = -math.inf
    for plan in plans:
        layout = space.read(plan)
        n = rivals.size(layout)

        def cost(u, layout=layout):
            v = space.score(space.place(layout, u))
            return -v if v > -math.inf else math.inf
        state = hybrid.HybridState(n, seed, cost)
        state.advance(max(50, budget // len(plans)))
        if state.best_vector is not None:
            best = max(best, space.polish(layout, state.best_vector)[0])
    return best


# -------------------------------------------------------------- test 1

def one_rival(job):
    dev, name, control, k = job
    case = version(dev, name, control, k)
    problem, row = case["problem"], {"group": name, "control": control, "version": k}
    wrong = investigate._known(case)
    space = rivals.Space(problem)
    row |= {"program_errors": wrong, "reference": reference(case), "numbers": space.numbers}
    started = time.perf_counter()
    found = rivals.hunt(problem, BUDGET, 1000 + k)
    seconds = time.perf_counter() - started
    row |= {"given": found["given"]["score"], "ufd": found["strongest"]["score"], "missing": found["missing"], "family": found["strongest"]["family"],
            "simplest": found["simplest"] and found["simplest"]["family"], "closed": found["closed"], "evaluations": found["evaluations"], "seconds": seconds}
    if not control:
        row["practice"] = max(row["given"], practice(problem, found["evaluations"], 2000 + k))
        row["genetic"] = max(row["given"], genetic(problem, found["evaluations"], 3000 + k))
        value, trials = bayes(problem, seconds, 4000 + k)
        row |= {"bayes": max(row["given"], value), "bayes_trials": trials}
    return row


def recovered(row: dict, method: str) -> float:
    return (row[method] - row["given"]) / (row["reference"] - row["given"])


def positive(row: dict) -> bool:
    return not row["control"] and row["reference"] > row["given"] + 0.01 * abs(row["given"])


# -------------------------------------------------------------- test 2

def catalogue(dev: bool, name: str, control: bool, k: int) -> dict:
    questions = []
    for i in range(QUESTIONS):
        case = version(dev, name, control, f"alone-{k}-{i}")
        questions.append({"name": f"{name} {i + 1}", "problem": case["problem"], "published": case["published"], "samples": [], "rules": []})
    return {"name": name, "questions": questions}


def referee(problem: dict, budget: int, seed: int, designs: list) -> dict:
    """The best simple rival and the best free design, on the finest mesh, with other seeds and other optimizers."""
    space = rivals.Space(problem, seed)
    fine, rng = space.meshes[-1], random.Random(seed)
    exact, two = rivals.Space(problem | {"meshes": [fine]}, seed), problem | {"meshes": space.meshes[-2:]}  # searched on one mesh, settled and measured on the finest
    own = rivals.Space(two, seed)
    free = max([exact.score(d) for d in designs], default=-math.inf)
    best_design = None
    for k in range(3):
        own.used = 0
        one = investigate.grow(own, budget // 12, None)
        if one and one[0] > free:
            free, best_design = one[0], own.place(one[1], one[2])
    start = best_design or (designs[0] if designs else None)
    try:
        hunted = rivals.hunt(two | {"design": start}, budget * 3 // 5, seed)["strongest"]
    except TypeError:  # rounding can put a design at the edge of a rule just outside it, and the first version of the tool did not expect it
        hunted = rivals.hunt(two, budget * 3 // 5, seed)["strongest"]
    simple = {"hunt": hunted["score"], "genetic": genetic(two, budget // 10, seed)}
    # Random families, settled with SciPy. They owe nothing to the way in which the tool moves between families.
    mixed, tries = Mixed(two), []
    kinds, deep = ["none", *space.names], max(map(len, space.names.values()))
    for _ in range(budget // 40):
        x = {}
        for i in range(space.most):
            x[f"kind{i}"] = rng.choice(kinds)
            for j in range(deep):
                x[f"role{i}_{j}"], x[f"value{i}_{j}"] = rng.choice(["free", "usual", "equal", "equal", "mirror"]), rng.random()
        before = mixed.best
        mixed.best = (-math.inf, None, None)
        value = mixed.score(x)
        if mixed.best[1] is not None:
            tries.append((value, len(tries), mixed.best[1]))
        mixed.best = max(before, mixed.best, key=lambda b: b[0])
    tries.sort(key=lambda t: -t[0])
    simple["scipy"] = max((scipy_best(exact, layout, fine, 2, seed) for _, _, layout in tries[:12]), default=-math.inf)
    simple["random"] = mixed.finish(2000)
    for layout in (space.read(r) for r in problem["rivals"]):
        simple["given"] = max(simple.get("given", -math.inf), scipy_best(exact, layout, fine, 4, seed))
    rival = max(simple.values())
    return {"rival": rival, "by": simple, "design": max(free, rival), "gain": redteam.gain(max(free, rival), rival)}


def one_alone(job):
    dev, name, control, k = job
    field = catalogue(dev, name, control, k)
    row = {"group": name, "control": control, "catalogue": k}
    started = time.perf_counter()
    try:
        r = investigate.investigate(field, ALONE, 10 + k)
    except Exception as error:  # noqa: BLE001  a crash is a failure of the tool and is counted
        return row | {"conclusion": f"crash: {type(error).__name__}: {error}"}
    row |= {"seconds": time.perf_counter() - started, "conclusion": r["conclusion"], "why": r["why"], "gain": r.get("gain", 0.0), "question": r.get("question"),
            "adopted": sum(e["step"] == "audit" for e in r["log"]), "audits": len(r.get("audits", [])), "not_checked": r.get("not_checked", [])}
    if r.get("question"):
        problem = next(q["problem"] for q in field["questions"] if q["name"] == r["question"])
        row |= {"numbers": r["protocol"]["free_numbers_of_a_rival"], "rival": fine_score(problem, r["rival"]["design"]), "rival_family": r["rival"]["family"],
                "given": max((e["given"]["score"] for e in r["log"] if e["step"] == "rivals"), default=None), "design": r.get("design")}
        row["referee"] = referee(problem, REFEREE, 77 + k, [r["design"]] if r.get("design") else [])
        row["choice"] = {q["name"]: referee(q["problem"], REFEREE // 100, 99 + k, [])["gain"] for q in field["questions"]}
    return row


def true_gain(row: dict) -> float:
    """The best design known against the best simple rival known. The rival of the tool counts too: it is as valid as those of the referee."""
    rival = max(row["referee"]["rival"], row["rival"])
    return redteam.gain(max(row["referee"]["design"], rival), rival)


def correct(row: dict) -> bool:
    if "referee" not in row or row["conclusion"] not in ("advantage", "no advantage"):
        return False
    truth = true_gain(row)
    return (truth > 0.01) == (row["conclusion"] == "advantage") and abs(truth - row["gain"]) <= max(0.01, 0.1 * truth)


# -------------------------------------------------------------- reports

def report(data: dict) -> str:
    rows, lines = data["rows"], []
    if data["test"] == "rivals":
        good, controls = [r for r in rows if positive(r)], [r for r in rows if r["control"]]
        lines += [f"{len(good)} versions with a better kind, {len(controls)} controls, {len(rows) - len(good) - len(controls)} discarded", ""]
        for m in ("ufd", "practice", "genetic", "bayes"):
            n = sum(recovered(r, m) >= 0.9 for r in good)
            text = f"  {m:9} found {n} of {len(good)} ({n / max(1, len(good)):.1%})"
            if m != "ufd":
                more = [(r["ufd"] - r[m]) / abs(r[m]) for r in good]
                text += f". Strongest rival: UFD better in {sum(v > 1e-3 for v in more)}, equal in {sum(abs(v) <= 1e-3 for v in more)}, worse in {sum(v < -1e-3 for v in more)}"
            lines.append(text)
        lines.append(f"  false alarms {sum(r['missing'] for r in controls)} of {len(controls)}")
        for r in rows:
            text = f"  {r['group']:12}{'control' if r['control'] else '':8}{r['version']} given {r['given']:.5g}"
            if not r["control"]:
                text += f" reference {r['reference']:.5g} " + " ".join(f"{m} {recovered(r, m):.0%}" for m in ("ufd", "practice", "genetic", "bayes")) if positive(r) else " discarded"
            else:
                text += f" found {r['ufd']:.5g}" + (" FALSE ALARM" if r["missing"] else "")
            lines.append(text + (" PROGRAM ERROR " + str(r["program_errors"]) if r["program_errors"] else ""))
    else:
        n = sum(map(correct, rows))
        lines.append(f"{n} of {len(rows)} conclusions correct ({n / len(rows):.1%})")
        for r in rows:
            text = f"  {r['group']:12}{'control' if r['control'] else '':8}{r['catalogue']} {'ok   ' if correct(r) else 'WRONG'} {r['conclusion']}"
            if "referee" in r:
                mean = sum(r["choice"].values()) / len(r["choice"])
                text += f" {r['gain']:.2%}, referee {true_gain(r):.2%}, adopted {r['adopted']}, choice {r['choice'][r['question']]:.1%} against {mean:.1%} on average"
            lines.append(text)
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("split", "rivals", "alone", "report"))
    parser.add_argument("file", nargs="?")
    parser.add_argument("--dev", action="store_true")
    parser.add_argument("--out")
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--first", type=int, default=0, help="number of the first version or catalogue")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.command == "split":
        dev, unseen = split()
        print("development:", *dev, "\nreserved:", *unseen)
        return 0
    if args.command == "report":
        print(report(json.loads(Path(args.file).read_text(encoding="utf-8"))))
        return 0
    if args.out and Path(args.out).exists():
        raise SystemExit(f"{args.out} exists already")
    count = VERSIONS if args.command == "rivals" else 1 if args.dev else CATALOGUES
    jobs = [(args.dev, name, control, k) for name, (_, has) in groups(args.dev).items() if not args.only or name in args.only
            for control in ([False, True] if has and args.command == "rivals" else [False]) for k in range(args.first, args.first + count)]
    partial = Path(args.out + ".partial") if args.out else None
    rows = json.loads(partial.read_text(encoding="utf-8")) if partial and partial.exists() else []  # an interrupted run goes on
    done = {(r["group"], r["control"], r.get("version", r.get("catalogue"))) for r in rows}
    jobs = [j for j in jobs if j[1:] not in done]
    with Pool(args.jobs) as pool:
        for row in pool.imap_unordered(one_rival if args.command == "rivals" else one_alone, jobs):
            rows.append(row)
            print(f"{len(rows)}/{len(jobs) + len(done)} {row['group']}", file=sys.stderr, flush=True)
            if args.out:  # nothing is lost if the run stops
                partial.write_text(json.dumps(redteam._plain(rows)), encoding="utf-8")
    rows.sort(key=lambda r: (NAMES.index(r["group"]), r["control"], r.get("version", r.get("catalogue"))))
    data = {"schema": "ufd.benchmark.autonomy.v1", "test": args.command, "budget": BUDGET if args.command == "rivals" else ALONE, "rows": redteam._plain(rows)}
    if args.out:
        Path(args.out).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        partial.unlink(missing_ok=True)
    print(report(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
