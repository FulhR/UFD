# Would the cage without a hole survive real wire and forces? Protocol, fixed before the runs

**Question.** The [cage without a hole](HOLE_FREE_CAGE.md) is 11.8 to 15.1 % deeper than its strongest rival for the same peak field. Does it stay ahead when the limits are those of a real superconductor and of the stresses?

**Designs, unchanged.** In the four cases, the stored free form (openings of 15°) and the stored Ioffe trap with graded currents (openings of 2°). Nothing is optimized again for these limits. Wall radius 5 cm.

**Same rules for both.** Each design is scaled, field and currents together, to the largest strength that meets both limits.

1. **Wire.** NbTi at 4.2 K with $J_c = 500\,(10-B)$ A/mm², $B$ in tesla, and 30 % of superconductor in the winding, typical values from [Magnetic Design of Superconducting Magnets](https://arxiv.org/abs/1501.07149). At every point of the winding the design stays at 80 % of the load line.
2. **Stress.** The von Mises stress in the winding stays below 120 MPa, the tensile stress at which [measured NbTi coils](https://ncsx.pppl.gov/NCSX_Engineering/ModCoil_TF-Coil_VVSA_Fab/TF%20Coil%20Fabrication/Insulation%20Systems/Coil%20Papers%20from%20Neumeyer/Mech_Prop_Solenoids.pdf) operate.
   The winding is a solid of 60 GPa, bonded to an outer steel shell of 1 cm and 200 GPa. The shell must stay below 500 MPa. Linear elasticity, finite elements, forces $J\times B$ at every point.

**Success.** The free form, scaled this way, is at least 10 % deeper in case A and deeper in B, C and D.

**Checks.** The elastic program against the exact solution of a thick sphere under pressure, within 3 %. The net force on each design below 1 % of the sum of the sizes of the forces. A finer mesh changes the largest stress by less than 10 %, or the finer value is used.
Winding stiffness of 40 and 95 GPa as variations.

**Not included.** Cooling and thermal contraction, preload, slip between wires, quench, joints and fatigue.
