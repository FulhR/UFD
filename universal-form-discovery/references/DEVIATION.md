# Behaviour that the theory does not explain

Many new effects first appeared as a small difference between careful measurements and a theory that worked. This tool looks for
such a difference and tries hard to explain it away.

~~~sh
python tools/ufd_deviation.py run templates/deviation.example.json --out found.json
python tools/ufd_deviation.py verify found.json
~~~

It needs NumPy and SciPy. The example holds made-up periods of a pendulum and the formula for small swings. The tool finds that the
period also depends on the swing.

## What to give

| Field | Meaning |
|---|---|
| `x`, `y` | One to five variables and the measured result, 12 to 5,000 rows |
| `theory`, `parameters` | A formula with its free constants, each as `[start, lowest, highest]` |
| `error` or `covariance` | The stated error of each row, or the full table |
| `group` | The instrument, laboratory or campaign of each row |
| `order` | When each row was taken |
| `reach` | How far a new measurement could go, as `{"x": [low, high]}` |
| `rounds` | More than 1: accept what it finds, add it to the theory and look again |

If the theory is not a formula, write a Python file that defines `case` with the same fields and `theory(x, p)`, where `x` and `p`
are dictionaries. A Python case can be run, but not checked with `verify`.

## What it does

1. Fits the constants of the theory, so that no correction is credited with what a constant can do.
2. Tries powers, exponentials, saturations, thresholds, peaks and waves, products of them, and every pair. That is about 100,000
   to 250,000 hypotheses with one variable and 8 million with four or five.
3. Repeats the whole search on 400 sets of shuffled leftovers. **`chance`** is how often shuffled data do as well, so trying more
   hypotheses raises the bar. It cannot go below 0.005 with 400 sets.
4. Repeats it after giving each instrument its own offset and gain, and removing a slow drift. Then it asks whether all the
   instruments see the same correction, whether it survives without the three strongest rows and whether it predicts unseen rows.
5. Lists the forms that the data cannot separate, and the measurement that would refute the candidate or separate the forms.

| Verdict | Meaning |
|---|---|
| `candidate` | A deviation that nothing above explains away |
| `theory_enough` | No correction beats the shuffled data. `would_have_seen` gives the size it could have noticed |
| `instrument_effect`, `drift`, `few_rows` | The cause is probably the measurement |
| `unexplained_scatter` | The errors are larger than stated, without any form |
| `undecided` | Something is there, but these rows cannot say what |

## Before you call it new physics

- **Read `not_checked`.** Without `group`, an error of the only instrument looks exactly like a discovery.
- **Confirm it on other data**, with the form fixed beforehand. In real supernovae a candidate at 4.9 standard errors in one
  survey was not seen in another.
- **Search the literature**, and check that the theory was used inside its limits. Most candidates are known effects.
- **Count your searches.** `chance` covers the hypotheses of one run, not several runs with different variables or cuts.
- The form is a description. Several usually fit, and the true one may be outside the grammar.

## How good it is

[Results](https://github.com/FulhR/UFD/blob/main/benchmarks/DEVIATION.md) on 40 hidden laws and 60 traps: it found 35 of 40 and gave 2 false alarms, and after a
correction 35 of 40 and none. An ordinary spline test **detects deviations just as well**. What this tool adds is the law, which stays
useful beyond the measured range, the name of the cause when it is not new, and the next measurement.
