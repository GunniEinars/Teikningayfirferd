# PHASE 1S — AI-key removal must ask before deleting

**Date:** 2026-11-12
**Status:** implemented in source, uncommitted, unreleased
**Scope:** one behaviour — the settings AI-key Remove action — in the source
Tauri/WebView2 desktop app. No engine, Rust, schema, contract, provider, OCR/VLM,
scheduler or installed-data change.

## 1. PROVEN

- Phase 1V proved natively that the previous `settings.ts` removal did
  `if (!window.confirm(...)) return;` and that in this Tauri build
  `window.confirm` is an async plugin-dialog function returning a truthy
  Promise, whose `plugin:dialog|confirm` command is not permitted. No dialog was
  shown, the rejection was unawaited and the key was deleted immediately.
- Re-reading the production source confirmed the same path: the Remove button
  had the only `window.confirm` call in `settings.ts`; there was no `window.alert`
  and no other confirmation gate.
- The Settings drawer overlay closes on a bubbled click from inside the drawer.
  Phase 1V recorded that saving a key closes the drawer. This means the arm and
  cancel clicks must keep the drawer open explicitly; the confirm click retains
  the pre-existing bubbled-close behaviour.
- The AI section is rebuilt by `render(drawer)`, so a module-level armed flag can
  be disarmed centrally at the start of every render and on close.
- `ai.has_stored_key` is the existing authority for whether Remove is enabled.

## 2. IMPLEMENTED

- **New pure helper** `desktop/src/settings_remove.ts`:
  `nextRemoveState(state, event)` with events `click-remove`, `click-confirm`,
  `cancel`, `timeout`, `rerender`, returning `{ armed, shouldDelete }`.
  `click-remove` only arms; `click-confirm` deletes only when previously armed
  and always disarms; cancel/timeout/re-render disarm. A second confirm cannot
  delete again.
- **`desktop/src/components/settings.ts`**:
  - the first click on **Fjarlægja lykil** arms in place; the button becomes a
    danger **Staðfesta fjarlægingu** button and a ghost **Hætta við** button plus
    the existing `settings.ai.removeConfirm` hint appear next to it;
  - confirm still calls `api.deleteAiKey()` and keeps the same success toast,
    error toast, `emit("ai")` and drawer re-render;
  - cancel, Escape inside the AI section, any drawer re-render (including
    closing/reopening) and an 8-second `setTimeout` disarm with no deletion; the
    timer is cleared on disarm and render;
  - `!ai.has_stored_key` leaves Remove disabled;
  - no `window.confirm` and no `window.alert` remain.
  - The arm and cancel handlers call `stopPropagation()` so the required armed
    buttons are visible in the drawer; the confirm handler does not, preserving
    today's bubbled drawer close.
- **`desktop/src/i18n.ts`**: added `settings.ai.removeConfirmButton`
  (“Staðfesta fjarlægingu”) and `settings.ai.removeCancel` (“Hætta við”);
  `settings.ai.removeConfirm` is reused as the visible hint.
- **New test** `desktop/scripts/settings_remove_confirm_test.mjs`, wired as
  `npm run test:settings-remove`. It imports the production helper, not a copy.
- No Tauri dialog capability was added, no modal was added and no other flow was
  changed.

## 3. VERIFIED

**Static/unit gates (all pass):**

| Command | Result |
|---|---|
| `npm run test:settings-remove` | PASS — 8 numbered checks: initial, first-click, armed-repeat, confirm-after-arm, double-confirm, unarmed-confirm, cancel/timeout/re-render, and the no-`window.confirm`/`window.alert` source assertion |
| `npm run typecheck` | PASS |
| `npm run test:layout` | PASS — 147/147 checks |
| `npm run test:localization` | PASS |
| `npm run test:review-list` | PASS |
| `npm run test:analysis` | PASS |
| `npm run test:assistant-context` | PASS |

The test was observed red before implementation (missing
`settings_remove.ts`, and later the real `window.confirm` source assertion), then
green after the helper and component change.

**Native Tauri/WebView2 source-app journeys** (isolated roots under
`%TEMP%\kilo\phase1s\`, own app debug opt-in `BIM_DEBUG_WS_PORT=9345`, dedicated
WebView2 profile, verified single application target
`http://127.0.0.1:1420/` titled `Teikningayfirferð`, throwaway fake key only):

| # | Journey | Result |
|---|---|---|
| 1 | Fresh isolated app | PASS — no stored key, Remove disabled |
| 2 | Save fake key | PASS — credential file created, success toast, drawer closed by the pre-existing overlay click |
| 3 | Remove (first click) | PASS — credential file still present; button is **Staðfesta fjarlægingu**; **Hætta við** and the confirmation hint visible; drawer open; nothing deleted |
| 4 | Cancel | PASS — key still present; normal **Fjarlægja lykil** restored; cancel/hint hidden |
| 5 | Escape inside the AI section | PASS — key still present; disarmed; drawer stays open |
| 6 | 8-second auto-disarm | PASS — after 8.6 s the key is present and the button is unarmed |
| 7 | Close and reopen the drawer | PASS — key still present; disarmed |
| 8 | Remove → Confirm | PASS — credential file deleted once, success toast `API-lykill fjarlægður.` |
| 9 | Reopen after deletion | PASS — key absent, Remove disabled again |

**Runtime diagnostics:** 0 page exceptions, 0 console errors and 0 failed
requests were produced by the interaction window. `Log.enable` replayed one
entry buffered from the initial document load:
`404 http://127.0.0.1:1420/favicon.ico` (the dev server has no favicon). It is
pre-existing load noise, not produced by this flow, and is recorded separately.
No `dialog.confirm not allowed` error occurs.

## 4. NOT VERIFIED

- The installed/frozen 0.9.7 application or any packaged candidate. Only the
  source development app was driven.
- Installer, clean install, genuine upgrade, native Save As, production data,
  MAIN/PILOT/USB.
- Other settings flows (theme, integration paths, diagnostics, orphan cleanup)
  were not exercised natively in this slice.
- The rendered browser layout harness (`test:layout:browser`) was not run; the
  static layout contract passed.
- No Python or Rust suite was run because no Python/Rust source changed.

## 5. LIMITATIONS

- The confirm click still closes the drawer through the pre-existing overlay
  click handler, exactly as the old removal did. This phase deliberately did not
  change that general drawer behaviour (Phase 1V observation O1), and saving a
  key still closes the drawer after a successful save.
- The 8-second auto-disarm uses `setTimeout`; if the renderer is blocked for
  longer, the disarm occurs when the callback runs. This is acceptable for the
  inline confirmation, which is not a security boundary.
- The helper is a UI state machine only. It does not itself call the API; the
  component does so only on `shouldDelete === true`.
- No timeout/escape handling was added outside the AI section; Escape elsewhere
  still closes the drawer as before.

## 6. SCOPE-SAFETY

Files changed or added:

- `desktop/src/settings_remove.ts` (new, pure helper)
- `desktop/src/components/settings.ts`
- `desktop/src/i18n.ts`
- `desktop/scripts/settings_remove_confirm_test.mjs` (new test)
- `desktop/package.json` (new `test:settings-remove` script only)
- `PHASE1S_ACCEPTANCE.md`, `CHANGELOG.md`, `TESTING.md`

No `window.confirm`/`window.alert` is used. No Tauri dialog capability,
permission or plugin configuration was added. No schema, engine, Rust, contract,
comparator, provider, OCR/VLM, scheduler, installer or release change was made.

Isolation: only `%TEMP%\kilo\phase1s\gui` (app/engine/WebView2 roots) was used.
`%LOCALAPPDATA%\Teikningayfirferd`, MAIN, PILOT, the 0.9.7 USB, installed
databases and the owner's drawings were not touched. The fake key existed only in
the isolated root and was removed by the test. The app was stopped afterwards and
ports 1420/9345 were released (remaining `cargo build` processes pre-date this
session and were left alone). Nothing was committed or pushed.

## 7. DEFECTS / OBSERVATIONS

1. **D1 fixed.** Removal is now gated by the inline two-step confirmation; the
   key is not deleted on the first click and the `window.confirm` rejection
   cannot occur.
2. **O1 (pre-existing, unchanged):** a successful key save still closes the
   Settings drawer via the overlay’s bubbled click. The confirm path also closes
   it as before. Not changed in this slice.
3. **O2 (pre-existing, not an application error):** the Vite dev server logs a
   `favicon.ico` 404 at initial load. It is outside this flow and was not
   changed.

No functional defect was found in the new behaviour.

## 8. EVIDENCE AND REPRODUCTION

- Unit proof: `cd desktop; npm run test:settings-remove`.
- Code: `desktop/src/settings_remove.ts`,
  `desktop/src/components/settings.ts` (`aiSection`),
  `desktop/src/i18n.ts` (`settings.ai.removeConfirmButton`,
  `settings.ai.removeCancel`).
- Native evidence: `%TEMP%\kilo\phase1s\native-removal.json`, produced by
  `%TEMP%\kilo\phase1s\settings_remove_probe.mjs` and launched with
  `%TEMP%\kilo\phase1s\launch_gui.ps1` (derived from the Phase 1V launcher;
  `BIM_DEBUG_WS_PORT=9345`; isolated roots under `%TEMP%\kilo\phase1s\gui`). The
  probe refuses any target other than the single verified application page.
  Evidence is outside the repository because this slice’s committed scope is
  limited to the files in §6.
- Reproduction: launch the isolated source app, verify exactly one application
  target, run the probe, and confirm `pass: true`, empty `pageErrors`, and the
  recorded credential-file existence transitions.

## 9. DOCUMENTATION

`CHANGELOG.md` gains a PHASE 1S entry and `TESTING.md` gains one PHASE 1S test
line. The Phase 1V report is preserved as history; this report supersedes only
its settings D1 defect statement (now fixed). No documentation claims an
installed or released fix.

## 10. FINAL VERDICT

**PASS**

The first Remove click can no longer delete the AI key; cancel, Escape, a drawer
re-render and the 8-second timer disarm without deleting; confirm after arming
deletes once with the existing success toast and re-render. Static gates pass and
the isolated native Tauri/WebView2 source app reproduced the required journeys
with 0 page exceptions/errors. The fix is source-only, uncommitted and not
verified in the installed/frozen application.
