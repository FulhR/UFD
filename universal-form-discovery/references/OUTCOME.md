# From a wanted result, without starting from any existing design

Use this before you choose a technology. The other Arjé tools find the best form of a mechanism that somebody has already chosen. This step looks for the mechanism, the materials and the order of the steps, starting from the result and from what nature allows. Today's best design does not enter until the end, as the rival.

~~~sh
python tools/ufd_outcome.py words                                             # the words that the file accepts
python tools/ufd_outcome.py cards templates/outcome.example.json --hand 1     # effects that no written idea uses
python tools/ufd_outcome.py look templates/outcome.example.json               # every effect that gives the result
python tools/ufd_outcome.py run templates/outcome.example.json --out ideas.json
python tools/ufd_outcome.py verify ideas.json
~~~

## The steps

**1. The result.** Write it without a technology: "keep the roof below the air temperature", not "design a better air conditioner". If the request names a device, ask what the device is for and write that. Copy the number to improve word by word, and say what it is: a mean, the worst case, or what 95 % of the devices keep. One message is not a continuous flow. Read again each rule that has two readings and choose the strict one, or give both results. Then ask what the number does not see, such as the time before it starts to count or the area around the point, and report it. Fill in `need` only if somebody asked for a number.

**2. The floor.** Compute the least that nature demands, or the most that it allows, from conservation laws, entropy, diffusion, breakdown or noise, for any device whatever. Write it in `floor` with its law. The distance between today and the floor is the room that you have. If there is no such law, say so.

**3. The chain of events, not of machines.** List what has to happen in the matter itself for the result to exist, in order. Then list what today's process does. Every step of today's process that is not in the first list exists only to serve another step: a design from nothing does not have it. Do the same with materials: write the property that is needed, not the usual material.

**4. Ideas.** Write your own list first, before you deal any card: every principle that could work, wild ones included. Then deal one hand of cards, and another only if the first gave something. For each card write the strongest idea in which that effect is the main cause of the result, or one line with the law that forbids it. Two ideas are the same principle if the same cause does the work, even if they look different. Most cards give nothing, and that is cheap: spend minutes here, not hours.

**5. A simulator with every loss.** Write one that can compare the best ideas of different kinds, with everything that spends the number, down to the controls, the start, the cleaning, the supports and the leaks. `tools/ufd_simulate.py` has seven kinds of tested simulators ([SIMULATE.md](SIMULATE.md)). Check it with a second method or a published case before you optimize with it: a simple model often puts the best point in the wrong place. Put the results in `measured`.

**6. Attack what limits the leader.** In the tests this step gave the largest gains, so give it the most effort.

- In `without`, write each cause that spoils the number and the number that the design would give if that cause disappeared. Compute it: do not guess it. The largest one is often something that nobody was looking at.
- For the largest one, write three ways of making it stop mattering: remove the step that causes it, let something that is already there do that step, or turn it into something useful. A better part only makes it smaller, so it is the last resort.
- In `assumes`, write what each idea takes for granted: one piece, steady, closed, rigid, this material, this order, this place. The tool shows what the best ideas share. Break each shared one and compute what happens.
- Put the best change into the simulator and repeat with the new largest cause. Stop when a whole round gains less than 5 %.

**7. The rival.** Only now optimize today's best solution with the same simulator and the same effort, and write it with `ordinary: true`. If it wins, say so.

**8. Hand over** the winner to the tool that finds its best form, and then to the red team.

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
| `outcome.avoid` | What is not allowed. Cards that need it are not dealt |
| `outcome.metric` | `name`, `unit`, `better` (`max` or `min`) and, if they exist, `need` and `figure`, what kind of number it is |
| `outcome.floor` | `{"value": ..., "law": "..."}` in the unit of the metric |
| `ideas` | See below |
| `ruled_out` | A kind of physics and the reason why it cannot help |

| Field of an idea | What it is |
|---|---|
| `name`, `how` | What it is and what causes the result |
| `effects`, `carrier` | Effects of the catalog that it uses, and the kind of physics that does the main work (by default, that of its last effect) |
| `estimate`, `values` | A formula and its values, each written `[number, unit, where it comes from]`. Say "assumed" when it is |
| `ideal` | A formula for the most that nature allows with this principle and perfect parts, if there is such a limit |
| `measured` | `{"value": ..., "by": "the program or test"}`. It replaces the estimate |
| `without`, `assumes` | See step 6 |
| `ordinary`, `lens` | `true` for the rival of step 7, and the question that led to the idea, if one did |

The tool ranks the ideas, drops those whose ideal limit misses the number asked, and finds units that do not match and estimates that beat their own limit. It names the largest loss of the leader, what the best ideas all take for granted, repeated principles and the distance to the floor.

## What to report

- The result, the floor, the best design and the best existing one, with their numbers.
- What was thrown away from today's process, and why it was not needed.
- The principles that failed and the law or the loss that stopped them.
- Which numbers are limits, which are estimates on paper and which come from a simulator.
- "Nothing reaches this" is a valid answer. Say what would have to change.

## The other direction: from a phenomenon to its uses

~~~sh
python tools/ufd_uses.py chains radiative_cooling              # what the effect leads to, one or two steps away
python tools/ufd_uses.py run templates/uses.example.json --out uses.json
python tools/ufd_uses.py verify uses.json
~~~

1. Write what makes the phenomenon different from everything else: what it crosses, what it does not need, what it keeps equal by law. A use that ignores that will lose to an ordinary device.
2. Look for a need in which every ordinary device lacks exactly that. The chains only suggest: most of them are known or useless.
3. For each use write the formula, the best rival with its own formula, every number as `[value, lowest, highest, where it comes from]`, what you searched, and the measurement that would refute it.
4. The tool draws the uncertain numbers and says `worth_testing` only if the use beats every rival by the factor asked (2) in enough draws (90%). `decided_by` names the numbers to measure first.

In the [first five uses](https://github.com/FulhR/UFD/blob/main/benchmarks/USES.md) none passed and three lost by a factor above 100. Nobody checks your formulas or your list of rivals, so look for the rival that would embarrass you.

## Limits

- **It is not proved that this helps.** With six new problems, the same model with this guide gave a better design in 4 and proposed 7 valid principles that it did not propose without it, against 5 in the other direction. Both targets were missed. See [the results](https://github.com/FulhR/UFD/blob/main/benchmarks/OUTCOME.md).

- The tool does not know whether a formula describes the real thing. Check conservation of energy, momentum and mass by hand, above all when the result is far better than anything known.
- The catalog, `integrations/PHYSICAL_EFFECTS.json`, has 258 effects written from general knowledge. It is not complete, it matches words and not physics, and its numbers are orders of magnitude.
- A principle that is new to you is not new to the world. Search before you call it new.
- Lists of physical effects and of questions that turn a problem around are old ideas in design (Koller, Altshuller, Osborn), and so is asking which steps only serve other steps.
