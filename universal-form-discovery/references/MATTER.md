# Matter that nobody has described

A compound can exist for a long time when no mixture of other phases of its elements has less energy. This tool writes hypotheses and
judges them against every rival phase that you list.

~~~sh
python tools/ufd_matter.py swaps templates/matter-swaps.example.json
python tools/ufd_matter.py run templates/matter.example.json --out found.json
python tools/ufd_matter.py verify found.json
~~~

It needs no packages. It does not calculate energies: they come from a program of electronic structure or a trained potential.

## Steps

1. **Check the calculator** with compounds already made and with others known to be unstable. Write the goals before.
2. **Write hypotheses** with `swaps`: known structures with ions exchanged for others of the same charge.
3. **Gather all the rivals**: every phase of every subset of the elements, from the open databases. A missing rival gives a false
   discovery. Add rivals of your own too: the same formula in the structures of similar compounds, and other proportions.
   Calculate the simpler members of the family that the databases lack (for KRb2BO3, also K3BO3 and Rb3BO3). Two false
   discoveries fell that way.
4. **Judge** with at least two methods that do not share their approximations. One method that refutes is enough to drop it.
5. **Try to refute** what is left: other structures, vibrations, heat and a direct quantum calculation.
6. **Search for it** in the databases by formula and by set of elements, and in the literature. Say where you looked.

## What the case holds

| Field | Meaning |
|---|---|
| `candidate` | `formula` and `energies`, in eV per atom, one for each method |
| `rivals` | The same for each phase. Another structure of the same formula also needs `structure` |
| `margin` | How far below the best mixture it must be, 0.005 eV per atom if absent |
| `tests` | `other_structures`, `vibrations`, `heat`, `second_method`, `novelty`, each with `passed` and a `note` |

All the energies of one method must share one reference. Do not mix programs or databases inside a method.

## Verdicts

| Verdict | Meaning |
|---|---|
| `refuted` | With some method a mixture, or another structure, has less energy, or a test failed |
| `weak` | It wins by less than the margin with some method |
| `undecided` | The rivals of some method cannot make its atoms |
| `stable, tests missing` | It wins with every method, and `tests_missing` says what is left |
| `candidate` | It wins and passed every test. It is still a calculation: only a laboratory can say that it exists |

## What the proof covers

For each method the answer has prices of the elements. No rival costs less than its atoms at those prices, and the best mixture costs
exactly that, so no other mixture is lower. `verify` checks this with fractions and does not search again. The proof does not cover
errors of the energies, phases that nobody listed, or temperature, except through `heat`.

The first uses are in benchmarks/NEW_MATTER.md and benchmarks/NEW_MATTER_ROUND2.md of the repository.
