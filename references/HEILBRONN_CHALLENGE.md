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
