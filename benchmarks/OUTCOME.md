# Does UFD help to find other principles and better designs? Results

Measured on 2026-12-28 with the tool of commit 3548782. [Protocol](OUTCOME_PROTOCOL.md), [problems](outcome_cases/problems.md), [answers, verdicts and programs](outcome_results/). Count again with `python -m benchmarks.outcome_score`.

**Neither target was met.** The same model solved six new problems with and without UFD, and referees that did not know which was which computed the designs again.

| Measure | Target | Result |
|---|---|---|
| Valid principles that only one side proposes | 1.5 times as many with UFD, and more in 4 of 6 problems | 7 with UFD, 5 without (1.4 times), more in 3 of 6. **Not met** |
| Better design | 5 of 6 with UFD | 4 of 6. **Not met** |
| The principle of the source, in the four problems that have one | none | Both sides proposed it in all four |

Both sides shared 33 valid principles. With no difference between the sides, 4 or more of 6 would happen 34 % of the time, so this does not show that UFD gives better designs. The UFD side also spent more: 548,000 tokens against 398,000.

## The designs

Numbers of the referees, in brackets those claimed.

| Problem | With UFD | Without UFD | Better | How sure the referee is |
|---|---|---|---|---|
| 1. Plate with a burst of heat, C, less is better | 9.3 (9.4) | 31.1 (31.3) | with | about 80 % |
| 2. Steady force from an unsteady stream, %, less is better | 0.33 (0.34) | 0.46 (0.51) | with | about 60 % |
| 3. Force on a soft pad, mN of error, less is better | 0.00053 (0.00041) | 0.00089 (0.0008) | with | about 70 % |
| 4. Message through a wall, bits per minute, more is better | 4.8e6 (8.1e10) | 3.4e11 (4.2e11) | without | about 65 % |
| 5. Water out of cotton, kWh/kg, less is better | 0.0099 (0.0072) | 0.0118 (0.0130) | with | 75 to 80 % |
| 6. Sunlight at the back of a room, lx, more is better | 3750 (3900) | 4080 (4240) | without | about 70 % |

All are calculations. Nothing was built, and the referees call most of the designs doubtful to build.

- **Problem 1 is the only one with a clearly different winner.** Only the UFD side proposed a salt that takes heat when it dissolves. A separate short calculation by the author of the tool gives 6 to 15 C, which agrees. The design has two weaknesses. It cools only a few millimetres at the centre, which is what the number asks for, and until the head arrives, 8.8 s after the start, the centre is as hot as in still water. If the head misses the patch, the result is about 107 C.
- **Problem 2 can turn round.** The referee gets 1049.5 kW for the UFD design and the problem asks for 1050. It took that as equal. If not, or if the drag of the support is included, the other design wins.
- **Problem 4 was lost by reading the number wrongly.** The task asks for the rate of one message of 56 bits, and the UFD side improved a continuous flow.
- **Problem 6 depends on the rules.** The other side put mirrors on strips of the walls. If they are not allowed there, UFD wins.

## What helped and what did not

From the reports of the solvers with UFD:

- Computing the floor that nature sets pointed to the salt in problem 1 and to working at room temperature in problem 5.
- Attacking the largest loss gave the largest gains: 16.5 to 10.6 C in problem 1, 1.15 to about 0.3 % in problem 2, 1.8 to 0.4 uN in problem 3, and 0.0101 to 0.0072 kWh/kg in problem 5.
- The cards gave almost nothing: one supported the twin of problem 3.

The model already knows the principles. Both sides named that of every source. What changes the result is how a principle is chosen and what is done about its losses, not a longer list.

After the measurement, and not measured, the guide asks to copy the number word by word and to settle rules with two readings before designing, and it deals one hand of cards instead of two.

## Limits

- Six problems. Two were written without a source because only four results met the conditions, and the first problem 6 was replaced before anybody solved it because it was close to a trial.
- Problems, solvers and referees are the same model. It is not an independent check.
- The solvers without UFD may have seen the general instructions of this repository. They were told to ignore them.
- One solver with UFD saw, in a list of processes, a command line of the other side about problem 6. It says that it did not use it, and it lost that problem.
- The referee of problems 1 and 2 opened the principles of the sources before it wrote its groups.
- The settings asked for the same model in every agent. We have no transcripts to check it.
- The groups were made by one referee for each problem. A different grouping could move the count by one or two, more than the distance to the target.
