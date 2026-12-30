# Continuous search evaluation

These reports were written when Arjé was called UFD. They keep that name, because some are sealed with hashes.

The continuous scheduler beat the old restart policy on **44 of 50** held-out
instances. SciPy differential evolution (DE) beat the continuous scheduler on
48. For these tasks, consider a single DE run before using a portfolio.

## Reproduce

Use a clean environment with Python 3.11 (tested on Windows, Python 3.11.9).
Only the optional benchmark needs NumPy and SciPy. From the project root run

```sh
python -m pip install numpy==2.4.6 scipy==1.17.1
python -m benchmarks.compare new-results
python -m benchmarks.check_results new-results
```

The destination must be new. Run `python -m benchmarks.check_results benchmarks/results`
to check the included files. It names any source file
that has changed since the measurement. For bytewise checks preserve LF endings. Different
platforms and math libraries can change floating-point results and trajectories.
See [protocol](PROTOCOL.md) and [summary](results/summary.json). Raw rows and the
frozen selector are in [results](results/).

## Findings

The known regression panel reproduced the earlier continuity simulation over 200
paired runs with 133 wins, 20 ties and 47 losses against restarts. Against a
single UFD DE trajectory the respective counts were 33, 1 and 166.

Each row below compares medians across five held-out seeds per instance.
Lower objective values win. The 100 instances comprise 10 functions × 5
dimensions × 2 shifts. Half were for training and half for testing.
A shift translates the argument inside the fixed search box [-5,5] in each
dimension. The seeds and shifts for testing are separate from training.

| Method | Comparator | Wins | Ties | Losses |
|---|---|---:|---:|---:|
| Continuous | Restart | 44 | 0 | 6 |
| Continuous | Random | 47 | 3 | 0 |
| Continuous | UFD DE | 2 | 0 | 48 |
| Continuous | SciPy DE | 2 | 0 | 48 |
| Selected | Restart | 50 | 0 | 0 |
| Selected | UFD DE | 49 | 0 | 1 |
| Selected | UFD DE with F=0.5 | 0 | 50 | 0 |
| Selected | SciPy DE | 5 | 0 | 45 |

The rank selector chose DE with mutation factor 0.5 for **all ten families**.
There is no measured benefit from conditioning on the family over that fixed
setting. This is offline model selection for the benchmark, not an automatic
change to the optimizer defaults. Evaluating four eligible methods during
training cost 640,000 objective calls. Including the two controls raises the
training total to 960,000. The test stage also used 960,000 calls across six
methods. The selector reuses the chosen method's score. It gets no opportunity
to choose after seeing a test outcome.

## Measured adsorption data

[NIST Misra1a](https://www.itl.nist.gov/div898/strd/nls/data/misra1a.shtml)
contains 14 observed pressure-volume pairs from D. Misra (1978).
The [data and certified fit](https://www.itl.nist.gov/div898/strd/nls/data/LINKS/DATA/Misra1a.dat)
provide a residual sum of squares (RSS) of 0.12455138894.
All methods use the same box. The global optimizers use 640 calls each.

| Solver | Median RSS | Runs within absolute tolerance 1e-8 |
|---|---:|---:|
| Restart | 3.22516415 | 0/30 |
| Continuous | 1.13620411 | 0/30 |
| UFD DE | 0.12813614 | 0/30 |
| UFD DE with F=0.5 | 0.12459558 | 1/30 |
| SciPy DE | 0.12455145 | 6/30 |
| UFD variable projection | 0.12455139 | 1/1 |
| SciPy least squares | 0.12455139 | 1/1 |

For fixed b, define u = 1 − exp(−b x). The least-squares amplitude is
a = (u · y)/(u · u), clipped to the allowed interval. At zero norm every
amplitude gives the same prediction. The profile solver searches only over b
using golden section and checks both endpoints. It assumes a unimodal profile.
Its 62 full-data evaluations and SciPy least squares' 87 residual calls
(including numerical derivatives) are different types of work. Both reached
the target. This comparison gives no timing advantage or general superiority.
The parameter bounds, numerical tolerance and starting point matter. All data
were used for fitting. The fitted model was specified in advance.
