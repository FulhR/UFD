# A copper model of the cage without a hole

A plan to build, on a desk, a small copy of the windable cage of [HOLE_FREE_WINDING.md](HOLE_FREE_WINDING.md)
(case A, two layers) and to measure its field. It holds no antimatter and needs no superconductor. **Nothing has been
built: every number here is calculated.**

Why it works: far below the limits of the material, the shape of the field does not depend on the current. A copper
wire with 5 A therefore checks the geometry of the field of a magnet of 5 T, at one 3000th of its strength. It does not
check the superconductor, the forces or the cooling.

```
python -m benchmarks.holefree_model check        # field of the real wire and errors of assembly, about two minutes
python -m benchmarks.holefree_model parts DIR    # STL parts, wire paths and table of points to measure
python -m benchmarks.holefree_model draw F.png   # the picture below
```

![The coils of both layers](holefree/model.png)

## What the calculation says

The target was fixed before the calculation: one continuous wire, with its joints, must keep the depth within 5 %.

| | Full design | Model |
|---|---:|---:|
| Turns | many thin sheets | 34, in 4 coils of 13, 5, 5 and 11 |
| Depth over the peak field | 0.644 | 0.635 (1.4 % less) |

Depth is the lowest field at the wall minus the lowest field inside. The model has one sheet of wire per layer, 21.4 m in
all, no bend below 5.8 mm and 2.27 mm between neighbours. At 5 A the lowest field is 1068 µT at the wall and 33 µT inside.
A cage with a hole would have 0 inside.

| Error | Lowest at the wall, 5 A | Lowest inside, 5 A |
|---|---:|---:|
| none | 1068 µT | 33.3 µT |
| wires 0.3 mm out of place (three trials) | 1067 to 1072 | 32.3 to 33.6 |
| each coil moved 1 mm in a random direction (three trials) | 1053 to 1065 | 32.8 to 34.0 |
| everything 1 % smaller | 1102 | 33.7 |

Three trials show the size of the effect; they are not a bound. For comparison, printed coil frames of a small
stellarator deviated by up to 1 mm ([arXiv 2507.22516](https://arxiv.org/abs/2507.22516), metal printing).

## Parts

- `layer1-top`, `layer1-bottom`, `layer2-top`, `layer2-bottom`: half spheres with grooves of 1.3 mm. Outer radii 62.0 and
  74.5 mm. The surfaces are closed and the walls between grooves are about 1 mm.
- `plug-0`, `-10`, `-20`, `-30`, `-40`: corks for the opening of layer 1. Each has a hole for a tube of 6 mm that leans by
  that many degrees, and twelve notches, one every 30°. The wide notch shows where the tube leans.
- 25 m of enamelled copper wire of 1.0 mm; a bench supply with adjustable current, 5 A and at least 3 V; thin adhesive
  tape; epoxy glue; pads 2.3 mm thick; a plastic or glass-fibre tube of 6 mm, 150 mm long, marked every millimetre.
- A three-axis sensor with a range of 5 mT or more. The MLX90393
  ([guide](https://learn.adafruit.com/mlx90393-wide-range-3-axis-magnetometer.md),
  [datasheet](https://media.melexis.com/-/media/files/documents/datasheets/MLX90393-datasheet-melexis.pdf)) resolves 0.16 µT
  in two axes and 0.29 µT in the third. The board must be at most 18 mm wide, with the chip at most 13 mm from the end of
  the tube. We found no published size, so measure the board before gluing it. Any small microcontroller with I2C reads it.

Print in PETG, which softens at 80 to 85 °C, against 55 to 60 °C for PLA
([source](https://all3dp.com/2/pla-petg-glass-transition-temperature-3d-printing/)). Print the shells with the flat face
down, a nozzle of 0.4 mm, layers of 0.15 mm or less and supports inside. Print one small piece first and try the wire in
its groove.

## Assembly

1. Glue the two halves of layer 1 with the notches at both openings in line. The notch marks the direction +x.
   `top` is the side +z.
2. Wind coil 1 (13 turns) from the innermost turn outwards. The groove already includes the step from each turn to the
   next. Bring the end back **above** the steps, along the same line: the two currents nearly cancel there. Fix with tape.
   `wire.csv` has the whole path, and its order is the direction of the current.
3. Twist both ends together and take them out along the surface to an opening.
4. Stick at least six pads on layer 1, away from the grooves. Close the halves of layer 2 around it, notches in line, and glue.
5. Wind coils 2, 3 and 4 in the same way.
6. **Check the direction of each coil before joining them.** With 1 A in one coil alone, the field at the centre must be:

| Coil | Bx (µT) | By (µT) | Bz (µT) |
|---|---:|---:|---:|
| 1 | 11.4 | 0.0 | −1.3 |
| 2 | −3.7 | 11.6 | 0.0 |
| 3 | −3.7 | −11.7 | 0.0 |
| 4 | 3.1 | 0.0 | 0.9 |

   If all signs are reversed, swap the two ends of that coil. Then join the four in series with twisted leads.

## Measuring

1. Keep iron, magnets and phones more than half a metre away. The model stands on a cup of plastic or cardboard.
2. Calculated resistance 0.47 Ω: 2.3 V and 12 W at 5 A. With no cooling the copper would warm by 0.2 °C per second, so use
   pulses of about 10 s, let it rest, and stop if the surface feels warm. Never leave it on unattended.
3. At each point measure with +5 A and with −5 A, and take **half the difference**. This removes the field of the Earth and
   the offset of the sensor.
4. `points.csv` gives for each point the pole, the plug, the turn, the depth and the three components expected. Count the turn
   from the notch +x: anticlockwise seen from the pole +z, clockwise seen from the pole −z. The depth is measured from the
   middle of the plug (3.7 mm above its lower face) to the chip.
5. First compare the readings of the sensor with a known field, such as a long coil: its gain may be off by some percent.

A board of that size reaches 42 mm from the centre, not the wall at 50 mm. The last point of the table, the weakest of the
wall, needs a smaller sensor. Without it, the depth itself is only inferred from the agreement at the other points.

## What would count as a success

Fixed here, before anything is built:

- **No hole.** With the plugs of 0°, follow the axis through the centre. Where Bz changes sign, the size of the field must be at
  least 20 µT (33 calculated). This test forgives errors of position, since the calculated field is 33 µT or more everywhere.
- **Right shape.** Over the points at 42 mm, the typical (root mean square) difference between the measured and calculated
  vectors must be below 60 µT, about 6 %. An error of 1 mm in position alone changes the field by 14 to 44 µT there.

If one fails, the first suspects are a coil joined backwards, the turn of the plug and iron nearby. If those are right, the
calculation is wrong, and that must be reported.

## Limits

- The model tests a calculation. It does not show that the cage holds antihydrogen or that its shape is the best.
- The classical rival was calculated in the same way (depth 0.520 of the same peak field, 58 turns in 15 coils in three layers,
  four turns with bends of 3.2 to 4.4 mm), but its parts are not drawn here. Building only the cage does not measure the advantage.
- The fit of the printed parts has not been tested on a printer.
