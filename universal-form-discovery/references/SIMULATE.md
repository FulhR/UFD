# Simulators

`tools/ufd_simulate.py` calculates what a physical case does. Every value comes with an error bar, and a case that the model cannot describe is refused or marked. It has seven models:

| Model | What it answers | What it leaves out | Needs |
|---|---|---|---|
| `motion` | Anything that changes with time by known rules: movement, orbits, circuits, reactions, populations | Chance and delays | Nothing |
| `magnets` | Field, force, torque and mutual inductance of coils, wires and permanent magnets | Iron, superconductors, changing currents | Nothing |
| `optics` | Light on flat layers and on small spheres | Rough or uneven layers, other shapes | Nothing |
| `frames` | Movement, stress, natural frequencies and buckling of frames, trusses and beams | Yielding, large movements, damping | NumPy, SciPy |
| `fields` | Steady heat, electricity, seepage, duct flow, torsion and membranes, in a plane or around an axis | Change with time, the third dimension | NumPy, SciPy |
| `flow` | Drag, lift, pressure and speed of a steady liquid or slow gas in a plane | Turbulence, compression, the third dimension | NumPy, SciPy |
| `quantum` | Levels and sizes of the states of one particle in any potential | Several electrons, spin, relativity | NumPy, SciPy |

~~~sh
python tools/ufd_simulate.py list                  # models, and what each one assumes
python tools/ufd_simulate.py list optics           # its input, its results and an example
python tools/ufd_simulate.py run templates/simulate-motion.example.json --out ball.json
python tools/ufd_simulate.py verify ball.json      # calculates everything again
python tools/ufd_simulate.py check magnets         # published results and measurements
~~~

## What the error bar means

The same case is calculated with three levels of detail, and the bar comes from how the three values approach each other. It covers the arithmetic: how far the answer is from the exact solution of the equations of the model. **It does not cover what the model leaves out.** One published steel strip vibrates 16% and 10% faster than the model says, and the bar of the calculation is below 0.01%.

- `inside` is false when the model does not apply. Do not use those values.
- `error` is null when it is not known.
- A warning that a value has not settled means that its bar is a guess.

Two optional parts of the specification say how good the answer is for a real object:

~~~json
{"model": "motion", "input": {"...": "..."},
 "uncertain": {"constants.k": "5%", "start.u": "0.3 m/s"},
 "measured": {"x": {"value": 85.0, "error": 2.0}}}
~~~

- `uncertain` gives how well each input is known. Each result then has `from_inputs`, how far that moves it, and `most_from`, the input that matters most.
- `measured` gives what was measured. The tool says whether the model agrees with it within twice the combined doubt. A model that disagrees is wrong for that object, however small its bars are.

## Use them in a search

`ufd_simulate.value(model, input, name)` returns one number and refuses what the model cannot calculate, so a search does not feed on its faults. [simulate-design.example.py](../templates/simulate-design.example.py) uses it, and `ufd_begin.py` turns it into a problem for `ufd_investigate.py`:

~~~sh
python tools/ufd_begin.py templates/simulate-design.example.py --about templates/simulate-design.example.txt --out begun
~~~

In your own file, write `import ufd_simulate`. Before you report an advantage, calculate the best design and its rival with `run`, compare the difference with their bars, and give the case to the [red team](RED_TEAM.md).

## How it was tested

The test was written before the simulators, and the result is that of its first run with new cases. See [SIMULATE.md](https://github.com/FulhR/UFD/blob/main/benchmarks/SIMULATE.md).

## Add a model

A model is one file, `tools/ufd_sim_NAME.py`, with `ABOUT`, `simulate(input)` and `CHECKS`. Return `values`, `inside`, `warnings` and `detail`, take each bar from `ufd_sim_core.settle`, and add the name to `MODELS`. A model needs at least three published results in `CHECKS`, and new random cases against the program of other people, before anybody trusts it.
