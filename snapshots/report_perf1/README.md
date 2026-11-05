# REPORT-PERF-1 evidence snapshots

Sanitized evidence for `REPORT_PERFORMANCE_INVESTIGATION.md` (2026-11-05).
Synthetic fixture only; no client drawing, project identifier, run identifier or
production database is stored here.

## Isolation

- The benchmark fixture is a disposable copy of the preserved 38-finding
  synthetic production-pipeline fixture under
  `%TEMP%\kilo\report_perf1\gui`, with `BIM_APP_ROOT`,
  `BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER` pointing at that copy.
- The native source app attached only to the explicitly identified
  `http://tauri.localhost/` WebView2 target on `127.0.0.1:9334`.
- The production `%LOCALAPPDATA%\Teikningayfirferd` data root, installed 0.9.3
  application and USB were not used or modified.
- Benchmarks open the SQLite database read-only.

## Files

| File | Meaning |
|---|---|
| `baseline-legacy.json` | 2 clean-host repeats with the pre-optimization `Font.text_length` measurement. Mean 18.97 s; `Fonts.width` 14.2–14.4 s. |
| `optimized.json` | 3 clean-host repeats with cached glyph advances. Mean 4.39 s; `Fonts.width` 0.31–0.34 s. |
| `memory.json` | Peak working set 102.6 MB → 103.3 MB (+0.7 MB) for the 82-page case. |
| `ab-equivalence.json` | Deterministic A/B for management/detailed × default/Verkís: page count, page text, decoded image pixels/rects, drawing/marker primitives, evidence counts and buckets. |
| `native-detailed.json` | Native UI detailed report: 82 pages, 76 images, truthful busy state, 63.8 ms max event-loop gap, 4.67 s file-write window, native Save As. |
| `native-management.json` | Native UI management report: 6 pages, 4 images, 1.59 s file-write window. |
| `native-cancel.json` | Native Save As cancel: explicit cancel toast, no success toast, no new PDF. |
| `native-verification.json` | Native PDF structure and authoritative review-state identity (38 findings, 2 audit events). |
| `pages/detailed/page-01.png`, `page-07.png`, `page-09.png` | Representative detailed pages (cover, evidence/markers, history). |
| `pages/management/page-01.png`, `page-04.png`, `page-05.png` | Representative management pages. |
| `tools/stage_profile.py` | Low-overhead stage profiler with `--legacy-width`. |
| `tools/ab_compare.py` | Deterministic text/pixel/marker A/B equivalence proof. |
| `tools/native_report_probe.mjs` | WebView2 report journey driver (save/cancel, timing, responsiveness). |
| `tools/verify_native.py` | Read-only review-state and PDF verification. |
| `tools/sample_process.ps1` | Peak working-set sampler for one child process. |

## Reproduce

See `REPORT_PERFORMANCE_INVESTIGATION.md` §12. Native Save As is driven by the
existing `snapshots/bulk_review/tools/installed_save_as.ps1` against the app's
own process id and a disposable guard directory.
