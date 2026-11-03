# CORE-AI-8 evidence snapshots

This directory contains sanitized verification evidence for
`CORE_AI_8_RESULTS_BRIDGE_CONCURRENCY_QUALIFICATION.md` (2026-11-02).

## Isolation and redaction

- The frontend probes use the repository demo contract with synthetic project
  markers (`proj-A`, `proj-B`, `REF-A-*`, `REF-B-*`, `run-A*`, `run-B*`). No real
  project id, drawing identifier, measured value, answer text, database, contract
  JSON, PDF or OCR payload is stored here.
- The bridge concurrency probe opens the preserved isolated fixture
  `%TEMP%\kilo\coreai6r\gui` read-only and copies it with SQLite's backup API into
  `%TEMP%\kilo\coreai_8\work-<pid>`. All writes (synthetic reviewer commits,
  lock tests) happen only in that disposable copy, which is removed unless
  `--keep` is passed.
- The native/debug runs used the same isolated fixture with `BIM_APP_ROOT` /
  `BIM_ENGINE_DATA_ROOT` / `WEBVIEW2_USER_DATA_FOLDER`. The production
  `%LOCALAPPDATA%\Teikningayfirferd` tree was not read or written.
- No provider, model, network, OCR or VLM request was made. The native debug app
  used the source bridge; no Defender-flagged binary was executed.
- The native JSON files retain only booleans, counts, timings and short status
  labels. They contain no drawing/project payload.

## Files

| File | Meaning |
|---|---|
| `cache_safety_probe.mjs` | Real built-frontend (headless Chromium) probe with a blocking fake Tauri IPC. Exercises project open/switch, new contract, completion, reviewer decision, manual refresh, late response, navigation, and the analysis-run identity window. |
| `cache-safety.json` | Final probe output (after correction): 9/9 cases, `mixedRunDisplayed=false`, `runChangedNotice=true`, 0 console/page/request errors. |
| `bridge_concurrency_probe.py` | Read-only qualification harness: copies the fixture DB, runs the real six bridge commands sequentially and simultaneously, interleaves a synthetic reviewer writer, and tests locked/corrupt/missing/killed-child paths. |
| `perf-concurrency.json` | Full bridge probe output: 5 rounds, sequential and concurrent timings, writer commits/errors, lock/corruption/missing/killed results. |
| `engine_time_probe.py` | Separates in-process engine/SQLite time from full bridge process time. |
| `engine-time.json` | Engine-versus-process timing output (contract, run status, view references, OCR status, Python startup, no-DB bridge). |
| `probe-ai7-baseline.json` | CORE-AI-7 deterministic responsiveness probe on the current tree before this slice (0 dimension + 1 view-reference; queue wait 1.018 s; total 1.470 s). |
| `probe-ai7-after-fix.json` | Same probe after the run-identity correction (0 + 1; queue wait 1.042 s; total 1.494 s). |
| `native-overview.json` | Native isolated Tauri/WebView2 run before correction, overview question (fresh open 6.042 s; ask 3.105 s). |
| `native-status.json` | Native run before correction, status question (fresh open 3.939 s; ask 3.331 s). |
| `native-drawings.json` | Native run before correction, drawings question (fresh open 5.094 s; ask 3.080 s). |
| `native-after-fix-overview.json` | Native run after correction, overview question (fresh open 3.509 s; ask 3.078 s). |
| `native-after-fix-status.json` | Native run after correction, status question (fresh open 3.938 s; ask 2.978 s). |
| `native-after-fix-drawings.json` | Native run after correction, drawings question (fresh open 3.987 s; ask 2.539 s). |

## Before/after defect observation

The pre-correction run of `cache_safety_probe.mjs` (same script, before the
`projectionRunIsCurrent` guard was added) recorded the analysis-run identity case
as:

```json
{
  "oldRunStillShown": true,
  "oldMarkerBeforeReload": true,
  "newRunMarkerAfterReload": true,
  "newRunIdShown": false,
  "mixedRunDisplayed": true
}
```

The current `cache-safety.json` records the corrected result:

```json
{
  "oldRunStillShown": true,
  "oldMarkerBeforeReload": true,
  "newRunMarkerAfterReload": false,
  "newRunIdShown": false,
  "runChangedNotice": true,
  "mixedRunDisplayed": false
}
```

The pre-correction output file was overwritten during the correction; the values
above are transcribed from that run and are also stated in the report.

## Measured summary

| Metric | Value |
|---|---:|
| Six commands sequential p50 total | 4 845.2 ms |
| Six commands simultaneous wall p50 | 1 933.6 ms |
| Concurrent wall speed-up | 2.51× |
| Failed concurrent batches | 0 |
| Synthetic reviewer commits during reads | 417 |
| Read/writer errors during interleaving | 0 |
| `review-contract` engine p50 / full p50 | 170.9 / 1 131.1 ms |
| `view-references` engine p50 / full p50 | 614.2 / 1 432.2 ms |
| `run-status` engine p50 / full p50 | 1.3 / 424.7 ms |
| `ocr-status` engine p50 / full p50 | 34.8 / 344.7 ms |
| Frontend ask queue wait (deterministic) | 1.042 s |
| Frontend total first response (deterministic) | 1.494 s |
| Native fresh open after fix | 3.509–3.987 s |
| Native first ask after fix | median 2.978 s |
| Native console/page/request errors | 0 / 0 / 0 |

## Reproduce

```powershell
cd desktop; npm run build; cd ..

node snapshots\core_ai_8\cache_safety_probe.mjs `
  --out snapshots\core_ai_8\cache-safety.json

python snapshots\core_ai_8\bridge_concurrency_probe.py --rounds 5 `
  --out snapshots\core_ai_8\perf-concurrency.json

python snapshots\core_ai_8\engine_time_probe.py

node snapshots\core_ai_7\responsiveness_probe.mjs `
  --out snapshots\core_ai_8\probe-ai7-after-fix.json
```

Native (isolated fixture required; see the report §9):

```powershell
# start the debug app with BIM_APP_ROOT/BIM_ENGINE_DATA_ROOT/WEBVIEW2_* pointing
# at the preserved fixture and WebView2 started with --remote-debugging-port=9334
node snapshots\core_ai_7\native_probe.mjs --intent overview `
  --out snapshots\core_ai_8\native-after-fix-overview.json
```

The native driver only attaches to an already-running app; it does not launch or
modify the app or any data.
