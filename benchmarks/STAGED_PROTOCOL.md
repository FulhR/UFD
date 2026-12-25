# Protocol: narrow grammar first, nested formulas second

Written and committed before the runs it describes. Results are added in a later commit without changing this text.

- **Reason.** NESTED_PROTOCOL.md did not confirm its change. With equal time the nested search recovered 21 of 53 laws in
  most seeds and the released search 16. By law it won 14 and lost 10 (sign test p = 0.54), and it lost simple laws that
  the released search always found, such as a torque. Quotients imitate products closely and crowded them out.
- **Change under test.** `search_law` runs the released grammar first and the nested grammar only when no exact law
  appeared. 3,000 candidates for the first and 1,000 for the second.
- **Development.** The 83 laws already used, on seed 301: 48 recovered, against 35 for the released search with 9,000
  candidates. That number is not a result, because the change was designed on those laws.
- **Panel `bonus`, 40 laws, none run before this commit.** The first 20 follow the harder "bonus" equations that
  accompany the AI Feynman data, recalled from memory and with some constants merged. The other 20 are common formulas of
  chemistry, biology, engineering and physics, written for this test. Several need forms the tool cannot express.
- **Methods.** `staged` is the changed tool. `previous_long` is the released search with 9,000 candidates, which took about
  as long in development. Median seconds of both are reported, and the comparison holds only if `staged` is not slower
  by more than a quarter.
- **Data, seeds and criterion** as in EVOLVE_PROTOCOL.md: 80 rows, seeds 101 to 105, error below 1e-6 inside the range and
  in ranges 1.5 times wider. A second run adds 1% noise and compares the squared error against the true law.
- **Primary test.** Two-sided sign test over laws, on the number of seeds recovered. Confirmed if p is below 0.05.

Predictions: `staged` recovers at least 13 of 40 laws in most seeds and `previous_long` at most 9. The primary test is
confirmed. With noise, `staged` is not worse in the median law.
