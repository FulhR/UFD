# Checks of problems 31 to 36

- 31_flywheel_disc: uniform disc gives (3+nu)/8 rho w^2 R^2 exactly; splitting it changes nothing; a four-step disc agrees with a separate 1D finite element model to 0.02 % in peak stress. Best score 24.78 (24.78 kJ/kg, five rings, peak 250.0 MPa, radius 0.35 m).
- 32_hoist_rope: one-piece mass and safety agree with the closed formula; optimum equals four equal lengths at equal stress, 18000 (r^4 - 1) = 20252 kg. Best score 0.4938.
- 33_air_compressor_train: temperatures, power and pressure of stage-cooler-stage recomputed by hand, equal. Best score 0.9647 (1037 kW, four stages, three coolers of about 0.93; isothermal ideal is about 700 kW).
- 34_machine_isolator: transmissibility equals a full complex matrix solution for three stacks. Best score 64.73 (transmissibility 0.00154; rubber-rubber-steel-steel-rubber, sag 15 mm, 300 kg, 193 mm).
- 35_pile_row: symmetric row agrees with N/n + M x / sum(x^2) and hand capacity; unsymmetric row agrees with a 2x2 equilibrium solution. Best score 0.5575 (17.93 m3, eight piles, safety 2.50, spacing 3.0).
- 36_hot_water_tank: loss at the best design recomputed separately, 9.08; loss falls steadily with insulation, to the 0.35 W/K of the stubs. Best score 1.1011 (9.08 kWh/day; D 1.652 m, H 1.4 m, 79 mm wool, 3000 l, 3800 euro).

# Checks of problems 41 to 46

Best scores are from short searches (differential evolution plus Nelder-Mead). Every simulator also ran on 3000 random designs: finite results or ValueError, at most about 0.1 ms per call.

- 41_gradient_coils: gradient, nonlinearity and power agree with a numerical Biot-Savart integral (6 digits). Best 0.4355 (2.30 W): two opposed windings, radius 30 mm, z = +/-24.8 mm, 21.2 turns; gradient and nonlinearity limits active.
- 42_beam_expander: free-space spreading agrees with w0*sqrt(1+(z/zR)^2), full train with an ABCD product. Best 1.0261 (97.46 mm): -40 dioptres, 97.46 mm, +8.14 dioptres; the ideal Galilean formula f*(M-1) gives 97.5 mm.
- 43_microphone_array: eight equal microphones at half a wavelength give the textbook 12.8 deg, -12.8 dB and 10*log10(8). Best 41.86 (-41.9 dB at 12.0 deg): symmetric, spacing about 0.066 m, tapered gains; found from a Dolph-Chebyshev start (Chebyshev itself -41.0 dB). Hard search: with the earlier 14 deg limit, an uninformed search reached 28.8 against 48.5 from the Chebyshev start.
- 44_decoupling_capacitors: impedance agrees with a separate admittance sum. Best 1.379 (7.25 mm2): 60 uF in 2.26 mm plus two of 10 uF in 1.0 mm; impedance and total capacitance limits active; two capacitors found no allowed design. The resistance, inductance and size fits are plausible approximations, not data from one maker.
- 45_oil_coolers: duty of each exchanger agrees with U*A*LMTD. Best 0.2691 (37,160 EUR/year): one tower cooler (123 m2, 10.1 kg/s), then one chilled cooler (39.7 m2, 1.32 kg/s); both temperature limits active; chilled water alone 0.208, three exchangers at most 0.257.
- 46_storage_choke: inductance, B = L*I/(N*A) and copper loss agree with closed formulas. Best 4.966 (20.1 g): 20.6 turns, gap 0.79 mm, leg 8.4 mm, window 3.5 x 9.8 mm, wire 0.92 mm; all four limits active.
