# A light sail that spreads during the flight

**Question.** Does a sail of ribbons that move apart while it accelerates need less distance to reach its final speed than the best fixed sail, with the same laser?

**Answer.** Yes, in our calculations. With the spacing known to 1%, it needs 25% to 88% less distance than the strongest fixed sail found, in the eight cases. The goal was 10%. **It is calculated, not built**, and nothing here shows how to move the ribbons.

**These numbers ignore heat.** [With a limit of temperature and a mechanism](LIGHTSAIL_HEAT.md) the advantage survives only with extremely pure silica or nitride, in 2 of 8 cases. With common purity, titania or silicon, a fixed sail is better.

[Protocol](LIGHTSAIL_PROTOCOL.md) · [Program](lightsail.py)

## The idea

A laser pushes a very light sail. As the sail gains speed it sees the laser redder, 22% at a fifth of the speed of light. A fixed sail must reflect that whole band, which needs thick material.
A grid of thin ribbons can reflect one colour almost completely with very little mass. If the spacing grows during the flight, that colour follows the laser.

## Results

Distance to the final speed, in millions of km. 100 GW, 10 m² and 1200 nm. Payload of 0.1 g and 20% of the speed of light unless the case says otherwise.

| Case | Spreading grid | Best fixed grid | Best fixed sheets | Less distance |
|---|---|---|---|---|
| Silica | **7.77** | 84.2 | 64.1 | 88% |
| Silicon nitride | **3.27** | 12.3 | 31.4 | 73% |
| Titania | **2.81** | 9.18 | 28.1 | 69% |
| Silicon | **0.875** | 1.89 | 6.77 | 54% |
| Nitride, payload of 1 g | **7.10** | 17.5 | 36.4 | 59% |
| Silicon, payload of 1 g | **4.31** | 5.79 | 11.0 | 25% |
| Nitride, up to 10% of the speed of light | **0.665** | 1.48 | 5.97 | 55% |
| Silicon, up to 10% of the speed of light | **0.181** | 0.284 | 1.34 | 36% |

Silica, nitride and silicon in the baseline were explored before fixing the protocol, so those three are not a blind test. The other five are.

- **Against the literature.** The best published fixed sail that we found is a silicon grid with [1.9](https://arxiv.org/abs/2502.17828). Our program gives 1.92 for a grid like it, and our own search 1.89.
- **Against a limit for fixed optics.** A [2026 preprint](https://doi.org/10.5281/zenodo.24662296), which we know only from its summary, gives at least 0.845 for silicon sails that do not change with time. Ours reaches 0.810 if the spacing is known to 0.3%, and 0.875 with 1%. A moving sail is outside that limit, so this does not contradict it.
- **The silicon design.** Ribbons 104 nm wide and 68 nm thick, 1,081 nm apart from centre to centre at the start. The spacing grows 30% in about 25 seconds.
- **Second program.** It solves the currents inside the ribbons and shares no step with the first. The distances agree within 0.3% with equal averages. The stored step 4 of the protocol compared a coarse average with a fine one and differs by up to 3.4% in silica, so this comparison was repeated in `extra`.
- **Red team.** No error found in the eight cases. Verdict `incomplete`: no limits between points were supplied, and too few other fixed kinds fit in its budget. Our own search of fixed grids, with up to four ribbons, was larger.

## What UFD did alone

- **It found the idea without being told**, in the eight cases: it received a fixed grid and a list of numbers that usually stay at zero, and reported that the growth of the spacing was missing. But that number was on the list because Claude had the idea first.
- **The whole investigation** chose silicon and concluded `no advantage` for complicated spreading sails: one ribbon and a steady growth do as well as anything else it tried.

## How fragile it is

| Error of the spacing | Silica | Nitride | Titania | Silicon |
|---|---|---|---|---|
| none | 5.72 | 2.70 | 2.34 | 0.804 |
| 1%, used above | 7.77 | 3.27 | 2.81 | 0.875 |
| 2% | 12.1 | 4.57 | 3.89 | 1.06 |
| 3% | not allowed | 6.01 | 5.08 | 1.29 |

- **Tilt.** With 0.3° the baseline cases lose less than 2%. With 1°, nitride loses 18% and silica starts to send light sideways.
- **Weight of the mechanism.** In silicon it can weigh 0.24 g before the fixed sail wins, twice the 0.12 g of the ribbons. In nitride, 1.9 g.
- **Heat.** For the same material it absorbs 3 to 4.4 times more light than the best fixed grid in the baseline cases, with less mass. This can rule out silicon, which can overheat out of control in [published calculations](https://arxiv.org/abs/2110.06185).
- **Another way to compare**, added after the results. If the area is free and the laser array has a given width, the product of power and width falls by 67% in silica, 54% in nitride, 52% in titania and 45% in silicon.

## What it does not show

- **That it can be built.** There is no mechanism, and stability, bending, dust and temperature are not modelled.
- **One direction of the field.** The light must keep its field along the ribbons. A sail that spins, or light without a fixed direction, needs a grid in two directions, not calculated here.
- **Every fixed sail.** Only grids of one thickness and flat sheets were optimized. The published crystals with holes are worse than the best grid in silicon, but we did not optimize them.
- **A laser that changes its colour** would give a fixed grid the same gain. The review considers it unrealistic with present lasers.
- **That the idea is new.** Several searches found no sail that changes its spacing to follow the colour. That is not proof, and no specialist has reviewed this.
- **An optimum.** The designs are the best ones found.

## Reproduce

~~~sh
pip install numpy
python -m benchmarks.lightsail check
rm -r benchmarks/lightsail && mkdir benchmarks/lightsail   # stored cases are skipped
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for step in kinds duel second extra alone; do python -m benchmarks.lightsail $step; done   # about 12 minutes with 4 cores
~~~
