"""Vehicle loading: breed rules on generated loads, judge them on the public BR1-BR7 set. See EVOLVE_PROTOCOL.md.

    python -m benchmarks.loading breed --seed 14
    python -m benchmarks.loading judge DATA_DIR out.json [--budget 3000] [--jobs 4]

DATA_DIR holds thpack1.txt ... thpack7.txt of the OR-Library, also at github.com/ESICUP/datasets (CC0).
"""
import argparse
import json
import random
import time
from multiprocessing import Pool
from pathlib import Path

from tools.ufd_evolve import evolve
from tools.ufd_loading import BRED_RULES, HAND_RULE, Load, PlanProblem, RuleProblem, check_plan, compile_rule, rule_text

VEHICLE, KINDS = (587, 233, 220), (3, 5, 8, 10, 12, 15, 20)


def generated(rng, kinds):
    """A load whose boxes would exactly or almost fill the vehicle if they were liquid."""
    boxes = []
    for _ in range(kinds):
        sides = (rng.randint(30, 120), rng.randint(25, 100), rng.randint(20, 80))
        up = tuple(sides[k] * 2 <= min(sides[j] for j in range(3) if j != k) * 4 and rng.random() < 0.7 for k in range(3))
        boxes.append((sides, (up[0], up[1], True)))
    count, volume, limit = [0] * kinds, 0, VEHICLE[0] * VEHICLE[1] * VEHICLE[2]
    while True:
        k = rng.randrange(kinds)
        unit = boxes[k][0][0] * boxes[k][0][1] * boxes[k][0][2]
        if volume + unit > limit:
            break
        count[k] += 1
        volume += unit
    return Load(VEHICLE, [(*sides, n, up) for (sides, up), n in zip(boxes, count) if n])


def breed(seed):
    rng = random.Random(1000)
    training = [generated(rng, k) for k in KINDS for _ in range(6)]
    validation = [generated(rng, k) for k in KINDS for _ in range(10)]
    problem = RuleProblem(training)
    run = evolve(problem, 1200, seed, 30, patience=500)
    genome = run["records"][run["best"]]["genome"]
    fill = lambda rule, loads: sum(l.place(compile_rule(rule))["fill"] for l in loads) / len(loads)
    return {"seed": seed, "rule": rule_text(genome), "genome": genome,
            "training": fill(genome, training), "validation": fill(genome, validation),
            "hand_training": fill(HAND_RULE, training), "hand_validation": fill(HAND_RULE, validation)}


def public(folder, number):
    values = iter(map(int, (Path(folder) / f"thpack{number}.txt").read_text().split()))
    loads = []
    for _ in range(next(values)):
        case = next(values)
        next(values)
        vehicle = (next(values), next(values), next(values))
        boxes = []
        for _ in range(next(values)):
            next(values)
            l, a, w, b, h, c, n = [next(values) for _ in range(7)]
            boxes.append((l, w, h, n, (a, b, c)))
        loads.append(Load(vehicle, boxes, name=f"BR{number}-{case}"))
    return loads


def judge(task):
    number, index, load, budget = task
    row = {"class": number, "case": index, "bound": load.bound}
    for name, rule in (("hand_rule", HAND_RULE), ("bred_rule", BRED_RULES[0])):
        plan = load.place(compile_rule(rule))
        if check_plan(load, plan["steps"]):
            raise RuntimeError("invalid plan")
        row[name] = plan["fill"]
    problem, started = PlanProblem(load, BRED_RULES, sweep=2 * budget // 3), time.perf_counter()
    run = evolve(problem, budget, 0, 16, injection=0.05, crossover=0.25, target=1e-6 - load.bound)
    row["seconds"] = time.perf_counter() - started
    rule, exceptions = run["records"][run["best"]]["genome"]
    plan = load.place(compile_rule(BRED_RULES[rule]), dict(exceptions))
    issues = check_plan(load, plan["steps"])
    if issues:
        raise RuntimeError(issues[0])
    row.update(bred_plan=plan["fill"], exceptions=len(exceptions), blocks=len(plan["steps"]),
               evaluations=run["evaluations"])
    return row


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("breed").add_argument("--seed", type=int, default=14)
    j = commands.add_parser("judge")
    j.add_argument("data")
    j.add_argument("out")
    j.add_argument("--budget", type=int, default=3000)
    j.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.command == "breed":
        print(json.dumps(breed(args.seed), indent=1))
        return
    tasks = [(n, i, load, args.budget) for n in range(1, 8) for i, load in enumerate(public(args.data, n))]
    with Pool(args.jobs) as pool:
        rows = pool.map(judge, tasks, chunksize=1)
    mean = lambda group, key: sum(r[key] for r in group) / len(group)
    keys = ("hand_rule", "bred_rule", "bred_plan", "seconds")
    summary = {f"BR{n}": {k: mean([r for r in rows if r["class"] == n], k) for k in keys} for n in range(1, 8)}
    summary["mean"] = {k: mean(rows, k) for k in keys}
    summary["mean_without_development_cases"] = {
        k: mean([r for r in rows if r["case"] >= 32], k) for k in keys}
    result = {"protocol": "benchmarks/EVOLVE_PROTOCOL.md", "budget": args.budget, "summary": summary, "rows": rows}
    with open(args.out, "x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=1)
        handle.write("\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
