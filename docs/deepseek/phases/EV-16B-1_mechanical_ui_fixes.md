# EV-16B-1 — Mechanical UI fixes found by EV-16A / EV-16A2 (desktop TypeScript/CSS only)

**Why (reviewer + advisor, 2026-11-15).** EV-16A and EV-16A2 measured the real review workspace. This entry fixes the defects that
need no design decision. The width budget of the review workspace (viewers 136-270 px wide at the supported sizes, one-drawing
mode, toolbar compaction) is a separate reviewer-designed entry (EV-16B-2) that runs AFTER this one in the same files: do NOT
change the two-viewer layout, the column widths, the segmented layout control or the viewer toolbar structure here.

Read first: `docs/deepseek/reports/EV-16A.md` (sections 2 and 9) and `docs/deepseek/reports/EV-16A2.md` (sections 4 and 9).
Evidence screenshots are under `%TEMP%\kilo\ev16a\shots\` and `%TEMP%\kilo\ev16a2\shots\` (open the ones you fix before and after).

## Fixes (each with its own test or assertion; list file + reason in the report)
1. **Maximise-right after maximise-left blanks both viewers (a real bug).** `desktop/src/views/teikningayfirferd.ts`
   `applySplit()`: every branch must set `sourceWrap` and `targetWrap` `display`, `flex` and the splitter `display` explicitly
   (reset the pane the previous branch hid). Add a unit-level test (the existing `scripts/*_test.mjs` style; extract the pure
   decision into a small function if needed) that walks left -> right -> side-by-side -> left -> right and asserts the visible set
   after each step.
2. **Previous-decision banner.** It is a `display:flex` row with four block children inside the 320/360 px details column
   (title 73 px / 4 lines). Make it a vertical stack (title, body sentences, reason, action button below), using the existing
   `.stack` utility or a small `.previous-decision` rule. No wording change.
3. **Finding counter wraps to three lines.** `.finding-nav .progress-text` (`styles/pdf.css`): `white-space: nowrap; flex: none`.
   Check the finding-navigation bar still fits at 1180 (the nav may wrap its buttons to a second row; the counter must not).
4. **Pane titles.** `desktop/src/pdf/viewer.ts` (the `.pane-title` element) and `.pdf-toolbar .pane-title` in `styles/pdf.css`:
   put `min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap` on the inner text `span` (the flex
   container cannot ellipsize its text), let the title shrink (`flex: 1 1 0` with the icon `flex: none`), keep the `title`
   tooltip. No string or i18n change.
5. **Evidence footnote clipped** ("Aðeins samhengi — ekki staðfest sönnun…" / "Context only — not confirmed evidenc…" at 1440):
   let it wrap onto two lines instead of clipping (find the badge/footnote class in `teikningayfirferd.ts` / `styles`).
6. **Project paths.** The project page shows `\\?\C:\...` (a Windows extended-length prefix) and fragments the drawing-folder path
   over three lines. Display-only: strip a leading `\\?\` (and `\\?\UNC\` -> `\\`) in the formatting helper used for display
   (`desktop/src/format.ts` or where `shortenPath` lives), and let long paths wrap at path separators (`overflow-wrap: anywhere`
   is NOT acceptable inside a `\`-separated token: use `word-break: break-word` on a `<wbr>`-after-separator rendering, or an
   ellipsis with the full path in the `title`). Never change a stored or transmitted path. Add a test for the helper.
7. **Contrast.** `--text-faint` on `--bg-surface-2` is 3.9:1 (11 px `.evidence-nav .loc-reason` and other small uses). Adjust the
   token (both themes: dark, light, and the system theme) so every small-text use reaches at least 4.5:1; record the computed
   ratios before/after in the report and add them to `test:layout` (a computed-contrast assertion on the token pairs).
8. **Empty Results** repeats one sentence as heading and body (`results.empty*` keys in `i18n.ts` / `i18n_en.ts`): give the body
   a real second sentence in both languages ("Results shows the findings of the selected project's analysis ..." in your own
   words, Icelandic first, English parity), no engineering claim.
9. **No guessed work package.** `desktop/src/views/verkefni.ts` `applyDraftToValues`: stop pre-filling `workPackage` from the
   first segment of the drawing type (the value flows into the project record and the PDF header as "Verkþáttur"). Leave the
   field empty unless the drafted title block has an explicit work-package field. Update the wizard test/expectations that
   pinned the old behaviour; list them.
10. **Layout check.** `desktop/scripts/layout_browser_check.mjs` (lines ~121-131): the `offsetParent !== null` visibility filter
    is a false positive for controls inside a closed `<details>` (the three `verkefni` failures). Replace it with
    `el.checkVisibility({ contentVisibilityAuto: true, visibilityProperty: true, opacityProperty: true })` or exclude
    `details:not([open]) *`, AND keep a positive control: a synthetic visible button placed below the viewport that the check
    must still report as unreachable (prove the check can fail). Then add a **selected-finding Drawing Review state** at the four
    supported sizes (1180x720, 1366x768, 1536x864, 1920x1080) with real assertions: no horizontal page overflow, the finding
    counter is one line, no pane title is clipped (`scrollWidth <= clientWidth` or an ellipsis is rendered and the `title`
    attribute is present), the maximise buttons never leave both viewers hidden. Run `npm run test:layout:browser`; the result
    must be 0 failures; update the docs that say "3 known failures" (grep `TESTING.md`, `docs/BASELINE_TEST_FAILURES.md`,
    `AGENTS.md`, `CHANGELOG.md` for that wording and add a successor note, do not rewrite history).

## Rules
No `window.confirm/alert/prompt`; every new/changed Icelandic string has its English counterpart (the parity test fails
otherwise); no engine/Rust/version change; stage nothing; no new dependency. Run: `npm run typecheck`, `test:layout`,
`test:layout:browser`, `test:language-switch`, `test:review-draft`, `test:review-list`, `test:previous-decision`,
`test:viewer-focus`, `test:ev14c` and every script you touch. Native check (isolated source app per EV-16A isolation): capture
`review_finding` and `previous_decision` at 1366x768 and 1920x1080 in Icelandic and English before/after for the report; do not
claim a visual result you did not capture.

## Done means
All ten fixes demonstrated (test or capture each), `test:layout:browser` 0 failures with the positive control proving the check
can fail, every listed npm script green with counts, report per `WORKFLOW.md` section 7 with the before/after screenshot names.
