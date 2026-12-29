# Topology optimization and the car structure: protocol

Written on 2026-12-29, before any structure of the car was calculated with the new tool.

## The tool

`tools/ufd_topology.py` finds where material should be. Two methods: *layout* (which bars, out of all that fit, for the least mass under several loads; a linear program with a proof of its bound) and *density* (which cells of a solid block, for the most stiffness with a given amount of material). It succeeds if:

1. Density: compliance within 1% of the six values printed for the MBB beam by [Andreassen et al. (2011)](https://lirias.kuleuven.be/retrieve/225946), figure 3 (three meshes, two filters).
2. Layout: within 2% above, and never below, two exact volumes: a point load midway between a pin and a roller 2L apart in a half-plane, pi F L / s, and the uniform load over an infinite row of pins, (4/3 + pi/2) w L^2 / s ([printed here](https://eprints.whiterose.ac.uk/id/eprint/91608/1/WRRO_91608.pdf)).
3. Every layout answer comes with a lower bound for its own set of bars, checked again from the stored numbers without the solver.

## The structure of the car

**Present structure:** carbon cell, 74 kg, estimated from areas by the author of the car, plus steel tubes, 18.9 kg: 92.9 kg. It has no part that joins the cell to the front axle. The new structure must include that part.

**Goal:** at most 79.0 kg (15% less), with joints and the panels that a structure of bars needs to do the job of the present cell: floor, and walls behind the crushable cores.

**The same loads for every contender.** The car floats, and the mass of its parts balances each load.

| Load | Size |
|---|---|
| Front wall | 250 kN on the two front tubes (232 x 1.08) |
| Front, one side | 62% of that on one tube |
| Rear | 221 kN on the two rear tubes (205 x 1.08) |
| Side pole, 254 mm wide, at x 1.85, 2.25 and 2.60 | 248 kN on the wall behind the core |
| Side barrier | 292 kN over 0.6 m of that wall |
| Roof, one side, plate tilted 25 and 5 degrees | 4 times the empty weight, 35.5 kN (the rule of the United States asks 3) |
| Battery | 50 g forwards, sideways and upwards |
| Road | 3 g on one front wheel, 3 g on one rear wheel, 1.5 g of braking, 2 g of cornering |

**Limits:** no stress above the allowed one of the material; no bar and no panel buckles, alone or as a whole (factor 1.5 or more on every load); the torsional stiffness between the axles is at least that of the present cell, completed with a front.

**After a first hit:** with any one bar gone, the structure still holds the road loads in full and every crash load at half. For panels, any one panel gone.

**Contenders**, each with its sizes optimized: (a) the topology found by the tool; (b) a classical triangulated tube frame, drawn by hand; (c) a carbon sandwich monocoque, the usual way today. Materials: at least two steels, one aluminium, one titanium alloy and carbon fibre.

**What will be said.** The gain over the present structure and the gain over the best of (b) and (c) are separate numbers. If (c) wins, that is the answer.

**Not covered:** real folding of metal and breaking of carbon in a crash, fatigue, noise, joints beyond a simple calculation, cost, approval under any rule.
