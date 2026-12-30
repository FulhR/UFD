# Missing rivals and whole investigations

Two tools for any agent. Both read your own Python file and run it, so never use a file that you did not write or read. They need only the standard library.

## Which kind of rival is missing?

~~~sh
python tools/ufd_rivals.py templates/rivals.example.py --out rivals.json
~~~

An advantage often disappears because nobody thought of a better kind of rival: a cone in two parts instead of one, two dampers instead of one, a first dose larger than the rest.
Every rival hides assumptions: how many parts it has, which numbers are equal or mirrored and which were left at their usual value. The tool drops them one at a time, optimizes each new family and keeps the best for each count of free numbers.

You declare the parts, their numbers with bounds and a score that accepts any list of parts:

~~~python
problem = {
    "name": "Beam in steps", "score": stiffness, "meshes": [1, 4], "ordered": True,
    "parts": {"segment": {"length": [0.05, 1], "height": [0.2, 1]}},   # a third value is the usual one
    "rivals": [[["segment", {"length": 1}]]],                          # what you already considered
    "numbers": 4, "most": 4,                                           # limits of a simple rival
}
~~~

If you give a `design`, the tool also simplifies it until it is as simple as a rival. This is often the quickest way to a strong one.
Give the same dictionary to `ufd_redteam` as `families`, and the audit includes this check. Without it, the audit says that other kinds were not tried and cannot end in `stands`.

- **Read the front.** It gives the best score for each count of free numbers, so you can see how simple a rival can be and still come close to your design.
- **`closed`** means that every single change of the best families was tried. It is not a proof.
- **`conclusive: false`** means that nothing was found but too little was tried. Slow programs need this warning: with 12,000 evaluations of a program that takes 0.05 s, only about 40 families fit.
- **Declare more kinds of part than you need.** A kind that nobody declares is never tried.
- **The bounds matter.** A part can only do what they allow. Give a usual value to every number that people normally leave alone.
- **Refuse what is not allowed** with ValueError inside the score, such as a design with fewer doses than prescribed. Otherwise the tool will use the gap.

## A whole investigation

~~~sh
python tools/ufd_investigate.py templates/investigate.example.py --out study
~~~

You give a field with several questions. The tool checks each program against known results, chooses the question with most room, freezes the rules in `protocol.json`, looks for rivals and for a free design in turns until neither improves, audits the result and concludes. If an audit finds a stronger rival, it is adopted and the audit is repeated.

| Conclusion | Meaning |
|---|---|
| `advantage` | The free design beats every rival found within the limit of free numbers, after the audit |
| `no advantage` | A simple rival does as well |
| `undecided` | The programs fail their known results, the audit found an error that a stronger rival does not correct, or the searches of a free design from nothing did not reach the best simple rival |

`report.md` explains each step. Report the checks that were not made, and supply what they need: a second method, rules about what can be made, new samples.
With three meshes or more, the last one is kept for the audit. If it changes the gain, both are settled and measured on it.

**The questions are yours.** The tool chooses among them and does not invent physics. If you only have a simulator and a description, [ufd_begin.py](BEGIN.md) writes the problem and lists what is missing. The conclusion is about your program, so a wrong program gives a wrong conclusion, and it says nothing about novelty: search the literature before calling a design new.

**Rules that conflict.** If the best designs lie where several rules are just met, a score with penalties has a sharp ridge and a search that sees only the score stops on it. Give the problem its `terms`: the values whose minimum is the score, and the rules as numbers that must not be negative (`ufd_rivals.py --help`). It needs SciPy; prefer 1.15, because 1.16 to 1.18 can crash, and on Windows the tool cannot protect itself. In [passive levitation](https://github.com/FulhR/UFD/blob/main/benchmarks/LEVITATION.md) Arjé failed alone without them and reached the best arrangement with them, but missed its strongest simple rival. The corrected search finds such rivals more often, but it still gets the size of some gains wrong in [another test](https://github.com/FulhR/UFD/blob/main/benchmarks/TWO_KINDS.md). In [18 easier problems](https://github.com/FulhR/UFD/blob/main/benchmarks/CONFLICTING_RULES.md) they did not improve the conclusions. Before you trust a gain, simplify the final design by hand too: make its numbers equal or mirrored until it is as simple as a rival, and settle it again.

**Errors to cancel.** If the score says how small some errors are, as in an even field, a flat filter or a constant force, give the problem its `errors` instead of `terms`: a function that returns each error with its sign, always as many and in the same order. The score still decides. In [18 new problems](https://github.com/FulhR/UFD/blob/main/benchmarks/CANCELLATION.md) Arjé was right in 17 with them, once a stronger rival was known, and in 8 without them.

~~~python
def errors(coils, mesh):
    middle = field(coils, 0.0)
    return [field(coils, x) / middle - 1 for x in points(mesh)]
~~~

**New data.** If the score depends on random data, `samples` can be a function: `samples(k)` returns `{"name", "score"}` with data number k. The audit asks for as many as it needs, up to `samples_budget`.

It does not replace a review: in our three general tests 27, 26 and 32 of 36 conclusions were correct, always below the target of 90%. Most mistakes are advantages announced larger than they are. It misses advantages when only a score is given and many errors must cancel. That test allowed 3,000,000 evaluations, so use `--budget 3000000` for the same effort. [Results](https://github.com/FulhR/UFD/blob/main/benchmarks/AUTONOMY.md).

