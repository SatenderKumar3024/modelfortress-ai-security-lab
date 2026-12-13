# Architecture and trust boundaries

| Layer | Input | Output | Boundary |
|---|---|---|---|
| Dataset generation | seeds and scenario | bounded feature arrays and labels | synthetic only; no real order book |
| Manifest | canonical feature/label arrays | SHA-256 per split | hash verifies consistency, not truth |
| Training | train fixtures only | JSON standardization and logistic parameters | no pickle or executable model payload |
| Validation | independent validation seeds | policy evidence | fixed policy; final test excluded |
| Signing | approved model, validation and data digests | distinct Ed25519 approval and release | one local process, separate test keys |
| Verification | release bundle + pinned operator anchors | six gate decisions | untrusted artifact cannot nominate signer |
| Runtime | verified release and synthetic features | score and version | loopback Host/Origin allowlist; bounded JSON |
| Monitoring | independent samples | actual AP, confusion, PSI and latency | drift is not evidence of attack |

Release acceptance requires both signatures, model digest, evidence binding, policy and distinct pinned identities. The bundle contains the validation report rather than held-out results; held-out report is separate. Runtime verifies the active bundle before each inference and verifies rollback candidate. A failed test never modifies active state. No model artifact loading through executable serialization.

The dashboard is not a production security boundary. The server has no authenticated multi-user access and accepts only synthetic operations; the loopback binding and Host/Origin controls are defense-in-depth, not user authentication. The local dashboard displays actual JSON report and API response data. No external systems or real orders are affected.

## Integration contract

Ten feature names correspond semantically to MarketSentinel's event features; this standalone implementation generates feature-level fixtures independently. A future adapter must use the actual MarketSentinel feature generator and rerun validation. Do not claim cross-project integration yet. QuantSOC integration would export security events with release ID, event type, timestamp, decision, failed gates and evidence digest; not implemented.
