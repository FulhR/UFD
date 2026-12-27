# Heat and mechanism of the spreading sail, protocol fixed before the searches

**Question.** [The spreading sail](LIGHTSAIL.md) needs 25% to 88% less distance than the best fixed one without heat. Does an advantage of at least 10% remain with a limit of temperature and with a mechanism that weighs as much as the ribbons, when the fixed sail has the same freedom?

**Seen before fixing this.** The nitride design of LIGHTSAIL.md, unchanged, loses with common nitride: 135 Gm against 93 for the fixed one. No search with heat has been made. Both sails are now designed again.

## Model

- **Absorption at the laser.** Measured values, k: silica 5.1e-10 (best) and 3.0e-7 (common), from the glasses in [Brar et al.](https://arxiv.org/abs/2110.06185); nitride 1.8e-7 (common, [membranes at 1064 nm](https://pmc.ncbi.nlm.nih.gov/articles/PMC12636069/)) and 3.7e-9 (best, resonators at 1550 nm, same source); titania [4.5e-6 after annealing](https://iopscience.iop.org/article/10.1088/1361-6382/ad3c8c), and 1e-6 as the lowest value its authors expect. They are used from 1200 to 1470 nm and at every temperature, which is an assumption. Silicon uses the tables of Franta et al. at 300 to 500 K, with lasers of 1200 and 1550 nm.
- **Cooling.** Both faces radiate from 5 µm on, with measured infrared indices from [refractiveindex.info](https://refractiveindex.info), at room temperature except silicon. Nitride has no data beyond 14.3 µm, so nothing is counted there.
- **Limit.** 1000 K for the three glasses and 500 K for silicon, the end of its tables. The sail is always in balance, because it weighs too little to store heat.
- **Laser.** As strong as the temperature allows, up to 100 GW, for each sail. The hottest speed and, for the spreading sail, the worst error of its spacing decide.
- **Mass.** Threads across the ribbons that hold a slope of 1° against the light, for both. The spreading sail also carries a mechanism as heavy as its ribbons. The payload of 0.1 g is spread over the sail; hung from the edge it would tear any of these sails.
- Error of the spacing of 1% for the spreading sail, none for the fixed one. 10 m², 0.2 c.

## Searches

`ufd_rivals` for the spreading grid, the fixed grid and the pile of sheets, with the same evaluations for each run and with sheets up to 1200 nm thick for both grids. With and without the mechanism. Then the second program measures the absorption and the distance of the final grids.

**Goal:** at least 10% less distance than the strongest fixed sail with the mechanism, in the eight cases. Whatever happens, the cases that hold and those that fail are listed.

**Prediction.** It fails in some cases: a narrow mirror stores more light, and thin ribbons cool badly.

**Novelty.** If a published sail that changes its spacing or its optics to follow the colour is found, the idea is not called new.
