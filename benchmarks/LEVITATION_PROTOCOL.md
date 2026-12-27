# Passive levitation, protocol fixed before the final searches

**Question.** A body floats at room temperature without power, air, cooling or control. Which arrangement of fixed magnets leaves the most free space around it, and is it clearly better than the best simple one?

The topic, levitation, was chosen by the owner of the project. The question inside it was chosen by Claude.

## What is known

- Magnets alone cannot hold a magnet (Earnshaw). A weak diamagnet such as graphite can, if other magnets carry the weight: [Simon, Heflinger and Geim, 2001](https://www.physics.ucla.edu/marty/diamag/ajp601.pdf).
- The largest height that we found for permanent magnets without superconductors is about 12 mm, with the weight compensated: [Küstler, 2012](https://doi.org/10.1109/tmag.2012.2183377). We only had the abstract, so its geometry is not known to us and cannot be compared one to one.

## Model

- **Device:** everything fits in a cylinder of 100 mm by 150 mm. Fixed rings or cylinders of N52, 1.45 T, magnetized along the axis, walls of at least 2 mm.
- **Body:** a disc or cylinder of pyrolytic graphite (susceptibility 45e-5 across the layers and 8.5e-5 along them), a carbon rod, a small N52 magnet as heavy as needed, and the payload.
- **Score:** the smallest distance between the body, with all its parts, and any fixed magnet.
- **Rules:** for each newton of weight, at least 5 N/m in height and 2.5 N/m sideways with free tilt. It must hold with errors of 1% in the strength and 0.2 mm in the height of each fixed magnet, at two standard deviations, after adjusting the ballast.
- The fixed magnets attract the small one because they are slightly permeable (0.05). This is counted.

## Rivals

1. A magnet that floats between two graphite plates, the usual design. It has a limit that no shape can pass, calculated by hand in the report.
2. One fixed magnet of any size around, above or below the body.
3. Two fixed magnets, every number free.
4. Anything that `ufd_rivals` finds with at most 12 free numbers, the count of rival 3.

## Searches

`ufd_investigate`, 3,000,000 evaluations at most, seeds 1, 2 and 3, for payloads of 0.1, 1 and 10 g. The strongest rivals 2 and 3 are also searched apart with SciPy, and the best result of either method counts. The final design and rival are measured by a second program that shares no code.

**Goal:** with 1 g, at least 20% more free gap than the strongest rival. The other two payloads are reported whatever happens.

**Seen before fixing this.** Short searches with 1 g, some before correcting an error in the tilt: 9.5 mm with one magnet, 8.6 to 12.0 mm with two and 12.0 to 15.4 mm with three. So the goal is not blind.

**Prediction.** The gain is met with 1 g, and it shrinks with 10 g.

**Novelty.** If a published design with the same arrangement is found, it is not called new.
