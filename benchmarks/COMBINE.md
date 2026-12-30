# Does calculating every mixture of effects beat the original? Results

**No. The target was not met:** 4 wins of 12 with the experimental tool and 4 of 12 with the original method, in the same problems. The target was 3 more.

[Protocol](COMBINE_PROTOCOL.md) · [problems](combine/problems.json) · [devices by hand](combine/hands.py) · [designs](combine/artifacts) · [judgement](combine/results.json).
Count again with `python -m benchmarks.combine.measure`, check the balances with `python -m benchmarks.combine.measure verify`.

Median gain over the best rival in 300 draws, and share of the draws ahead of it. A win needs 10% and 90%.

| Problem | Original | Experimental | Experimental over original |
|---|---|---|---|
| 1. Light and heat, sun and waste heat | -0.5% (2%) | -0.2% (10%) | 0.0% |
| 2. Water from cold dry air, waste heat | +77.1% (100%), win | +77.1% (100%), win | 0.0% |
| 3. Water from air and heat, waste heat | +7.6% (96%) | +7.6% (96%) | 0.0% |
| 4. Cooling and fresh water, sun and waste heat | +4.0% (100%) | +3.4% (100%) | -0.7% |
| 5. Hydrogen, sun and waste heat | +23.7% (100%), win | +23.7% (100%), win | 0.0% |
| 6. Light and hydrogen, sun | +5.6% (98%) | +5.9% (99%) | +0.4% |
| 7. Light, waste heat | -0.9% (16%) | -0.9% (15%) | 0.0% |
| 8. Electricity, sun | +4.4% (100%) | +4.4% (100%) | 0.0% |
| 9. Fresh water and hydrogen, sun | +10.5% (100%), win | +10.5% (100%), win | 0.0% |
| 10. Electricity and cold, waste heat | +21.7% (100%), win | +22.6% (100%), win | +0.4% |
| 11. Electricity and hydrogen, sun | +9.0% (100%) | +8.3% (100%) | -0.3% |
| 12. Light and electricity, sun | 0.0% (0%) | -0.2% (33%) | -0.2% |

## What this says

- **A person or model that follows the original method already finds the best mixture.** With 10 to 15 attempts it was never more than 1% behind a search that covers every mixture of the library.
- **There was little left to find.** Without any limit on the number of parts, no mixture passes the experimental designs by more than 6.2% (problem 2) and in nine problems by 1% or less.
- The winning ideas are known ones: a heat pump that lifts waste heat to the temperature of a sorbent, steam for an electrolyser made with a heat pump, solar panels cooled by the sea, a plate that faces the sky as a second cold side. None is claimed as new.

## What this does not say

- The original method used the calculator of the experimental version. What the calculator adds to somebody who has none was not measured.
- The solver by hand is the author of the tool and had seen 21 practice problems solved by it.
- The library holds devices whose performance is published. An effect without a published device is not there, so nothing really new could come out.
- In the model a kind of part can work at many temperatures at once, as a chain of small machines. That favours both sides and the rivals. Cost, size, weight and wear are not counted.
- 29 of the 67 numbers were read in a source, 37 are recalled and 1 is a choice.

## The calculator against published devices

| Device | Published | Calculated |
|---|---|---|
| Dish with Stirling engine, Sandia 2008 | 31.25% | 30.2% (its losses were adjusted after seeing 26.8%) |
| Thermoelectric module, 200/30 C and 150/50 C | 5.4% and 3.4% | 5.6% and 3.5% (one fitted number) |
| Segmented module over 541 K | 12% | 12.0% (the same number) |
| Ten stage still under one sun | 5.78 kg/m2/h | 5.66 |
| Electricity at night from the cold of the sky | 0.05 to 0.35 W/m2 | 0.03: too low, the grid of 5 K is coarse for so little heat |
