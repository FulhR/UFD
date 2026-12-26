# Pushing a particle away through the vacuum, with real gold

## Protocol, fixed before the search

**Question.** Metal bodies attract a small particle through the quantum fluctuations of the vacuum. A plate with a hole can repel it instead
([Levin et al.](https://arxiv.org/abs/1003.3487)). Can a free shape repel more, and does the advantage survive real materials?

**Rules.** The particle is on the axis at height 1 and all the metal is below height 0. Bodies are rings around the axis, made of gold (plasma model), at least 0.2 thick, with rounded edges, at least 0.1 apart
and inside radius 12. The particle is a gold needle, eight times longer than wide, along the axis and much smaller than the distance. Its sideways polarizability is included. The force is not
retarded, so it holds for distances of some tens of nanometres or less. The unit is chosen so that a flat perfect conductor attracts a needle polarized only along the axis with 0.375.

**Rival.** The plate with a hole, with hole radius, outer radius and thickness optimized under the same rules.

**Already seen.** With perfect metal and an ideal needle the plate with a hole reaches 0.0042. With these rules it stays near $10^{-6}$ to $10^{-5}$ in a small scan. Two tilted rings
were 1.48 times better in the ideal model. No free shape has been tried with real gold.

**Success.** The free shape repels at least 1.5 times more than the rival, on a mesh twice finer, and a second program agrees within 5 %.

**Reality filter.** The advantage is called robust only if the shape, unchanged, still repels and still beats the best plate chosen for the main case in each of these: needles of aspect 6 and 12,
gold with losses (9.0 eV and 0.035 eV), a particle at 0.9 and 1.1 times the distance, and bodies 10 % thicker. Otherwise the result is labelled with the cases that fail.

## Result

**The target was not met.** With real gold, the best free shape found repels 1.5 % more than the best plate with a hole, not 50 % more. It is almost the same plate, with its outer part
thickened from 0.20 to 0.35. The filter calls that small lead **fragile**.

Forces in units of $10^{-4}$, positive when the particle is pushed away:

| Case | Curved sheet | Plate with hole | Difference |
|---|---:|---:|---:|
| Gold, needle of aspect 8 | 2.212 | 2.180 | +1.5 % |
| Finer mesh | 2.212 | 2.182 | +1.4 % |
| Needle of aspect 6 | 0.168 | 0.173 | **−2.6 %** |
| Needle of aspect 12 | 4.684 | 4.622 | +1.4 % |
| Gold with losses | 2.155 | 2.123 | +1.5 % |
| Particle at 0.9 of the distance | 2.916 | 2.885 | +1.1 % |
| Particle at 1.1 times the distance | 1.418 | 1.388 | +2.2 % |
| Bodies 10 % thicker | 2.003 | 1.981 | +1.1 % |

**The shape that won in the ideal model is a product of that model.** Two tilted rings inside the hole looked 48 % better. Unchanged, except that the sheets get the thickness of 0.2 and the outer
radius of the rules, they attract. The filter calls them **simple-only**. All rows are in units of $10^{-4}$. The rival is the best plate of the ideal model.

| Model | Tilted rings | Ideal plate |
|---|---:|---:|
| Infinitely thin perfect metal, needle polarized only along the axis | +62.2 | +42.1 |
| The same with real thickness | −226.5 | +10.4 |
| Also with a needle of aspect 8 | −739.5 | −138.7 |
| Also with gold | −359.4 | −37.7 |

Thickness alone removes the advantage. The needle does the most harm to the plate: a real one is also polarized sideways, and that part is attracted. With real matter the hole has to be wider, 2.75 instead of 1.73, and the repulsion that is left is about 20 times
weaker than in the ideal model.

## How the answer was reached

1. **Rules and rival first.** The protocol above was written before any search with real gold.
2. **A first program** solved for the charge on the surface. It suggested free shapes about 40 % better than the plate.
3. **A second program** solved for the potential instead, and was compared with a sphere, whose force is known. It showed that the first one had not converged. The 40 % was a numerical error, so all the searches were repeated with the second program.
4. **Separate rings.** One to three free bars, with position, length and tilt, from random starts and by adding rings to the best bar. The best scored 2.11 on the search mesh. The plate scored 2.16.
5. **Curved sheet.** Twelve free numbers: hole, width, and height and thickness at five places. Two starts from the plate gave the same shape. One from a random sheet ended at 2.12, below the plate, and the last found nothing valid.
6. **Reality filter.** Both designs, unchanged, in the cases fixed beforehand.

## Checks

- Against the sphere, the main program is wrong by at most 1.7 %, 0.44 % and 0.11 % with 24, 48 and 96 elements.
- The charge program, now with extrapolation from two meshes, gives 2.143 for the plate and 2.181 for the curved sheet, 1.7 % and 1.4 % below the main one. The limit was 5 %. Both programs were written by Claude.
- The two thin-sheet values come from a third calculation, in `vacuumforce_check.py`.

## Mathematics and building plan

The energy of a particle with polarizability $\alpha$ at $\mathbf r$ is $U=-\frac{\hbar}{2\pi}\int_0^\infty\sum_i\alpha_i(i\xi)\,G_{ii}(\mathbf r,i\xi)\,d\xi$, where $G_{ii}$ is the field that the bodies return on a unit dipole along $i$. At each
imaginary frequency the gold has $\varepsilon=1+\omega_p^2/\xi^2$ and the needle $\alpha_i\propto1/(\xi^2/\omega_p^2+L_i)$, with $L_i$ the shape factors of a long spheroid.
The unit of force is $\frac{\hbar}{\pi d^4}\int_0^\infty\alpha_z\,d\xi$, with $d$ the distance from the particle to the plane that limits the metal.

Every length scales with $d$. For $d=50$ nm, the curved sheet is a gold disc of radius 600 nm with a hole of radius 138 nm. Its upper face is flat, except for the last part, which drops 0.6 nm. The thickness is 10 nm from the
hole to 196 nm, and it then grows smoothly to 16 nm at 300 nm and 17 nm from 434 nm outwards. A plain plate 10 nm thick does almost the same and is easier to make.

For a gold needle 16 nm long and 2 nm wide at that distance, the push is $4.0\times10^{-19}$ N. That is 64 times its weight, but force times distance is $5\times10^{-6}$ of the thermal energy at room temperature,
so thermal motion hides it completely. This is not a way to levitate anything.

## Limits

- The protocol says that the plate stays between $10^{-6}$ and $10^{-5}$. That came from the first program and is wrong. The plate reaches $2.2\times10^{-4}$.
- The search does not prove that no better shape exists. It covers up to three rings around the axis and one curved sheet, not shapes without that symmetry.
- The delay of light is ignored. [Published work](https://arxiv.org/abs/1003.3487) with gold includes it and finds that it matters at larger distances. At 50 nm it is already a correction that was not calculated.
- The needle is treated as a point and as always aligned with the axis. The balance is unstable sideways. Gold a few nanometres thick is described as if it were bulk metal.
- [An automatic design with gold](https://arxiv.org/abs/2412.01483) for a rubidium atom was published in 2024. Its force is not given in units and its atom is different, so the results are not compared.
- The bibliography review was short, and no other person has checked this work.

## Reproduce

~~~sh
python -m benchmarks.vacuumforce sphere     # compare with the exact sphere
python -m benchmarks.vacuumforce cases      # both tables, and the inputs of the filter
python -m benchmarks.vacuumforce units      # the force in newtons
python -m benchmarks.vacuumforce search     # curved sheet, needs cma, about 2 minutes
python -m benchmarks.vacuumforce_check      # second program, about 1 minute
cd universal-form-discovery
python tools/ufd.py run reality ../benchmarks/vacuumforce/tilted-rings.json --out /tmp/label.json
~~~

The search with separate rings was exploratory and is not stored.
