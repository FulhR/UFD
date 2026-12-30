# Begin from a simulator and a description

`ufd_investigate.py` and `ufd_rivals.py` need a written problem: the kinds of part, their ranges, the rules and the goal. `ufd_begin.py` writes it from an ordinary simulator and a description, and stops when something cannot be known. It needs only the standard library. It runs your Python file, so never use one that you did not write or read.

~~~sh
python tools/ufd_begin.py templates/begin.example.py --about templates/begin.example.txt --claims templates/begin.example.json --out begun
python tools/ufd_investigate.py begun/field.py --out study      # when nothing is missing
~~~

The simulator is one function that receives the parts of a design as several lists, as one list of tuples, dictionaries or objects, or as plain numbers, and returns a number or named results. It does not have to know about Arjé.

## Who does what

| Step | Who | How |
|---|---|---|
| Read the description | You, the agent, in `claims.json` | One claim for each fact, with its exact words |
| Check the reading | The tool | The words must be in the text, the number and its unit in the words, and every number of the text explained |
| Kinds of part, properties, units | The tool | From the code, its documentation and trial calls |
| Accepted values, count and order of parts, level of detail, what has no effect | The tool | By running the simulator |
| Ranges that nobody gave | The tool | Widened until the best design no longer leans on them |
| A rule that is missing | The tool | The goal improves without end, and it says which results and sizes could stop it |
| Whatever is missing | The person | The tool says which sentence to add. **Do not fill it in yourself** |

Every fact in `plan.json` and `begin.md` is `said`, `measured`, `proposed` or missing. Show the person the proposed ones, above all a comparison "at the same mass" that nobody asked for, and the sizes that nobody limits.

## The claims

A list of objects, or `{"claims": [...], "units": [...]}`:

~~~json
[{"of": "goal", "name": "deflection", "way": "min", "quote": "bends as little as possible"},
 {"of": "result", "name": "stress", "high": "200 MPa", "quote": "should not see more than 200 MPa"},
 {"of": "property", "name": "heights", "low": "5 mm", "high": "10 cm", "quote": "any height between 5 mm and 10 cm"},
 {"of": "none", "quote": "The old arm sagged 9 mm."}]
~~~

| `of` | What it is |
|---|---|
| `goal` | The result to improve, with `way`: `max` or `min` |
| `result` | A limit of a result |
| `property` | A range of a property of each part, or of a number of a design without parts |
| `total` | A limit of the sum of a property over the parts. With `low` equal to `high` it is fixed |
| `count` | How many parts. `name` is `count` |
| `condition` | An argument with one value for the whole design: `low` equal to `high` |
| `same` | A result that is equal for every design without saying how much, as in "for the same mass" |
| `none` | A number that is not a rule |
| `unclear` | A rule that you cannot express with the names of the simulator. The tool then stops and shows it |

- `name` is the name in the simulator: the key of the result, or the argument, field or key of the property.
- `low` and `high` are written as in the text, with their unit: `"5 mm"`. The tool converts them. Give only one of them for "at most" and "at least".
- `quote` is copied word for word. Keep it short, but include the number and the words that say what kind of limit it is.
- `kind` is needed when a limit is only for one kind of part. Use the name of the class or the word that selects it.
- `why` is for a number that follows from the words but is not in them as the simulator needs it. Write the number as the simulator uses it and, in `why`, how it follows. The plan labels it `proposed`, so that the person confirms it. Examples: "4 m on either side" gives `"low": "-4 m"`, a diameter gives a radius, "40 %" gives 0.4 if the simulator returns a fraction, and "no layer may be stressed beyond what it can carry" gives a ratio of at most 1.
- `units` is for a unit that the tool does not find: `{"name": "loss", "unit": "dB", "quote": "transmission loss over the band [dB]"}`, copied from the simulator. Your unit replaces the one that the tool read. If the words do not contain it, add `why`.
- If the text does not give something, leave it out. The tool asks for it.

Read what the tool answers before you go to the person. A refused claim, a number that is not explained or a unit that is not found are yours to correct, if the words of the text or of the simulator allow it. A fact that nobody gave is for the person.

Without `--claims` the tool reads only sentences in a plain form, such as "Minimize the mass", "The stress is at most 200 MPa", "Each segment has a height between 5 mm and 10 cm" or "The total length is 1 m". It does not guess the rest: it says what it did not understand. A line that begins with `Note:` is ignored.

Without a simulator it lists the parts, limits and goal that the text gives and writes an empty `simulator.py` to fill in.

## Exact results

When the text fixes a total or a result exactly, such as a ratio of 25, the tool scales each design to give it. A search on the plan therefore shows numbers before scaling. `ufd_begin.real_design("begun/plan.json", design)` returns the sizes to build.

## Limits

- In the last test with new problems it recovered 86% of the facts, named 8 of 12 missing facts and gave a good start in 6 of 12. Review the plan.

- It does not know whether the simulator is right. Add `published` results to the question, as [AUTONOMY.md](AUTONOMY.md) explains.
- It cannot see a wrong reading that the words allow, such as taking the limit of one result for another with the same unit.
- It cannot notice a missing limit when the goal has a best value at an absurd size. It shows the size of every part that nobody limits: read it.
- If a simulator is written in a way that it does not understand, it says that no call works. Pass the parts as one list of tuples, dictionaries or objects, and name their numbers in the documentation.
- A range can stop too early if the first look does not see a better region far away.
- Whole numbers are searched as continuous ones and rounded.

[Results](https://github.com/FulhR/UFD/blob/main/benchmarks/BEGIN.md).
