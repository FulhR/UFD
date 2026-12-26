# Concentrating a weak magnetic field on a tiny sensor

**Closed after a cheap test.** Two pieces of soft ferrite that face each other gather a weak field into the gap between them, where a sensor sits. An ideal model promised shapes 47 % better than a cone.
With real ferrite that shape fails, and shapes adapted to the material beat an ordinary optimized rod with a disc by 0.4 % to 3.8 %. The target was 25 %, so the long search was not run.

This was a feasibility test. The target was announced before it, but there was no frozen protocol.

## Setup

- **Long pieces.** The size of a [published diamond sensor](https://arxiv.org/abs/1911.05070): each piece 10 mm long and at most 5 mm in radius, tips 0.185 mm in radius, gap 0.043 mm.
- **Compact pieces.** Everything inside a sphere of radius 1, with a free ball of radius 0.1 around the sensor.
- **Material.** The same ferrite (MN60): relative permeability 6500 with an imaginary part of 26.
- **Rivals.** The published cone, and a rod with a cone-shaped tip and an outer disc. Its dimensions are optimized for each score.
- **Free shape.** Seven free radii joined smoothly, from two to four starts.
- **Scores.** Gain is the field at the centre divided by the field without ferrite. Noise is the thermal magnetic noise of the ferrite at 1 Hz, expressed as an outer field. It limits the weakest field that can be detected, so gain alone is misleading.

## Results

| Pieces | Shape | Gain | Noise |
|---|---|---:|---:|
| Long | Published cone | 279 | 0.617 pT |
| Long | Rod with disc, most gain | 319 | 0.720 pT |
| Long | **Free, most gain** | **331** (+3.8 %) | 0.772 pT |
| Long | Rod with disc, least noise | 299 | 0.598 pT |
| Long | **Free, least noise** | 302 | **0.582 pT** (−2.6 %) |
| Compact | Cone | 6.47 | 3.37 |
| Compact | Rod with disc, most gain | 9.01 | 10.3 |
| Compact | **Free, most gain** | **9.09** (+0.9 %) | 9.88 |
| Compact | Rod with disc, least noise | 6.82 | 2.78 |
| Compact | **Free, least noise** | 6.90 | **2.77** (−0.4 %) |

Percentages compare with the rod with disc. The noise of the compact pieces is for a radius of 1 mm.

**Reality filter.**

- The best shape of the ideal model is a needle with a bulb. With unlimited permeability its gain is 9.50, against 6.47 for the cone. With real ferrite it falls to 1.25, because the needle is too thin to carry the field. Label: **simple-only**.
- The quiet long free shape keeps its lead of about 3 % with a finer mesh, with permeability 3000 and 15000, and with a gap 20 % wider. Label: **robust**. Robust does not mean large.

**What was learned.** Most of the advantage in the ideal model came from comparing with a cone. In that same model an ordinary rod with a disc already reaches 9.17. More gain also costs noise: in the long pieces, every shape made for gain is noisier than the published cone.

**Seen afterwards, not tested.** The quiet long free shape has 124 mm³ per piece, against 191 for the quiet rod with disc and 272 for the cone. No rival was optimized for weight, so this is a hint
and not a result.

## Checks

- One sphere, whose field is known: error of 0.01 % with 48 elements.
- The simulated gain published for the cone is about 280. This program gives 279.
- The published noise for the cone is about 0.54 pT. This program gives 0.617 pT, 14 % more. The reason was not found, so only ratios of noise should be used.
- With unlimited permeability, a separate program that solves for the charge gives 6.47 for the cone, 9.17 for the rod with disc and 9.50 for the needle. The program used here gives 9.18 for that needle, 3 % less, because it loses accuracy in such an extreme case.
- An early run gave the rod with disc a gain of 16. Its tip crossed itself. The charge program exposed it, and the shapes were restricted.

## Limits

- Nothing here proves that a much better shape is impossible. A bound for the ideal compact case, $(1+10^{1.5})/2=16.3$, was derived in this project and is not published. It is not known whether it can be reached.
- Only shapes with symmetry around the axis, with one piece on each side. The gain is that of the centre, not the average over a sensor.
- Saturation, eddy currents, glue and machining are not modelled. The searches were exploratory and only their best shapes are stored.
- The bibliography review was short, and no other person has checked this work.

## Reproduce

~~~sh
python -m benchmarks.fluxconcentrator       # about 10 seconds, needs NumPy and SciPy
cd universal-form-discovery
python tools/ufd.py run reality ../benchmarks/fluxconcentrator/ideal-needle.json --out /tmp/label.json
~~~
