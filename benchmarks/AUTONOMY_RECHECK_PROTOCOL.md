# Judging the investigations again, protocol fixed before judging

The [test of whole investigations](AUTONOMY.md) published 31, 28 and 33 correct conclusions of 36. Its referee used part of the search code of the tool, so it could fail where the tool fails. With coils it did, and the figures became 30, 27 and 33. This is a second judgement of all the other subjects: 34 conclusions in each round, 102 in total. The conclusions of the tool do not change.

## The new referee

- **No shared code.** The scores are written again in C and compared with the original ones on random designs. The searches are new. The original score measures every final design.
- **Rivals.** It lists every family of simple rivals: each number of each part is fixed, new, or equal or mirrored to that of another part, with at most the allowed count of free numbers. All of them are tried when a list has at most 60,000 families if the order matters and 240,000 if not. Longer lists are sampled at random. Then it goes on from the best ones, one change at a time, until none improves.
- **Designs.** Evolution with covariance adaptation, a simplex, L-BFGS-B, and SLSQP with the worst case as constraints. It starts from random points, from the best designs with one part less, from the best rival and from the design of the tool.
- **Twice.** Both searches run two times with different seeds.
- **Sampling.** Every plan with whole numbers is tried, except those that cannot be better because they already cost more.
- **Where theory answers.** Mirror and quadrature have an unbeatable score of 1000. The shortest network of a rectangle is known. The best order of two insulators is known. In antennas every design is also a simple rival, so no advantage can exist.

It was tried on one catalogue that no round used (90). Its search of designs was made stronger there, before this protocol.

## Rule

The rule of the first protocol stays: the verdict agrees, with 1% as the smallest advantage, and the size is within one percentage point or a tenth of the real gain. The real gain uses the best design and the best simple rival that anybody found: the new referee, the old one and the tool.

- **Interval.** The gain is also computed with each of the two runs alone. The interval is the gain plus and minus twice the largest difference. Where there is an unbeatable score, that score is the upper end.
- **Doubtful.** The answer changes inside the interval.
- **Confirmed.** It is not doubtful and it is the same as before.
- **Corrected.** It is not doubtful and it changes, up or down.

The three crashes of the second round stay wrong. The six coil conclusions stay wrong, as found in [the test of cancelled errors](CANCELLATION.md).

The published figure will be the count of right conclusions, with the doubtful ones reported apart and not counted as right. It is published whether it goes up or down.

## Corrected after a first pass over 14 of the 17 subjects

That pass was discarded and everything was judged again, because the new referee had errors too:

- **Rivals that were not allowed.** One of its steps could make two different numbers equal, such as the place of an intercept and its temperature. The definition of a simple rival only shares the same number between parts. Those rivals made four conclusions look worse than they are: cryogenics 0, 4 and 5, and tariff 3. Now every final rival is checked against the definition.
- **Impossible starts.** In cryogenics nearly every random design breaks a rule, and those points were lost. They now get a penalty that grows with what is broken.
- **Ends of the interval.** The program looked for a change of the answer only at the ends of the interval. It now looks inside too, as the rule says.
- **More depth.** Two more searches with more effort are made for the subjects with fewer than 25,000 families and for every doubtful conclusion. The interval then uses these two. All rivals and designs found still count. For coating 2 of the second round these searches were stopped after 32 minutes without an answer, so that conclusion stays doubtful.

## The first test

The first test says that UFD found 153 of 157 better kinds of rival. A kind counts if the tool recovers 90% of the improvement of the known solution. If that known solution was badly optimized, the figure is too high. So each known family is optimized again, with the same rule. Coils are included.
