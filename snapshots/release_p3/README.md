# Release P3 evidence — installer and installed application

Sanitized evidence for `RELEASE_P3_INSTALLER_ACCEPTANCE.md`.

| File | Contents |
|---|---|
| `installer-verification.json` | Installer and installed binary hashes, silent install/uninstall results, DEV data preservation and MAIN isolation counters |
| `installed-engine-summary.json` | Installed frozen engine run, coverage, provider accounting, assistant and both PDF report counts |
| `native-acceptance-summary.json` | CDP-driven installed-UI journeys, diagnostics counts and the one first-finding page-input timing note |
| `regression-summary.json` | Python, desktop, Rust and packaging regression outcomes, including the known pre-existing failures |

The installer artifact itself stays under `dist/qualification/releasep3/` and is
not committed. No production database, client drawing, review ledger or
installed MAIN profile is included.
