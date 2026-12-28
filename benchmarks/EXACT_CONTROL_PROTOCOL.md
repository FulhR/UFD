# Exact balance, sensor and rate tools: protocol

Fixed before running the measurement seed. Development used seed 11 only.

- Cases: 200 new random problems for each of `beam_wrench`, `sensor_value` and `minimum_rate`, seed 20281228.
- Referee: SciPy HiGHS on equations written again in the benchmark, without importing the compilers of the tools.
  Values must agree within 1e-6 and every certificate must pass the verifier.
- Comparison with what one could do before:
  - balance: the older `beam_balance`, which ignores torque, on the same plane geometry;
  - sensor: the error computed at the middle of each reading interval, which ignores overlaps at the edges;
  - rate: the largest rate required by any pair of scenarios, which ignores chains of three or more.
- A tool stays only if it has no disagreement with the referee and the older or simpler way is wrong in at least 10% of
  the cases. The cases are generated, so the percentages describe this generator and not real problems.
