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

Each step is stored with its score and the reason for the decision. `verify` computes the ideal fields, the certificate and the coils again. It does not repeat the search.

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

## Limits

- A result is the best shape found, not a proven optimum. The ceiling is not reached.
- Field strength is not the whole design. Heat, forces, quenches, supports, field errors in position and how particles enter are not modelled.
- The field is zero at the centre. Trapped atoms can flip their spin there and escape.
- Coils are only designed for the ring family.

See the [comparison with other methods](https://github.com/FulhR/UFD/blob/main/benchmarks/FREEFORM.md).
