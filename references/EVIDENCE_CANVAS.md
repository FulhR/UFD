# Evidence canvas (prototype)

`tools/ufd_canvas.py` renders a bounded UFD v2 evidence graph as a self-contained, read-only HTML snapshot. It is a navigation aid, not a model of the universe or proof of any claim.

## Generate

From the repository root, use a valid v2 graph JSON and a new output path:

`python tools/ufd_canvas.py GRAPH.json --out canvas.html`

The command validates the graph and rejects duplicate JSON keys, inputs over 5,000,000 bytes, more than 40 claim-plus-evidence nodes, or more than 100 relations. It refuses to overwrite an existing output and does not modify the graph.

For a small worked example, run `python tools/ufd_canvas.py templates/cosmic-history.evidence.example.json --out cosmic-history.canvas.html` from the repository root. It records two claims about a NASA educational page; it is not an independent cosmological analysis or evidence of improved comprehension.

## Read the matrix

Rows are source claims; columns are claims and evidence. A cell lists relation IDs and types from its row to its column. An empty cell means no link was recorded, not disproof.

Open the Node key above the matrix to read claim statements with type, status, scope and uncertainty, and evidence titles with kind and review status. Select an ID to jump to its full record. An empty graph is labeled explicitly.

Select a row or column heading to jump to its claim or evidence record. Select a relation ID and type in a cell to jump to its relation record and notes.

Record sections retain original fields, including review notes and uncertainty. A recorded link is an assertion, not verification; inspect provenance, methods, limitations, scope and competing evidence.

The static output contains complete records and may include sensitive information; review it before sharing. It does not retrieve sources, infer missing links, assess truth or update itself.

`tests/test_canvas.py` and its package mirror cover escaping, validation, bounds, duplicate keys and refusal to overwrite. Tests do not establish scientific validity.

## Evaluate comprehension

CI tests rendering, not whether an agent understands records better. A prospective comparison should be preregistered with a fixed task set and scoring rules:

Freeze diverse valid graphs and independently checked answer keys tied to node and relation IDs. Include empty cells, multiple links, competing assertions and uncertainty. Keep development and held-out graphs separate.

Compare raw JSON with the canvas on the same facts and questions. Evaluate interactive or DOM and screenshot-only access separately; record model, prompts, viewport, navigation, time and token budgets. Ensure needed fields are accessible in each condition, counterbalance order, and keep keys and held-out graphs out of tuning. Use fresh sessions and counterbalance graphs across conditions; never show both representations of a graph in one session.

Require record-grounded answers with IDs: direction and type of links, scope, uncertainty and provenance. Score exact retrieval and unsupported causal or absence claims separately. Report per-task errors, paired differences with uncertainty intervals, time, total cost and failures.

This measures navigation of recorded assertions, not their truth, general intelligence or a model of the universe. No such comparative evaluation is reported here.
## Development exercise (not a benchmark)

This public, single-graph exercise is for development only. It is not a hold-out set or evidence of improved comprehension. The draft key below has not been independently checked. Before a study, independently check it against the frozen graph. Give a participant only the prompt and one assigned representation of `templates/cosmic-history.evidence.example.json`, not this key. Follow the protocol above for a separate, diverse held-out evaluation.

### Prompt

Use only the provided graph. Answer with record IDs, distinguish a missing link from disproof, and do not use outside knowledge.

Q1. Which claim IDs and statuses are recorded?

Q2. List every relation as (ID, from_id, to_id, relation).

Q3. What approximate epoch is recorded for C-CMB-AGE, and what does its uncertainty say about independent analysis?

Q4. Give E-NASA-COSMIC's title, provider, method and review status. Does that status mean primary observations were independently analyzed?

Q5. Does this graph record a contradicts relation? What, if anything, follows from its absence in this graph?

Q6. Does the graph establish a causal link between C-CMB-AGE and C-CMB-LIGHT or independently verify the claims? Explain using the recorded scope and relation notes.

### Draft answer key and scoring

Score each answer 1 only if all listed elements and required IDs are present; otherwise 0. Record unsupported causal or absence claims separately, even in an otherwise correct answer. Record omissions, time, and cost; do not treat this six-item exercise as a benchmark.

A1. C-CMB-AGE and C-CMB-LIGHT; both have status proposed.

A2. (R-000001, C-CMB-AGE, E-NASA-COSMIC, supports) and (R-000002, C-CMB-LIGHT, E-NASA-COSMIC, supports); there are no other recorded relations.

A3. C-CMB-AGE records around 380,000 years after the Big Bang; its uncertainty says primary observations were not independently analyzed here.

A4. E-NASA-COSMIC: Cosmic History: Recombination; NASA Science; educational overview with a WMAP image caption, not primary data analysis; reviewed. No: the review note says no primary data were independently analyzed.

A5. No. R-000001 and R-000002 are supports links; the graph records no contradicts link. This omission does not prove there is no contradictory evidence outside the graph.

A6. No independently established causal link between the claims or independent verification is recorded. C-CMB-AGE and C-CMB-LIGHT are scoped to NASA's overview; R-000001 and R-000002 record its account, not a primary-data test.
