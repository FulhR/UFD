# External engineering-practice review: Cursor pstack

## Source and provenance

Reviewed on 2026-12-18 from \`cursor/plugins\`, branch \`main\`, repository commit:

\`6ddd43568b1b1629fa4a51a7e834324e8fae88eb\`

The pstack plugin manifest declares version \`0.15.51\` and license \`MIT\`. The corresponding source license is \`pstack/LICENSE\` (copyright Lauren Tan, 2026). This review records engineering practices and their provenance; Arjé does not vendor pstack scripts, models, or Cursor-specific task orchestration.

Selected source files inspected:

- \`pstack/skills/benchmark-checklist/SKILL.md\` — blob \`88546fa684c003625a13d61b975ced97b8fcb90e\`
- \`pstack/skills/poteto-mode/playbooks/hillclimb.md\` — blob \`dbcff8f923eab39976bb2e34b89b328d4385e825\`
- \`pstack/skills/figure-it-out/SKILL.md\` — blob \`625a53c4d8be54dcca071952859aeaa1e0ccff9c\`
- \`pstack/skills/principle-prove-it-works/SKILL.md\` — blob \`1c293b3c3ad0f7cb021858b17e7588d30a0a1acb\`
- \`pstack/skills/principle-attack-the-premise/SKILL.md\` — blob \`5ee25b02e701ca3e304122248a412d2372ab097c\`
- \`pstack/skills/principle-sequence-verifiable-units/SKILL.md\` — blob \`3998185a29f287f6f30f0909c98ac4e2af5ddb97\`
- \`pstack/skills/show-me-your-work/SKILL.md\` — blob \`bf64d5de06efce56152c4a6030a084213c69b228\`
- \`pstack/skills/create-formal-verification-skill/SKILL.md\` — blob \`92f7aa4fa966b857dd7fcc994b3c59650767c878\`
- \`pstack/skills/maintain-formal-verification-skill/SKILL.md\` — blob \`5d2f7f2228a3b771ca5b03124fc265ddfc53c5fc\`

Upstream links: [pstack](https://github.com/cursor/plugins/tree/main/pstack), [skills](https://github.com/cursor/plugins/tree/main/pstack/skills), [pstack license](https://github.com/cursor/plugins/blob/main/pstack/LICENSE).

## Practices adopted in Arjé

1. **Benchmark validity, not attractive numbers.** Define the claim and workload first, measure actual objective evaluations, use equal budgets and paired seeds, report distribution and invalid evaluations, and call uncertain results inconclusive. Applied in \`references/COMPUTATIONAL_SEARCH.md\` and \`tools/ufd_search.py\`.
2. **One change per verifiable unit.** Keep a baseline, change one hypothesis, run the gate, and retain or revert before moving on. Applied to the Arjé development workflow and future search-engine extensions.
3. **Verify the real artifact.** Search results carry normalized specifications and hashes; \`ufd_search.py verify\` replays them and checks their recorded objective values and aggregates. This is deterministic self-replay, not independent proof.
4. **Demonstrate that a verifier can fail.** Regression tests tamper with results and require the verifier to reject them. Future formal verification must also test a deliberately broken model or implementation.
5. **Attack shared premises.** When multiple candidates fail the same gate, record and test the shared assumption before adding more mechanisms. See \`references/RESEARCH_METHODS.md\` and the Arjé quality gates.
6. **Keep an auditable decision trail.** Use the existing Arjé SHA-256 event ledger for material choices and results; its hash chain detects accidental or partial tampering but is not immutable or digitally signed.
7. **Design the data model before adding logic.** Keep algorithm, objective, constraints, evaluation budget, provenance, and result fields explicit rather than scattering them through prompts.

## Deliberately not adopted

- Cursor-specific slash commands, \`Task\` APIs, model slugs, worktree conventions, UI workflows, and machine-local pstack configuration.
- A blind multi-agent consensus as a substitute for independent evidence.
- Performance-optimization heuristics as a substitute for scientific correctness or causal identification.
- A claim that the presence of formal-verification instructions means Arjé has formally verified its own engine.
- Automatic multi-agent spawning or vendor/model contests: those workflows depend on Cursor/Claude-specific task APIs and local configuration not guaranteed by Arjé's runtime.

## Integration rule

Treat these documents as design input, not a dependency. Keep Arjé's own domain-specific validation, safety boundaries, test suite, and provenance records. Recheck the upstream pinned revision before relying on future changes to pstack.
