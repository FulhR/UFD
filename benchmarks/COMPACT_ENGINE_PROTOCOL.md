# Compact engine for Starship: protocol

Fixed on 2026-12-28, before the search and after the checks of the models.

Question: is there a smaller engine than Raptor 3 that gives the same lift-off thrust of the whole vehicle (33 engines, 80.8 MN) without losing payload?

Reference (published): Raptor 3 as flown, 250 tf at sea level, 1,525 kg, 3.1 m long, 1.3 m in diameter. Raptor 2 flow, area ratio and specific impulse: DLR, CEAS Space Journal 2025 (663.4 kg/s, 300 bar, area ratio 32, 326.4 s and 347.4 s).
The chamber pressure of Raptor 3 at 250 tf (about 344 bar) is calculated from those figures, not published.

Families: one bell of any length; 4 to 61 round bells in one disc; 7 to 61 cells whose exits tile the disc; annular plug with the pumps inside. Same pumps, pressure, mixture, propellants and materials for all.

Checks of the models before searching: specific impulse of the DLR Raptor 2 and vacuum Raptor with one common loss factor; divergence loss of a 15 degree cone; loss of hexagonal exits against US5343698A (0.2 %).

Success needs all of these:
1. Length, and volume of the cylinder that contains the engine, at most 70 % of Raptor 3, even with the pumps standing upright.
2. Sea-level thrust of at least 2,452 kN and exit diameter of at most 1.3 m.
3. Payload of the same vehicle not lower than with Raptor 3.
4. Throat wall not hotter than that of Raptor 3 in the same cooling model, with the same coolant pressure drop and no printed feature below 0.5 mm.
5. Stresses below the allowable of the alloy.
6. The advantage survives a red team: the rivals are optimized with the same freedom, finer meshes and pessimistic assumptions.

If any fails, it is reported as not met. No claim of novelty without a search of earlier work: clusters of cells with hexagonal exits already exist in patent US5343698A (1994).

**Added after the first search, and therefore not part of the fixed criterion.** The film of gas that protects the wall may not travel more chamber diameters than in Raptor 3, which made the final design heavier. The rival bell may carry its pumps beside the chamber. A variant for the 20 outer engines, whose outline fills a sector of their ring, breaks condition 2 and is reported apart.
