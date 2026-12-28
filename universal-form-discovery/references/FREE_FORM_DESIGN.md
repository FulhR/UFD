# Free-form design

`tools/ufd_freeform.py` looks for a shape without being given one. It needs a law that is linear in its sources, and a goal: be strong on one set of
points while staying below a limit on another. The score is the smallest strength on the first set divided by the largest on the second.

~~~sh
python tools/ufd.py run freeform templates/freeform.example.json --out research/cage.json
python tools/ufd_freeform.py explain research/cage.json     # the path, the mathematics and the building plan
python tools/ufd.py verify research/cage.json
~~~

## What it does on its own

1. **Textbook.** Scores the simplest shapes, one at a time.
2. **Race.** Compares families: rings around an axis, two-fold, three-fold and no symmetry. It keeps the simplest one among the best.
3. **Grow.** Adds one degree of detail at a time. A degree that gains less than `min_gain` is abandoned. After three failures in a row it stops.
4. **Certify.** Bounds the field at every point of both spheres.
5. **Rival.** Optimizes the four dimensions of the classical trap, a pair of opposite coils, in the same space and with the same limits.
6. **Coils.** Frees the current of every block of conductor, and searches again with the worst points of a finer mesh until both meshes agree.
7. **Carve.** Removes blocks while the total loss stays below `simplify`.
8. **Recheck and tolerance.** Measures on a third mesh, and with small errors in every current.

Each step is stored with its score and the reason for the decision. `verify` computes the ideal fields, the certificate, the coils, their real units and the rival again. It does not repeat the search, the trials with wrong currents or the loss without each part.

## Laws

- `vacuum`: the field is the gradient of a harmonic potential in a ball without sources, and it is zero at the centre. This covers static magnetic and electric fields, gravity, steady heat flow and ideal flow. `wall` is the radius where the field must be strong and `source` the radius where the sources start.
  With `build`, it designs circular windings for a magnet. `current_limit` is in units of (field limit)/(μ0 · length). It is easier to give `scale` in tesla, metres and A/mm².
- `table`: any other linear system. Give `sources` (names), and `strong` and `limit` as one list per source, with a vector for each point. Compute those responses with a simulator of the field in question. `zero` lists points where the field must vanish.

## Two facts behind the numbers

**Certificate.** On a great circle each component of a field of degree $l$ is a trigonometric polynomial of degree $n=l-1$. If its largest value on the sphere is $M$, then
at distance $d$ it is still at least $M\cos(nd)$, and by Bernstein's inequality it changes by at most $nMd$. The sphere is divided until these facts decide every cell. Rounding is
covered by a margin, not by directed rounding.

**Ceiling.** With the wall at radius 1 and sources outside $a$, no field that is zero at the centre scores more than $1/a$. Each component is a sum of
homogeneous harmonic polynomials, and different degrees are orthogonal on a sphere, so the mean of $|F|^2$ on radius $r$ is $\sum_{n\ge1}\beta_nr^{2n}$ with $\beta_n\ge0$. There is no $n=0$ term, because it is the field at the
centre. The mean on radius 1 is then at most $a^{-2}$ times the mean on radius $a$, which is at most the square of the limit, and the minimum is not above the mean.

## Fields from a table of responses

When the goal is a field that is strong on some points and weak on others, and you already have the response of each source at each point, use `tools/ufd_maxmin.py`. It takes the `table` format of the tool above, and needs NumPy.

~~~sh
python tools/ufd.py run maxmin templates/maxmin.example.json --out research/sound.json
python tools/ufd_maxmin.py explain research/sound.json
python tools/ufd.py verify research/sound.json      # measures the shape again without NumPy
~~~

It maximizes the smallest strong field divided by the largest one on the limits. It starts hot, when every point counts, cools until only the worst points count, and then pushes the best shape and
heats it again. It works for antennas, loudspeakers, coils, electrodes or heaters. On 72 unseen problems it beat six standard methods with equal time, with ties in more than half of the problems.
Almost all of its lead over SLSQP comes from one field, so also run SLSQP when the result matters. [Results and limits](https://github.com/FulhR/UFD/blob/main/benchmarks/MAXMIN.md).

The result is the best shape found, not a proven optimum. Before you report an advantage, attack it with the [red team](RED_TEAM.md).

## Reality filter

A shape can win only because it exploits what a simple model leaves out. `tools/ufd_reality.py` takes the scores of a design and of its rival, both unchanged, under several models and
returns a label. The scores can come from any simulator, so it works for any field. Higher is better.

~~~sh
python tools/ufd.py run reality templates/reality.example.json --out research/label.json
python tools/ufd.py verify research/label.json --spec templates/reality.example.json
~~~

| Label | Meaning |
|---|---|
| `robust` | It wins in every realistic, mesh and variation case, by more than the stated errors |
| `fragile` | It wins in the realistic and mesh cases, but not in every variation |
| `simple-only` | It wins in the simple model and loses in a realistic one |
| `numerical` | The advantage disappears with a finer mesh |
| `not-an-advantage` | It does not win in a realistic model, nor in the simple one if there is any |
| `undecided` | The errors are too large somewhere, or no realistic case was given |

Mark each case as `simple`, `realistic`, `mesh` or `variation`. `threshold` is a score that the design must also reach, such as 0 for a force that must still push. Choose the cases and
the size of the variations before the search. The label is only as good as the scores, and it says nothing about effects that no case includes. A robust label does not say that
the advantage is large. The example is a [real case](https://github.com/FulhR/UFD/blob/main/benchmarks/VACUUM_FORCE.md): a shape 48 % better in the ideal model that fails with a real thickness.

## When the field must not vanish

The tool above assumes a zero at the centre. To forbid zeros, as in the [cage without a hole](https://github.com/FulhR/UFD/blob/main/benchmarks/HOLE_FREE_CAGE.md):

- Require a floor for the strength inside. Start the search with a high floor and lower it, because shapes with and without a zero are not connected.
- Look for the lowest field by descent from many points. Samples miss narrow zeros. Check that the degree of the field direction over the wall is 0.
- Compare with rivals in every orientation. A rule such as an opening can hurt a classical design only because of how it is placed.
- If it must be wound, limit the curvature of the current lines inside the search, for the rival too, and measure the design made of separate wires. Removing tight loops afterwards can [turn a lead into a loss](https://github.com/FulhR/UFD/blob/main/benchmarks/HOLE_FREE_WINDING.md).
- Check the field of the design with a second method before the final search, not only after it.

## Limits

- A result is the best shape found, not a proven optimum. The ceiling is not reached.
- Field strength is not the whole design. Heat, forces, quenches, supports, field errors in position and how particles enter are not modelled.
- The field is zero at the centre. Trapped atoms can flip their spin there and escape.
- Coils are only designed for the ring family.

See the [comparison with other methods](https://github.com/FulhR/UFD/blob/main/benchmarks/FREEFORM.md).
