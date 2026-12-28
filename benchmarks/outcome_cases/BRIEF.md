# Instructions for the agent that writes the problems

Find six results published in November or December 2026 (paper, preprint or announcement by a laboratory) in physics or engineering where something useful was achieved through a principle that is not the usual one. Check the date on the page. Take them from at least five different fields. Leave out medicine, weapons, security, antimatter and rocket engines. Do not choose results that need new particles or that cannot be judged with a calculation.

For each one write in `problems.md`:

- The wanted result, without naming a device, a material or an effect, and without any hint of the principle.
- The conditions: size, place, temperatures, what is available, what is not allowed. Give numbers. At least three really different principles must be able to satisfy them.
- One number to improve, with its unit, whether more or less is better, and exactly what it is (a mean, the worst case). It must be possible to calculate it from the values of a design with a program of less than about 200 lines.
- Any data that a solver would otherwise look for on the web, if it does not give the principle away.

And in `hidden.json`, for each one: the title, the address and the date of the source, the principle in two sentences, the number that the source reports (and in which conditions), the best usual solution, and `useful`: the least number that would be worth having.

Read again each problem as somebody who does not know the source. If the words point to the principle, change them.
