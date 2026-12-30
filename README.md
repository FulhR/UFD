<p align="center">
  <img src="docs/arje.svg" alt="Arjé. A feasible region with two active constraints meeting at (2, 2)." width="100%">
</p>

<p align="center">
  <a href="https://github.com/FulhR/UFD/actions/workflows/ci.yml"><img alt="Arjé CI" src="https://github.com/FulhR/UFD/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-315998?style=flat">
  <img alt="Core dependencies: standard library" src="https://img.shields.io/badge/core-standard_library-157a68?style=flat">
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#one-decision-for-every-gain">Worked example</a> ·
  <a href="#results">Results</a> ·
  <a href="GUIDE.md">CLI guide</a> ·
  <a href="universal-form-discovery/references/DECISION_ENGINE.md">Decision engine</a>
</p>

**Arjé** (formerly UFD, Universal Form Discovery) turns mathematical questions into reproducible experiments. Write constraints as equations, search for candidates, and check the evidence behind a result. For supported linear models, Arjé returns a point you can substitute or a weighted sum of constraints that proves a contradiction.

**Development line:** 4.24.0-dev · [What changed](CHANGELOG.md)

> [!NOTE]
> *Arjé*, from the Greek *archē*, is the first principle from which everything else comes. The name is written with its accent in text, `arje` in commands and Arje in what the tools print, because some terminals cannot show the accent. The repository, the package folder, the `ufd_*.py` files and the `ufd.*` formats keep their old names, because saved results store them together with the hash of the tool. The [benchmark reports](benchmarks/README.md) and older changelog entries still say UFD: it is the same project.

## Quick start

Python 3.10 or later is enough for the core tools. From a terminal, run

```sh
git clone https://github.com/FulhR/UFD.git
cd UFD/universal-form-discovery
python tools/ufd_certify.py templates/reformulate.example.json --out checks.json
python tools/ufd_certify.py templates/reformulate.example.json --verify checks.json
```

The first command inside the project solves five models. The second reconstructs the constraints and checks the certificates without calling the solver. Expect `VERIFIED`. Use a new output name on subsequent runs.

## One decision for every gain

Can one value of $u$ keep $|ku-1|$ at or below $1/3$ for **every** gain $k$ between 1 and 2?

```json
{
  "cases": [{
    "id": "robust-control",
    "tool": "auto",
    "input": {
      "variables": ["u"],
      "parameters": {"k": [1, 2]},
      "constraints": ["abs(k*u - 1) <= 1/3", "abs(u) <= 1"]
    }
  }]
}
```

Save this as `model.json` and run `python tools/ufd_certify.py model.json`.

**The answer is $u=2/3$.** The two endpoint errors have opposite signs and equal magnitude. The error between them cannot be larger because the residual is affine in the gain. Change the bound to `0.333333333333333333` and the constraints become incompatible. Exact fractions preserve this distinction.

> [!NOTE]
> A certificate applies to the equations you supplied. The solver and verifier share the translation from equations to inequalities. Inspect the generated rows and assumptions before interpreting a result physically.

## Explore the toolkit

From that folder, agents can start with `python tools/arje.py list`, which describes the tools in JSON and runs or verifies any of them. `python tools/arje.py certify` is the same as `python tools/ufd_certify.py`, and so on for every tool. With `--memory DIR`, it also reuses earlier results. Decisions are checked twice, the second time by a [program that shares no code with the solver](universal-form-discovery/references/DECISION_ENGINE.md#results-and-evidence).

| Goal | Start here | Evidence produced |
|---|---|---|
| Decide a bounded problem | [Decision engine](universal-form-discovery/references/DECISION_ENGINE.md) | Exact solution, optimum bounds or proof that none exists |
| Solve a system exactly | [Linear certificates](universal-form-discovery/references/CERTIFICATES.md) · [Reformulation](universal-form-discovery/references/REFORMULATION.md) | Rational witness or contradiction |
| Know what a sensor is worth, or how gentle a control can be | [Exact control](universal-form-discovery/references/EXACT_CONTROL.md) | Exact optimum with a matching lower bound |
| Check mathematical assumptions | [Regularity, spectral bounds, recoil and stability](universal-form-discovery/references/INQUIRY.md) | Conditional results and counterexamples |
| Fit a model to observations | [Symbolic discovery](universal-form-discovery/references/SYMBOLIC_DISCOVERY.md) · [NIST fit](benchmarks/README.md) | Candidate equations and fit errors |
| Search a design space | [Scalar](universal-form-discovery/references/COMPUTATIONAL_SEARCH.md) · [Pareto](universal-form-discovery/references/PARETO_SEARCH.md) · [MAP-Elites](universal-form-discovery/references/QUALITY_DIVERSITY_SEARCH.md) | Candidates under a fixed budget |
| Calculate what a physical case does | [Simulators](universal-form-discovery/references/SIMULATE.md): motion, magnets, light, frames, steady fields, slow flow and quantum states | Values with an error bar, and a warning outside the model |
| Find a shape from a physical law | [Free-form design](universal-form-discovery/references/FREE_FORM_DESIGN.md) | Path of decisions, certified bound for vacuum fields and building plan |
| Check that an advantage is real | [Reality filter](universal-form-discovery/references/FREE_FORM_DESIGN.md#reality-filter) | Label: robust, fragile, simple-only, numerical, undecided or not an advantage |
| Find the mistakes in a claimed advantage | [Red team](universal-form-discovery/references/RED_TEAM.md) | Gain left after ten attacks, and what was not checked |
| Find a kind of rival that nobody proposed | [Missing rivals](universal-form-discovery/references/AUTONOMY.md) | Best score for each count of free numbers |
| Start from a wanted result, without an existing design | [Outcome](universal-form-discovery/references/OUTCOME.md) | The limit of nature, different principles, and what holds back the best one |
| Write the problem from a simulator and a description | [Begin](universal-form-discovery/references/BEGIN.md) | Goal, rules and kinds of part, and a list of what is missing |
| Go from questions to a conclusion without help | [Whole investigation](universal-form-discovery/references/AUTONOMY.md#a-whole-investigation) | Frozen protocol, audited conclusion and a report of each step |
| Recall earlier results | [Discovery memory](universal-form-discovery/references/DISCOVERY_MEMORY.md) | Ranked records and conflicting outcomes |
| Compare strategies | [Adaptive search](universal-form-discovery/references/AUTONOMOUS_INTEGRATION.md) · [Representations](universal-form-discovery/references/REPRESENTATION_TOURNAMENT.md) · [Transformation discovery](universal-form-discovery/references/TRANSFORM_DISCOVERY.md) | Replayable comparisons |
| Document an experiment | [Protocols](universal-form-discovery/references/EXPERIMENT_PROTOCOLS.md) · [Evidence canvas](universal-form-discovery/references/EVIDENCE_CANVAS.md) | Run records, sources and claims |

## Results

**[Heilbronn challenge](universal-form-discovery/references/HEILBRONN_CHALLENGE.md):** the published records for 7 to 14 points were matched to 8 decimals, with exact lower bounds. From 15 to 20 points the results are 89% to 99.5% of the records. None was improved.

| Experiment | Outcome | Interpretation |
|---|---|---|
| [Simulators](benchmarks/SIMULATE.md) | In 278 of 280 new cases of seven fields, the answer of an independent program or an exact formula is inside the error bar of Arjé. All 77 published results agree | The bar covers the arithmetic. Against nine measurements the models are off by up to 14%. One model wrote the simulators and the test |
| [Red team](benchmarks/REDTEAM.md) | Flagged 302 of 304 planted mistakes of seven kinds in its second and third rounds, after 148 of 152 in the first. No false alarm in the 96 clean cases of those kinds, but the third round also had 19 clean cases of an eighth kind, and 4 got a false alarm. That check was then changed. It also finds the six real mistakes of this repository | Designs adjusted to their own data: 67 of 67 when the tool can ask for new data, and 57 of 67 with a fixed list of 24 scenarios. The mistakes were planted by the author of the tool, so real ones may be harder |
| [Missing rivals and whole investigations](benchmarks/AUTONOMY.md) | Finds 148 of 157 better kinds of rival known in the literature, in three rounds with no false alarm in 81 controls; a genetic algorithm finds 132. Whole investigations without help are correct in 27, 26 and 32 of 36 cases, so the target of 90% was not met | Corrected on 2026-12-28 with a stricter referee: 153, and 31, 28 and 33, were published before. In the last round, always answering "no advantage" would be right in 20 of 36. It rediscovers known kinds and discovers nothing new. One model wrote the tools, the cases and the referee |
| [Problems that cancel errors](benchmarks/CANCELLATION.md) | Whole investigations are right in 18 of 18 reserved cases of six new fields, and the version before in 6. A stronger rival found later leaves 17 | It needs the signed error of each point. With only a score it is right in 8. The fields were chosen because they cancel errors, and one model wrote everything |
| [Rivals made of opposite parts](benchmarks/TWO_KINDS.md) | Whole investigations are right in 19 and 18 of 24 reserved cases in two rounds with six new fields, and the version before in 9 and 7 | The target of 21 was not met in either round. It still misses some rivals, and small gains can be 1 or 2 points off. The fields were chosen because they have opposite parts, and one model wrote everything |
| [Light sail that spreads](benchmarks/LIGHTSAIL.md) | A grid of ribbons that move apart during the flight follows the colour of the laser and needs 25% to 88% less distance than the strongest fixed sail found, in eight cases without heat | [With heat and a mechanism](benchmarks/LIGHTSAIL_HEAT.md) it wins in only 2 of 8 cases, with extremely pure silica (76% less) or nitride (50% less). With common materials a fixed sail is better. Calculated, not built, and not called new. Not reviewed by a person |
| [Passive levitation](benchmarks/LEVITATION.md) | Two rings and two cylinders leave 20.8 mm free around a body with 1 g of payload that floats without power, and the usual design between graphite plates cannot pass 6.4 mm | Target not met: unusual arrangements add only 1.5% to 3.8% over the strongest simple rival. Calculated, not built, and not called new. Not reviewed by a person |
| [More slow positrons](benchmarks/SLOW_POSITRONS.md) | A stack of thin tungsten foils cut in strips, displaced by half a strip from foil to foil, gives about 2.6 times the slow positrons of the best rival found, with the electron beam of GBAR at CERN | Target met only in part: the gain falls below 2 with 0.1 V between foils, or with walls that reflect 80%. The simulator is uncertain by several times in absolute numbers. Calculated, not built, hard to make, and not called new |
| [Strong field, little electricity](benchmarks/COLD_COAST.md) | A closed superconducting coil holds 5 T in a 20 mm hole with a mean of about 7 W. One small cooler visits a cold shield and then the coil, and is taken away for 34 hours. The best ordinary design found needs 21 W | Target met only in part: the advantage falls to 1.8 times if a cooler that is off leaks half of what was assumed, and disappears with every datum pessimistic. In 300 random combinations of the data it spends less in 292, but half or less in only 149. Below about 2.6 T permanent magnets are better. Calculated, not built, and not called new |
| [Compact 1,200 hp electric motor](benchmarks/ELECTRIC_MOTOR.md) | Two magnet rings around a thin sheet of curved copper petals, twice, with the gears in the hole: 11.5 kg for 895 kW, against about 15.2 kg for the best published motor scaled to that power | The goal, 12.1 kg, holds with nominal data and in only 30% of 400 uncertain cases; all stay under 15.2 kg. Calculated against a measured rival, not built. The inverter and the containment of a broken rotor are not solved. Its parts are known ideas |
| [Two-seat car around the 1,200 hp motor](benchmarks/PETAL_CAR.md) | Three slender hulls, two people one behind the other: 1,064 kg with both, 0 to 100 km/h in 2.45 s and 7.1 kWh per 100 km at 110 km/h | Three of four goals met with nominal data, the fourth in part. With 400 uncertain cases the energy goal holds in 46% and full power by 200 km/h in 16%. Calculated, not built; one of three checks of the air simulation failed |
| [Second body for that car](benchmarks/PETAL_CAR_2.md) | Front covers that turn with the wheels and a wing in two halves that reacts: a circle of 11.3 m, and all 1,200 hp on the ground from 188 km/h with only the driver | Energy goal not met: 9.1 kWh per 100 km at 110 km/h, 28% more than the first body. With 400 uncertain cases the power goal holds in 64%. Calculated, not built |
| [Third body: side by side, drawn around the crash rules](benchmarks/PETAL_CAR_3.md) | One wide hull with the battery in the middle and crush zones on every side: 1,057 kg with two people and 0 to 100 km/h in 2.48 s, with the new battery. A [table](benchmarks/PETAL_CAR_3_RULES.md) goes rule by rule | Energy goal not met: 14.4 kWh per 100 km at 110 km/h, against 11 asked and 9.1 for the second body. Full power goal not met either. Crashes are simple calculations, not simulations, and nobody has approved the car. Not built |
| [Compact battery for that car](benchmarks/CAR_BATTERY.md) | A honeycomb of 460 cells with water inside its walls: 59.8 kWh and 975 kW in 225 kg. In 2,000 draws of doubtful data the neighbours of a burning cell stay at 122 °C or less | Volume goal not met: 7% less than the best ordinary battery found, against 25% asked. Without its water, 1% to 2% of the draws pass 180 °C. With a stronger box, 244 kg, no cell is damaged at 50 g or by a pole with 250 kN, but if a crash empties a zone of water, that zone may burn. Hits from below need a guard of about 7 kg, and a pointed object fixed to the road and taller than the clearance by about 2 cm cracks it. Calculated, not built, and its parts are not new |
| [Would element 115 be stable?](benchmarks/ELEMENT_115.md) | Built from its protons and neutrons, the longest-lived isotope of moscovium has 184 neutrons and a middle half-life of about 23 seconds (90% of the draws between 0.1 s and 7.7 h). None is stable | The chance of lasting 20 years is about 1 in 10,000, and 3.4% with the most favourable reading. One of four tests was not met: for known isotopes 4 of 20 cases last more than 100 times too long. Calculated only |
| [Search for a stable element 115](benchmarks/ELEMENT_115_SEARCH.md) | A better model, 54,783 pairs of nucleus and shape, 53.6 million excited arrangements and 23,600 pressures. Mc-299 lasts about 8 hours. With 258 neutrons and the pressure of the crust of a neutron star, four models close every decay checked | Not stable in ordinary conditions (2.7% for 20 years). Under pressure it is possible, not shown: 31% to 42% at a pressure fixed in advance, and 50% was needed. Calculated only |
| [Antimatter used at birth](benchmarks/ANTIMATTER_AT_BIRTH.md) | Balance of 12 routes: using it at once avoids storage but never gives a gain. Muons used at birth for fusion return 61%, the best of those shown in a laboratory | A balance of energies with published values, not a design |
| [More fusions for each muon](benchmarks/MUON_RECYCLING.md) | Frozen wires in a rotating field give 143 fusions in calculation against 126 for a block. Keeping the fuel frozen costs at least twice what each fusion gives | Closed: goal of 245 not reached in any of 60 draws. One check of the model not met |
| [Compact engine for Starship](benchmarks/COMPACT_ENGINE.md) | A disc of 19 small nozzles gives the thrust of Raptor 3 with 37% less length, or 57% if its pumps fit lying down | Goal not met: it weighs about 13% more and costs 1 to 3 tonnes of payload. An ordinary bell with its pumps beside the chamber already comes down to 2.5 m, against 1.9 m for the disc. Calculated, not built, and not a new idea |
| [Reheated search](benchmarks/MAXMIN.md) | Best mean score on 72 unseen field problems, confirmed over six standard methods with equal time | Ties in more than half of the problems. Without one of the nine fields, the lead over SLSQP is not confirmed |
| [Free-form magnetic cage](benchmarks/FREEFORM.md) | 8% to 10% deeper than the best classical pair of opposite coils, for the same peak field at the magnet | The target was 25% and was not met. Calculated, not built. The search ties with SLSQP and beats the previous Arjé |
| [Magnetic cage without a hole](benchmarks/HOLE_FREE_CAGE.md) | A free form whose field is never zero is 11.8% to 15.1% deeper than the strongest known kind of trap we could optimize, for the same peak field, in four cases | The target of 10% was met. Calculated, not built, and not proved optimal. Against rivals with the same openings the gain is 31% to 56%, but most of that comes from orientation. [With real wire and forces](benchmarks/HOLE_FREE_FORCES.md) the lead is 11.5% to 13.8% for a smooth current, but 366 of its 950 loops bend too tightly, and without them it loses. [Searched again with a limit on the bends](benchmarks/HOLE_FREE_WINDING.md), for both, it can be wound with no bend below 5 mm and is 15.9% to 21.8% deeper. There is a [plan to test it with copper wire](benchmarks/HOLE_FREE_MODEL.md) |
| [Nozzle for an antimatter engine](benchmarks/ANTIMATTER_NOZZLE.md) | A free coil shape gives 1.5% to 2.9% more thrust than the best classical nozzle with the same magnet energy, in four cases | The target, 20% less lost thrust, was met in only one case. The published 85% uses a field cut at the ends of the coil. With the true field that coil gives 55% in our program |
| [Pushing through the vacuum](benchmarks/VACUUM_FORCE.md) | With real gold, the best free shape repels a small needle 1.5% more than the best plate with a hole | The target was 50% and was not met. A shape 48% better in the ideal model attracts when it has a real thickness |
| [Lightest warp shell](benchmarks/WARP_SHELL_FULL.md) | With Einstein's equations in full, 33.6% less mass than the best spherical shell found, for the same shift and size and with all energy conditions. [To leading order](benchmarks/WARP_SHELL.md), a lower bound for every shape, checked with exact fractions | Theory only. The conditions are proved by computer at every point; the lead itself is an ordinary calculation. Still a quarter of Jupiter, with densities that no known matter has. Not reviewed by a person |
| [Magnetic field concentrator](benchmarks/FLUX_CONCENTRATOR.md) | With real ferrite, free shapes beat an ordinary rod with a disc by 0.4% to 3.8% | Closed after a cheap test, because the target was 25%. The shape that won in the ideal model fails with real ferrite |
| [Positron source](benchmarks/POSITRON_SOURCE.md) | No free target or magnet beats the published design. The best new magnet gathers 2.9% fewer positrons in CERN's RF-Track | A 13% lead in our own simulator came from a mistake in its accelerator model. An independent simulator exposed it |
| [Bits in a qubit](benchmarks/QUBIT_BITS.md) | Proved that the best known codes for reading any of 4, 5 or 6 bits from one qubit are optimal. They are right 74.148%, 71.358% and 69.405% of the time | The question for 4 bits was left open in 2008. The codes are not new, the proofs are. Not reviewed by a person |
| [L2 discrepancy](benchmarks/L2_DISCREPANCY.md) | Proved minimum for up to 10 points in the square. Two programs agree up to 9 points, and only one has done 10 | Settles a case of a public table that had records and no proofs. The point sets were already known numerically. Not reviewed by a person |
| [Spherical dynamo](benchmarks/SPHERICAL_DYNAMO.md) | Proved that no flow stopped at the wall of a sphere can sustain a magnetic field below a magnetic Reynolds number of 12.240. The best published value found was 8.079 | Computer-assisted, for one idealized type of wall. The low-frequency part is Petkov's method and code. The best known working flow is at about 62, so the gap stays large. Not reviewed by a person |
| [Wind-farm layouts](benchmarks/WIND_FARM.md) | 0.32% and 1.06% more energy than the best published layouts found for 36 and 64 turbines, and a tie for 16 | Same official rules and a simplified wake model. These layouts lose 11% to 15% when wind blows from any direction, so a second set is optimized for that. With [more realistic models](benchmarks/WIND_FARM_TRANSFER.md), one of the six layouts keeps its lead in every model. A third set, [optimized for two models at once](benchmarks/WIND_FARM_ROBUST.md), leads in three reserved models by 0.07% to 0.47% with varying speeds and all directions, a wind the published layouts were not tuned for [Against TopFarm](benchmarks/WIND_FARM_TOPFARM.md), an established tool, on the same wind and computing time, Arjé wins with 36 and 64 turbines and ties with 16 |
| [Engineering optima](benchmarks/ENGINEERING.md) | Exact bounds for 5 classical design problems in 11 versions | Shows that small changes in the formulas move the optimum and that some published values are impossible. No better design is claimed |
| [Exact balance, sensors and gentle control](benchmarks/EXACT_CONTROL.md) | No disagreement with HiGHS in 599 decided problems of 600, all with an exact certificate | Small generated problems. The ideas are known. HiGHS is faster and handles larger ones, without an exact certificate |
| [Case 955](universal-form-discovery/references/REFORMULATION.md) | 13 rows reduced to 5 · 16 pairs after preprocessing | [Full and reduced checks](benchmarks/case955.json) agree on feasibility |
| [Fresh feasibility panel](benchmarks/projection-42679.json) | 460 feasible · 540 infeasible | All 1,000 decisions agreed with SciPy HiGHS on these small systems |
| [Search continuity](benchmarks/README.md) | 44 wins in 50 held-out instances against restarts | SciPy differential evolution still beat the continuous scheduler in 48 |
| [Transformation selector](universal-form-discovery/references/TRANSFORM_DISCOVERY.md) | 34 of 40 structured problems improved · 0 of 30 controls changed | Generated families with structure the selector can recognize |
| [External problems](universal-form-discovery/references/TRANSFORM_DISCOVERY.md#external-problems) | 0.833 mean success on 132 held-out SciPy benchmark cases, against 0.784 for the best external tool | Confirmed against differential evolution and CMA-ES, not against dual annealing or L-BFGS-B. Arjé reads the formula and they do not |
| [Search without a formula](universal-form-discovery/references/TRANSFORM_DISCOVERY.md#search-without-a-formula) | 46.4% of 720 new BBOB runs solved, against 36.0% for the best external tool | Confirmed against SciPy differential evolution and dual annealing, not against L-BFGS-B or CMA-ES |
| [Same search on CUTEst](benchmarks/CUTEST_PROTOCOL.md) | 69.7% of 134 problems solved, against 70.7% for restarted L-BFGS-B | The lead on BBOB does not hold over L-BFGS-B. It does over SciPy differential evolution and dual annealing |
| [Against tools that read the formula](benchmarks/FORMULA_PROTOCOL.md) | 83.8% of 158 unseen CUTEst problems solved in 5 seconds, against 90.7% for Ipopt | Ipopt is better. Tie with L-BFGS-B using exact gradients, confirmed lead over SCIP and MAiNGO, which also work on a proof |
| [Reformulating before Ipopt](benchmarks/REFORMULATED_PROTOCOL.md) | 94.4% of runs solved on 341 fits to real data, against 98.2% with the original formula, and slower | The reformulation helps Arjé's own search, not Ipopt. Both ideas were already known |
| [Explainable evolution, laws](universal-form-discovery/references/EXPLAINABLE_EVOLUTION.md) | 11 of 30 known laws recovered exactly from data, against 0 for the earlier Arjé search and 1 for gplearn | Known laws |
| [Explainable evolution, nested laws](universal-form-discovery/references/EXPLAINABLE_EVOLUTION.md#results) | 8 of 40 harder unseen laws, against 5 for the earlier version with equal time | Not confirmed (p = 0.125). Most laws with five or six variables are missed |
| [Explainable evolution, loading](universal-form-discovery/references/EXPLAINABLE_EVOLUTION.md#loading) | 93.77% mean fill on 700 public container loads | The best published mean in a 2014 review is 94.74% |
| [NIST Misra1a](benchmarks/results/misra1a.csv) | 62 profile evaluations · 87 least-squares residual calls | Both reached the RSS target. The calls have different costs |

The [experiment log](benchmarks/PROGRESS.md) records the failures that motivated the changes. SciPy is optional and only needed for the comparison scripts.

## Development

```sh
cd universal-form-discovery
python -m unittest discover -s tests
python tools/ufd_check.py
```

The `universal-form-discovery` folder is both the source and the installable package, so there is one copy to edit. The last command checks its resources. Run the [benchmarks](benchmarks/README.md) from the repository root instead.

**Agent packages** · [Arjé](universal-form-discovery/SKILL.md) · [Noncanonical optimization](universal-form-discovery/skills/noncanonical-optimization/SKILL.md)

Copy the entire package directory when installing it. For the full set of commands, output conventions and statistical limitations, see the [command reference](GUIDE.md).
