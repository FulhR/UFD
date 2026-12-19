# UFD experiment protocol and run manifest

tools/ufd_protocol.py freezes predeclared protocols and records run manifests. It preserves decision rules and verifies that submitted artifact files match their recorded hashes. It does not execute procedures, monitor instruments, verify operator identity, certify ethics approval, or determine whether a scientific result is true.

## Freeze a protocol before execution

The protocol requires an objective, domain, design type, linked claims, system, unit of analysis, sampling method, planned sample size or rationale, variables, comparator, procedure, primary outcome, analysis plan, success/failure criteria, risk assessment, ethics applicability/status, mitigation and limitations.

Validate and freeze:

    python tools/ufd_protocol.py validate templates/experiment-protocol.example.json
    python tools/ufd_protocol.py freeze templates/experiment-protocol.example.json --out research/protocol.lock.json

Freeze assigns registered_at and status=registered, canonicalizes the protocol and records its SHA-256. Do not rewrite a frozen protocol to fit observed results. A changed design requires a new protocol ID/revision and an explicit explanation. The hash is not a digital signature or trusted timestamp.

## Record a run

Create a run manifest using templates/experiment-run.example.json. It declares operator, timezone-aware start/end, environment, seed when relevant, deviations, metrics with units and optional uncertainty/sample size, and artifact paths.

From the repository root, with artifact paths relative to the artifact root:

    python tools/ufd_protocol.py record research/protocol.lock.json templates/experiment-run.example.json --artifact-root ./research --out research/run-0001.json

The tool hashes every artifact file and records its byte size. Paths must be relative and cannot escape the artifact root, including through symlinks. Do not include credentials, confidential data or identifiable sensitive data in a workspace.

Verify against the exact frozen protocol and artifact root:

    python tools/ufd_protocol.py verify research/run-0001.json --protocol-lock research/protocol.lock.json --artifact-root ./research

Verification detects protocol mismatch, changes to the result manifest, changed/missing artifacts, size changes, malformed timestamps and invalid metrics. It proves only that the manifest matches the specified protocol lock and files currently present; it does not prove those files came from the claimed instrument, operator or procedure.

## Interpretation and safety

A manifest with outcome=completed means the operator recorded completion. It is not independently verified execution. Deviations must be recorded rather than silently normalizing a run to the original plan. Failed and inconclusive runs are valid records and must not be discarded solely because they are unfavorable.

For people, animals, biological material, hazardous substances or clinical settings, the protocol's ethics and safety fields are recordkeeping only. They do not grant approval or make an unsafe procedure permissible. Obtain required institutional and regulatory review before execution.


## Immutable-by-convention output records

Both `freeze` and `record` create their output paths exclusively. If a lock or run-record path already exists, the command fails and leaves the earlier file unchanged. Use a new path for each protocol revision and run rather than replacing historical artifacts.
