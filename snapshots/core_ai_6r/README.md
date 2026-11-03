# CORE-AI-6R evidence snapshots

This directory contains verification evidence for
`CORE_AI_6R_BROWSER_NAVIGATION_ACCEPTANCE.md` (2026-11-02).

## Isolation and redaction

The GUI acceptance used the actual Tauri/WebView2 source app (debug `tauri dev`)
with `BIM_APP_ROOT` and `BIM_ENGINE_DATA_ROOT` pointed at
`%TEMP%\kilo\coreai6r\gui`, on a read-only copy of the preserved isolated
44-sheet run. The production `%LOCALAPPDATA%\Teikningayfirferd` tree was not
used (last write time unchanged).

This repository must not carry client drawing content, project metadata or
review ledgers. Therefore:

- The browser logs are from the synthetic long-demo fixture only.
- The GUI summary records counts, states, booleans and answer lengths; it omits
  drawing identifiers, project identifiers, measured values and answer text.
- Only two screenshots are stored. They show the Results summary and assistant
  context chips without drawing content or drawing identifiers.
- No database, contract JSON, PDF or OCR/text payload is included.

## DevTools / UI acceptance commands

Native (actual Tauri/WebView2 source app, debug build):

```powershell
$env:BIM_APP_ROOT = "$env:TEMP\kilo\coreai6r\gui\app"
$env:BIM_ENGINE_DATA_ROOT = "$env:TEMP\kilo\coreai6r\gui\engine"
$env:WEBVIEW2_USER_DATA_FOLDER = "$env:TEMP\kilo\coreai6r\gui\webview2"
$env:BIM_DEBUG_WS_PORT = "9334"
$env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = "--remote-debugging-port=9334 -force-renderer-accessibility"
$env:PATH = "C:\msys64\mingw64\bin;$env:PATH"
cd desktop; npm run tauri dev
# then drive http://127.0.0.1:9334 over CDP while sampling Win32_Process for
# bim_bridge.py command lines
```

Browser frontend (built dist, Chromium):

```powershell
cd desktop; npm run build
node <isolated-checkout>\scripts\layout_browser_check.mjs
```

The browser demo contract has no comparisons, so comparison navigation and the
bridge transport are exercised only in the native run.

## Files

| File | Meaning |
|---|---|
| `browser-baseline-head.log` | Unmodified HEAD export (`git archive` of `desktop/`) built and run at 1920x1080, 1600x900, 1366x768 and 1180x720. Shows the three pre-existing `verkefni` failures and passing navigation restore. |
| `browser-working-tree-before-fix.log` | Current uncommitted tree before correction. Shows all seven failures. |
| `browser-after-first-fix.log` | After the capability-notice correction. Navigation restore passes; three baseline `verkefni` failures remain. |
| `browser-after-fixes.log` | Final state after both corrections. Four navigation-restore cases and all Results/project/review interaction checks pass; the same three baseline `verkefni` failures remain. |
| `browser-frontend.json` | Chromium run of the rendered dist: Results initialization, finding/review/back, assistant capability notice across context changes, console/page errors and failed requests. |
| `screenshots/browser-results.png` | Chromium Results page from the synthetic long-demo fixture. |
| `devtools-acceptance.json` | Native DevTools/WebView2 journey results, console/network capture and latency, sanitized. |
| `bridge-timeline.txt` | Sanitized Win32 process timeline of every `bim_bridge.py` call during the native run, showing the Rust parent and the assistant `--context-json` requests. |
| `gui-acceptance.json` | Redacted native contextual finding/comparison navigation results, console/network summary and latency. |
| `comparison-pdf-render.json` | Both comparison PDF panes painted from the recorded sources (canvas sizes, dark-pixel counts and one evidence-overlay marker per pane). The screenshot is not stored because it contains client drawing content. |
| `corrections.txt` | The two bounded `nidurstodur.ts` presentation-state corrections. |
| `git-state.txt` | Starting and ending commit/tree/branch and the file scope of this task. |
| `screenshots/10-context-switched.png` | Native Results after switching from comparison #1 to comparison #2: chip updated, previous answer cleared. |
| `screenshots/11-switch-back.png` | Native Results after switching back to finding #1: chip updated, previous answer cleared, no stale comparison-row highlight. |

No installed/frozen GUI, native Save As, provider, OCR, VLM, packaging or release
path was exercised.
