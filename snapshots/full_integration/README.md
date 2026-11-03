# Full integration release evidence

Sanitized evidence for `FULL_INTEGRATION_RELEASE_ACCEPTANCE.md` (2026-11-03).

Confidentiality: every file here contains counts, states, hashes and generic case
labels only. No drawing text, filename, coordinate, measurement value, credential,
review ledger, client folder path or production database is included. Real
drawings and production databases remain outside the repository.

| File | Purpose |
|---|---|
| `cases/*.json` | Production-pipeline results for 13 corpora |
| `coverage-summary.json` | Coverage/OCR flags derived from the case files |
| `assistant-verification.json` | Assistant intent/status verification |
| `artifact-identity.json` | Installer, engine, OCR model and WebView2 hashes |
| `upgrade-083-090.json` | 0.8.3 baseline, disposable upgrade and DEV installer mechanics |
| `installed-acceptance.json` | Installed-UI journey matrix |
| `security-scan.json` | Defender scan results and signing/vendor risk |
| `suite-isolated.json` | Per-file Python suite result (when complete) |
| `tools/` | Read-only measurement and sanitisation tools |

The local ignored file
`dist/handoff/installer-0.8.3-upgrade-from-0.8.2/PACKAGED_ENGINE_VERIFICATION.json`
contains real subject identifiers and must not be committed.
