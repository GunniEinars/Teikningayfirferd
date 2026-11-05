# REPORT-PERF-1 / 0.9.4 release acceptance evidence

Sanitized evidence for `REPORT_PERF_RELEASE_ACCEPTANCE.md` (2026-11-05). The
fixtures are synthetic; no client drawing content, project metadata or
production database is stored here.

| File | Meaning |
|---|---|
| `pre-upgrade.json` | Read-only scan of MAIN 0.9.3 data before upgrade. |
| `backup-scan.json` | Scan of the verified 0.9.3 data backup. |
| `backup-verification.json` | Backup counts/bytes/composite plus 0.9.3 app and engine hashes. |
| `post-upgrade.json` | Read-only scan after 0.9.4; composite identical to `pre-upgrade.json`. |
| `installed-report-performance.json` | Installed 0.9.3 vs 0.9.4 detailed-report timings on the same 82-page fixture. |
| `installed-pdf-equivalence-0.9.3-vs-0.9.4.json` | Generated PDFs: bytes identical except random `/ID`; text layout, images, drawings and rendered pixels identical. |
| `installed-release-verification.json` | Version/hashes, data preservation, OCR, contract, assistant, UI and Defender summary. |
| `installed-ui-readonly.json` | Installed UI observation on the isolated fixture. |
| `native-detailed-0.9.4.json` | Honest record of the failed native Save As automation (no success claim). |
| `main-contract-summary.json` | Read-only contract/assistant summary for an existing synthetic MAIN project. |
| `usb-verification.json` | USB device identity, copied files, hash read from USB, 0.9.3 archive/removal and eject status. |
| `isolated-suite.json` | Fresh-process per-file Python suite result (not a single-process full-suite pass). |
| `usb/` | Exact Icelandic instructions, limitations, build info and checksum copied to the USB. |

The production repository and `%LOCALAPPDATA%\Teikningayfirferd` were not
modified by these evidence tools. Report generation on the fixture opened the
database read-only; the installed UI used an isolated app/data root.
