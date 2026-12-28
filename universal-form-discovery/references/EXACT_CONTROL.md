# Exact balance, sensors and gentle control

Four models of `tools/ufd_certify.py` answer questions that a sampled simulation can get wrong at an edge. All use exact fractions, and `--verify` checks the answer against the original problem without solving it again.

~~~sh
python tools/ufd_certify.py templates/sensor-value.example.json --out report.json
python tools/ufd_certify.py templates/sensor-value.example.json --verify report.json
~~~

| Question | Tool | Example |
|---|---|---|
| What is the least worst error without a sensor, with it and with full information? | `sensor_value` | templates/sensor-value.example.json |
| Can one action per reading meet a given tolerance? | `ambiguous_control` | templates/ambiguity.example.json |
| How slowly can a control change with its reading and still satisfy every rule? | `minimum_rate` | templates/minimum-rate.example.json |
| Can fixed beams hold a weight without turning it? | `beam_wrench` | templates/wrench.example.json |

Inputs use the scenarios of `shared_control` in [the guide of certificates](CERTIFICATES.md): `bounds` for each action, and a `matrix` $B_i$ with a `target` $t_i$ for each scenario. The limits are the same, 10 unknowns and 128 inequalities.

## What a sensor is worth

Give one of these fields, with one entry per scenario.

| Field | Example | Meaning |
|---|---|---|
| `possible_signals` | `[["A"],["A","B"],["B"]]` | The second scenario can show either signal |
| `reading_intervals` | `[[0,1],[1,2],[2,3]]` | A reading of 1 fits the first two scenarios |

An exact sensor has one signal per scenario. `sensor_value` takes no `tolerance`, because it computes it. `ambiguous_control` needs one.

**Why finite cases are enough.** Let $F_i$ be the actions valid for scenario $i$. A static policy works for every scenario and every reading it can produce exactly when, for each reading $y$, the sets $F_i$ of the scenarios compatible with $y$ share a point. The condition is necessary because the policy gives one action at $y$, and sufficient because each reading can pick its own. Between two consecutive ends of closed intervals the compatible scenarios do not change. The ends are examined separately, including isolated contacts.

**Why the error is minimal.** For one group, the least $r$ with $|B_iu-t_i|\le r$ is found by cuts. Each impossible $r$ gives weights $y\ge0$ with $y^TA=0$, which prove a larger lower bound, and the next attempt uses that bound. The final report keeps an action that reaches $r$ and the weights that exclude anything smaller. The error of the sensor is the largest among its readings.

**Example.** The targets for $4u$ are 3, 2 and 1. Without a sensor the least worst error is 1. If the ranges of two neighbours touch at a single reading, the error with the sensor is 1/2 and not 0. If all three share one reading, the sensor is worth nothing in the worst case.

## The gentlest control

`minimum_rate` needs `bounds`, `tolerance`, `scenarios` and `reading_intervals`. It returns the least $L$ for which some $f$ satisfies $\|f(x)-f(y)\|_\infty\le L|x-y|$ and the rules of every scenario over its whole interval. Use comparable scales for the actions, because $L$ is shared.

Take one unknown vector at each end of an interval. Any valid $f$ gives a solution. In the other direction, join the values with straight lines and keep them constant outside. The bounds and rules are convex and do not change between consecutive ends, so the lines satisfy them.

Checking scenarios in pairs is not enough. With $u(0)=0$, $u(1)+v(1)=1$ and $v(2)=0$, each pair allows a constant control and the three together need $L=1/2$.

~~~python
from pathlib import Path
from tools import ufd_certify as cli, ufd_rate_check

spec = cli.load(Path("templates/minimum-rate.example.json"))
report = cli.analyze(spec)
case = spec["cases"][0]
proof = report["results"][case["id"]]["certificate"]
print(ufd_rate_check.evaluate(case["input"], proof, "1/4"))
~~~

The minimum can have a corner. The tool does not say whether a smooth control reaches the same $L$.

## Force and torque together

`beam_wrench` needs `mass_kg`, `gravity_m_s2`, `power_cap_w` and 1 to 10 `beams`. Each beam has an outgoing unit `direction`, a `position_m` from the center of mass and an optional `max_power_w`. The axes are right-handed with z upward. The norm must be exactly one, so write directions such as `["3/5", 0, "-4/5"]`. The recoil of a beam of power $P_i$ is $-P_in_i/c$, and the model requires

$$
-\sum_iP_in_i=Mgc\,e_z,\qquad -\sum_iP_i(r_i\times n_i)=0.
$$

`beam_balance` checks forces only. A vertical beam that misses the center of mass passes that test and still turns the body, whatever its power.

## Limits

- Everything is static. There are no delays, dynamics, stability or probabilities, and nothing is said about scenarios or readings that were not listed.
- `sensor_value` and `ambiguous_control` let the action jump between readings. Use `minimum_rate` when it must not.
- The beam model needs about 300 MW for each newton. It is a check of balance, not a proposal for a device.
- `inconclusive` means that a computing limit was reached. It does not suggest an answer.
- The ideas are known: robust linear feasibility, the value of information, Lipschitz selection and bounds from linear duality. What the tools add is an exact answer with a certificate.

[Test against HiGHS](https://github.com/FulhR/UFD/blob/main/benchmarks/EXACT_CONTROL.md)
