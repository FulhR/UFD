# Claim record schema

Each important claim should be recorded as an object with:
- id: stable identifier such as C-001.
- statement: one precise sentence.
- type: established_fact | observation | derivation | computation | hypothesis | speculation.
- status: proposed | written | executed | observed | verified | failed.
- evidence: list of source/artifact identifiers and what each supports.
- counterevidence: list, including searches that found no support where relevant.
- scope: conditions and population/system to which it applies.
- uncertainty: qualitative description and known uncertainty sources.
- reviewer_level: I0 | I1 | I2 | I3 | I4.

Never infer verified status from a model-generated explanation. A claim is not stronger than its weakest essential evidence link.
