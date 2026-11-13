# PHASE 1C - EVIDENCE ZOOM IN THE MAIN REVIEW PANE

**Date:** 2026-11-12
**Status:** implemented in source; unreleased; not independently reviewed
**Scope:** one behaviour in the main Drawing Review panes, the shared evidence
focus geometry, one extracted pure helper test, and the existing fit-page
control.

## 1. PROVEN

- Before this slice the main review pane (`desktop/src/views/teikningayfirferd.ts`,
  `updatePanes`) called `PdfPane.focusActive()` after loading each side, which
  only changed the page. The reviewer landed on a whole A1 sheet.
- `PdfPane.focusEvidence()` already existed in `desktop/src/pdf/viewer.ts` and
  was used by the Results modal and pilot. It navigated to the evidence page and
  zoomed/centred a rectangle, but it had no minimum focus box for a native point
  anchor or a tiny rectangle.
- A real centring defect was reproduced in the actual app: every focused
  evidence box was 18 px below the visible vertical centre. The `.pdf-stage`
  element has an 18 px top margin, but the scroll calculation omitted the
  stage offset (`offsetTop = 18`). This affected the existing `focusEvidence()`
  callers as well as the new main-pane use.
- The existing pane toolbar already has the fit-page control
  (`review.zoom.fitPage`, icon `fitPage`). It calls `setFit("page")` and
  returns to the whole sheet. No new toolbar chrome was required.

## 2. IMPLEMENTED

Production source changes (2 source files):

- `desktop/src/pdf/viewer.ts`
  - Added one named minimum constant, `EVIDENCE_MIN_FOCUS_PT = 120`.
  - Added the exported pure helper `expandFocusRect(rect, minPt)`. A rectangle
    is treated as too small when either side is below one third of the minimum
    (40 pt for the default 120 pt minimum); it is expanded around its centre to
    at least 120 x 120 pt, preserving any larger axis. Coordinates are
    normalised. The printed value is never involved.
  - `focusEvidence()` now treats a native point anchor as a degenerate rectangle
    and runs it through the same expansion, so an approximate point is focused
    at a readable minimum rather than a few pixels. Evidence with neither a
    rectangle nor a point (sheet-only) still falls back to `focusActive()`.
  - The focus scroll now includes the stage's own `offsetLeft`/`offsetTop`, so
    the evidence centre lands on the visible pane centre. This corrects the
    proven 18 px vertical offset in every `focusEvidence()` caller.
- `desktop/src/views/teikningayfirferd.ts`
  - The main source pane calls `focusEvidence()` instead of `focusActive()`.
  - The main target pane calls `focusEvidence()` instead of `focusActive()`.
  - The existing `stillCurrent()` guards are unchanged.
  - Evidence navigation (`renderEvidenceNav` next/previous and source/target
    index changes) already routes through `updatePanes`, so it now re-focuses
    each location without a second handler being added.

No change to evidence data, markers, overlay drawing, review contract, saving,
or the Results modal's data or actions. The shared focus correction changes the
modal's vertical focus scroll from 18 px low to centred.

Test and fixture files (not production source):

- `desktop/scripts/viewer_focus_test.mjs` - pure `expandFocusRect` and constant
  test (red before implementation, green after).
- `desktop/package.json` - `test:viewer-focus` script.
- `snapshots/phase1c/tools/build_fixture.py` - isolated synthetic fixture.
- `snapshots/phase1c/tools/launch_gui.ps1` - isolated launcher on port 9345.
- `snapshots/phase1c/tools/native_acceptance_probe.mjs` - CDP acceptance probe.
- `snapshots/phase1c/native-acceptance.json` - numeric evidence.

## 3. VERIFIED

### Automated tests

- `npm run test:viewer-focus` - 8 groups passed: tiny rectangle, point anchor,
  one thin axis, normal rectangle, reversed corners, 40 pt threshold, 39 pt
  expansion and a custom minimum. The helper was red before implementation and
  green after.
- `npm run typecheck` - pass.
- `npm run test:layout` - 147/147 pass.
- `npm run test:review-list`, `test:localization`, `test:analysis`,
  `test:analysis-copy`, `test:assistant-context` - pass.

### Native source-app acceptance

The actual Tauri/WebView2 source development app was driven through its own
verified CDP target (`http://127.0.0.1:1420/`, port 9345) against an isolated
synthetic root under `%TEMP%\kilo\phase1c\gui`. Both source and target panes
were measured. Scale is the toolbar percentage; containment compares the active
evidence overlay's client rectangle with the scroll viewport after scrolling;
centre offset is the active overlay centre minus the viewport centre.

Main review pane (finding selection):

| Case | Pane | Fit | Focus | Page | Active overlay | Inside | Centre |
|---|---|---|---|---|---|---|---|
| readable stored rect (160 x 60 pt) | source | 0.20 | 1.20 | 1 | box | yes | 0, 0 |
| readable stored rect | target | 0.20 | 1.20 | 1 | box | yes | 0, 0 |
| tiny stored rect (10 x 8 pt) | source | 0.20 | 1.52 | 1 | box | yes | 0, 0 |
| tiny stored rect | target | 0.20 | 1.52 | 1 | box | yes | 0, 0 |
| native point anchor | source | 0.20 | 1.52 | 1 | marker | yes | 0, 0 |
| native point anchor | target | 0.20 | 1.52 | 1 | marker | yes | 0, 0 |
| sheet-only stale finding | source | 0.20 | 0.20 | 1 | none | n/a | n/a |
| sheet-only stale finding | target | 0.20 | 0.20 | 1 | none | n/a | n/a |

A second focus after the fit-page click measured 1.60 for the tiny and point
cases and 1.20 for the readable rectangle. The 1.52/1.60 values match the
expected fit of a 120 x 120 pt focus box on the measured pane, not the 10 x 8 pt
stored rectangle.

Direct production `PdfPane` geometry (same module, actual app WebView2; source
and target panes both measured):

| Case | Rel path | Fit | Focus | Expected from expanded box | Match | Page | Inside | Centre |
|---|---|---|---|---|---|---|---|---|
| readable rect | gamma-target / gamma-source | 0.61 | 3.69 | 3.69 | yes | 1 | yes | 0, 0 |
| tiny rect | gamma-target / gamma-source | 0.61 | 4.00 | 4.00 | yes | 1 | yes | 0, 0 |
| point anchor | gamma-target / gamma-source | 0.61 | 4.00 | 4.00 | yes | 1 | yes | 0, 0 |
| rotated 90 page | beta-target.pdf | 0.74 | 4.00 | 4.00 | yes | 1 | yes | 0, 0 |
| different page | multi-source.pdf | 0.61 | 2.95 | 2.952 | yes | 1 -> 2 | yes | 0, 0 |
| sheet-only | multi-source.pdf | 0.61 | 0.61 | n/a | n/a | 1 -> 2 | none | n/a |

The tiny and point cases report 120 x 120 pt as the expanded focus box and the
observed scale equals the expected scale derived from that box. The rotated-page
box is 240 x 640 px, consistent with the 160 x 60 pt rectangle rotated by 90
degrees at scale 4.

Evidence navigation:

- Source pane, two real source locations: fit 0.20 on page 1 -> next 0.96 on
  page 2, active box inside, centre 0, 0 -> previous 0.91 on page 1, active box
  inside, centre 0, 0.
- Target pane, anchor plus reference context: after fit 0.20 the marker is at
  the fit-page position; next moves to the sheet-only reference, where no
  active overlay exists; previous re-focuses the anchor at 1.60, marker inside,
  centre 0, 0. This proves the navigation handler uses `focusEvidence()`.
- Rapid switch normal -> tiny -> point: the final active key is the point
  finding, both panes show the point finding's PDFs, and both active markers are
  inside and centred (0, 0). The `stillCurrent()` guard is unchanged and the
  final settled state is not a stale zoom or scroll from an earlier finding.
- Fit-page control: the existing `review.zoom.fitPage` toolbar button was found
  and clicked in both panes for every main-pane case (`fit_buttons_found` true)
  and restored 0.20 with scroll 0, 0.

Diagnostics: 0 console errors, 0 console warnings, 0 page errors and 0 request
failures for the complete run. The probe refused to attach unless exactly one
application target was listed.

## 4. NOT VERIFIED

- Installed/frozen 0.9.7 or any packaged candidate. Only the source development
  app was driven.
- Native Save As, installer, upgrade/uninstall and production data.
- A finding on a rotated page in the main review pane. The rotated target PDF
  did not produce a production finding in this synthetic fixture, so rotation
  was verified through the production `PdfPane` component in the actual app
  WebView2, not through a main-pane finding.
- A synthetic finding whose evidence has a stored rectangle came from
  presentation-only DB geometry overrides in the disposable fixture. The
  detection/finding itself is production-path; the rectangle and the
  sheet-only stale row are presentation fixtures, not engineering evidence.
- A human reviewer, provider/OCR/VLM behaviour, and the rest of the review
  workflow beyond the evidence-focus cases.

## 5. LIMITATIONS

- The main review pane still draws all of a finding's evidence locations as
  overlays, including inactive locations on other pages. The probe measures the
  active overlay (`.pulse` box or opacity-1 marker); an inactive overlay can be
  outside the viewport. This was already the overlay behaviour and was not
  changed.
- The rapid-switch test measures the final settled state. At 300 ms the panes
  were still loading the previous PDF; once the final PDFs loaded, both panes
  and overlays matched the final finding. The guard was verified, not
  re-implemented.
- The 1.52 versus 1.60 difference is the expected effect of the vertical
  scrollbar appearing after the first zoom; both scales match the expanded
  120 pt focus box calculation for the measured client size.
- The fixture's stored rectangles and stale sheet-only row are synthetic
  presentation geometry; no engineering accuracy is claimed.

## 6. SCOPE-SAFETY

- Only `desktop/src/pdf/viewer.ts` and
  `desktop/src/views/teikningayfirferd.ts` are production source changes.
- No engine, Rust, schema, contract, comparator, provider, OCR/VLM, scheduler,
  installer, release or installed-data change.
- No evidence data, marker, overlay-drawing, review-saving or Results-modal
  action semantics changed. The shared focus scroll now centres correctly.
- The isolated root is `%TEMP%\kilo\phase1c\gui`; installed
  `%LOCALAPPDATA%\Teikningayfirferd`, MAIN, PILOT, the USB and the owner's
  drawings were not touched.
- Automation attached only to the verified source-app WebView2 target. No user
  browser tab or unrelated website was used.
- No commit, push, tag or release.

## 7. DEFECTS / OBSERVATIONS

1. **D1 (corrected): the focus scroll omitted the stage offset.** The
   `.pdf-stage` top margin is 18 px, and the old scroll calculation used the
   viewport point directly. Every `focusEvidence()` caller therefore placed the
   evidence 18 px below the visible centre. The scroll now adds
   `this.stage.offsetLeft`/`offsetTop`. After the correction, all native focus
   cases measured a centre offset of 0, 0.
2. **O1 (observed, not changed): inactive evidence overlays remain drawn.** The
   pane draws every evidence location for the finding. Inactive overlays can
   sit outside the viewport; this is existing overlay behaviour and outside this
   slice.
3. No other defect was found in the bounded evidence-focus behaviour.

## 8. EVIDENCE AND REPRODUCTION

- `snapshots/phase1c/native-acceptance.json` - scale, page, scroll, active
  overlay rectangle, containment, centre offset, navigation and diagnostics for
  source and target panes.
- `snapshots/phase1c/tools/build_fixture.py` - isolated synthetic fixture.
- `snapshots/phase1c/tools/launch_gui.ps1` - isolated launcher (`BIM_DEBUG_WS_PORT=9345`).
- `snapshots/phase1c/tools/native_acceptance_probe.mjs` - CDP driver.
- `desktop/scripts/viewer_focus_test.mjs` - pure geometry test.

Reproduction (isolated only):

```powershell
python snapshots\phase1c\tools\build_fixture.py --force
# launch snapshots\phase1c\tools\launch_gui.ps1, then verify exactly one
# http://127.0.0.1:1420/ target on port 9345
node snapshots\phase1c\tools\native_acceptance_probe.mjs `
  --fixture "$env:TEMP\kilo\phase1c\gui\fixture.json" `
  --endpoint http://127.0.0.1:9345 `
  --out snapshots\phase1c\native-acceptance.json
```

From `desktop`:

```powershell
npm run test:viewer-focus
npm run typecheck
npm run test:layout
```

## 9. DOCUMENTATION

`CHANGELOG.md` and `TESTING.md` each gain one PHASE 1C entry. The Phase 1A/1B/
1B-R/1S/1V reports are preserved as history; this report supersedes only their
"main review evidence focus not verified" limitation for the bounded source-app
scope.

## 10. FINAL VERDICT

**PASS**

The main review pane now focuses the evidence rectangle for both source and
target panes, including stored rectangles, tiny rectangles, native point
anchors, rotated pages, different pages and source/target location navigation.
The existing fit-page control returns to the whole sheet. Sheet-only evidence
falls back to a page change without a console error. Rapid switching settles on
the final finding with no stale zoom or scroll. The proven 18 px centring
defect is corrected. The installed/frozen app remains NOT VERIFIED.
