# Heilbronn challenge

Place $n$ points in a unit square so that the smallest triangle formed by any three of them is as large as possible. The best arrangement is proved only for $n\le8$ [[1]](https://arxiv.org/html/2603.11107). From $n=9$ on the problem is open, and the known values are records found by computer.

The challenge asks two questions. Does UFD's search reach the published records? Do irregular arrangements beat regular ones?

## Protocol, fixed before the measured run

- Sizes 7 to 20. Seeds 1 and 2. Each strategy gets 60 seconds per size and seed on one core.
- All strategies share the same method: linear programs raise the smallest area, then one or two points are removed and placed again.
  - **irregular** starts from random points without any symmetry.
  - **symmetric** keeps an exact half turn or mirror symmetry.
  - **broken** finds a symmetric optimum first, then drops the symmetry.
- A size counts as reached when the exact area, truncated to 8 decimals, is at least the value printed in the [record table](https://math.tejstead.com/heilbronn/) as copied on 2026-12-24.
- Predictions: every record up to 12 points is reached by some strategy, and broken is the best strategy in most sizes from 13 on.
- Seed 100 with 14 seconds and sizes 8, 10, 12 and 14 was used for development.

## Result

Exact smallest area, best of both seeds. An asterisk marks a size that reaches the record.

| n | Record | irregular | symmetric | broken |
|---:|---:|---:|---:|---:|
| 7 | 0.08385900 | 0.08385901* | 0.08333333 | 0.08385901* |
| 8 | 0.07237642 | 0.07237642* | 0.07237642* | 0.07237642* |
| 9 | 0.05487599 | 0.05487600* | 0.05487600* | 0.05487600* |
| 10 | 0.04653741 | 0.04653742* | 0.04653742* | 0.04653742* |
| 11 | 0.03703703 | 0.03703704* | 0.03703704* | 0.03703704* |
| 12 | 0.03259885 | 0.03259886* | 0.03259886* | 0.03259886* |
| 13 | 0.02701991 | 0.02640092 | 0.02669743 | 0.02701992* |
| 14 | 0.02430397 | 0.02350222 | 0.02387834 | 0.02430398* |
| 15 | 0.02121054 | 0.02110617 | 0.01993205 | 0.01956270 |
| 16 | 0.02052785 | 0.01725904 | 0.02038105 | 0.01836811 |
| 17 | 0.01726167 | 0.01430753 | 0.01563519 | 0.01535421 |
| 18 | 0.01552605 | 0.01324195 | 0.01397819 | 0.01351254 |
| 19 | 0.01394786 | 0.01127097 | 0.01181387 | 0.01308837 |
| 20 | 0.01293819 | 0.00995161 | 0.01157264 | 0.01066450 |

The table prints rounded values and the source truncates them, which explains the difference of one unit in the last digit. **No record was improved.**

- **First prediction held.** Every record up to 12 points was reached. Sizes 13 and 14 were reached as well, both only by breaking a symmetric optimum.
- **Second prediction failed.** Broken was the best strategy in 3 of the 8 sizes from 13 on (13, 14 and 19). Symmetric was best in 16, 17, 18 and 20, and irregular in 15.
- **Irregularity is not better by itself.** With 7 points the best arrangement has no symmetry and the symmetric search cannot reach it. For larger sizes symmetry helps because it halves the number of coordinates. Starting from symmetry and then dropping it was the only strategy that reached every size up to 14.
- From 15 points on, the best results are between 89% and 99.5% of the records within this time.

Every area is a proved lower bound, recomputed from the stored coordinates with exact fractions. Nothing here proves that an arrangement is optimal. The search uses SciPy for the linear programs. Results depend on time and hardware, so a new run can differ. The stored coordinates can always be checked.

~~~sh
python -m pip install numpy==2.4.6 scipy==1.17.1
python -m benchmarks.heilbronn check benchmarks/heilbronn.json
python -m benchmarks.heilbronn run 13 14 --seconds 60 --seeds 1 2 --out new-result.json
~~~
