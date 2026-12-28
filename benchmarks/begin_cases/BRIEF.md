# Instructions for the agent that writes the reserved problems

You write 16 design problems that test a tool. The tool receives an ordinary simulator and a description in plain English and has to work out the goal, the kinds of part and the rules. **Do not open** anything in this repository except this folder. In particular do not look at `universal-form-discovery/tools/`, `benchmarks/BEGIN_PROTOCOL.md` or the history of the repository: the test is worth nothing if you know how the tool reads.

Each problem is a folder `NN_name` with five files.

**`simulator.py`** An ordinary Python function, written as an engineer or a scientist would write it for their own use, with the documentation that such a person would leave. It does not know about any optimization tool. It receives a design made of parts and returns a named result or several (a dictionary, a named tuple or one number).
- The parts come as several lists, one list of tuples, one list of dictionaries or one list of objects (dataclasses). Use each form at least three times. At least three problems have two or more kinds of part. Two problems have no parts, only plain numbers.
- The physics, economics or statistics must be correct and give finite numbers, in less than 2 ms for each call, with the standard library and at most NumPy. One public function in the file; helpers begin with `_`.
- Some have conditions (a load, a temperature) as arguments, with or without usual values. Some have a number of steps or points. Some refuse bad designs with ValueError.
- 16 different subjects, in at least ten different fields. No cryptography, security or attacks on AI models.

**`description.txt`** What a person who wants the design would write to a colleague, 2 to 10 sentences, in your own words and in a different style each time: some brief, some chatty, some as a list. It contains every fact that is needed: the goal, the limits, the ranges or conditions that the simulator does not give. The best design must be finite with these facts. Do not copy the names of the arguments on purpose, but use words that a person who knows the simulator would understand. Include in some of them numbers that are not rules.

**`incomplete.txt`** The same description without one fact, removed in a natural way. Without it the problem cannot be solved properly: the goal is unknown, a condition with no usual value is unknown, or the goal improves without end. Remove the goal in 4 problems, a condition in 4 and a limit or a range in 8.

**`truth.json`**
```
{"goal": {"result": "mass", "way": "min"},
 "limits": [{"of": "result", "name": "stress", "low": null, "high": 2e8}],
 "same": [],
 "ordered": true,
 "removed": {"topic": "limit", "name": "stress"}}
```
- `limits` has every limit, range, count and condition that the description states, in the units of the simulator. `of` is `result`, `property` (each part, or a number of a design without parts), `total` (sum of a property over the parts), `count` (how many parts, with the name `count`) or `condition` (an argument that is one value for the whole design). For an exact value `low` and `high` are equal. A range that only one kind of part has carries `"kind"`.
- Names are those of the simulator: the key of the result, and the name of the argument, field or key of the property.
- `same` has the results that the description wants equal for every design without saying how much, as in "for the same mass". Use it in two or three problems, where the best shape does not depend on the amount.
- `ordered` says whether changing the order of the parts can change any result. Use null for designs without parts.
- `removed` has the topic, `goal`, `condition` or `limit`, and the name.

**`problem.py`** The same problem written by hand for a search that maximizes. It defines `problem`:
```
problem = {"name": "beam",
           "parts": {"segment": {"length": [0.05, 1], "height": [0.01, 0.1]}},   # kind: {property: [low, high]}
           "score": score,        # score(d, mesh): d is a list of (kind, [numbers in the order of the dictionary]), higher is better
           "rivals": [[["segment", {}]]],   # simple families to begin with: a list of [kind, {property: fixed value}]
           "most": 4, "ordered": True}
```
- It imports the simulator that is next to it (`sys.path.insert(0, str(Path(__file__).parent))` and then `import simulator`, removing any earlier module of that name from `sys.modules`).
- Properties have the names of the simulator (a list `lengths` may be `length`), and the kinds the names of the classes or of the words that select them. With one kind of part any name is good.
- The score is positive for good designs, for example one over the mass if the mass has to be small. A broken rule multiplies it by `exp(-50 * sum of the relative violations)`. ValueError means that the design is not allowed. A total that is exact is reached by scaling the property inside the score.
- The ranges that the description does not give are chosen so that the best design is not at their ends.
- `mesh` is always 1. Ignore it, and do not use it as the number of points.
- Check it: run a random search and a local one, and see that the best design makes sense and obeys the rules.

Write also `CHECKS.md` in this folder: one line for each problem with what you checked in its physics and the best score that you found.
