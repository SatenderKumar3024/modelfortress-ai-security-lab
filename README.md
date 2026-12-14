# ModelFortress — SecureQuant Lab / Project 03

**Executable synthetic financial ML security laboratory.** Train a baseline and an augmented logistic-regression candidate, compare independent validation and held-out stress fixtures, verify signed approvals and releases, test blocked candidates and roll back to a verified baseline. No real trading, live credentials, external targets, or claims of misconduct.

[![CI](https://github.com/SatenderKumar3024/modelfortress-ai-security-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/SatenderKumar3024/modelfortress-ai-security-lab/actions/workflows/ci.yml)

[Public recorded dashboard](https://satenderkumar3024.github.io/modelfortress-ai-security-lab/) · [Architecture](docs/architecture.md) · [Model card](docs/model-card.md) · [Threat model](docs/threat-model.md) · [Benchmark](docs/benchmark.md) · [Measured results](docs/measured-report.json) · [Dashboard source](site/index.html)

## Run

Requires Python 3.11–3.13. From the repository root:

~~~sh
git clone https://github.com/SatenderKumar3024/modelfortress-ai-security-lab.git
cd modelfortress-ai-security-lab
python -m venv .venv
# Activate .venv for your shell.
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m tests.smoke_http
python fortress.py build
python fortress.py serve
~~~

Open **http://127.0.0.1:8763**. The UI reads the actual generated report and calls the local cryptographic verification, inference and rollback endpoints. No public network binding. To regenerate artifacts, run `python fortress.py build`; every build generates new ephemeral keys, so trust anchors must be retained with that build. The `build/private/anchors.json` file contains public verification keys, not private signing keys, and is not served over HTTP. Protect the directory against modification. Do not upload private signing keys or treat the local file as an independently administered trust service.

## Public dashboard and visual QA

The visual QA workflow builds a fresh measured report, tests it in Chromium, and uploads the `public-dashboard` artifact containing only `index.html`, `report.json`, `release.json`, and `.nojekyll`. GitHub Pages serves the isolated [`dashboard-public` branch](https://github.com/SatenderKumar3024/modelfortress-ai-security-lab/tree/dashboard-public) at its root. The CI public check compares the served release identity with that branch. To promote a new tested release, download the successful workflow's `public-dashboard` artifact and commit its four files to `dashboard-public` using an authorized GitHub account; main-branch code pushes do not automatically promote the static site. Confirm the public [`release.json`](https://satenderkumar3024.github.io/modelfortress-ai-security-lab/release.json) matches the selected artifact before sharing. This separation preserves the last verified public release if a new build fails. The public dashboard replays recorded signature-check outcomes, inference and rollback; it does not run a public Python backend. Local execution provides actual live verification. Browser regression tests cover both modes and capture desktop/mobile screenshots before deployment. See the [Pages workflow](.github/workflows/pages.yml) and [visual QA source](tests/visual_qa.mjs).

## Demonstration sequence

1. Inspect clean/stress model comparison, precision/recall/FPR and dataset lineage.
2. Evaluate the unmodified candidate in the release lab.
3. Select modified artifact, wrong trusted signer and modified validation evidence; observe actual rejection.
4. Run inference with the verified active model; request rollback and verify the active version changes to the verified baseline.
5. Inspect quantity drift and local inference latency. Read the benchmark scope.

## Architecture

~~~mermaid
flowchart TD
 A[Seeded synthetic feature windows] --> B[Dataset digest manifest]
 B --> C[Baseline and augmented training]
 C --> D[Independent validation]
 C --> E[Held-out final test]
 D --> F{Deterministic policy}
 F -->|approved| G[Ed25519 approval and release signatures]
 F -->|rejected| H[Blocked candidate]
 G --> I[Verify against pinned local keys]
 I -->|valid| J[Verified inference]
 I -->|invalid| H
 J --> K[Monitoring and verified rollback]
 E --> L[Measured report / dashboard]
~~~

## Recorded local results

| Held-out scenario | Baseline AP | Candidate AP |
|---|---:|---:|
| Clean | 0.8964 | 0.8828 |
| Controlled corruption | 0.7753 | 0.7755 |
| Regime shift | 0.8496 | 0.8469 |

Average precision, not trapezoidal PR-AUC. The candidate reduces false positives at the cost of recall. The proposed +0.05 stress AP improvement was not achieved. The report retains negative results. CI regenerates the full measurements, including sampled precision-recall curves and dataset manifests; the committed report is a compact prior measurement summary.

## Status and limitations

- Implemented: deterministic synthetic feature fixtures and dataset hashes, two trained models, independent seed partitions, actual AP/precision/recall/FPR/Brier/confusion results, safe feature-level corruption and regime-shift tests, signed release and approval records, pinned-key verification, JSON-only model representation, input validation, local verified inference, rollback, live local verification UI, drift comparison and latency measurement.
- Implemented as a local lab: separate signing/approval keys but no independent human approvers; temporary signing keys, local trust anchors, in-memory active release. No full production IAM, durable registry, runtime sandbox, actual MarketSentinel model import, ONNX/MLflow, external SBOM/vulnerability scanning, or live QuantSOC connector. No claim of adversarial robustness or 100% security.
- The candidate uses augmentation; it is not guaranteed to be more robust. Both models meet the configured validation quality gates in the recorded run. Candidate approval reflects minimum quality, not superiority.
- Scheduled GitHub CI is configured for pushes, PRs, manual and weekly runs when Actions is enabled. Check actual run results before treating any release as verified.

## Reference starting points

[NIST adversarial ML taxonomy](https://doi.org/10.6028/NIST.AI.100-2e2025) · [NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final) · [Sigstore](https://docs.sigstore.dev/) · [scikit-learn](https://scikit-learn.org/stable/) · [cryptography Ed25519](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/). These are engineering references, not certification.

**Author: Satender Kumar** · Cybersecurity × AI × Quantitative Trading

## Final audit research follow-up

Run `python research.py` for a fresh, independently seeded comparison of the original two models and a predeclared additional stress augmentation mix. Each threshold is selected only on validation under a 2% pooled FPR budget; actual per-scenario held-out FPR and recall are reported. The original +0.05 stress AP criterion and clean-loss limit remain unchanged, and the existing signed release is not modified or promoted by research results. An unmet target is retained as a negative result. CI includes the new report in its model-evaluation artifact.

Configuration: `python fortress.py build --out PATH`, `python fortress.py serve --out PATH --port 8763`. Keep the public keys in the matching build's `private/anchors.json` and do not expose the loopback server. Public release identity: [release.json](https://satenderkumar3024.github.io/modelfortress-ai-security-lab/release.json). Current screenshots: [visual QA workflow](https://github.com/SatenderKumar3024/modelfortress-ai-security-lab/actions/workflows/pages.yml).

Roadmap: investigate robustness at comparable operating points, separate trust administration, and add provenance-pinned upstream model integration.

### Fresh robustness research results (run 49232268901)

| Model | Clean AP | Corruption AP | Regime-shift AP |
|---|---:|---:|---:|
| Baseline | 0.914018 | 0.793385 | 0.875660 |
| Original augmented candidate | 0.905532 | 0.786222 | 0.861201 |
| Additional stress mixture | 0.905682 | 0.788692 | 0.859062 |

Both augmentation variants regress in AP on all three fresh held-out scenarios; neither meets the material-improvement objective. Thresholds were selected on separate validation data at a common pooled 2% FPR budget, not matched exactly on test. The current public signed-release demonstration remains unchanged. [Research artifact and CI](https://github.com/SatenderKumar3024/modelfortress-ai-security-lab/actions/runs/49232268901).
