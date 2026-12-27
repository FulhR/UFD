# A light sail that spreads, protocol fixed before the final searches

**Question.** A laser of one colour pushes a very light sail to a fifth of the speed of light. The sail sees the laser up to 22% redder at the end, so published sails must reflect a wide band, and that costs mass or reflection. How much shorter is the acceleration if the sail is a grid of ribbons whose spacing grows during the flight, so that a narrow and very light mirror follows the colour?

This is a new subject for UFD. Its earlier test on antireflection coatings also used thin sheets, but not grids, sails or anything that moves.

## What was known before

- [Ilic, Went and Atwater 2018](https://pubs.acs.org/doi/10.1021/acs.nanolett.8b02035) and [Santi et al. 2022](https://www.nature.com/articles/s43246-022-00240-8) optimize fixed sheets. [Jin et al. 2020](https://arxiv.org/abs/2005.04840) and others optimize fixed grids. A [2025 review](https://arxiv.org/abs/2502.17828) compares them: the best fixed one is a silicon grid with 1.9 Gm (millions of km).
- The review says that a laser that changes its colour would solve the problem but may be unrealistic, so "the sail must carry the burden".
- A [2026 preprint](https://doi.org/10.5281/zenodo.24662296), which we know only from its summary, gives a lower limit of 0.845 Gm for silicon sails whose optics do not change with time.
- Several searches on 2026-12-27 found no sail that changes its spacing to follow the colour. That does not prove that there is none.

## What was seen before fixing this

The first idea was flat sheets with growing gaps. It gains only 1% to 5%, and was dropped. A quick search of grids with an earlier program gave, with a period known to 1%, about 0.89 Gm for silicon, 3.2 for nitride and 7.7 for silica, against 1.9, 12.3 and 85 for fixed grids. So those three cases are not a blind test. **The other five were not explored.**

The idea came from Claude, not from UFD. What UFD does alone is measured in steps 1 and 2.

## Model

Ribbons of one material and one thickness in vacuum, light at a right angle with its field along the ribbons. Ribbons are rigid and only the air between them grows. 100 GW on the sail, 10 m² at its widest, the material without absorption and with a constant index. Baseline: payload of 0.1 g, laser of 1200 nm, 0.2 c.
Eight cases: silica, nitride, titania and silicon in the baseline; nitride and silicon with 1 g; nitride and silicon up to 0.1 c.

Ribbons, gaps of at least 50 nm and sheets of at least 20 nm. The period of the spreading sail has an unknown error of up to 1%, and its reflectance is averaged over it. The fixed sail has no error, which favours it.

## Steps

1. `kinds`: `ufd_rivals` receives a fixed grid and the kinds of number. Does it find by itself that the sail should spread?
2. `alone`: `ufd_investigate` receives the eight cases as its catalogue. It answers another question: whether a complicated spreading sail beats a simple one.
3. `duel`: the best spreading sail with up to 6 free numbers against the strongest fixed grid with up to 7 and four ribbons, and the strongest pile of up to five fixed sheets. Then the red team.
4. `second`: a second program, which solves the currents inside the ribbons and shares no step with the first.

## Success

- **Goal:** at least 10% less distance than the strongest fixed sail found, in the eight cases, with the error of 1%, and confirmed by the second program within 2% of the distance.
- **Alone:** step 1 finds the spreading kind in the eight cases.

Reported in any case, without a criterion: tilt of 0.1° to 3°, errors of the period up to 3%, and how much the mechanism that moves the ribbons may weigh.

## What this cannot show

That such a sail can be built. The mechanism, heat, absorption, stability, bending, light with another direction of the field and dust are not modelled.
