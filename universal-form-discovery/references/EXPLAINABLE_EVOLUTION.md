# Explainable evolution

A search that breeds candidates and can say how it reached the winner. `tools/ufd_evolve.py` holds the core and applies
it to laws hidden in tables of numbers. `tools/ufd_loading.py` applies it to filling a vehicle with boxes.

~~~sh
python tools/ufd_evolve.py run templates/evolve-law.example.json --out law.json
python tools/ufd_evolve.py verify law.json
python tools/ufd_loading.py run templates/vehicle-loading.example.json --out loading.json
python tools/ufd_loading.py verify loading.json
~~~

The first example receives the distance and the period of eight planets and returns `T = 0.999522*a^(3/2) + 0.00166451`,
Kepler's third law. The second loads a van with 84 boxes and proves that the plan cannot be improved, because everything fits.

## What an explanation contains

| Part | Question it answers | How it is checked |
|---|---|---|
| Genealogy | How was it reached? Every edit from the founder to the winner, with its gain | `verify` recomputes every score in the chain |
| Anatomy | Why is each part there? The loss when it is removed | Recomputed from the reduced candidate |
| Replay | Would it happen again? | `verify` repeats the whole search and compares digests |

The genealogy often has a single step. That means the ordered search found the answer and no breeding was needed.

## Laws

A candidate has the form **g(y) = c₀ + c₁t₁ + …**. Here g is y, log y, y², 1/y or 1/y², and each t is a product of powers,
optionally multiplied by the sine, cosine, exponential or logarithm of another product.

1. **Change the view.** Many formulas are sums once the target is transformed. The hypotenuse becomes
   `y^2 = a^2 + b^2` and the thin lens `1/y = 1/p + 1/q`.
2. **Solve, do not guess.** Coefficients come from least squares. The constant inside a function is tuned by a line search.
3. **Simplest first.** All pairs among up to 180 short terms are compared with a closed formula. Building the table costs
   about 1.6 µs per pair, and reusing it for another change of variable 0.1 µs (one core of the test machine).
4. **Breed the rest.** Children change a power, a function, a term or the view. Some add the term that best follows the
   remaining error. Views do not compete for survival. A complete candidate costs about 0.7 ms.
5. **Prefer short.** The score is a description length: error, coefficients and structure, all in bits.

A quarter of the rows never influences the choice, and the report gives the error on it. Each term needs five fitted rows,
because with fewer the search memorized the planets instead of finding Kepler's law.

## Loading

A **rule** is a formula that scores every possible block of equal boxes. The rule was bred on generated loads:

~~~text
fill * tight * unit * reach^2 - base * size
~~~

It prefers blocks that fill the gap, cover one of its sides, use big boxes and leave gaps that other boxes can complete,
and it penalizes wide blocks that take much of the vehicle. A **plan** is a rule plus exceptions such as "at step 7 take
the 2nd choice". A beam search proposes exceptions and evolution combines them. The report gives the value of each one.

`check_plan` shares no code with the loader. It checks single boxes in whole numbers: overlap, walls, orientation,
quantity, payload and complete support. Axle loads, crushing strength, unloading order and curved walls are not modelled.

## Results

[Protocol, frozen before the runs](https://github.com/FulhR/UFD/blob/main/benchmarks/EVOLVE_PROTOCOL.md)

**Thirty laws not used in development**, five seeds each. Recovered means an error below 1e-6 on fresh rows, also outside
the original range. [Data](https://github.com/FulhR/UFD/blob/main/benchmarks/evolve-laws.json)

| Method | Candidates | Runs recovered | Laws recovered in most seeds | Median seconds |
|---|---:|---:|---:|---:|
| Complete evolver | 3,000 | 53/150 | 11/30 | 2.2 |
| Only breeding | 3,000 | 45/150 | 9/30 | 2.0 |
| Only ordered search | fewer | 40/150 | 8/30 | 0.6 |
| gplearn 0.4.3 | 20,000 | 6/150 | 1/30 | 6.9 |
| `ufd_symbolic.py` | 3,000 | 0/150 | 0/30 | 2.9 |

With 1% noise no method meets the exact criterion. The median squared error against the true law is 0.001 of the variance
for the evolver and 0.53 for `ufd_symbolic.py`.

**700 public loads** (BR1 to BR7), every base completely supported, 3,000 plans per load.
[Data](https://github.com/FulhR/UFD/blob/main/benchmarks/loading-br.json)

| Method | Mean fill | Seconds per load |
|---|---:|---:|
| Hand-written rule | 86.03% | below 0.01 |
| Bred rule, one pass | 88.11% | below 0.01 |
| Bred plan | **93.77%** | 9.4 |
| Best mean with stability in a [2014 review](https://eprints.soton.ac.uk/364226/) (Araya and Riff) | 94.74% | not compared |

Without the development cases the bred plan reaches 93.82%. Of the 14 means with stability in that review, 8 are lower
and 6 are higher. Some of those methods accept partly supported boxes, so the comparison is approximate. Work after 2014
was not reviewed.

**Predictions.** Three held: `ufd_symbolic.py` recovers at most 5 laws, the bred rule gains at least 1 point, and the plan
stays below the best published mean. Three failed: the evolver recovered 11 laws and not 12, the ordered search alone
recovered 75% of its runs and not 80%, and the plan exceeded the predicted ceiling of 93.5%.

## What did not work

- **Carrying parts of earlier laws into new searches.** Tilting the search towards powers and functions of other
  recovered laws gave 42 of 120 recoveries, against 47 without it. The option was removed.
- **Joining supported surfaces of equal height.** On 16 loads it was slower and did not fill more. It was removed.
- **Nested formulas.** The evolver cannot express quotients of sums, such as a center of mass, or a function of a sum.
  Those are most of the 19 laws it misses.

## Limits

Symbolic regression and packing with blocks are established fields. The change of variable, the pair search and the beam
are known ideas, and no claim of novelty is made for them. The laws were already known. Dedicated symbolic regression
systems recover more of the Feynman equations, usually with far more computation, and were not run here.

## Adding a problem

Pass `evolve` an object with `founder(rng)`, `mutate(rng, genome)`, `crossover(rng, a, b)` and `score(genome)`, where lower
is better and genomes are hashable. For `explain`, add `ablate(genome)`, `describe(genome)` and `encode(genome)`.
Optional methods are `founders()` for an ordered first search and `niche(genome)` to protect different views.
