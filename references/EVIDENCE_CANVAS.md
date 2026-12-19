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
