# Checks of problems 51 to 56

# Checks

Best scores come from differential evolution plus Nelder-Mead on every family of parts (up to 5 or 6 parts of one kind, up to 4 of two kinds); they are good, not proven, optima.

- 51_gabion_wall: sliding, overturning and toe pressure equal a separate Rankine force and moment balance integrated numerically. Best score 1.4056 (volume 7.11 m3/m, five courses widening downwards; overturning binds).
- 52_hooped_barrel: stresses equal a direct linear solve of the layered Lame equations after each shrink and under pressure. Best score 0.9315 (107 kg/m, three hoops; both stresses and nearly the heating bind).
- 53_mooring_line: rise and reach equal a step-by-step integration of the line, 110.00 m and 738.5 m. Best score 0.2688 (37 200 euro, chain at the anchor then rope; grounded length and safety bind).
- 54_laminate_panel: isotropic layup gives 4 pi^2 D/b^2; a two-angle layup equals a matrix-transformed CLT integrated through the thickness. Best score 7.049 (70.5 N/mm, about +/-44 outside and 0 inside; axial modulus binds).
- 55_cooling_line: temperatures and peak rate equal an ODE solution; Biot number about 0.02 at most in the best design. Best score 1.609 (6.21 euro/h, two air zones then a weak spray; exit temperature, length and peak rate bind).
- 56_journal_bearing: load and friction power equal numerical integration of the Ocvirk pressure and the Couette shear over the film. Best score 0.4037 (248 W; shaft 60 mm and play 90 micron at the stated limits, bush 51 mm set by the film).

# Checks of problems 61 to 66

# Checks

Every simulator also ran on 2000 random designs through `problem.py` (finite scores, mean time below 0.2 ms).

- 61_shielded_magnet: loop field (both components) equals a direct Biot-Savart sum of 4000 elements at three off-axis points to 8 digits. Best score 0.703 (three coils, 14.2 kW, 0.300 T, 0.050 mT); four and five coils gave nothing more.
- 62_horn: transmission equals an independent integration of the Webster equation with exact J1 and Struve functions within 0.0005 at 800, 3000 and 8000 Hz (difference from the approximate Struve function). Best score 0.700 (Cone, Exponential, Exponential, Cone, 143 mm, transmission 0.850); two sections 0.64.
- 63_circular_polarizer: indices at 589 nm match the published values within 0.0001; a quarter-wave plate at +45, -45 and 0 degrees gives 0, 1 and 0.5. Best score 17.0 (quartz, mgf2, quartz, leakage 5.9e-4); two crossed plates 13.7. Four plates reach at least 6500, so the count matters. Landscape with many local optima.
- 64_constant_phase: one R-C branch gives -45 degrees and 1414 ohm at its corner frequency. Best score 13.04 (four branches, 0.77 degrees). Scaling all C up and all R down leaves the phase unchanged, so the total capacitance only sets the scale.
- 65_desalination: local flux and permeate salinity equal the root of the original equations found by another method (brentq) at four points; 30 against 300 slices changes the flow by 0.6 % or less; osmotic pressure 29.7 bar at 35 g/L. Best score 0.882 (three loose stages, 1.134 kWh/m3); two stages 0.880, one stage 0.773.
- 66_cyclone: a Stairmand high-efficiency cyclone gives 6.4 inlet velocity heads, the textbook value, and a cut size of 4.9 micrometres for D = 0.6 m at 15 m/s. Best score 0.243 (4.11 micrometres, 1100 Pa); the height of the cylinder has no effect while the vortex core is narrower than the dust outlet, so the best design is not unique in it.
