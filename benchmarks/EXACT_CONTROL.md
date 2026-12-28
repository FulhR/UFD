# Exact balance, sensor and rate tools: results

[Protocol](EXACT_CONTROL_PROTOCOL.md), committed before the measurement · [Data](exact-control.json) · 200 new random problems for each tool.

| Tool | Disagreements with HiGHS | Undecided | The simpler way is wrong in |
|---|---:|---:|---:|
| `beam_wrench` | 0 of 199 | 1 | 75 of 199, ignoring torque |
| `sensor_value` | 0 of 200 | 0 | 28 of 200, looking only at the middle of each range |
| `minimum_rate` | 0 of 200 | 0 | 60 of 200, comparing scenarios in pairs |

All the certificates of decided problems passed the verifier. The three tools met the rule for staying: no disagreement, and at least 10% of cases where the simpler way fails.

**Limits.** The problems are small and generated, so the last column describes this generator and not real problems. One balance problem reached a computing limit and is reported as undecided. HiGHS also solves these problems, faster and at larger sizes, but in floating point and without an exact certificate. `ambiguous_control` shares its groups with `sensor_value` and has its own tests, but it was not measured here. One model wrote the tools and the benchmark.

~~~sh
python -m benchmarks.exact_control new.json    # needs SciPy
~~~
