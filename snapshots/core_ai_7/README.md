# CORE-AI-7 evidence snapshots

This directory contains sanitized verification evidence for
`CORE_AI_7_RESULTS_BRIDGE_RESPONSIVENESS_RESULT.md` (2026-11-02).

## Isolation and redaction

- The native/debug runs used the preserved isolated fixture
  `%TEMP%\kilo\coreai6r\gui` with `BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` /
  `WEBVIEW2_USER_DATA_FOLDER`. The production
  `%LOCALAPPDATA%\Teikningayfirferd` tree was not used.
- No project id, drawing identifier, measured value, answer text, database,
  contract JSON, PDF or OCR payload is stored here.
- Process timelines retain only the bridge command name, timestamps and
  sanitized arguments. Drawing filenames, run ids, project ids and context JSON
  are redacted.
- The native runs made no provider, model, network or OCR/VLM request.

## Files

| File | Meaning |
|---|---|
| `responsiveness_probe.mjs` | Deterministic Chromium probe of the real built frontend with a fake Tauri IPC that models main-thread blocking commands. Records command counts, queue/processing split and verdict. |
| `probe-baseline.json` | Unmodified source. 7 `dimension-annotations` + 7 `view-references` on bootstrap, 5 + 5 on a project switch; ask queue wait 8.116 s, total 8.567 s. |
| `probe-after.json` | After contract-scoped section reuse only: 1 + 1 per open; ask queue wait 1.505 s, total 1.957 s. |
| `probe-after-lazy.json` | Final: DEV dimension inspector explicit-load; 0 `dimension-annotations` + 1 `view-references`; ask queue wait 1.034 s, total 1.489 s. |
| `native_probe.mjs` | Actual Tauri/WebView2 dev-app driver over the WebView2 CDP endpoint. Runs Results, fresh project open, finding detail, a fresh contextual ask, assistant finding navigation and the two-pane comparison modal; records wall-clock timings and diagnostics. |
| `native-overview.json` | Native run after section reuse only (before the DEV inspector change): fresh ask 5.940 s. |
| `native-after-lazy-overview.json` | Native after both corrections, overview question: 3.182 s. |
| `native-after-lazy-sampled.json` | Native after both corrections, status question, with the Win32 process sampler active: 2.982 s. |
| `native-after-lazy-evidence.json` | Native after both corrections, evidence question, no sampler: 3.081 s. |
| `bridge-native-lazy.txt` | Sanitized Win32 process timeline for the final sampled run. It contains **no `dimension-annotations` call** (the DEV inspector is explicit-load) and one `view-references`, one contract/status batch and the assistant call. |
| `browser-after.log` | `npm run test:layout:browser` after the first correction. Same 3 pre-existing `verkefni` failures as the CORE-AI-6R baseline; all other checks pass. |
| `browser-after-lazy.log` | Same browser check after the final correction. Identical result. |

## Measured summary

| Metric | Before | Final |
|---|---:|---:|
| Projection calls per cold Results open (probe) | 7 + 7 | 0 + 1 |
| Ask queue wait (probe) | 8.116 s | 1.034 s |
| First response (probe) | 8.567 s | 1.489 s |
| Native first contextual ask | 37.9 s (CORE-AI-6R) | ~3.08 s median |
| Assistant bridge child | 0.44–0.83 s (6R) | 0.75–1.10 s |
| Console/page/request errors | — | 0 / 0 / 0 |

The probe models bridge queueing only; it intentionally excludes V8 paint. The
native numbers are the source dev app, not an installed/frozen build.

## Reproduce

```powershell
cd desktop; npm run build
cd ..
node snapshots/core_ai_7/responsiveness_probe.mjs --out snapshots/core_ai_7/probe.json
```

Native (isolated fixture required; see the report §8):

```powershell
# start the debug app with BIM_APP_ROOT/BIM_ENGINE_DATA_ROOT/WEBVIEW2_* pointing
# at the preserved fixture and WebView2 started with --remote-debugging-port=9334
node snapshots/core_ai_7/native_probe.mjs --intent overview --out snapshots/core_ai_7/native.json
```

The native driver only attaches to an already-running app; it does not launch or
modify the app or any data.
