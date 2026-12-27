# Passive levitation: how much free space can a floating body have?

**Question.** A body floats at room temperature without power, air, cooling or control. Which fixed magnets leave the most free space around it, and is an unusual arrangement clearly better than the best simple one?

**Answer.** The goal, 20% more than the strongest simple rival with a payload of 1 g, was **not met**. Five free magnets leave 19.8 mm, and a simple rival with three leaves 18.9 mm: **4.9% more**. The useful result is the simple family: calculated, two or three plain magnets leave 17 to 19 mm in a device of 100 mm by 150 mm.

[Protocol](LEVITATION_PROTOCOL.md) · [Program](levitation.py) · [Second program](levitation_second.py) · [Designs](levitation/designs.json)

## How it floats

The body is a plug of pyrolytic graphite, a thin rod and a small magnet. The fixed magnets pull the small magnet up and carry the weight. Magnets alone cannot hold it still, but the graphite is weakly pushed away by every field and sits where the field is weakest. The rod keeps the two jobs apart.

## Results

Free gap in mm between any part of the body and any fixed magnet, with the same rules for all.

| Payload | One magnet | Two magnets | Three magnets, 12 free numbers | Five free magnets | Against two | Against the strongest rival |
|---:|---:|---:|---:|---:|---:|---:|
| 0.1 g | 12.1 | 18.9 | **20.8** | 21.8 | 15.4% | **4.7%** |
| 1 g | 10.3 | 16.7 | **18.9** | 19.8 | 18.5% | **4.9%** |
| 10 g | 6.3 | 11.8 | **13.9** | 15.0 | 27.8% | **8.2%** |

- **The usual design cannot reach this.** A magnet that floats between two wide graphite plates stays below 6.4 mm with these rules, whatever its shape and the magnet above it. The best plain disc reaches about 4.6 mm without any payload.
- **The simplest good device has two rings.** Its body can be pushed 15 mm, the most that we tried, up, down or sideways and it still returns, with 1 g. With three magnets it escapes after 1.75 mm downwards, and with five after 3 mm. So two rings are the ones we would build.
- **Errors.** The rules already include 1% in the strength and 0.2 mm in the height of each magnet. One magnet 0.1 mm off the axis, not in the rules, moves the body at most 0.36 mm.
- **Second program.** It agrees within 2% in stiffness and 0.02% in weight in all designs. It found a mistake in the first one before the final searches, in how the graphite resists tilting.

## The limit of the usual design

For a magnet of volume V and any magnetization up to B, wide plates of mean susceptibility c at a gap g give at most

K ≤ V c B² k² e^(-2kg) / (2 µ0) ≤ V c B² / (2 e² µ0 g²)

for the best wave number, k = 1/g. Two plates share the magnetization, so they do not give more. Each unit of stiffness that the magnet above gives sideways costs two in height (Earnshaw), so the rules need K ≥ 10 /m times the weight. With N52 and graphite this gives g ≤ 6.4 mm. It is our own derivation, not reviewed by a person, and it holds for plates, not for graphite around the sides.

## How UFD did alone

This was the first subject chosen by another person. `ufd_investigate` ran nine times without help and **none of its conclusions is right**: three say `no advantage` and six stop as `undecided`. It never announced a false advantage. With 1 g its best rivals reach 9.7, 15.3 and 16.5 mm and its designs 12.3, 16.6 and 18.2 mm, all below what exists.

The cause is the shape of the problem. The best designs lie on a sharp ridge where several rules are just met, and a search that sees only the score stops there. The table comes from [levitation_settle.py](levitation_settle.py), written after seeing this, which treats each rule as a constraint. This was not in the protocol. It made the rival stronger, and so the gain smaller.

## Is it new?

**We do not call it new.** [Küstler, 2012](https://doi.org/10.1109/tmag.2012.2183377) reports about 12 mm with permanent magnets and a compensated weight, and [a later work of his](https://doi.org/10.1049/el.2015.1081) combines compensation and diamagnetic stabilization. We could read only the abstracts, so we do not know the size or geometry of his device and make no comparison with it. We found no published device with this geometry in about fifteen searches, which proves nothing.

## Limits

- Calculated, not built. No specialist has reviewed it.
- The magnets weigh 5 to 7 kg of N52, and one of the rings alone can crush a hand. A model should be made smaller first.
- Strong magnets that face each other can lose magnetization. This was not calculated.
- Magnetization that is not parallel to the axis was not calculated. A device would need screws to centre its magnets.
- One degree of heating changes the lift by about 0.24% and moves the body about 0.3 to 0.5 mm.
- The graphite would be a stack of thin pieces, and its susceptibility changes between suppliers.
- The designs are the best found, not proven optima. The numbers with five magnets still rise a little with more search.

## Reproduce

~~~sh
pip install numpy scipy numba magpylib
export OMP_NUM_THREADS=1
python -m benchmarks.levitation                     # known field, and both programs against each other
python -m benchmarks.levitation_report              # the table
python -m benchmarks.levitation_settle 1 2 100 1    # payload, magnets, seconds, seed
python -m benchmarks.levitation_rivals 1 2 100 1    # the same with another method
python universal-form-discovery/tools/ufd_investigate.py benchmarks/levitation/field_1g.py --out study --budget 3000000 --seed 1
~~~

`field_01g.py` is the payload of 0.1 g. The nine investigations are in `levitation/alone/result.json`.
