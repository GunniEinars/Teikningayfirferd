# Release 0.9.0 final gate evidence

Sanitized evidence for `TEIKNINGAYFIRFERD_090_FINAL_RELEASE_GATE.md`
(2026-11-03). Every file contains counts, states, hashes and environment facts
only. No drawing text, filename, coordinate, measurement value, credential,
review ledger, client folder path or production database is included.

| File | Purpose |
|---|---|
| `environment-isolation-assessment.json` | Which isolation methods exist on this host and why none is a safe substitute for MAIN |
| `artifact-verification.json` | Recomputed installer hash, manifest match, version resource, signature state and build-commit traceability |
| `focused-regression.json` | Release-path packaging and frozen-artifact test results, including known pre-existing failures |
| `defender-rescan.json` | 2026-11-03 Defender scan of the release installer |

The source and installer artifacts are not duplicated here. The installer remains
at `dist/phase6c/release/Teikningayfirferd-Setup-0.9.0-x64.exe` and the build
record at `dist/phase6c/release/build-manifest-0.9.0.json`.
