# Heat and mechanism of the spreading sail

**Question.** Does the advantage of [the sail that spreads](LIGHTSAIL.md) survive a limit of temperature and a mechanism as heavy as its ribbons, when the fixed sail has the same freedom?

**Answer.** Only with extremely pure glass. It holds in 2 of 8 cases and the goal, 10% in the eight, was **not met**. With silica or nitride of common purity, titania or silicon, a fixed sail is better.

[Protocol](LIGHTSAIL_HEAT_PROTOCOL.md) · [Program](lightsail_heat.py)

## Results

Distance to 20% of the speed of light, in millions of km. Each sail uses as much laser as its temperature allows, up to 100 GW. The mechanism weighs as much as the ribbons.

| Material and purity | k at the laser | Spreading grid | Best fixed grid | Best fixed sheets | Against the best fixed one |
|---|---|---|---|---|---|
| Silica, best measured | 5.1e-10 | **15.1** | 84.7 | 64.3 | **76% less** |
| Silica, common | 3.0e-7 | 297 | 297 | **132** | 126% more |
| Nitride, best measured | 3.7e-9 | **6.19** | 12.4 | 31.5 | **50% less** |
| Nitride, common | 1.8e-7 | 45.0 | 45.0 | **31.5** | 43% more |
| Titania, lowest expected | 1.0e-6 | 221 | 221 | **123** | 79% more |
| Titania, annealed | 4.5e-6 | 947 | 996 | **554** | 71% more |
| Silicon, laser of 1200 nm | table | 120,000 | 120,000 | **97,000** | 23% more |
| Silicon, laser of 1550 nm | table | 1,930 | 1,930 | **1,050** | 84% more |

Without the mechanism the two good cases rise to 88% and 73%, and the other six still fail.

- **Why it fails.** The narrow mirror that makes the ribbons light also stores more light, and thin ribbons cool badly. When heat matters, the search closes the ribbons and stops spreading them, so the sail becomes a fixed one.
- **Purity needed**, added after the results. With the mechanism, silica keeps 64% at k = 1e-8 and nothing at 3e-8. Nitride keeps 35% at 1e-8 and 2% at 2e-8. Common membranes of nitride absorb 18 times more than 1e-8, and common silica 30 times more.
- **Silicon.** The 0.875 of the first study is not reachable in this model: silicon overheats at a tiny part of that laser. The same happens to the published fixed silicon grids with the same laser.
- **Checks.** A plain nitride membrane of 100 to 200 nm reaches 833 to 898 K at 10 GW/m², and the published range is 700 to 950 K. The second program agrees within 0.4% in distance, with its own absorption.

## Is the idea new?

**We do not call it new.** We found no published sail that changes its spacing to follow the colour, in about ten searches of articles, reports and patents. But the problem and its other cure are old: [Kare, 2002](https://www.niac.usra.edu/files/studies/final_report/597Kare.pdf) proposes a laser that changes its colour, or a row of lasers of different colours, each for one range of speed. With them a fixed grid would get much of the same gain without moving parts. Not finding a proposal in a search is not a proof, and no specialist has reviewed this.

## Limits

- The best purities come from thick glass and from resonators at 1550 nm, not from free ribbons of 160 to 300 nm at 1200 to 1470 nm.
- The purity is taken as equal at every temperature. If hot glass absorbs more, the result gets worse.
- No mechanism is designed. Its weight is an assumption, and it does not absorb light in the model.
- The infrared indices are from room temperature, and nitride has no data beyond 14.3 µm, which makes both sails look hotter.
- Neither sail has a layer added only to cool it. Dust, bending, stability and a second direction of the field are missing.
- The designs are the best ones found, with short searches.

## Reproduce

~~~sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -m benchmarks.lightsail_heat check
python -m benchmarks.lightsail_heat report          # stored results
python -m benchmarks.lightsail_heat report purity
~~~

Delete `heat.json`, `heat-second.json` and `heat-purity.json` in `benchmarks/lightsail/` and use `run`, `second` and `purity` to calculate them again, about 8 minutes with 4 cores. The indices in `benchmarks/lightsail/optical/tables.json` come from [refractiveindex.info](https://refractiveindex.info), in the public domain (CC0): Franta et al. for silica, titania and silicon, and Kischkat et al. for nitride.
