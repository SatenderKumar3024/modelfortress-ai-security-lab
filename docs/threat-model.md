# Threat model (local defensive laboratory)

| Threat | Control | Remaining risk |
|---|---|---|
| Model file tampering | Ed25519 signatures and model SHA-256 | compromised signer or anchors |
| Evaluation/dataset manifest substitution | Approval binds canonical evidence digests | a trusted approver can approve false evidence |
| Untrusted signer | operator-pinned keys | local operator controls keys and anchors |
| Approval bypass | deterministic re-evaluation of policy | no independent human approval or enterprise IAM |
| Unsafe model deserialization | bounded JSON parameter schema, no executable pickle | resource limits not production sandbox |
| Malformed input | body size, range and schema checks | local DoS not eliminated |
| Unverified rollback | same release gate | no revocation service, active version ephemeral |
| Data drift | PSI and stress testing | drift does not establish compromise or accuracy |
| Data poisoning | separate fixture hashes and training/test seeds | no formal adversarial poisoning evaluation |

Threat tests modify only local inert synthetic artifacts, never third-party systems. An attacker with control of the entire host can replace both data and trust anchors. A valid signature establishes integrity and identity under pinned trust, not prediction correctness. No real trading or high-impact action exists in the application.
