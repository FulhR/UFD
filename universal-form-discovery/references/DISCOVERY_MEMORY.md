# Memory of results and conflicts

`tools/ufd_memory.py` stores results, searches them and points out the ones that contradict each other. Any agent that can run a command and read JSON can use it.

~~~sh
python tools/ufd_memory.py add research/memory templates/discovery-memory.example.json
python tools/ufd_memory.py search research/memory "continuous scheduler"
python tools/ufd_memory.py conflicts research/memory
python tools/ufd_memory.py verify research/memory
~~~

## What is stored

The fields are in `schemas/discovery-memory.schema.json`. With `--artifact file`, `add` computes the SHA-256 of the source bytes. An unknown or oversized field is rejected.

In `conditions`, declare everything that must match for two results to be comparable, such as the budget, the domain or the data version. An empty object states that there are no relevant conditions. If you omit the field, it is recorded as not declared.

`failed` means that the run failed. It is not a refutation. Record an unconfirmed advantage as `inconclusive`.

Every tool can store its results here: add `--memory DIR` to `python tools/ufd.py run`.

- The [decision engine](DECISION_ENGINE.md) stores supported and refuted answers, reuses them and resumes unfinished proofs.
- The other tools reuse a result only if the specification file and all the toolkit code are byte-identical and the stored artifact still verifies. They store it as `inconclusive`, because a good candidate or a measurement does not settle a question. They cannot resume.

## What counts as a conflict

Each `supported` record is compared with each `refuted` record of the same question. Questions are matched by their text, ignoring letter case and repeated spaces.

| Category | Meaning |
|---|---|
| `direct` | The question, the domain and every declared condition match |
| `underspecified` | Information is missing to tell whether they are comparable, or they only match when letter case is ignored |
| `different_conditions` | At least one shared condition has another value |

Each pair includes the reasons for its category. `same_source` means that both records cite the same artifact with opposite conclusions.

`add` stores the result even if it contradicts others and returns its conflicts. `search` lists in `opposed_by` the records that oppose each result. The tool does not choose a winner.

## Exit codes

| Code | Meaning |
|---:|---|
| 0 | Operation completed. `add` returns 0 even when there are conflicts |
| 1 | `conflicts` found a direct conflict, or `verify` found an invalid record |
| 2 | Invalid input or memory |

`search`, `conflicts` and `add` stop if any record fails its checks.

## Limits

- It does not interpret meaning. Two differently worded questions are not matched, so an empty list does not show that there are no contradictions.
- It does not convert units or evaluate expressions. `25 C` and `298.15 K` count as different values.
- The search ranks by shared words, not by quality of evidence.
- Hashes detect changes to a record. They do not detect its deletion or authenticate the source.
- All pairs are compared, so many opposite results for one question increase the cost quadratically.
- It reads the v1 records of `add_memory_record`. They declare no conditions, so they never produce a `direct` conflict.
- It does not update the [evidence graph](EVIDENCE_CANVAS.md). A person or agent must review the sources there and mark the claim as contested if appropriate.
