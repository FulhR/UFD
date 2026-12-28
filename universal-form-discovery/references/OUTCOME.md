# From a wanted result to different principles

Use this before you choose a technology. The other UFD tools find the best form of a mechanism that somebody has already chosen. This step chooses the mechanism.

~~~sh
python tools/ufd_outcome.py words                                             # the words that the file accepts
python tools/ufd_outcome.py cards templates/outcome.example.json --seed 0     # effects far from the ideas already written
python tools/ufd_outcome.py look templates/outcome.example.json               # every effect that gives the result
python tools/ufd_outcome.py run templates/outcome.example.json --out ideas.json
python tools/ufd_outcome.py verify ideas.json
~~~

## The seven steps

1. **Write the result without a technology.** "Keep the roof below the air temperature", not "design a better air conditioner". If the request names a device, ask what the device is for and write that. Give the number to improve and say what it is: a mean, the worst case, or what 95 % of the devices keep. Two designs compared with different figures say nothing.
2. **Write your own list first**, before you run anything: the ordinary solution and every principle that you can think of, wild ones included. Put them in the file with their `effects`.
3. **Deal cards.** `cards` gives twelve effects that none of your ideas uses, the kinds of physics that you used least first. For each card write the strongest idea in which that effect is the main cause of the result, or one line with the law that forbids it. Do not dismiss a card because it looks unrelated: you already have the related ones. Then deal again with another `--seed`, until a whole hand gives nothing that could work. Two hands are the minimum.
4. **Put a number on each idea.** `ideal` is the most that nature allows with perfect parts, and `estimate` what a good build would give. Run the tool. It drops what cannot reach the number asked, finds units that do not match and shows repetitions. Two ideas are the same principle if the same cause does the work, even if they look different. If your program already gives the number, write it in `measured` and leave the formulas out.
5. **Test one of each kind.** For the best idea of each kind write a small simulator with the losses that hurt it most, not only the ones that are easy to write. Give the same effort to the ordinary solution.
6. **Attack what limits the winner.** This is where a design becomes better than the obvious one.
   - List what spoils its number, each cause with its share. For the largest one deal cards with `--for` and the quantity that would remove it, such as `heat_insulation`, `stability` or `cooling`, and write three different ways to remove it. Not to reduce it by a better part: to make it stop mattering.
   - List what all your best designs take for granted: a closed box, one single part, a constant temperature, a rigid wall, this material, this order in time. Break each one and compute what happens.
   - Put the best change into the simulator and repeat with the new largest cause. Stop when a round gains less than 5 %.
7. **Hand over the winner** to the tool that finds its best form, and then to the red team.

| The winner needs | Tool |
|---|---|
| A shape in a linear field: magnets, coils, heat, ideal flow | `tools/ufd_freeform.py` |
| Parts to be chosen and placed, with a simulator | `tools/ufd_begin.py`, then `tools/ufd_rivals.py` |
| A few numbers in a formula | `tools/ufd_transform.py` |
| Proof that a set of limits can or cannot be met | `tools/ufd_solve.py` |
| An attack on the advantage, always | `tools/ufd_redteam.py` |

## The file

| Field | What it is |
|---|---|
| `outcome.want` | The result in one sentence, without a device |
| `outcome.gives` | Two to four quantities that would each settle it. For a cold roof: `cooling`, `temperature_difference`, `heat_insulation` |
| `outcome.have` | What is already there or allowed as a source |
| `outcome.avoid` | What is not allowed. Effects that need it are left out |
| `outcome.metric` | `name`, `unit`, `better` (`max` or `min`) and, if there are any, the number to reach, `need`, and what the number is, `figure` |
| `ideas` | See below |
| `ruled_out` | A kind of physics and the reason why it cannot help |

Each idea has a `name`, `how` it works, the `effects` it uses and its `carrier`, the kind of physics that does the main work (by default, that of its last effect). `lens` is the question that led to it, if one did. `ordinary: true` marks the conventional rival. `values` are written `[number, unit, where it comes from]`: say "assumed" when it is. `ideal` and `estimate` are formulas with those values and the constants listed by `words`. `blocked_by` names what is missing, such as `cooling` or `stiffness`. `measured` is `{"value": ..., "by": "the program or test"}`.

| State | Meaning |
|---|---|
| `works` | The estimate reaches the number |
| `short` | The estimate misses it and the ideal limit does not. There is room to improve |
| `open` | The outcome asks for no number |
| `impossible` | Even the ideal limit misses it |
| `forbidden` | It uses something that the outcome avoids |
| `wrong` | The units do not match, or the estimate beats its own limit |
| `no numbers` | There is neither an estimate nor a measured number |

## What to report

- The result, the best ordinary solution and its number.
- The principles that were really different, with the ones that failed and why.
- Which numbers are limits, which are estimates on paper and which come from a simulator.
- "No principle reaches this" is a valid answer. Say what would have to change.

## Limits

- The tool does not know whether a formula describes the real thing. An `ideal` that leaves out a law is worse than none: check conservation of energy, momentum and mass by hand.
- The catalog, `integrations/PHYSICAL_EFFECTS.json`, has 250 effects written from general knowledge. It is not complete. Its numbers are orders of magnitude to start with.
- A principle that is new to you is not new to the world. Search before you call it new.
- Lists of physical effects and of questions that turn a problem around are old ideas in design (Koller, Altshuller, Osborn). What this adds is the deal of cards away from what is already written, the limit computed for each idea and the hand-over to the UFD tools.
