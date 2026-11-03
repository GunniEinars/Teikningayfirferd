# CORE-AI-6R — Contextual Results Chat: Browser/DevTools and Navigation Acceptance

Date: 2026-11-02
Scope: verification and two bounded CORE-AI-6 presentation-state corrections. No
model, provider, network, OCR/VLM, comparator, finding, evidence-store, SQLite
schema, bridge/transport, Results-viewer architecture, installer or release
change.

Record status: implemented in source, unreleased, not pushed, **not independently
reviewed**. Installed/frozen GUI is **NOT VERIFIED**.

---

## 1. Starting and ending Git state

Authoritative root: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`.

| | Start | End |
|---|---|---|
| HEAD | `6a6af04ba2c57e95b5e8406fbf81eb3c27acf472` | unchanged |
| Tree | `b8b0dd90e8b37ae667f472a9f799f1996a96db0a` | unchanged |
| Branch | `review/stage3-source-freeze-2026-10-23` | unchanged |

The pre-existing tracked modifications (CORE-AI-6) and untracked CORE-AI-1..6 /
CORE-Q8/Q9 evidence were preserved. No reset, clean, stash, checkout, commit,
amend, tag or push was performed. Production
`%LOCALAPPDATA%\Teikningayfirferd` was not used; its last write time remained
2026-10-29 01:14:39. See `snapshots/core_ai_6r/git-state.txt`.

This task changed only:

- `desktop/src/views/nidurstodur.ts` — two presentation-state corrections;
- `README.md`, `ARCHITECTURE.md`, `TESTING.md`, `AGENTS.md`, `CHANGELOG.md` and
  the CORE-AI-6 report (superseded-in-part note) for documentation accuracy;
- added `CORE_AI_6R_BROWSER_NAVIGATION_ACCEPTANCE.md` and
  `snapshots/core_ai_6r/`.

---

## 2. Reused UI/DevTools infrastructure

No new test framework was built.

| Capability | Existing asset reused |
|---|---|
| Rendered browser layout/interaction | `desktop/scripts/layout_browser_check.mjs` (`npm run test:layout:browser`), built `desktop/dist`, Chromium from the existing Playwright cache |
| Browser console/network inspection | Playwright Chromium `console`, `pageerror` and `requestfailed` events; local static server used only to load the built dist |
| Native application | existing `npm run tauri dev` workflow with the existing `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT`, `WEBVIEW2_USER_DATA_FOLDER`, `BIM_DEBUG_WS_PORT` and `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS` support |
| Native inspection | WebView2 DevTools protocol (`http://127.0.0.1:9334/json`) driven by a minimal Node WebSocket client (same approach as the preserved CORE 3A-R/WP6 CDP evidence) |
| Rust→Python bridge observation | `Get-CimInstance Win32_Process` sampling for `bim_bridge.py`, including parent PID/name, command and observed lifetime |
| Fixture | read-only copy of the preserved isolated 44-sheet run under `%TEMP%\kilo\coreai6r\gui`; synthetic `?longdemo=1` demo for the browser frontend |

Native launch (abridged; full commands in `snapshots/core_ai_6r/README.md`):

```powershell
$env:BIM_APP_ROOT = "$env:TEMP\kilo\coreai6r\gui\app"
$env:BIM_ENGINE_DATA_ROOT = "$env:TEMP\kilo\coreai6r\gui\engine"
$env:WEBVIEW2_USER_DATA_FOLDER = "$env:TEMP\kilo\coreai6r\gui\webview2"
$env:BIM_DEBUG_WS_PORT = "9334"
$env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = "--remote-debugging-port=9334 -force-renderer-accessibility"
$env:PATH = "C:\msys64\mingw64\bin;$env:PATH"
cd desktop; npm run tauri dev
```

The debug build was used (`bim-teikningar.exe`). No Defender-flagged binary was
executed and no endpoint control was bypassed.

---

## 3. The seven browser failures: exact evidence and disposition

`npm run test:layout:browser` was run on the current tree and on a safe HEAD
export produced with `git archive` (no worktree mutation). The same script and
demo fixture were used in both runs.

| # | Exact failing check | Before (current tree) | HEAD baseline | Final | Disposition |
|---|---|---|---|---|---|
| 1 | `1920x1080 navigation restore` | cycle 1 `2134→2089`, filter `1493→1448` | **PASS** `2134→2134`, filter `1493→1493` | **PASS** | **CORE-AI-6 regression** |
| 2 | `1600x900 navigation restore` | cycle 1 `2707→2662`, filter `1742→1697` | **PASS** | **PASS** | **CORE-AI-6 regression** |
| 3 | `1366x768 navigation restore` | cycle 1 `4820→4775`, filter `1999→1954` | **PASS** | **PASS** | **CORE-AI-6 regression** |
| 4 | `1180x720 navigation restore` | cycle 1 `5070→5025`, filter `2160→2116` | **PASS** | **PASS** | **CORE-AI-6 regression** |
| 5 | `1600x900 verkefni: 1 vertically-unreachable controls` | 1 unreachable control | **FAIL** identically | **FAIL** | **Pre-existing test-harness defect** |
| 6 | `1366x768 verkefni: 1 vertically-unreachable controls` | 1 unreachable control | **FAIL** identically | **FAIL** | **Pre-existing test-harness defect** |
| 7 | `1180x720 verkefni: 1 vertically-unreachable controls` | 1 unreachable control | **FAIL** identically | **FAIL** | **Pre-existing test-harness defect** |

Raw logs: `snapshots/core_ai_6r/browser-{baseline-head,working-tree-before-fix,after-first-fix,after-fixes}.log`.

### 3.1 The four navigation-restore failures (CORE-AI-6 regression)

DevTools measurement of the difference:

- Results scroll height fell `4902 → 4857` (**−45 px**) between the finding click
  and the return.
- The assistant card height fell `233 → 189` and its answer host went from a
  45 px capability callout to empty.
- The click changed the assistant context. CORE-AI-6's new `renderContext()` did
  `clear(answerHost)` unconditionally. In the demo/unavailable-capability state
  the answer host contained the pre-existing “engine does not support this”
  notice, so the notice was deleted.
- Chromium scroll anchoring adjusted `scrollTop` by −45 during the click
  (snapshot `2089`), and the existing restore mechanism faithfully reproduced
  `2089`. The check compares the pre-click offset (`2134`), so it failed. The
  same path produced the filter delta (`1493→1448`).

This is a genuine CORE-AI-6 state regression: the capability notice is not a
record-specific answer and must not disappear when the selected record changes.
It was not merely “a test being strict”: the operator lost the explanation while
the assistant remained unavailable and disabled.

### 3.2 The three `verkefni` failures (pre-existing, not application behavior)

The unreachable control is **“Heimila gervigreindargreiningu”**. It lives inside
a closed `<details class="ai-optional">`. Chromium does not render closed-details
content, but the element still has a layout box and a non-null `offsetParent`, so
the audit's visibility filter counts it as interactive. `scrollIntoView` scrolls
the summary, not the unrendered child; at 1600x900 the child's stale box was
`top 887 … bottom 922` in a 900 px window. At 1920x1080 the stale box happened to
fall inside the viewport, so the check passed.

This reproduces identically on the HEAD baseline and is a **pre-existing browser
test-harness visibility defect**, not an application defect and not caused by
CORE-AI-6. It was deliberately not modified in this slice.

### 3.3 Additional CORE-AI-6 defect found by real interaction

The native run showed a second state defect: after opening a comparison detail
and then selecting a finding, the old comparison row stayed highlighted while the
context chip named the finding. The answer was already cleared, but Results
implied two active records. This was corrected (below) and is not counted among
the seven.

---

## 4. Bounded corrections (only verified CORE-AI-6 regressions)

Both are in `desktop/src/views/nidurstodur.ts`. No contract, bridge, Rust,
schema, comparator, finding or evidence change; versions are unchanged.

1. **Preserve the capability notice on context change.** The answer host is
   cleared on a selection change only when the assistant capability is actually
   available:

   ```ts
   if (nextContextKey !== renderedContextKey) {
     renderedContextKey = nextContextKey;
     assistantMemory.delete(memoryKey);
     // The unavailable notice is a capability state, not a record-specific
     // answer ...
     if (!assistantInfoUnavailable) clear(answerHost);
   }
   ```

   A real answer is still removed, so a previous record's answer can never be
   reused.

2. **Clear the previous comparison-row highlight.** The selection handler now
   calls `syncComparisonSelection?.()` after `syncFindingSelection?.()`, so a
   finding context (or no selection) cannot leave a comparison row styled as
   selected.

Full before/after text: `snapshots/core_ai_6r/corrections.txt`.

### 4.1 Reused source functions (no new navigation mechanism)

| Layer | Functions/path reused |
|---|---|
| Engine | `bim_engine.review_assistant.interpret_question`, `retrieve_facts`, `answer_question`, `validate_context`; context contract 1.0.0; the 17 published intents unchanged |
| Rust transport | `ask_review` with the optional typed context (project/run refusal before spawn); existing capability probe |
| Bridge | `bim_bridge.py review-assistant --context-json` |
| Desktop context | `assistantContextKey`, `currentResultsContext`, `resolveFindingTarget`, `resolveComparisonTarget`, `assistantAnswerIsCurrent`, `findingContext`, `comparisonContext` |
| Navigation | the existing `openFindingInReview` (review workspace) and `openComparisonDetail` (two-pane evidence modal); `syncFindingSelection`, `syncComparisonSelection`, `syncAssistantContext`/`renderContext` |

Source inspection confirmed that the assistant link handlers call
`resolveFindingTarget`/`resolveComparisonTarget` and then the imported
`openFindingInReview`/`openComparisonDetail`. Runtime inspection confirmed the
landing pages: `.review-layout` for a finding and the existing
`.overlay .modal` for a comparison. No new navigation component, route or data
path was introduced.

---

## 5. Real interaction journeys

Environment: **actual Tauri/WebView2 source app** (debug `tauri dev`) on isolated
roots, driven through CDP; plus the **Chromium frontend** from the built dist.
The two are reported separately.

### 5.1 Native Tauri/WebView2 journeys (11 pass; 1 not applicable)

The DevTools driver recorded 12 passing journeys (initialization, selection,
answers, both navigation targets, record/context changes, clear and project
navigation). The separate marked-evidence item below is not applicable to this
fixture.

Fixture: isolated copy of the preserved run — 44 pages, 1 current finding, 13
current equal comparisons, source freshness current.

| Journey | Observed | Pass |
|---|---|---|
| Results initialization | Niðurstöður; 1 finding row; 13 comparison rows | ✅ |
| Finding selection and detail | `Teikningayfirferð`; review layout; 2 PDF canvases; back control | ✅ |
| Marked source evidence for that finding | **Not applicable**: the canonical finding records no source drawing/page uid/rectangle; the pane correctly says the drawing is not available (0 evidence rectangles) | ➖ |
| Finding context + answer | chip `Samhengi: athugasemd #1`; `status=answered`, `intent=context.record`, context `resolved`; 298-char grounded answer; `Opna athugasemd` link present | ✅ |
| `openFindingInReview` | switched to `Teikningayfirferð`; review layout and finding detail shown; existing component reused | ✅ |
| Comparison selection + detail | modal `Samanburður #1`; both `Upprunateikning`/`Markteikning` sides; recorded values and PDF coordinates; both PDFs rendered side by side (309×218 canvases, 22 714 / 22 006 dark pixels, one evidence marker per pane, loader hidden); the screenshot is not stored because it contains client drawing content | ✅ |
| Comparison context + answer | chip `Samhengi: samanburður #1`; `answered`; 523-char grounded answer; `Opna samanburð` link present | ✅ |
| `openComparisonDetail` | modal `Samanburður #1`; both recorded sides displayed; existing two-pane modal reused | ✅ |
| Change selected record | chip `…samanburður #2`; previous 523-char answer removed (`0` chars); not reused | ✅ |
| Switch back to finding | chip `…athugasemd #1`; answer `0`; comparison-row highlight list empty | ✅ |
| Clear context | chip `null`; answer `0`; contextless question then returned `clarification_required` | ✅ |
| Project navigation/state | Verkefni → Niðurstöður returns to Results; no context resurrected | ✅ |

The comparison modal loaded both sides through the existing `resolve-file`
command (observed in the bridge timeline). Both PDF canvases then actually
painted the recorded drawings side by side (309×218 canvases; 22 714 / 22 006
dark pixels; one evidence-overlay marker per pane; loader hidden). Rendering
completed about 8 s after the modal opened in this environment; the spinner was
visible before that. The screenshot is deliberately not stored because it shows
client drawing content. The finding navigation used the existing review
workspace; no new navigation mechanism was added.

**Finding-level marked evidence could not be demonstrated** because the only
current finding in the preserved run is a drawing-set identity inquiry with no
linked drawing or evidence rectangle. This is a fixture limitation, not a pass
and not a failure of the navigation path. Comparison detail did display the two
recorded evidence sides and coordinates.

### 5.2 Browser frontend (Chromium, built dist, synthetic demo)

| Journey | Observed | Pass |
|---|---|---|
| Results initialization | 32 findings (synthetic long-demo), 0 comparisons (demo fixture has none), assistant card present, capability unavailable, input disabled, context chip `#1` | ✅ |
| Finding → review → back | review layout opened; back returned to Results; capability notice **survived**; context chip `athugasemd #1` | ✅ |
| Repeat context change | capability notice survived; no selected comparison rows | ✅ |
| Comparison navigation | **Not applicable** — the demo contract has no comparisons; comparison navigation is covered by the native run | ➖ |
| Console/page/resource health | console warnings/errors `[]`; page errors `[]`; failed requests `[]` | ✅ |

The browser frontend cannot exercise the assistant transport because it has no
Tauri bridge; it exercises presentation and the two corrected states.

### 5.3 Console, network and rendering errors (native)

Captured through WebView2 DevTools during a complete 12-journey run:

- `Runtime.exceptionThrown`: **none**.
- Page/rendering errors: **none**.
- Console: two Vite development messages (`[vite] connecting...`, `[vite]
  connected.`).
- One log entry: `GET http://127.0.0.1:1420/favicon.ico` → **404**. This is a
  pre-existing development-server asset gap; no UI or functional consequence was
  observed, and it is not part of the packaged application.
- Network: 22 observed requests; failed requests **0**; non-2xx/4xx/5xx
  responses **0** (the favicon 404 was reported through the browser log).
- Tauri IPC is not HTTP; assistant and file operations were observed through the
  process/bridge timeline, not the network panel.

### 5.4 Rust→Python bridge verification

A process sampler recorded every `bim_bridge.py` child during the native run.
Every assistant request had parent `bim-teikningar.exe` and the correct command:

```
bim_bridge.py review-assistant ... --question "Útskýrðu þessa athugasemd"
  --context-json {"finding_id":1,"finding_kind":"phase3_finding","kind":"finding",...}
bim_bridge.py review-assistant ... --question "Hvað var borið saman hér?"
  --context-json {"comparison_id":1,"kind":"comparison",...}
```

Observed assistant child lifetimes: **0.44 s** (finding) and **0.83 s**
(comparison). Sanitized timeline: `snapshots/core_ai_6r/bridge-timeline.txt`.

### 5.5 Latency

| Measurement | Value |
|---|---|
| Native assistant bridge call, finding context | 0.44 s |
| Native assistant bridge call, comparison context | 0.83 s |
| Native UI ask→answer, comparison (after the page settled) | 1.66 s |
| Native UI ask→answer, first finding ask after a fresh Results render | **37.9 s** |
| Warm CLI median, finding | 1.08 s |
| Warm CLI median, comparison | 0.77 s |

The 37.9 s is **not** the assistant. The page's pre-existing background bridge
calls were executing serially ahead of it: `review-contract`, 8×
`dimension-annotations` (~0.4 s each) and 7× `view-references` (~0.8–1.8 s
each), then the assistant request (0.44 s). This background data-loading
serialization is pre-existing and outside CORE-AI-6R. It is recorded as a
performance limitation, not claimed as fixed. Separately, the comparison PDF
panes took about 8 s to paint in this development environment; that is the
existing `PdfPane` load/render path and is not changed by CORE-AI-6R.

**Superseded in part by CORE-AI-7 (2026-11-02).** The 37.9 s observation above is
preserved as the “before” evidence. CORE-AI-7 reuses the two read-only evidence
projections per materialized contract and makes the DEV dimension inspector
explicit-load; the deterministic bridge-queue wait fell 8.116 s → 1.034 s and the
native cold ask 37.9 s → ~3.08 s median. The comparison-PDF paint time was not
changed. See `CORE_AI_7_RESULTS_BRIDGE_RESPONSIVENESS_RESULT.md`.

---

## 6. Regression results

### 6.1 Seven previously failing cases (individual)

| Case | Final result |
|---|---|
| 1920x1080 navigation restore | **PASS** (cycles `2134→2134, 2716→2716, 3182→3182`; filter exact) |
| 1600x900 navigation restore | **PASS** (`2707→2707, 3445→3445, 4035→4035`) |
| 1366x768 navigation restore | **PASS** (`4820→4820, 6135→6135, 7186→7186`) |
| 1180x720 navigation restore | **PASS** (`5070→5070, 6453→6453, 7559→7559`) |
| 1600x900 verkefni | **FAIL** — pre-existing closed-`<details>` audit defect; unchanged |
| 1366x768 verkefni | **FAIL** — same pre-existing defect |
| 1180x720 verkefni | **FAIL** — same pre-existing defect |

All other rendered checks passed: Results interaction, project interaction,
review interaction, Results page, project page and review page at every viewport.

### 6.2 Other suites

- Python: 71 assistant tests (50 WP6 + 21 CORE-AI-6) and 109 focused/neighboring
  review/evidence tests — **passed**.
- Desktop: `typecheck`; `test:layout` **128/128**; `test:localization`,
  `test:analysis`, `test:review-status` (13 scenarios), `test:review-list`,
  `test:wizard`, `test:analysis-copy`, `test:assistant` (17 intents),
  `test:assistant-context`, `test:assistant-state`, `test:state` — **passed**.
- Rust: **170 unit + 3 integration passed; 1 ignored**.
- Browser: four navigation-restore cases and Results/project/review interaction
  **passed**; the three baseline `verkefni` cases remain as above.
- The full single-process Python suite was **not rerun** in this slice. The known
  `run_liveness.py: socket` import check is a pre-existing offline-security
  audit issue recorded by earlier work (AI-6: 2799 passed, 20 skipped, 1 failed).
  It is not treated as a CORE-AI-6R regression and the offline-security policy was
  not altered.

---

## 7. Documentation maintenance

**Inspected:** `README.md`, `ARCHITECTURE.md` §12.2, `TESTING.md` (command table
and §1.0q), `AGENTS.md` current-state notes, `CHANGELOG.md`, `BUILD.md`,
`CORE_AI_4_RESULTS_CHAT_INTEGRATION_BASELINE.md`,
`CORE_AI_5_TOOL_AUGMENTED_RESULTS_QA_QUALIFICATION.md`,
`CORE_AI_6_CONTEXT_AWARE_RESULTS_ASSISTANT_RESULT.md`.

**Updated:** `README.md` (assistant status row, documentation map),
`ARCHITECTURE.md` (CORE-AI-6R UI-state corrections, no transport change),
`TESTING.md` (CORE-AI-6R command row and evidence, including DevTools and the
three pre-existing failures), `AGENTS.md` (current-state note),
`CHANGELOG.md` (CORE-AI-6R entry), and the CORE-AI-6 report (superseded-in-part
pointer to this record). Added this report and `snapshots/core_ai_6r/`.

**Unchanged (correctly):** `BUILD.md` (no packaging/version change),
`RELEASING.md`, `OPERATIONS.md`, `SECURITY.md`, `GIT_WORKFLOW.md` (no release,
security, operations or source-control change).

**Still limited:** installed/frozen GUI interaction and native Save As are not
verified; documentation says so explicitly.

---

## 8. NOT VERIFIED / remaining limitations

- **Installed/frozen GUI**: not launched. This environment has no disposable
  Windows VM/profile for the installer, and the previously released frozen engine
  must not be executed after the Defender classification. The native proof is the
  **source development application**, not the installed product.
- **Native Save As**: not exercised.
- **Finding-level marked drawing evidence**: the preserved run's only finding has
  no source drawing/rectangle, so this specific step is not applicable to the
  available fixture. Comparison evidence was displayed.
- **Provider/OCR/VLM/network paths**: not used (0 provider requests).
- **Background-load serialization**: the first contextual ask can wait behind the
  page's pre-existing contract/annotation/reference calls (37.9 s observed). Not
  changed in this slice. CORE-AI-7 subsequently removed the duplicate projection
  calls and reduced the native cold ask to ~3.08 s median; see
  `CORE_AI_7_RESULTS_BRIDGE_RESPONSIVENESS_RESULT.md`.
- **PDF pane paint time**: the comparison panes painted after about 8 s in this
  development environment. The existing `PdfPane` path was not modified.
- **Shutdown job-object warning**: the development app logged
  `[bim] could not assign bridge child … to the crash-cleanup job object: Access is
  denied (os error 5)` on this host. Assistant calls had completed normally; this
  is an environment restriction, not a CORE-AI-6R change.
- **Full single-process Python suite**: not rerun (known socket-import check);
  partitioned/focused coverage is not reported as a full-suite pass.
- **Browser demo comparisons**: the synthetic demo has no comparisons; comparison
  interaction is verified only in the native run.

---

## 9. Next bounded recommendation

Fix the shared rendered-audit visibility predicate (`layout_browser_check.mjs`)
to exclude controls that are not rendered because of a closed `<details>`
ancestor (for example `Element.checkVisibility()` plus an explicit
closed-details ancestor check), then re-run the three `verkefni` cases and the
four navigation-restore cases. This is a **test-harness** correction only; it
does not change product behavior, engineering logic or the Results design, and it
would make the remaining three failures meaningful rather than noisy.

---

## Verdict

IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW

with the explicit boundaries above: installed/frozen GUI and native Save As are
NOT VERIFIED, and the three pre-existing `verkefni` audit failures remain outside
this slice.
