# Slow positrons from a 9 MeV electron beam: protocol

Fixed on 2026-12-28, before the search.

Question: is there a structure that turns the electron beam of the GBAR experiment at CERN into at least twice as many slow positrons as the best known kind of structure? Slow means a few eV, which is what a trap can hold.

Beam: electrons of 9 MeV, 2.57 kW (1.8e15 per second, 300 Hz, pulses of 2.85 us), round Gaussian spot with sigma of 1.06 mm.

Figure: slow positrons per electron that leave the structure towards the transport line inside a circle of 20 mm. If their energies differ by more than 50 eV they need one more slowing step before a trap and count half (the published silicon carbide remoderator returns 46 to 65 %). Differences above 1 keV are not allowed.

Model: Geant4 11 gives where positrons stop. A stopped positron reaches a face of a foil of thickness t with probability (2L/t) tanh(t/2L), and a wire with the equivalent for a cylinder. It leaves as slow with probability Y0 and 3 eV along the normal plus thermal motion. Trajectories follow the real electric and magnetic field. At each contact the positron is reflected with probability R and lost otherwise.

Parameters, the same for all designs: tungsten, L = 55 nm, Y0 = 0.33, R = 0.56. The factor for heat is 1, 0.7 and 0.15 at 300, 800 and 2800 K. Y0, R and the factor come from the GBAR paper.

Checks of the model before searching: (a) GBAR, 0.28e-7 per electron measured with 12 meshes; (b) saturation of the yield between 9 and 12 meshes; (c) 1e-3 with a 22Na source and tungsten meshes. Accepted if (a) and (c) agree within a factor of 5 (published models miss by 2 to 4) and the shape of (b) is reproduced. One factor from (a) is then applied to all designs.

Rivals, optimized with the same model and limits:
- R1. The target and meshes of GBAR, with free number of layers and bias.
- R2. A grid of plain foils, 5 um or thicker, behind the target, with an extraction field.
- R3. Foils in the beam itself, as converter and moderator, with an extraction field (idea of ANL 2005, and of Hugenschmidt 2011 for gamma beams), with free thickness from 5 um, gap and length.

Success needs all of these:
1. At least 2 times the best rival, and 3 sigma.
2. The same with R between 0 and 0.8 and with L of 55 or 135 nm.
3. Metal below 1500 K at the full beam.
4. Foils of 1 um or thicker and an electric field below 5 kV/mm.
5. Errors of 5 % in the gaps and 2 % in voltages and magnetic field keep the factor 2.

A design is not called new without a search of the literature, and nothing is called built or measured.

**Added after the search, and therefore not part of the fixed criterion.** Gaps of at least 20 um, for both designs. Unwanted voltages between foils and between strips, and a stray magnetic field: the protocol had forgotten them, and they decide the result. Both designs optimized again for each condition, after the red team did it for two of them.
