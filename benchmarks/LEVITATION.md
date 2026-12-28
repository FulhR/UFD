# Passive levitation: how much free space can a floating body have?

**Question.** A body floats at room temperature without power, air, cooling or control. Which fixed magnets leave the most free space around it, and is an unusual arrangement clearly better than the best simple one?

**Answer.** The goal, 20% more than the strongest simple rival with a payload of 1 g, was **not met**. Five free magnets leave 21.1 mm, and a simple rival with four leaves 20.8 mm: **1.5% more**. The useful result is the simple family: calculated, two wide rings and two cylinders leave 20.8 mm in a device of 100 mm by 150 mm.

**Correction, 2026-12-27.** The first version of this page gave 19.8 mm against 18.9 mm, 4.9% more. Both searches had missed a better arrangement. UFD found it alone after a change in its engine, [see below](#how-ufd-did-alone). The figures in the table did not come from UFD alone.

**Correction, 2026-12-28.** The rival with 1 g rose from 20.5 to 20.8 mm, so the gain fell from 2.8% to 1.5%. A new version of `ufd_rivals` found it by folding the design that UFD had found alone. The same family was not better with 0.1 g and 10 g.

[Protocol](LEVITATION_PROTOCOL.md) · [Program](levitation.py) · [Second program](levitation_second.py) · [Designs](levitation/designs.json)

## How it floats

The body is a plug of pyrolytic graphite, a thin rod and a small magnet. The fixed magnets pull the small magnet up and carry the weight. Magnets alone cannot hold it still, but the graphite is weakly pushed away by every field and sits where the field is weakest. The rod keeps the two jobs apart.

## Results

Free gap in mm between any part of the body and any fixed magnet, with the same rules for all.

| Payload | One magnet | Two magnets | Three magnets, 12 free numbers | Four magnets, 12 free numbers | Five free magnets | Against two | Against the strongest rival |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.1 g | 12.1 | 18.9 | 20.8 | **22.9** | 23.6 | 24.8% | **2.9%** |
| 1 g | 10.3 | 16.7 | 18.9 | **20.8** | 21.1 | 26.1% | **1.5%** |
| 10 g | 6.3 | 11.8 | 13.9 | **15.1** | 15.7 | 33.8% | **3.8%** |

- **The best simple family.** Two rings as wide as the device, magnetized in opposite directions, and two solid cylinders on the axis, a tall one below and a short one above. With 0.1 g and 10 g the best rings found are equal and placed as mirror images. With 1 g the upper ring is about twice as tall as the lower one. The free designs are close to it.
- **The usual design cannot reach this.** A magnet that floats between two wide graphite plates stays below 6.4 mm with these rules, whatever its shape and the magnet above it. The best plain disc reaches about 4.6 mm without any payload.
- **Pushes.** With 1 g the body can be pushed 15 mm, the most that we tried, up, down or sideways and it still returns, with two, four or five magnets. With the three magnets of the table it escapes after 1.75 mm downwards, and with four and only 0.1 g after 3.5 mm. Two rings remain the simplest good device, with 16.7 mm.
- **Errors.** The rules already include 1% in the strength and 0.2 mm in the height of each magnet. One magnet 0.1 mm off the axis is not in the rules. It moves the body at most 0.12 mm with up to three magnets, and up to 0.8 mm with four or five, which need better centring.
- **Second program.** It agrees within 2% in stiffness and 0.02% in weight in all designs. It found a mistake in the first one before the final searches, in how the graphite resists tilting.

## The limit of the usual design

For a magnet of volume V and any magnetization up to B, wide plates of mean susceptibility c at a gap g give at most

K ≤ V c B² k² e^(-2kg) / (2 µ0) ≤ V c B² / (2 e² µ0 g²)

for the best wave number, k = 1/g. Two plates share the magnetization, so they do not give more. Each unit of stiffness that the magnet above gives sideways costs two in height (Earnshaw), so the rules need K ≥ 10 /m times the weight. With N52 and graphite this gives g ≤ 6.4 mm. It is our own derivation, not reviewed by a person, and it holds for plates, not for graphite around the sides.

## How UFD did alone

This was the first subject chosen by another person. `ufd_investigate` ran nine times without help and **none of its conclusions is right**: three say `no advantage` and six stop as `undecided`. It never announced a false advantage. With 1 g its best rivals reach 9.7, 15.3 and 16.5 mm and its designs 12.3, 16.6 and 18.2 mm, all far below what exists.

**Cause.** The best designs lie on a sharp ridge where several rules are just met, and a search that sees only the score stops there.

**After the change.** The engine can now receive the rules as constraints ([test on other problems](CONFLICTING_RULES.md)). Three runs with 1 g, on a case already used to develop the change, so they are not a test of it:

| Seed | Design, without rules as constraints | Rival | Design, with them | Rival | Reported gain | Largest gain, with every rule |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 16.59 | 15.29 | **20.76** | 18.87 | 1.4% | 10.0% |
| 2 | 18.20 | 16.54 | 19.84 | 18.85 | 1.8% | 5.2% |
| 3 | 12.30 | 9.72 | 20.71 | 18.85 | 1.4% | 9.8% |

- Without the rules as constraints the changed engine also says `advantage`, but of 7% to 25%, with a design and a rival far below the best.
- UFD alone found the better arrangement, 20.76 mm, which our own searches had missed. That is the source of the new table.
- **It still misses the strongest rival.** It says 18.9 mm and a simplified version of its own arrangement gives 20.8 mm, more than any of its three designs. So its three claims of `advantage` were not justified: they are right only because better designs exist, and the gain known today is 1.5%.
- The table comes from [levitation_settle.py](levitation_settle.py), which started from the designs of UFD, and [levitation_ties.py](levitation_ties.py), which tried 12-number versions of them. The rival with 1 g comes from the last command below. None of this was in the protocol.

## Is it new?

**We do not call it new.** [Küstler, 2012](https://doi.org/10.1109/tmag.2012.2183377) reports about 12 mm with permanent magnets and a compensated weight, and [a later work of his](https://doi.org/10.1049/el.2015.1081) combines compensation and diamagnetic stabilization. We could read only the abstracts, so we do not know the size or geometry of his device and make no comparison with it. We found no published device with this geometry in about fifteen searches, which proves nothing.

## Limits

- Calculated, not built. No specialist has reviewed it.
- From two magnets on, they weigh 5 to 7.5 kg of N52, and one of the rings alone can crush a hand. A model should be made smaller first.
- Strong magnets that face each other can lose magnetization. This was not calculated.
- Magnetization that is not parallel to the axis was not calculated. A device would need screws to centre its magnets.
- One degree of heating changes the lift by about 0.24% and moves the body about 0.3 to 0.5 mm.
- The graphite would be a stack of thin pieces, and its susceptibility changes between suppliers.
- The designs are the best found, not proven optima. This page was already corrected twice because better arrangements existed, and the gain can change again.

## Reproduce

~~~sh
pip install numpy scipy numba magpylib
export OMP_NUM_THREADS=1
python -m benchmarks.levitation                     # known field, and both programs against each other
python -m benchmarks.levitation_report              # the table
python -m benchmarks.levitation_settle 1 2 100 1    # payload, magnets, seconds, seed
python -m benchmarks.levitation_rivals 1 2 100 1    # the same with another method
python -m benchmarks.levitation_ties 1              # simple rivals with four magnets, five minutes
python -m benchmarks.levitation_ties 1 fold         # the strongest one with 1 g: folds the design of UFD, three minutes
python universal-form-discovery/tools/ufd_investigate.py benchmarks/levitation/field_1g.py --out study --budget 3000000 --seed 1
~~~

`field_01g.py` is the payload of 0.1 g. The nine investigations are in `levitation/alone/result.json`, and the six after the change in `levitation/alone/corrected.json`.
