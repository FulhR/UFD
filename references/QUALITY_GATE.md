# Quality gates

| Gate | Pass requirement | Critical failure |
|---|---|---|
| G0 capability | Tools, permissions and costs known | Hidden cost or unauthorized action |
| G1 problem | Operational outcome, constraints and stop rule | Undefined objective |
| G2 evidence | Provenance and credible baseline | Fabricated/irrelevant source or no baseline |
| G3 model | Coherent assumptions, equations and domain | Logical, dimensional or conservation error |
| G4 test | Predictions and criteria fixed before test | Post-hoc success criteria |
| G5 robustness | Counterexamples and alternatives examined | Single fragile result treated as decisive |
| G6 transfer/safety | Ethics, safety and real-world limits addressed | Unsafe deployment claim |

Score separately: problem definition, evidence, model validity, test quality, robustness, reproducibility and communication. A critical G0/G3/G6 failure caps the overall assessment at 4/10 until resolved. Score is a review aid, not a truth metric.

Adversarial checks: reproducibility; simple baseline; units/normalization artifacts; falsifier; retained null results; leakage; model domain; independent method; primary/current sources; claims calibrated to evidence.
